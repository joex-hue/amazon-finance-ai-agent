const fmtUsd = (n) => `$${Number(n || 0).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

async function loadHealth() {
  try {
    const res = await fetch("/api/health");
    const data = await res.json();
    const badge = document.getElementById("healthBadge");
    const modeLabel = data.llm_mode === "deepseek_api" ? "DeepSeek API" : "离线降级模式";
    badge.textContent = `运行中 · ${modeLabel}`;
  } catch {
    document.getElementById("healthBadge").textContent = "服务未连接";
  }
}

async function loadDashboard() {
  const mkt = document.getElementById("marketplaceFilter").value;
  const qs = mkt ? `?marketplace=${encodeURIComponent(mkt)}` : "";
  const res = await fetch(`/api/dashboard${qs}`);
  const data = await res.json();

  document.getElementById("kpiSales").textContent = fmtUsd(data.sales.total_net_sales_usd);
  document.getElementById("kpiUnits").textContent = `净销量 ${data.sales.total_net_units} 件`;

  document.getElementById("kpiProfit").textContent = fmtUsd(data.profits.total_net_profit_usd);
  document.getElementById("kpiMargin").textContent = `综合净利率 ${data.profits.overall_margin_pct}%`;

  const totalAlerts = data.anomalies.sku_alert_count + data.anomalies.settlement_diff_count;
  document.getElementById("kpiAlerts").textContent = `${totalAlerts} 项`;
  document.getElementById("kpiRefundRate").textContent = `整体退款率 ${data.sales.overall_refund_rate_pct}%`;

  document.getElementById("kpiDiff").textContent = fmtUsd(data.reconciliation.total_diff_usd);
  document.getElementById("kpiReconcile").textContent =
    `已平账 ${data.reconciliation.matched_count} 笔 / 差异 ${data.reconciliation.diff_alert_count} 笔`;

  const skuBody = document.getElementById("skuTableBody");
  skuBody.innerHTML = data.profits.skus
    .map((s) => {
      const profitCls = s.net_profit_usd < 0 ? "tag-danger" : s.net_margin_pct < 10 ? "tag-warn" : "tag-ok";
      const acosCls = s.acos_pct > 35 ? "tag-danger" : "";
      const refCls = s.refund_rate_pct > 8 ? "tag-danger" : "";
      return `
        <tr>
          <td><strong>${s.sku}</strong><br/><span style="color:#64748b;font-size:11px">${s.product_name}</span></td>
          <td>${s.marketplace}</td>
          <td>${fmtUsd(s.net_sales_usd)}</td>
          <td class="${acosCls}">${s.acos_pct}%</td>
          <td class="${refCls}">${s.refund_rate_pct}%</td>
          <td class="${profitCls}">${fmtUsd(s.net_profit_usd)}</td>
          <td class="${profitCls}">${s.net_margin_pct}%</td>
        </tr>`;
    })
    .join("");

  const recBody = document.getElementById("reconcileTableBody");
  recBody.innerHTML = data.reconciliation.records
    .map((r) => {
      const cls = r.reconcile_status === "MATCHED" ? "tag-ok" : "tag-danger";
      const label = r.reconcile_status === "MATCHED" ? "已平账" : "差异预警";
      return `
        <tr>
          <td><strong>${r.settlement_id}</strong></td>
          <td>${r.marketplace} / ${r.period_month}</td>
          <td>${fmtUsd(r.expected_payout_usd)}</td>
          <td>${fmtUsd(r.actual_payout_usd)}</td>
          <td class="${cls}">${fmtUsd(r.diff_usd)}</td>
          <td><span class="${cls}">[${label}]</span> ${r.remark || ""}</td>
        </tr>`;
    })
    .join("");
}

async function loadAuditLogs() {
  const res = await fetch("/api/audit-logs?limit=8");
  const data = await res.json();
  const body = document.getElementById("auditTableBody");
  if (!data.logs.length) {
    body.innerHTML = `<tr><td colspan="4" style="color:#64748b">暂无调用日志</td></tr>`;
    return;
  }
  body.innerHTML = data.logs
    .map((l) => `
      <tr>
        <td>${escapeHtml(l.user_query)}</td>
        <td><code>${escapeHtml(l.mode)}</code></td>
        <td><code>${escapeHtml(l.tools_called)}</code></td>
        <td>${l.latency_ms} ms</td>
      </tr>`)
    .join("");
}

function escapeHtml(str) {
  return String(str)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
}

function appendMessage(role, meta, text, trace = []) {
  const box = document.getElementById("chatBox");
  const div = document.createElement("div");
  div.className = `msg ${role === "user" ? "msg-user" : "msg-bot"}`;
  let traceHtml = "";
  if (trace && trace.length) {
    const steps = trace
      .map((t, i) => `${i + 1}. <code>${t.tool}(${JSON.stringify(t.arguments)})</code>`)
      .join("<br/>");
    traceHtml = `<div class="trace-box"><strong>工具调用链：</strong><br/>${steps}</div>`;
  }
  div.innerHTML = `<div class="msg-meta">${escapeHtml(meta)}</div><div class="msg-body">${escapeHtml(text)}</div>${traceHtml}`;
  box.appendChild(div);
  box.scrollTop = box.scrollHeight;
}

async function sendQuery(query) {
  if (!query.trim()) return;
  appendMessage("user", "提问", query);
  const btn = document.getElementById("sendBtn");
  btn.disabled = true;
  btn.textContent = "查询中...";
  try {
    const res = await fetch("/api/agent/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query }),
    });
    const data = await res.json();
    if (!res.ok) {
      appendMessage("bot", "错误", data.error || "请求失败");
    } else {
      appendMessage(
        "bot",
        `Agent · ${data.mode} · ${data.latency_ms} ms`,
        data.answer,
        data.tool_trace
      );
      loadAuditLogs();
    }
  } catch (err) {
    appendMessage("bot", "网络异常", String(err));
  } finally {
    btn.disabled = false;
    btn.textContent = "查询";
  }
}

document.getElementById("chatForm").addEventListener("submit", (e) => {
  e.preventDefault();
  const input = document.getElementById("chatInput");
  const q = input.value;
  input.value = "";
  sendQuery(q);
});

document.querySelectorAll(".chip").forEach((btn) => {
  btn.addEventListener("click", () => sendQuery(btn.dataset.q));
});

document.getElementById("marketplaceFilter").addEventListener("change", loadDashboard);

loadHealth();
loadDashboard();
loadAuditLogs();
