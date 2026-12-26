-- AmazonBiz-Agent 跨境电商业务与财务 AI Agent 平台
-- 关系型数据库表结构（兼容 MySQL 8.0 / SQLite 3）

-- 1. 商品主数据与成本表（SKU 维度）
CREATE TABLE IF NOT EXISTS products (
    sku VARCHAR(32) PRIMARY KEY,
    product_name VARCHAR(120) NOT NULL,
    category VARCHAR(50) NOT NULL,
    marketplace VARCHAR(16) NOT NULL,          -- US / DE / UK / JP
    unit_cost_usd DECIMAL(10, 2) NOT NULL,     -- 采购成本（美元）
    fba_fee_usd DECIMAL(10, 2) NOT NULL,       -- FBA 尾程配送费
    referral_rate DECIMAL(5, 4) NOT NULL,      -- 亚马逊平台佣金比例（如 0.15）
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. 亚马逊业务订单表
CREATE TABLE IF NOT EXISTS amazon_orders (
    order_id VARCHAR(40) PRIMARY KEY,
    sku VARCHAR(32) NOT NULL,
    marketplace VARCHAR(16) NOT NULL,
    order_date DATE NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price_usd DECIMAL(10, 2) NOT NULL,
    gross_sales_usd DECIMAL(10, 2) NOT NULL,
    status VARCHAR(20) NOT NULL,               -- COMPLETED / REFUNDED / PENDING
    refund_amount_usd DECIMAL(10, 2) DEFAULT 0.00,
    FOREIGN KEY (sku) REFERENCES products(sku)
);

-- 3. 亚马逊站内广告（PPC）花费表
CREATE TABLE IF NOT EXISTS ad_campaigns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sku VARCHAR(32) NOT NULL,
    marketplace VARCHAR(16) NOT NULL,
    report_month VARCHAR(7) NOT NULL,          -- YYYY-MM
    impressions INTEGER NOT NULL,
    clicks INTEGER NOT NULL,
    ad_spend_usd DECIMAL(10, 2) NOT NULL,
    ad_sales_usd DECIMAL(10, 2) NOT NULL,
    FOREIGN KEY (sku) REFERENCES products(sku)
);

-- 4. 财务结算与对账流水表
CREATE TABLE IF NOT EXISTS finance_settlements (
    settlement_id VARCHAR(40) PRIMARY KEY,
    marketplace VARCHAR(16) NOT NULL,
    period_month VARCHAR(7) NOT NULL,
    expected_payout_usd DECIMAL(12, 2) NOT NULL,
    actual_payout_usd DECIMAL(12, 2) NOT NULL,
    diff_usd DECIMAL(10, 2) NOT NULL,
    reconcile_status VARCHAR(20) NOT NULL,     -- MATCHED / DIFF_ALERT
    remark VARCHAR(255)
);

-- 5. AI Agent 调用审计与性能监控表（用于日常部署运维监控）
CREATE TABLE IF NOT EXISTS agent_audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_query TEXT NOT NULL,
    mode VARCHAR(24) NOT NULL,                 -- deepseek_api / local_router
    tools_called TEXT NOT NULL,                -- JSON 数组
    latency_ms INTEGER NOT NULL,
    status VARCHAR(16) NOT NULL,               -- SUCCESS / ERROR
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 复合索引：加速站点+日期、SKU+月份聚合查询
CREATE INDEX IF NOT EXISTS idx_orders_mkt_date ON amazon_orders (marketplace, order_date);
CREATE INDEX IF NOT EXISTS idx_orders_sku_status ON amazon_orders (sku, status);
CREATE INDEX IF NOT EXISTS idx_ads_sku_month ON ad_campaigns (sku, report_month);
CREATE INDEX IF NOT EXISTS idx_finance_mkt_month ON finance_settlements (marketplace, period_month);
