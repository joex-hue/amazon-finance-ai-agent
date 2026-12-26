"""项目一键启动脚本：自动初始化数据库并启动 Flask 服务。"""

import os
from backend.app import create_app

if __name__ == "__main__":
    app = create_app()
    port = int(os.getenv("PORT", "5000"))
    print(f"AmazonBiz-Agent 已启动 -> http://127.0.0.1:{port}")
    app.run(host="0.0.0.0", port=port, debug=False, load_dotenv=False)
