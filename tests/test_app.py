"""AmazonBiz-Agent 自动化单元测试与 HTTP 接口集成测试。"""

import json
import os
import tempfile
import unittest
from pathlib import Path

from backend.app import create_app
from backend.tools import (
    calculate_sku_profit,
    detect_finance_anomalies,
    generate_reconciliation_report,
    query_sales_summary,
)
from database.seed import init_db


class AmazonFinanceAgentTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp_dir.name) / "test_amazon.db"
        os.environ["DB_PATH"] = str(self.db_path)
        os.environ["DEEPSEEK_API_KEY"] = ""
        init_db(self.db_path, reset=True)
        self.app = create_app()
        self.client = self.app.test_client()

    def tearDown(self):
        os.environ.pop("DB_PATH", None)
        self.tmp_dir.cleanup()

    def test_health_and_frontend_static(self):
        resp = self.client.get("/api/health")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["status"], "ok")
        self.assertEqual(data["llm_mode"], "offline_fallback")

        for path in ["/", "/style.css", "/app.js"]:
            with self.client.get(path) as r:
                self.assertEqual(r.status_code, 200, f"Static route failed: {path}")

    def test_sales_and_profit_calculation(self):
        sales = query_sales_summary("US")
        self.assertEqual(sales["filter_marketplace"], "US")
        self.assertGreater(sales["total_net_sales_usd"], 30000)

        pet_profit = calculate_sku_profit(sku="AMZ-PET-05")
        self.assertEqual(pet_profit["sku_count"], 1)
        pet = pet_profit["skus"][0]
        # AMZ-PET-05 退货率偏高 + 广告超支，应检出负利润
        self.assertLess(pet["net_profit_usd"], 0)
        self.assertGreater(pet["acos_pct"], 40)

    def test_anomaly_and_reconciliation(self):
        anomalies = detect_finance_anomalies()
        self.assertGreaterEqual(anomalies["sku_alert_count"], 1)
        self.assertEqual(anomalies["settlement_diff_count"], 2)
        alert_skus = [a["sku"] for a in anomalies["sku_alerts"]]
        self.assertIn("AMZ-PET-05", alert_skus)

        rec = generate_reconciliation_report()
        self.assertEqual(rec["total_settlements"], 5)
        self.assertLess(rec["total_diff_usd"], 0)

    def test_dashboard_and_agent_chat_pipeline(self):
        dash = self.client.get("/api/dashboard")
        self.assertEqual(dash.status_code, 200)
        self.assertIn("profits", dash.get_json())

        chat = self.client.post(
            "/api/agent/chat",
            data=json.dumps({"query": "帮我巡检亏损SKU和财务对账差异"}),
            content_type="application/json",
        )
        self.assertEqual(chat.status_code, 200)
        body = chat.get_json()
        self.assertIn("AMZ-PET-05", body["answer"])
        called = [t["tool"] for t in body["tool_trace"]]
        self.assertIn("detect_finance_anomalies", called)
        self.assertIn("generate_reconciliation_report", called)

        # 验证审计日志已自动写入数据库
        logs_resp = self.client.get("/api/audit-logs")
        self.assertEqual(logs_resp.status_code, 200)
        logs = logs_resp.get_json()["logs"]
        self.assertEqual(len(logs), 1)
        self.assertEqual(logs[0]["status"], "SUCCESS")


if __name__ == "__main__":
    unittest.main()
