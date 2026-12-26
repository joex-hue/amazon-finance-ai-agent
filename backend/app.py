"""Flask API 入口与静态前端托管。"""

import os
from pathlib import Path
from flask import Flask, jsonify, request, send_from_directory

from backend.agent import run_agent
from backend.db import ensure_database, get_recent_audit_logs
from backend.env_loader import load_local_env
from backend.tools import (
    calculate_sku_profit,
    detect_finance_anomalies,
    generate_reconciliation_report,
    query_sales_summary,
)

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"


def create_app() -> Flask:
    load_local_env()
    ensure_database()
    app = Flask(__name__, static_folder=str(FRONTEND_DIR), static_url_path="")

    @app.route("/")
    def index():
        return send_from_directory(str(FRONTEND_DIR), "index.html")

    @app.route("/favicon.ico")
    def favicon():
        return "", 204

    @app.route("/api/health", methods=["GET"])
    def health():
        return jsonify(
            {
                "status": "ok",
                "service": "amazon-finance-ai-agent",
                "llm_mode": "deepseek_api" if os.getenv("DEEPSEEK_API_KEY", "").strip() else "offline_fallback",
            }
        )

    @app.route("/api/dashboard", methods=["GET"])
    def dashboard():
        marketplace = request.args.get("marketplace") or None
        return jsonify(
            {
                "sales": query_sales_summary(marketplace),
                "profits": calculate_sku_profit(marketplace=marketplace),
                "anomalies": detect_finance_anomalies(),
                "reconciliation": generate_reconciliation_report(),
            }
        )

    @app.route("/api/agent/chat", methods=["POST"])
    def agent_chat():
        data = request.get_json(silent=True) or {}
        query = (data.get("query") or "").strip()
        if not query:
            return jsonify({"error": "query 不能为空"}), 400
        return jsonify(run_agent(query))

    @app.route("/api/audit-logs", methods=["GET"])
    def audit_logs():
        limit = min(int(request.args.get("limit", 15)), 50)
        return jsonify({"logs": get_recent_audit_logs(limit=limit)})

    return app


if __name__ == "__main__":
    app = create_app()
    port = int(os.getenv("PORT", "5000"))
    print(f"AmazonBiz-Agent running at http://127.0.0.1:{port}")
    app.run(host="0.0.0.0", port=port, debug=False, load_dotenv=False)
