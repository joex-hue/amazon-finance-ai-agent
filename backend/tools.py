"""跨境电商业务与财务 Agent 工具集（OpenAI / DeepSeek Function Calling 标准定义）。"""

from typing import Any, Dict, List, Optional

from backend.db import query_all


def query_sales_summary(marketplace: Optional[str] = None) -> Dict[str, Any]:
    """按站点汇总亚马逊业务订单销售额、销量与退款率。"""
    where = ""
    params: tuple = ()
    if marketplace:
        where = "WHERE UPPER(o.marketplace) = UPPER(?)"
        params = (marketplace,)

    rows = query_all(
        f"""
        SELECT
            o.marketplace,
            SUM(CASE WHEN o.status = 'COMPLETED' THEN o.quantity ELSE 0 END) AS net_units,
            SUM(CASE WHEN o.status = 'REFUNDED' THEN o.quantity ELSE 0 END) AS refund_units,
            ROUND(SUM(CASE WHEN o.status = 'COMPLETED' THEN o.gross_sales_usd ELSE 0 END), 2) AS net_sales_usd,
            ROUND(SUM(o.refund_amount_usd), 2) AS refund_usd
        FROM amazon_orders o
        {where}
        GROUP BY o.marketplace
        ORDER BY net_sales_usd DESC
        """,
        params,
    )

    total_sales = round(sum(r["net_sales_usd"] for r in rows), 2)
    total_refund = round(sum(r["refund_usd"] for r in rows), 2)
    total_units = sum(r["net_units"] for r in rows)
    total_refund_units = sum(r["refund_units"] for r in rows)
    for r in rows:
        denom = r["net_units"] + r["refund_units"]
        r["refund_rate_pct"] = round((r["refund_units"] / denom) * 100, 2) if denom else 0.0

    return {
        "filter_marketplace": marketplace or "ALL",
        "total_net_sales_usd": total_sales,
        "total_refund_usd": total_refund,
        "total_net_units": total_units,
        "overall_refund_rate_pct": round(
            (total_refund_units / (total_units + total_refund_units)) * 100, 2
        )
        if (total_units + total_refund_units)
        else 0.0,
        "by_marketplace": rows,
    }


def calculate_sku_profit(sku: Optional[str] = None, marketplace: Optional[str] = None) -> Dict[str, Any]:
    """联动业务订单、商品采购成本、FBA配送费、平台佣金与站内广告花费，核算各 SKU 净利润与毛利率。"""
    clauses: List[str] = []
    params: List[Any] = []
    if sku:
        clauses.append("UPPER(p.sku) = UPPER(?)")
        params.append(sku)
    if marketplace:
        clauses.append("UPPER(p.marketplace) = UPPER(?)")
        params.append(marketplace)
    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""

    rows = query_all(
        f"""
        SELECT
            p.sku,
            p.product_name,
            p.category,
            p.marketplace,
            p.unit_cost_usd,
            p.fba_fee_usd,
            p.referral_rate,
            COALESCE(o.completed_units, 0) AS completed_units,
            COALESCE(o.refunded_units, 0) AS refunded_units,
            ROUND(COALESCE(o.net_sales_usd, 0), 2) AS net_sales_usd,
            ROUND(COALESCE(o.refund_usd, 0), 2) AS refund_usd,
            ROUND(COALESCE(a.ad_spend_usd, 0), 2) AS ad_spend_usd,
            ROUND(COALESCE(a.ad_sales_usd, 0), 2) AS ad_sales_usd
        FROM products p
        LEFT JOIN (
            SELECT
                sku,
                SUM(CASE WHEN status = 'COMPLETED' THEN quantity ELSE 0 END) AS completed_units,
                SUM(CASE WHEN status = 'REFUNDED' THEN quantity ELSE 0 END) AS refunded_units,
                SUM(CASE WHEN status = 'COMPLETED' THEN gross_sales_usd ELSE 0 END) AS net_sales_usd,
                SUM(refund_amount_usd) AS refund_usd
            FROM amazon_orders
            GROUP BY sku
        ) o ON p.sku = o.sku
        LEFT JOIN (
            SELECT sku, SUM(ad_spend_usd) AS ad_spend_usd, SUM(ad_sales_usd) AS ad_sales_usd
            FROM ad_campaigns
            GROUP BY sku
        ) a ON p.sku = a.sku
        {where}
        ORDER BY net_sales_usd DESC
        """,
        tuple(params),
    )

    items = []
    total_profit = 0.0
    total_sales = 0.0
    for r in rows:
        sales = float(r["net_sales_usd"])
        units = int(r["completed_units"])
        refund_units = int(r["refunded_units"])
        cogs = round(units * float(r["unit_cost_usd"]), 2)
        fba = round((units + refund_units) * float(r["fba_fee_usd"]), 2)
        commission = round(sales * float(r["referral_rate"]), 2)
        ad_spend = float(r["ad_spend_usd"])
        ad_sales = float(r["ad_sales_usd"])
        net_profit = round(sales - cogs - fba - commission - ad_spend, 2)
        margin_pct = round((net_profit / sales) * 100, 2) if sales > 0 else 0.0
        acos_pct = round((ad_spend / ad_sales) * 100, 2) if ad_sales > 0 else 0.0
        denom = units + refund_units
        refund_rate_pct = round((refund_units / denom) * 100, 2) if denom > 0 else 0.0

        total_profit += net_profit
        total_sales += sales
        items.append(
            {
                "sku": r["sku"],
                "product_name": r["product_name"],
                "marketplace": r["marketplace"],
                "completed_units": units,
                "refund_rate_pct": refund_rate_pct,
                "net_sales_usd": sales,
                "cogs_usd": cogs,
                "fba_fee_total_usd": fba,
                "commission_usd": commission,
                "ad_spend_usd": ad_spend,
                "acos_pct": acos_pct,
                "net_profit_usd": net_profit,
                "net_margin_pct": margin_pct,
            }
        )

    return {
        "sku_count": len(items),
        "total_net_sales_usd": round(total_sales, 2),
        "total_net_profit_usd": round(total_profit, 2),
        "overall_margin_pct": round((total_profit / total_sales) * 100, 2) if total_sales > 0 else 0.0,
        "skus": items,
    }


def detect_finance_anomalies(
    max_acos_pct: float = 35.0,
    max_refund_rate_pct: float = 8.0,
    min_margin_pct: float = 10.0,
) -> Dict[str, Any]:
    """自动巡检业财风险：亏损/低毛利 SKU、高退货率、广告 ACoS 超标及财务对账差异。"""
    profit_data = calculate_sku_profit()
    sku_alerts = []
    for item in profit_data["skus"]:
        reasons = []
        if item["net_profit_usd"] < 0:
            reasons.append(f"净利润亏损（${item['net_profit_usd']}）")
        elif item["net_margin_pct"] < min_margin_pct:
            reasons.append(f"净利率偏低（{item['net_margin_pct']}% < {min_margin_pct}%）")
        if item["acos_pct"] > max_acos_pct:
            reasons.append(f"广告 ACoS 超标（{item['acos_pct']}% > {max_acos_pct}%）")
        if item["refund_rate_pct"] > max_refund_rate_pct:
            reasons.append(f"退货率偏高（{item['refund_rate_pct']}% > {max_refund_rate_pct}%）")
        if reasons:
            sku_alerts.append(
                {
                    "sku": item["sku"],
                    "product_name": item["product_name"],
                    "marketplace": item["marketplace"],
                    "net_profit_usd": item["net_profit_usd"],
                    "acos_pct": item["acos_pct"],
                    "refund_rate_pct": item["refund_rate_pct"],
                    "severity": "HIGH" if item["net_profit_usd"] < 0 else "MEDIUM",
                    "reasons": reasons,
                }
            )

    settlement_diffs = query_all(
        """
        SELECT settlement_id, marketplace, period_month, expected_payout_usd, actual_payout_usd, diff_usd, remark
        FROM finance_settlements
        WHERE reconcile_status != 'MATCHED'
        ORDER BY ABS(diff_usd) DESC
        """
    )

    return {
        "sku_alert_count": len(sku_alerts),
        "settlement_diff_count": len(settlement_diffs),
        "sku_alerts": sku_alerts,
        "settlement_diffs": settlement_diffs,
    }


def generate_reconciliation_report() -> Dict[str, Any]:
    """生成业财对账总览：对比业务预计回款与财务实际到账，输出差异明细与处理建议。"""
    rows = query_all(
        """
        SELECT settlement_id, marketplace, period_month, expected_payout_usd, actual_payout_usd, diff_usd, reconcile_status, remark
        FROM finance_settlements
        ORDER BY period_month DESC, marketplace ASC
        """
    )
    total_expected = round(sum(r["expected_payout_usd"] for r in rows), 2)
    total_actual = round(sum(r["actual_payout_usd"] for r in rows), 2)
    total_diff = round(sum(r["diff_usd"] for r in rows), 2)
    diff_rows = [r for r in rows if r["reconcile_status"] != "MATCHED"]

    return {
        "total_settlements": len(rows),
        "matched_count": len(rows) - len(diff_rows),
        "diff_alert_count": len(diff_rows),
        "total_expected_payout_usd": total_expected,
        "total_actual_payout_usd": total_actual,
        "total_diff_usd": total_diff,
        "records": rows,
    }


TOOL_REGISTRY = {
    "query_sales_summary": query_sales_summary,
    "calculate_sku_profit": calculate_sku_profit,
    "detect_finance_anomalies": detect_finance_anomalies,
    "generate_reconciliation_report": generate_reconciliation_report,
}

# 标准 OpenAI / DeepSeek Function Calling Schema
TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "query_sales_summary",
            "description": "查询亚马逊各站点（US/DE/UK/JP）的净销售额、销量、退款金额与退款率汇总。",
            "parameters": {
                "type": "object",
                "properties": {
                    "marketplace": {
                        "type": "string",
                        "description": "可选站点代码：US、DE、UK、JP，不传则查询全部站点。",
                    }
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calculate_sku_profit",
            "description": "联动订单、采购成本、FBA配送费、平台佣金与广告费，核算单个或全部 SKU 的净利润与毛利率。",
            "parameters": {
                "type": "object",
                "properties": {
                    "sku": {"type": "string", "description": "可选 SKU 编码，例如 AMZ-PET-05。"},
                    "marketplace": {"type": "string", "description": "可选站点代码，例如 US。"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "detect_finance_anomalies",
            "description": "自动巡检业务与财务异常：亏损 SKU、高退货率、广告 ACoS 超标以及财务结算回款差异。",
            "parameters": {
                "type": "object",
                "properties": {
                    "max_acos_pct": {"type": "number", "description": "广告 ACoS 告警阈值，默认 35。"},
                    "max_refund_rate_pct": {"type": "number", "description": "退货率告警阈值，默认 8。"},
                    "min_margin_pct": {"type": "number", "description": "最低净利率阈值，默认 10。"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "generate_reconciliation_report",
            "description": "查询业务与财务结算对账表，返回预期回款、实际到账、对账差异及原因备注。",
            "parameters": {"type": "object", "properties": {}},
        },
    },
]
