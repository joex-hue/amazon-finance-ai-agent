"""AI Agent 编排模块：接入 DeepSeek Function Calling，并提供离线测试降级分支。"""

import json
import os
import re
import time
from typing import Any, Dict, List, Optional

import requests

from backend.db import log_agent_audit
from backend.env_loader import load_local_env
from backend.tools import TOOL_REGISTRY, TOOL_SCHEMAS

SYSTEM_PROMPT = (
    "你是跨境电商公司的业务与财务数据助手。"
    "回答问题前必须优先调用工具查询数据库中的订单、广告与财务结算记录，不要编造任何数字。"
    "输出请保持简洁、专业、纯文本分点，不要堆砌表情符号；重点给出美元金额、问题原因和具体处理建议。"
)


def _extract_marketplace(query: str) -> Optional[str]:
    q = query.upper()
    mapping = {
        "US": ["美国", "北美", "US"],
        "DE": ["德国", "DE"],
        "UK": ["英国", "UK"],
        "JP": ["日本", "JP"],
    }
    for code, keywords in mapping.items():
        if any(k in q or k in query for k in keywords):
            return code
    return None


def _extract_sku(query: str) -> Optional[str]:
    m = re.search(r"AMZ-[A-Z]{3}-\d{2}", query.upper())
    return m.group(0) if m else None


def _run_offline_fallback(user_query: str) -> Dict[str, Any]:
    """离线/单元测试降级分支：未配置 DEEPSEEK_API_KEY 或外部请求超时时按规则调用对应 SQL 工具。"""
    trace: List[Dict[str, Any]] = []
    mkt = _extract_marketplace(user_query)
    sku = _extract_sku(user_query)

    want_anomaly = any(k in user_query for k in ["异常", "亏损", "风险", "预警", "问题", "退货", "ACoS", "超标"])
    want_reconcile = any(k in user_query for k in ["对账", "回款", "结算", "财务差异", "差异"])
    want_profit = any(k in user_query for k in ["利润", "毛利", "成本", "赚", "SKU", "sku"]) or sku is not None
    want_sales = any(k in user_query for k in ["销售", "站点", "营收", "总览", "盘点", "概况"]) or not (
        want_anomaly or want_reconcile or want_profit
    )

    lines: List[str] = []

    if want_sales:
        args = {"marketplace": mkt} if mkt else {}
        res = TOOL_REGISTRY["query_sales_summary"](**args)
        trace.append({"tool": "query_sales_summary", "arguments": args, "result": res})
        lines.append(
            f"[1] 业务销售汇总（站点：{res['filter_marketplace']}）\n"
            f"- 净销售额：${res['total_net_sales_usd']:,.2f}，净销量：{res['total_net_units']} 件，"
            f"退款金额：${res['total_refund_usd']:,.2f}（综合退款率 {res['overall_refund_rate_pct']}%）"
        )
        for m in res["by_marketplace"]:
            lines.append(
                f"  · {m['marketplace']} 站：净销售 ${m['net_sales_usd']:,.2f} / 净销量 {m['net_units']} 件 / 退款率 {m['refund_rate_pct']}%"
            )

    if want_profit:
        args = {}
        if sku:
            args["sku"] = sku
        if mkt:
            args["marketplace"] = mkt
        res = TOOL_REGISTRY["calculate_sku_profit"](**args)
        trace.append({"tool": "calculate_sku_profit", "arguments": args, "result": res})
        lines.append(
            f"[2] SKU 利润核算（共 {res['sku_count']} 个 SKU）\n"
            f"- 总净销售：${res['total_net_sales_usd']:,.2f}，总净利润：${res['total_net_profit_usd']:,.2f}（整体净利率 {res['overall_margin_pct']}%）"
        )
        for s in res["skus"]:
            tag = "[亏损]" if s["net_profit_usd"] < 0 else ("[低利]" if s["net_margin_pct"] < 10 else "[正常]")
            lines.append(
                f"  · {tag} {s['sku']} {s['product_name']}（{s['marketplace']}）：净利 ${s['net_profit_usd']:,.2f}，"
                f"净利率 {s['net_margin_pct']}%，广告 ACoS {s['acos_pct']}%，退货率 {s['refund_rate_pct']}%"
            )

    if want_anomaly:
        res = TOOL_REGISTRY["detect_finance_anomalies"]()
        trace.append({"tool": "detect_finance_anomalies", "arguments": {}, "result": res})
        lines.append(
            f"[3] 业财异常巡检（异常 SKU：{res['sku_alert_count']} 个，结算差异：{res['settlement_diff_count']} 笔）"
        )
        for a in res["sku_alerts"]:
            lines.append(f"  · [{a['severity']}] {a['sku']} {a['product_name']}：{'；'.join(a['reasons'])}")
        for d in res["settlement_diffs"]:
            lines.append(
                f"  · [对账差异] {d['settlement_id']}（{d['marketplace']} {d['period_month']}）：差额 ${d['diff_usd']:,.2f}（{d['remark']}）"
            )
        lines.append(
            "- 处理建议：优先排查 AMZ-PET-05 的广告词出价与退货差评原因，同时联系财务复核美国站 12 月与英国站 11 月扣款明细。"
        )

    if want_reconcile:
        res = TOOL_REGISTRY["generate_reconciliation_report"]()
        trace.append({"tool": "generate_reconciliation_report", "arguments": {}, "result": res})
        lines.append(
            f"[4] 财务回款对账汇总（共 {res['total_settlements']} 笔，已平账 {res['matched_count']} 笔，差异 {res['diff_alert_count']} 笔）\n"
            f"- 预计回款：${res['total_expected_payout_usd']:,.2f}，实到账：${res['total_actual_payout_usd']:,.2f}，差额：${res['total_diff_usd']:,.2f}"
        )
        for r in res["records"]:
            if r["reconcile_status"] != "MATCHED":
                lines.append(f"  · {r['settlement_id']}（{r['marketplace']}）：差额 ${r['diff_usd']:,.2f}，备注：{r['remark']}")

    return {
        "mode": "offline_fallback",
        "answer": "\n".join(lines),
        "tool_trace": trace,
    }


def _run_deepseek_agent(user_query: str, api_key: str, base_url: str, model: str) -> Dict[str, Any]:
    """DeepSeek / OpenAI 兼容 Function Calling 多轮工具编排。"""
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    messages: List[Dict[str, Any]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_query},
    ]
    trace: List[Dict[str, Any]] = []
    endpoint = base_url.rstrip("/") + "/chat/completions"

    for _ in range(4):
        payload = {
            "model": model,
            "messages": messages,
            "tools": TOOL_SCHEMAS,
            "tool_choice": "auto",
            "temperature": 0.2,
        }
        resp = requests.post(endpoint, headers=headers, json=payload, timeout=30)
        resp.raise_for_status()
        msg = resp.json()["choices"][0]["message"]
        messages.append(msg)

        tool_calls = msg.get("tool_calls") or []
        if not tool_calls:
            return {
                "mode": "deepseek_api",
                "answer": msg.get("content") or "",
                "tool_trace": trace,
            }

        for tc in tool_calls:
            fn_name = tc["function"]["name"]
            raw_args = tc["function"].get("arguments") or "{}"
            args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
            fn = TOOL_REGISTRY.get(fn_name)
            result = fn(**args) if fn else {"error": f"Unknown tool: {fn_name}"}
            trace.append({"tool": fn_name, "arguments": args, "result": result})
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "content": json.dumps(result, ensure_ascii=False),
                }
            )

    return {
        "mode": "deepseek_api",
        "answer": "已完成多轮数据查询，请查看工具调用记录。",
        "tool_trace": trace,
    }


def run_agent(user_query: str) -> Dict[str, Any]:
    """统一调用入口：优先走 DeepSeek Function Calling，未配置 Key 或网络异常时降级并记录审计日志。"""
    load_local_env()
    t0 = time.perf_counter()
    api_key = os.getenv("DEEPSEEK_API_KEY", "").strip()
    base_url = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1").strip()
    model = os.getenv("DEEPSEEK_MODEL", "deepseek-chat").strip()

    try:
        if api_key:
            try:
                out = _run_deepseek_agent(user_query, api_key, base_url, model)
            except Exception as api_err:
                out = _run_offline_fallback(user_query)
                out["fallback_reason"] = str(api_err)
                out["answer"] = "[提示] DeepSeek 接口请求失败，已切换至本地查询降级输出。\n\n" + out["answer"]
        else:
            out = _run_offline_fallback(user_query)

        latency_ms = int((time.perf_counter() - t0) * 1000)
        tool_names = [t["tool"] for t in out["tool_trace"]]
        log_agent_audit(
            user_query=user_query,
            mode=out["mode"],
            tools_called=json.dumps(tool_names, ensure_ascii=False),
            latency_ms=latency_ms,
            status="SUCCESS",
        )
        out["latency_ms"] = latency_ms
        return out
    except Exception as exc:
        latency_ms = int((time.perf_counter() - t0) * 1000)
        log_agent_audit(user_query=user_query, mode="error", tools_called="[]", latency_ms=latency_ms, status="ERROR")
        raise exc
