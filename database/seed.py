"""初始化模拟亚马逊多站点业务订单、广告投放与财务结算数据。"""

import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
SCHEMA_PATH = BASE_DIR / "database" / "schema.sql"
DEFAULT_DB_PATH = BASE_DIR / "database" / "amazon_biz.db"


PRODUCTS = [
    ("AMZ-EAR-01", "无线降噪蓝牙耳机 Pro", "3C数码", "US", 14.50, 5.20, 0.15),
    ("AMZ-CHG-02", "65W 氮化镓多口快充头", "3C数码", "US", 8.20, 4.10, 0.15),
    ("AMZ-LED-03", "智能磁吸护眼台灯", "家居照明", "DE", 11.00, 5.80, 0.15),
    ("AMZ-KIT-04", "便携真空咖啡保温杯", "厨具家居", "JP", 6.50, 4.30, 0.15),
    ("AMZ-PET-05", "自动感应宠物饮水机", "宠物用品", "US", 13.80, 6.90, 0.15),
    ("AMZ-HUB-06", "Type-C 8合1 扩展坞", "3C数码", "UK", 9.60, 4.60, 0.15),
]

ORDERS = [
    # US - AMZ-EAR-01 (高毛利主力款)
    ("ORD-202611-001", "AMZ-EAR-01", "US", "2026-11-03", 120, 59.99, 7198.80, "COMPLETED", 0.00),
    ("ORD-202611-002", "AMZ-EAR-01", "US", "2026-11-12", 145, 59.99, 8698.55, "COMPLETED", 0.00),
    ("ORD-202611-003", "AMZ-EAR-01", "US", "2026-11-24", 10, 59.99, 599.90, "REFUNDED", 599.90),
    ("ORD-202612-001", "AMZ-EAR-01", "US", "2026-12-05", 160, 59.99, 9598.40, "COMPLETED", 0.00),
    # US - AMZ-CHG-02 (稳定盈利款)
    ("ORD-202611-004", "AMZ-CHG-02", "US", "2026-11-08", 210, 32.99, 6927.90, "COMPLETED", 0.00),
    ("ORD-202611-005", "AMZ-CHG-02", "US", "2026-11-21", 8, 32.99, 263.92, "REFUNDED", 263.92),
    ("ORD-202612-002", "AMZ-CHG-02", "US", "2026-12-09", 230, 32.99, 7587.70, "COMPLETED", 0.00),
    # DE - AMZ-LED-03 (正常盈利)
    ("ORD-202611-006", "AMZ-LED-03", "DE", "2026-11-10", 95, 42.00, 3990.00, "COMPLETED", 0.00),
    ("ORD-202612-003", "AMZ-LED-03", "DE", "2026-12-07", 110, 42.00, 4620.00, "COMPLETED", 0.00),
    ("ORD-202612-004", "AMZ-LED-03", "DE", "2026-12-15", 6, 42.00, 252.00, "REFUNDED", 252.00),
    # JP - AMZ-KIT-04 (健康高周转)
    ("ORD-202611-007", "AMZ-KIT-04", "JP", "2026-11-14", 180, 26.50, 4770.00, "COMPLETED", 0.00),
    ("ORD-202612-005", "AMZ-KIT-04", "JP", "2026-12-11", 195, 26.50, 5167.50, "COMPLETED", 0.00),
    # US - AMZ-PET-05 (异常预警款：退货率偏高 + 广告 ACoS 超标导致亏损)
    ("ORD-202611-008", "AMZ-PET-05", "US", "2026-11-06", 70, 34.99, 2449.30, "COMPLETED", 0.00),
    ("ORD-202611-009", "AMZ-PET-05", "US", "2026-11-19", 18, 34.99, 629.82, "REFUNDED", 629.82),
    ("ORD-202612-006", "AMZ-PET-05", "US", "2026-12-04", 65, 34.99, 2274.35, "COMPLETED", 0.00),
    ("ORD-202612-007", "AMZ-PET-05", "US", "2026-12-18", 16, 34.99, 559.84, "REFUNDED", 559.84),
    # UK - AMZ-HUB-06 (轻微广告偏高，低毛利)
    ("ORD-202611-010", "AMZ-HUB-06", "UK", "2026-11-16", 110, 29.99, 3298.90, "COMPLETED", 0.00),
    ("ORD-202612-008", "AMZ-HUB-06", "UK", "2026-12-12", 105, 29.99, 3148.95, "COMPLETED", 0.00),
    ("ORD-202612-009", "AMZ-HUB-06", "UK", "2026-12-20", 11, 29.99, 329.89, "REFUNDED", 329.89),
]

AD_CAMPAIGNS = [
    ("AMZ-EAR-01", "US", "2026-11", 185000, 2950, 2150.00, 11200.00),
    ("AMZ-EAR-01", "US", "2026-12", 142000, 2310, 1480.00, 8200.00),
    ("AMZ-CHG-02", "US", "2026-11", 112000, 1840, 960.00, 5400.00),
    ("AMZ-CHG-02", "US", "2026-12", 125000, 2010, 1020.00, 6100.00),
    ("AMZ-LED-03", "DE", "2026-11", 64000, 980, 620.00, 3100.00),
    ("AMZ-LED-03", "DE", "2026-12", 72000, 1120, 690.00, 3650.00),
    ("AMZ-KIT-04", "JP", "2026-11", 89000, 1460, 580.00, 3900.00),
    ("AMZ-KIT-04", "JP", "2026-12", 95000, 1590, 610.00, 4250.00),
    # AMZ-PET-05: 广告超支，ACoS > 45%
    ("AMZ-PET-05", "US", "2026-11", 98000, 1620, 1380.00, 2100.00),
    ("AMZ-PET-05", "US", "2026-12", 91000, 1510, 1290.00, 1950.00),
    ("AMZ-HUB-06", "UK", "2026-11", 58000, 890, 680.00, 2250.00),
    ("AMZ-HUB-06", "UK", "2026-12", 61000, 920, 740.00, 2100.00),
]

FINANCE_SETTLEMENTS = [
    ("STL-US-202611", "US", "2026-11", 14820.50, 14820.50, 0.00, "MATCHED", "美国站 11 月回款已核销"),
    ("STL-DE-202611", "DE", "2026-11", 2385.00, 2385.00, 0.00, "MATCHED", "德国站 11 月回款已核销"),
    ("STL-JP-202611", "JP", "2026-11", 2940.00, 2940.00, 0.00, "MATCHED", "日本站 11 月回款已核销"),
    ("STL-UK-202611", "UK", "2026-11", 1745.20, 1612.80, -132.40, "DIFF_ALERT", "英国站存在 VAT 预扣与仓储费差异，待财务核查"),
    ("STL-US-202612", "US", "2026-12", 12650.00, 12210.40, -439.60, "DIFF_ALERT", "美国站 AMZ-PET-05 高额退货扣款与广告账单时间差"),
]


def init_db(db_path: Path = DEFAULT_DB_PATH, reset: bool = False) -> Path:
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if reset and db_path.exists():
        db_path.unlink()

    conn = sqlite3.connect(str(db_path))
    try:
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))

        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM products")
        if cur.fetchone()[0] == 0:
            cur.executemany(
                "INSERT INTO products (sku, product_name, category, marketplace, unit_cost_usd, fba_fee_usd, referral_rate) VALUES (?, ?, ?, ?, ?, ?, ?)",
                PRODUCTS,
            )
            cur.executemany(
                "INSERT INTO amazon_orders (order_id, sku, marketplace, order_date, quantity, unit_price_usd, gross_sales_usd, status, refund_amount_usd) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                ORDERS,
            )
            cur.executemany(
                "INSERT INTO ad_campaigns (sku, marketplace, report_month, impressions, clicks, ad_spend_usd, ad_sales_usd) VALUES (?, ?, ?, ?, ?, ?, ?)",
                AD_CAMPAIGNS,
            )
            cur.executemany(
                "INSERT INTO finance_settlements (settlement_id, marketplace, period_month, expected_payout_usd, actual_payout_usd, diff_usd, reconcile_status, remark) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                FINANCE_SETTLEMENTS,
            )
            conn.commit()
    finally:
        conn.close()
    return db_path


if __name__ == "__main__":
    p = init_db(reset=True)
    print(f"Database initialized with sample Amazon business & finance data: {p}")
