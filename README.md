# AmazonBiz-Agent

结合毕设里 Python Flask + DeepSeek 的开发经验，针对亚马逊跨境电商日常“业务看订单、财务算利润和对账难打通”的场景写的一个业财查询与对账小系统。

核心思路是把常用的业财 SQL 查询封装成标准 Function Calling 工具，前端发自然语言问题给 DeepSeek，大模型自己决定调哪些工具查库，最后再结合真实数据给出分析和风险提示。

## 主要功能

- **多站点看板**：按 US / DE / JP / UK 筛选净销售额、净销量、综合净利率与回款差额。
- **SKU 利润核算**：联动商品采购成本、FBA 尾程费、平台佣金（15%）和站内 PPC 广告费计算单品净利。
- **DeepSeek Function Calling 问答**：
  - `query_sales_summary`：按站点统计净销售与退款率
  - `calculate_sku_profit`：核算单个或全部 SKU 净利润与广告 ACoS
  - `detect_finance_anomalies`：自动巡检亏损 SKU、高退货率、ACoS 超标及回款差异
  - `generate_reconciliation_report`：汇总财务结算应回款与实到账差额
- **离线降级与审计日志**：
  - 未配置 `DEEPSEEK_API_KEY` 或外部接口超时时，自动走 `offline_fallback` 分支，方便本地单元测试和无网演示。
  - 每次查询自动记录模式、工具调用链与响应耗时到 `agent_audit_logs` 表，前端可直接查看。

## 目录结构

- `database/schema.sql`：5 张核心表结构（含外键及复合索引，兼容 SQLite 3 / MySQL 8）
- `database/seed.py`：初始化模拟订单、广告及结算数据（内置了高退货+广告超支的亏损款 `AMZ-PET-05` 方便演示预警）
- `backend/tools.py`：4 个业财 SQL 工具函数与 Tool Schema
- `backend/agent.py`：DeepSeek Function Calling 多轮调用循环与异常降级逻辑
- `backend/app.py`：Flask 接口（`/api/health`、`/api/dashboard`、`/api/agent/chat`、`/api/audit-logs`）
- `frontend/`：纯静态看板与问答页面，开箱即用
- `tests/test_app.py`：核心计算逻辑与接口的 `unittest` 自动化测试

## 本地运行

```bash
# 1. 创建虚拟环境并安装依赖
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2. 配置 DeepSeek API Key（.env 已被 .gitignore 忽略，不会上传）
copy .env.example .env
# 在 .env 中填入 DEEPSEEK_API_KEY=你的密钥

# 3. 启动服务（首次运行会自动生成数据库并写入测试数据）
python run.py
# 浏览器访问 http://127.0.0.1:5000
```

Docker 启动：

```bash
docker compose up -d --build
```

运行测试：

```bash
python -m unittest discover -s tests -v
```

## 开发记录与后续计划（TODO）

- [x] 完成 5 张业财基础表与多站点模拟数据
- [x] 跑通 DeepSeek Function Calling 多轮工具调用与离线降级
- [x] 补充接口单元测试与 Docker 启动配置
- [ ] 支持上传真实亚马逊 Settlement / Business Report CSV 导入数据库
- [ ] 增加对账差异表导出 Excel 功能
- [ ] 后续计划把前端拆分为独立 Vue 3 + Vite 工程
