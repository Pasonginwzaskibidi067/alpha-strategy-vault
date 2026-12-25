"""Configuration constants, branch taxonomy, free source registries, and pass criteria."""

from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
STATIC_DIR = BASE_DIR / "static"
DB_PATH = DATA_DIR / "vault.db"
PRICE_CACHE_PATH = DATA_DIR / "prices_cache.csv"
FRED_CACHE_PATH = DATA_DIR / "fred_macro_cache.csv"
KEN_FRENCH_CACHE_PATH = DATA_DIR / "ken_french_factors.csv"
BINANCE_CACHE_PATH = DATA_DIR / "binance_crypto_cache.csv"
ECB_FX_CACHE_PATH = DATA_DIR / "ecb_fx_cache.csv"
EXNESS_CFD_CACHE_PATH = DATA_DIR / "exness_cfd_cache.csv"
EXNESS_OHLC_CACHE_PATH = DATA_DIR / "exness_ohlc_cache.csv"
COMMODITIES_CACHE_PATH = DATA_DIR / "commodities_cache.csv"
STOCKS_CACHE_PATH = DATA_DIR / "stocks_cache.csv"
STOCKS_11SECTOR_CACHE_PATH = DATA_DIR / "stocks_11sector_cache.csv"
ETF_PROXIES_CACHE_PATH = DATA_DIR / "etf_proxies_cache.csv"
USDTHB_CACHE_PATH = DATA_DIR / "usdthb_cache.csv"
SEC_FUNDAMENTALS_CACHE_PATH = DATA_DIR / "sec_fundamentals_cache.csv"
UNADJ_11SEC_CACHE_PATH = DATA_DIR / "stocks_11sector_unadj_close_cache.csv"

CORE_UNIVERSE = [
    # Core 19 ETFs & Equities
    "SPY", "QQQ", "EFA", "TLT", "IEF", "GLD", "VNQ", "SHY",
    "XLK", "XLF", "XLV", "XLE", "XLI", "XLP", "XLU", "XLY", "XLB",
    "KO", "PEP",
    # Expanded 10 Multi-Asset & Credit ETFs
    "AGG", "BIL", "DBC", "DIA", "EEM", "HYG", "IWM", "LQD", "SLV", "TIP",
]

EXNESS_SYMBOL_MAP = {
    "XAUUSD": "GC=F",
    "XAGUSD": "SI=F",
    "USOIL": "CL=F",
    "EURUSD": "EURUSD=X",
    "GBPUSD": "GBPUSD=X",
    "USDJPY": "USDJPY=X",
    "AUDUSD": "AUDUSD=X",
    "US500": "ES=F",
    "USTEC": "NQ=F",
    "BTCUSD": "BTC-USD",
}
EXNESS_CORE_UNIVERSE = [
    "XAUUSD", "XAGUSD", "USOIL",
    "EURUSD", "GBPUSD", "USDJPY", "AUDUSD",
    "US500", "USTEC",
]
EXNESS_ALL_UNIVERSE = list(EXNESS_SYMBOL_MAP.keys())

EXNESS_CONTRACT_SPECS: dict[str, dict[str, Any]] = {
    "XAUUSD": {
        "name_th": "ทองคำแท่ง (Gold Spot)",
        "asset_class_th": "โลหะมีค่า",
        "contract_size": 100.0,
        "unit_label": "oz",
        "quote_mode": "usd_quote",
        "pip_size": 0.10,
        "decimals": 2,
        "min_lot": 0.01,
        "lot_step": 0.01,
        "max_leverage": 2000,
    },
    "XAGUSD": {
        "name_th": "แร่เงิน (Silver Spot)",
        "asset_class_th": "โลหะมีค่า",
        "contract_size": 5000.0,
        "unit_label": "oz",
        "quote_mode": "usd_quote",
        "pip_size": 0.01,
        "decimals": 3,
        "min_lot": 0.01,
        "lot_step": 0.01,
        "max_leverage": 2000,
    },
    "USOIL": {
        "name_th": "น้ำมันดิบ WTI",
        "asset_class_th": "พลังงาน",
        "contract_size": 1000.0,
        "unit_label": "bbl",
        "quote_mode": "usd_quote",
        "pip_size": 0.01,
        "decimals": 2,
        "min_lot": 0.01,
        "lot_step": 0.01,
        "max_leverage": 2000,
    },
    "EURUSD": {
        "name_th": "ยูโร / ดอลลาร์",
        "asset_class_th": "Forex Major",
        "contract_size": 100000.0,
        "unit_label": "EUR",
        "quote_mode": "usd_quote",
        "pip_size": 0.0001,
        "decimals": 5,
        "min_lot": 0.01,
        "lot_step": 0.01,
        "max_leverage": 2000,
    },
    "GBPUSD": {
        "name_th": "ปอนด์ / ดอลลาร์",
        "asset_class_th": "Forex Major",
        "contract_size": 100000.0,
        "unit_label": "GBP",
        "quote_mode": "usd_quote",
        "pip_size": 0.0001,
        "decimals": 5,
        "min_lot": 0.01,
        "lot_step": 0.01,
        "max_leverage": 2000,
    },
    "AUDUSD": {
        "name_th": "ออสเตรเลีย / ดอลลาร์",
        "asset_class_th": "Forex Commodity",
        "contract_size": 100000.0,
        "unit_label": "AUD",
        "quote_mode": "usd_quote",
        "pip_size": 0.0001,
        "decimals": 5,
        "min_lot": 0.01,
        "lot_step": 0.01,
        "max_leverage": 2000,
    },
    "USDJPY": {
        "name_th": "ดอลลาร์ / เยนญี่ปุ่น",
        "asset_class_th": "Forex Major",
        "contract_size": 100000.0,
        "unit_label": "USD",
        "quote_mode": "usd_base",
        "pip_size": 0.01,
        "decimals": 3,
        "min_lot": 0.01,
        "lot_step": 0.01,
        "max_leverage": 2000,
    },
    "US500": {
        "name_th": "ดัชนี S&P 500",
        "asset_class_th": "ดัชนีหุ้นสหรัฐฯ",
        "contract_size": 1.0,
        "unit_label": "index",
        "quote_mode": "usd_quote",
        "pip_size": 1.0,
        "decimals": 2,
        "min_lot": 0.01,
        "lot_step": 0.01,
        "max_leverage": 400,
    },
    "USTEC": {
        "name_th": "ดัชนี Nasdaq-100",
        "asset_class_th": "ดัชนีหุ้นสหรัฐฯ",
        "contract_size": 1.0,
        "unit_label": "index",
        "quote_mode": "usd_quote",
        "pip_size": 1.0,
        "decimals": 2,
        "min_lot": 0.01,
        "lot_step": 0.01,
        "max_leverage": 400,
    },
    "BTCUSD": {
        "name_th": "Bitcoin (24/7 Crypto)",
        "asset_class_th": "คริปโต 24/7",
        "contract_size": 1.0,
        "unit_label": "BTC",
        "quote_mode": "usd_quote",
        "pip_size": 1.0,
        "decimals": 2,
        "min_lot": 0.01,
        "lot_step": 0.01,
        "max_leverage": 400,
    },
}

COMMODITY_SYMBOL_MAP = {
    "COPPER": "HG=F",
    "NATGAS": "NG=F",
    "AGRI": "DBA",
    "USO": "USO",
}
COMMODITY_CORE_UNIVERSE = list(COMMODITY_SYMBOL_MAP.keys())

ETF_PROXY_TICKERS = ["UUP", "DXJ", "FXE", "FXB", "FXA", "CPER", "COPX", "UNG", "IBIT", "MSTR"]

BROKER_ETF_PROXY_MAP = {
    "USOIL": {
        "etf": "USO",
        "alt": "XLE / XOM",
        "asset_type": "Commodity Futures → ETF",
        "name_th": "United States Oil Fund ETF (แทนสัญญา Crude Oil CL=F)",
    },
    "COPPER": {
        "etf": "CPER",
        "alt": "COPX / FCX",
        "asset_type": "Commodity Futures → ETF",
        "name_th": "US Copper Index ETF (แทนสัญญา Copper HG=F)",
    },
    "NATGAS": {
        "etf": "UNG",
        "alt": "XLE",
        "asset_type": "Commodity Futures → ETF",
        "name_th": "US Natural Gas Fund ETF (แทนสัญญา Natural Gas NG=F)",
    },
    "AGRI": {
        "etf": "DBA",
        "alt": "MOO",
        "asset_type": "Commodity → ETF",
        "name_th": "Invesco DB Agriculture Fund ETF",
    },
    "USDJPY": {
        "etf": "UUP",
        "alt": "DXJ",
        "asset_type": "Forex → Currency ETF",
        "name_th": "Invesco US Dollar Bullish ETF (แทน Forex USD/JPY)",
    },
    "EURUSD": {
        "etf": "FXE",
        "alt": "VGK",
        "asset_type": "Forex → Currency ETF",
        "name_th": "CurrencyShares Euro Trust ETF (แทน Forex EUR/USD)",
    },
    "GBPUSD": {
        "etf": "FXB",
        "alt": "EWU",
        "asset_type": "Forex → Currency ETF",
        "name_th": "CurrencyShares British Pound ETF (แทน Forex GBP/USD)",
    },
    "AUDUSD": {
        "etf": "FXA",
        "alt": "EWA",
        "asset_type": "Forex → Currency ETF",
        "name_th": "CurrencyShares Australian Dollar ETF (แทน Forex AUD/USD)",
    },
    "XAUUSD": {
        "etf": "GLD",
        "alt": "IAU / NEM",
        "asset_type": "Spot Commodity → ETF",
        "name_th": "SPDR Gold Shares ETF (แทน Spot Gold XAU/USD)",
    },
    "XAGUSD": {
        "etf": "SLV",
        "alt": "SIL",
        "asset_type": "Spot Commodity → ETF",
        "name_th": "iShares Silver Trust ETF (แทน Spot Silver XAG/USD)",
    },
    "US500": {
        "etf": "SPY",
        "alt": "VOO / IVV",
        "asset_type": "Index Futures → ETF",
        "name_th": "SPDR S&P 500 ETF (แทน S&P 500 CFD/Futures)",
    },
    "USTEC": {
        "etf": "QQQ",
        "alt": "QQQM",
        "asset_type": "Index Futures → ETF",
        "name_th": "Invesco QQQ Trust ETF (แทน Nasdaq-100 CFD/Futures)",
    },
    "BTCUSD": {
        "etf": "IBIT",
        "alt": "MSTR / COIN",
        "asset_type": "Spot Crypto → Spot ETF",
        "name_th": "iShares Bitcoin Trust Spot ETF (แทน Spot BTC • หรือหุ้น MSTR)",
    },
}

SINGLE_STOCK_UNIVERSE = [
    "AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "INTC", "IBM",
    "JPM", "BAC", "GS",
    "UNH", "JNJ", "LLY", "PFE",
    "XOM", "CVX",
    "CAT", "BA", "GE",
    "WMT", "HD", "DIS",
]

# Full 11 Official GICS Sectors (73 US Stocks: Blue-Chip Leaders + Fallen/Bankrupt Tests + Bright Future Leaders/IPOs)
GICS_11_SECTORS = [
    {
        "id": "tech",
        "name_en": "Information Technology",
        "name_th": "เทคโนโลยี & AI",
        "etf": "XLK",
        "color": "#38bdf8",
        "tickers": ["AAPL", "MSFT", "NVDA", "AVGO", "CRWD", "PLTR", "INTC", "IBM", "XRX"],
    },
    {
        "id": "comm",
        "name_en": "Communication Services",
        "name_th": "สื่อสาร & แพลตฟอร์ม",
        "etf": "XLC",
        "color": "#818cf8",
        "tickers": ["GOOGL", "META", "NFLX", "TMUS", "DIS", "LUMN"],
    },
    {
        "id": "cons_disc",
        "name_en": "Consumer Discretionary",
        "name_th": "สินค้าฟุ่มเฟือย",
        "etf": "XLY",
        "color": "#f59e0b",
        "tickers": ["AMZN", "HD", "TSLA", "BKNG", "CMG", "M", "VFC"],
    },
    {
        "id": "cons_staples",
        "name_en": "Consumer Staples",
        "name_th": "สินค้าอุปโภคบริโภค",
        "etf": "XLP",
        "color": "#10b981",
        "tickers": ["WMT", "COST", "PG", "MNST", "KHC", "CPB"],
    },
    {
        "id": "health",
        "name_en": "Health Care",
        "name_th": "สุขภาพ & ไบโอเทค",
        "etf": "XLV",
        "color": "#ec4899",
        "tickers": ["LLY", "UNH", "JNJ", "ISRG", "VRTX", "PFE", "MRNA"],
    },
    {
        "id": "financials",
        "name_en": "Financials",
        "name_th": "การเงิน & ฟินเทค",
        "etf": "XLF",
        "color": "#6366f1",
        "tickers": ["JPM", "BAC", "GS", "V", "PGR", "KKR", "PYPL"],
    },
    {
        "id": "industrials",
        "name_en": "Industrials",
        "name_th": "อุตสาหกรรม & โครงสร้าง",
        "etf": "XLI",
        "color": "#f97316",
        "tickers": ["CAT", "BA", "GE", "ETN", "URI", "AXON", "AAL"],
    },
    {
        "id": "energy",
        "name_en": "Energy",
        "name_th": "พลังงาน & น้ำมัน",
        "etf": "XLE",
        "color": "#eab308",
        "tickers": ["XOM", "CVX", "COP", "EOG", "TRGP", "APA"],
    },
    {
        "id": "materials",
        "name_en": "Materials",
        "name_th": "วัสดุพื้นฐาน & เหมืองแร่",
        "etf": "XLB",
        "color": "#14b8a6",
        "tickers": ["LIN", "SHW", "MLM", "FCX", "NEM", "MOS"],
    },
    {
        "id": "utilities",
        "name_en": "Utilities",
        "name_th": "สาธารณูปโภค & พลังงานไฟฟ้า",
        "etf": "XLU",
        "color": "#a855f7",
        "tickers": ["NEE", "SO", "DUK", "VST", "CEG", "PCG"],
    },
    {
        "id": "real_estate",
        "name_en": "Real Estate",
        "name_th": "อสังหาฯ & Data Centers",
        "etf": "VNQ",
        "color": "#06b6d4",
        "tickers": ["EQIX", "DLR", "PLD", "WELL", "AMT", "SLG"],
    },
]

GICS_11_SECTOR_MAP = {s["id"]: s for s in GICS_11_SECTORS}
STOCK_11SECTOR_UNIVERSE = [
    t for sec in GICS_11_SECTORS for t in sec["tickers"]
]
STOCK_TO_SECTOR_MAP = {
    t: sec["id"] for sec in GICS_11_SECTORS for t in sec["tickers"]
}
STOCK_11SECTOR_EXTRA = [
    t for t in STOCK_11SECTOR_UNIVERSE
    if t not in set(SINGLE_STOCK_UNIVERSE) and t not in set(CORE_UNIVERSE)
]

STOCK_11SECTOR_NOTES_TH = {
    "PCG": "Chapter 11 ล้มละลาย ปี 2019 (ถูกถอดจาก S&P 500)",
    "AAL": "Chapter 11 ล้มละลาย ปี 2011 & วัฏจักรผันผวนสูง",
    "INTC": "ถูกถอดจาก Dow Jones ปี 2024 (ร่วงกว่า -60%)",
    "XRX": "อดีตยักษ์ใหญ่ที่ตกชั้นจาก S&P 500 (DD > -90%)",
    "LUMN": "ถูกถอดจาก S&P 500 หลังหนี้และรายได้หดตัวแรง",
    "M": "ค้าปลีกห้างสรรพสินค้าที่ถูกถอดจาก S&P 500",
    "VFC": "ถูกถอดจาก S&P 500 หลังยอดขายชะลอตัว",
    "SLG": "REIT อาคารสำนักงานที่ตกชั้นจาก S&P 500",
    "MRNA": "พุ่งแรงช่วงโควิดแล้วร่วงลึกกว่า -90%",
    "PYPL": "ฟินเทคที่ปรับฐานลึก > -85% หลังปี 2021",
    "BA": "ประสบวิกฤตเครื่องบินและถูกกดดันหนักช่วง 2019–2024",
    "PFE": "ปรับฐานลึกหลังจุดสูงสุดยุคโควิด",
    "APA": "พลังงานที่ถูกถอดจาก S&P 500 ช่วงขาลงน้ำมัน",
    "MOS": "วัฏจักรปุ๋ย/เหมืองที่ปรับฐานลึก > -70%",
    "NVDA": "ผู้นำชิป AI (เข้า/ออกตามรอบ Causal Vol & DD)",
    "AVGO": "IPO 2009 • ผู้นำเซมิคอนดักเตอร์และโครงสร้าง AI",
    "CRWD": "IPO 2019 • ผู้นำ Cybersecurity แห่งอนาคต",
    "PLTR": "IPO 2020 • ผู้นำ Enterprise AI Platform",
    "META": "IPO 2012 • แพลตฟอร์มและ AI ระดับโลก",
    "TSLA": "IPO 2010 • ยานยนต์ไฟฟ้า & พลังงานสะอาด",
    "ABBV": "Spin-off 2013 • ชีวเภสัชภัณฑ์",
    "VST": "IPO 2016 • พลังงานไฟฟ้าป้อน Data Center & AI",
    "CEG": "Spin-off 2022 • พลังงานนิวเคลียร์ป้อน AI",
    "AXON": "เทคโนโลยีป้องกันภัยที่เติบโตต่อเนื่อง",
    "ETN": "โครงสร้างพื้นฐานไฟฟ้าและ Data Center",
    "URI": "ผู้นำให้เช่าเครื่องจักรก่อสร้างอุตสาหกรรม",
    "LLY": "ผู้นำยา GLP-1 และการแพทย์สมัยใหม่",
    "ISRG": "ผู้นำหุ่นยนต์ผ่าตัดทางการแพทย์",
    "EQIX": "Data Center REIT โครงสร้างพื้นฐาน Cloud & AI",
    "DLR": "Data Center REIT สำหรับ Hyperscaler AI",
    "TRGP": "Midstream Energy ที่เติบโตสูง",
    "LIN": "ก๊าซอุตสาหกรรมและเทคโนโลยีสะอาดอันดับ 1 โลก",
}

# Global Multi-Asset + BTC Max-Sharpe Index Rotation (13 Assets / 6 Asset Pillars)
GLOBAL_ROTATION_PILLARS = [
    {
        "id": "us_equity",
        "name_en": "US Equity Indices",
        "name_th": "ดัชนีหุ้นสหรัฐฯ (Nasdaq, S&P 500, Russell 2000)",
        "color": "#38bdf8",
        "tickers": ["QQQ", "SPY", "IWM"],
    },
    {
        "id": "global_equity",
        "name_en": "Global Equity (Ex-US)",
        "name_th": "หุ้นโลกพัฒนาแล้ว & ตลาดเกิดใหม่",
        "color": "#818cf8",
        "tickers": ["EFA", "EEM"],
    },
    {
        "id": "real_estate",
        "name_en": "Real Estate (REITs)",
        "name_th": "อสังหาริมทรัพย์สหรัฐฯ (REITs)",
        "color": "#f59e0b",
        "tickers": ["VNQ"],
    },
    {
        "id": "gold_commodities",
        "name_en": "Gold & Broad Commodities",
        "name_th": "ทองคำ & สินค้าโภคภัณฑ์โลก",
        "color": "#eab308",
        "tickers": ["GLD", "DBC"],
    },
    {
        "id": "bonds",
        "name_en": "US Treasuries & TIPS",
        "name_th": "พันธบัตรสหรัฐฯ ระยะยาว/กลาง & เงินเฟ้อ",
        "color": "#10b981",
        "tickers": ["TLT", "IEF", "TIP"],
    },
    {
        "id": "crypto",
        "name_en": "Digital Asset (Bitcoin)",
        "name_th": "สินทรัพย์ดิจิทัล Bitcoin (Vol-Budget Overlay)",
        "color": "#f97316",
        "tickers": ["BTCUSD"],
    },
]

GLOBAL_ROTATION_UNIVERSE = [
    "QQQ", "SPY", "IWM",
    "EFA", "EEM",
    "VNQ",
    "GLD", "DBC",
    "TLT", "IEF", "TIP",
    "BTCUSD",
    "SHY",
]

GLOBAL_ASSET_LABELS_TH = {
    "QQQ": ("Nasdaq-100 (QQQ)", "us_equity"),
    "SPY": ("S&P 500 (SPY)", "us_equity"),
    "IWM": ("Russell 2000 Small-Cap (IWM)", "us_equity"),
    "EFA": ("MSCI EAFE หุ้นโลกพัฒนาแล้ว", "global_equity"),
    "EEM": ("MSCI Emerging หุ้นตลาดเกิดใหม่", "global_equity"),
    "VNQ": ("US Real Estate REITs (VNQ)", "real_estate"),
    "GLD": ("ทองคำ SPDR Gold (GLD)", "gold_commodities"),
    "DBC": ("Commodity Index รวม (DBC)", "gold_commodities"),
    "TLT": ("US Treasury 20+ ปี (TLT)", "bonds"),
    "IEF": ("US Treasury 7-10 ปี (IEF)", "bonds"),
    "TIP": ("TIPS พันธบัตรป้องกันเงินเฟ้อ", "bonds"),
    "BTCUSD": ("Bitcoin (BTC/USD)", "crypto"),
    "SHY": ("เงินสด/พันธบัตรสั้น 1-3 ปี (SHY)", "cash"),
}

STAGGERED_UNIVERSE = list(STOCK_11SECTOR_EXTRA) + ["BTCUSD", "CPER", "COPX", "IBIT"]

BENCHMARK_ASSETS = [
    {"id": "SPY", "name": "S&P 500 (SPY)", "short": "SPY ★", "category": "US Large-Cap", "color": "#f59e0b"},
    {"id": "QQQ", "name": "Nasdaq-100 (QQQ)", "short": "QQQ ★", "category": "US Tech / Nasdaq", "color": "#38bdf8"},
    {"id": "DIA", "name": "Dow Jones (DIA)", "short": "DIA ★", "category": "US Blue-Chip 30", "color": "#a855f7"},
    {"id": "GLD", "name": "Gold (GLD)", "short": "GLD ★", "category": "Precious Metal", "color": "#eab308"},
    {"id": "DBC", "name": "Commodities (DBC)", "short": "DBC ★", "category": "Broad Commodity", "color": "#f97316"},
    {"id": "USOIL", "name": "WTI Crude Oil", "short": "USOIL ★", "category": "Energy / Oil", "color": "#ec4899"},
]

BENCHMARK_TICKER = "SPY"
RISK_FREE_TICKER = "SHY"

DATA_START_DATE = "2008-01-01"
DEFAULT_EVAL_START = "2012-01-03"
DEFAULT_OOS_START = "2020-01-01"
DEFAULT_COST_BPS = 10.0

DEFAULT_CRITERIA = {
    "min_sharpe": 0.70,
    "min_oos_sharpe": 0.55,
    "max_drawdown_pct": -25.0,
    "min_cagr_pct": 6.0,
    "min_calmar": 0.35,
}

DEFAULT_SYNC_SETTINGS = {
    "enabled": True,
    "interval_hours": 1.0,
    "auto_rerun_backtests": True,
    "auto_harvest_papers": True,
    "enabled_paper_sources": [
        "arxiv", "openalex", "doaj", "zenodo", "crossref",
        "youtube", "google", "quant_blogs", "github", "hackernews",
    ],
    "enabled_data_sources": [
        "yfinance",
        "fred",
        "ken_french",
        "binance",
        "ecb",
        "exness_cfd",
        "commodities_feed",
        "single_stocks_feed",
        "stocks_11sector_feed",
        "etf_proxies_feed",
        "sec_edgar_fundamentals",
    ],
    "last_sync_at": None,
    "last_backtest_at": None,
    "last_data_fingerprint": None,
    "last_backtest_fingerprint": None,
    "data_version": 1,
}

PAPER_SOURCES = [
    {
        "id": "arxiv",
        "name": "arXiv Quantitative Finance (q-fin)",
        "category": "Preprints & Working Papers",
        "url": "https://arxiv.org/archive/q-fin",
        "license_badge": "100% Free • Open Access PDF",
        "description_th": "คลังบทความวิจัย Preprint ด้าน Quantitative Finance จาก Cornell University เข้าถึง PDF ฟรีทุกฉบับ",
    },
    {
        "id": "openalex",
        "name": "OpenAlex Open-Access Graph",
        "category": "Academic Metadata & OA Links",
        "url": "https://openalex.org/",
        "license_badge": "CC0 / Public Open API",
        "description_th": "ฐานข้อมูลงานวิจัยเปิดกว้างระดับโลก กรองเฉพาะงานที่มีลิงก์อ่านฟรี (is_oa=true) พร้อมสถิติ Citation",
    },
    {
        "id": "doaj",
        "name": "DOAJ (Directory of Open Access Journals)",
        "category": "Peer-Reviewed Open Journals",
        "url": "https://doaj.org/",
        "license_badge": "Peer-Reviewed Open Access",
        "description_th": "วารสารวิชาการที่ผ่านการตรวจสอบโดยผู้ทรงคุณวุฒิและเปิดให้อ่านฉบับเต็มฟรี 100%",
    },
    {
        "id": "zenodo",
        "name": "Zenodo (CERN Open Science)",
        "category": "Open Research & Datasets",
        "url": "https://zenodo.org/",
        "license_badge": "CERN Open Science • Free",
        "description_th": "คลังงานวิจัยเปิดกว้างจาก CERN มีทั้งเปเปอร์กลยุทธ์การลงทุน โค้ด และชุดข้อมูลสาธารณะ",
    },
    {
        "id": "crossref",
        "name": "Crossref Open Full-Text API",
        "category": "DOI & Publisher Full-Text",
        "url": "https://www.crossref.org/",
        "license_badge": "Public DOI Metadata API",
        "description_th": "ระบบดัชนี DOI ทางการ กรองเฉพาะงานวิจัยที่มี Full-Text Link และ Abstract เปิดเผยต่อสาธารณะ",
    },
    {
        "id": "youtube",
        "name": "YouTube Quant Channels (10 RSS Feeds)",
        "category": "Video Research & Python Backtests",
        "url": "https://www.youtube.com/@QuantifiedStrategies",
        "license_badge": "100% Free • Atom XML RSS (No Key)",
        "description_th": "ดึงวิดีโอกลยุทธ์เทรดและผล Backtest ล่าสุดจาก 10 ช่อง Quant ชั้นนำ (QuantifiedStrategies, PartTimeLarry, QuantPy, Algovibes, MoonDev, AlphaArchitect, QuantConnect, RaynerTeo, QuantInsti, DimitriBianco)",
    },
    {
        "id": "google",
        "name": "Google Strategy Search (News RSS)",
        "category": "Web Articles & Quant Research",
        "url": "https://news.google.com/",
        "license_badge": "100% Free • Public RSS (No Key)",
        "description_th": "ค้นหาบทความกลยุทธ์การลงทุน ข่าววิจัย Backtest และ Tactical Asset Allocation ทั่วโลกผ่าน Google News RSS แบบเรียลไทม์",
    },
    {
        "id": "quant_blogs",
        "name": "Quant Blogs (Quantpedia, Alpha Architect, Allocate Smartly, Robot Wealth)",
        "category": "Institutional Strategy Blogs",
        "url": "https://quantpedia.com/",
        "license_badge": "100% Free • Official RSS Feeds",
        "description_th": "รวมฟีดบทความเชิงลึกจาก 4 เว็บไซต์วิจัย Quant ระดับสถาบัน พร้อมกฎกติกาซื้อขายและผลทดสอบระยะยาว",
    },
    {
        "id": "github",
        "name": "GitHub Quant Repositories API",
        "category": "Open-Source Python Backtests",
        "url": "https://github.com/topics/algorithmic-trading",
        "license_badge": "Public GitHub API • Star Ranked",
        "description_th": "ค้นหาโปรเจกต์กลยุทธ์เทรดและโค้ด Backtest โอเพนซอร์สยอดนิยมบน GitHub เรียงตามจำนวน Star",
    },
    {
        "id": "hackernews",
        "name": "Hacker News Quant Stories (Algolia API)",
        "category": "Community Research & Critiques",
        "url": "https://news.ycombinator.com/",
        "license_badge": "Public Algolia API • No Key",
        "description_th": "รวมโพสต์และบทวิจารณ์กลยุทธ์เชิงปริมาณที่ได้รับคะแนนโหวตสูงจากชุมชนวิศวกรและ Quant ทั่วโลก",
    },
]

DATA_SOURCES = [
    {
        "id": "yfinance",
        "name": "Yahoo Finance (29 Global ETFs & Equities)",
        "category": "Equity, Bond, Commodity & Credit ETFs",
        "url": "https://finance.yahoo.com/",
        "license_badge": "Public Market Feed • No Key",
        "description_th": "ราคาปิดปรับปันผลรายวัน (Adjusted Close) ของ ETF 29 ตัว ครอบคลุมหุ้นสหรัฐฯ โลก พันธบัตร ทองคำ และหุ้นกู้ตั้งแต่ปี 2008",
    },
    {
        "id": "fred",
        "name": "FRED (Federal Reserve Bank of St. Louis)",
        "category": "Macro, Volatility & Credit Spreads",
        "url": "https://fred.stlouisfed.org/",
        "license_badge": "US Federal Reserve • Public CSV",
        "description_th": "ข้อมูลเศรษฐกิจมหภาคทางการจากธนาคารกลางสหรัฐฯ: VIXCLS, T10Y2Y, T10Y3M, BAA10Y Credit Spread, DGS10 และ Fed Funds",
    },
    {
        "id": "ken_french",
        "name": "Kenneth French Data Library (Dartmouth)",
        "category": "Academic Factor Benchmarks",
        "url": "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html",
        "license_badge": "Academic Standard • Public ZIP",
        "description_th": "ชุดข้อมูลแฟกเตอร์มาตรฐานโลก (Mkt-RF, SMB, HML, Mom, RF) สำหรับคำนวณ 4-Factor Alpha Attribution ของทุกกลยุทธ์",
    },
    {
        "id": "binance",
        "name": "Binance Public Spot Market API",
        "category": "24/7 Crypto Spot Daily Feed",
        "url": "https://www.binance.com/",
        "license_badge": "Public Market Klines • No Key",
        "description_th": "ราคาปิดรายวันของสกุลเงินดิจิทัลหลัก (CRYPTO:BTC, ETH, SOL, BNB) สำหรับนำไปทดสอบใน Custom Strategy Lab",
    },
    {
        "id": "ecb",
        "name": "European Central Bank (ECB) Data Portal",
        "category": "Official Reference FX Rates",
        "url": "https://data.ecb.europa.eu/",
        "license_badge": "Central Bank Official • SDMX CSV",
        "description_th": "อัตราแลกเปลี่ยนอ้างอิงรายวันจากธนาคารกลางยุโรป (EUR/USD, USD/JPY, GBP/USD) เพื่อติดตามสภาวะค่าเงินโลก",
    },
    {
        "id": "exness_cfd",
        "name": "Exness CFD Multi-Asset Feed (Metals, FX, Indices, Oil, BTC)",
        "category": "Bidirectional CFD Long/Short Universe",
        "url": "https://www.exness.com/",
        "license_badge": "Public Futures & Spot FX Proxy • No Key",
        "description_th": "ราคาปิดรายวันอ้างอิงสินทรัพย์ยอดนิยมบน Exness ทั้งทองคำ (XAUUSD), เงิน (XAGUSD), น้ำมัน (USOIL), คู่เงินหลัก (EURUSD, GBPUSD, USDJPY, AUDUSD), ดัชนีสหรัฐฯ (US500, USTEC) และ BTCUSD ตั้งแต่ปี 2008 (คัดกรองราคาติดลบ WTI เม.ย. 2020 แล้ว)",
    },
    {
        "id": "commodities_feed",
        "name": "Commodity Futures & Agri Feed (Copper, NatGas, Agri, Oil ETF)",
        "category": "Industrial Metals, Energy & Agriculture",
        "url": "https://finance.yahoo.com/",
        "license_badge": "Public Futures & ETF Feed • No Key",
        "description_th": "ข้อมูลราคาปิดรายวันของทองแดง (COPPER / HG=F), ก๊าซธรรมชาติ (NATGAS / NG=F), สินค้าเกษตรโลก (AGRI / DBA) และ Oil ETF (USO) ตั้งแต่ปี 2008",
    },
    {
        "id": "single_stocks_feed",
        "name": "US Blue-Chip 22 Single-Stock Universe (Cross-Sector Dow/S&P)",
        "category": "Single-Stock Momentum Rotation Pool",
        "url": "https://finance.yahoo.com/",
        "license_badge": "Adjusted Close Daily • No Key",
        "description_th": "ข้อมูลหุ้นรายตัวสหรัฐฯ ข้าม 6 อุตสาหกรรม 22 บริษัท (AAPL, MSFT, NVDA, AMZN, GOOGL, INTC, IBM, JPM, BAC, GS, UNH, JNJ, LLY, PFE, XOM, CVX, CAT, BA, GE, WMT, HD, DIS) ตั้งแต่ปี 2008",
    },
    {
        "id": "stocks_11sector_feed",
        "name": "US 11-GICS-Sector 73-Stock Adaptive Pool (Leaders + Fallen + IPOs)",
        "category": "All 11 GICS Sectors & Lifecycle Feed",
        "url": "https://finance.yahoo.com/",
        "license_badge": "Staggered IPO • No Look-Ahead",
        "description_th": "ข้อมูลหุ้นรายตัวสหรัฐฯ ครบทั้ง 11 อุตสาหกรรม GICS จำนวน 73 บริษัท ครอบคลุมทั้งหุ้นผู้นำอนาคต (AVGO, CRWD, PLTR, VST, CEG, ETN, EQIX) และหุ้นที่เคยล้มละลาย/ตกชั้น (PCG, AAL, XRX, LUMN, INTC, M, VFC, SLG) โดยไม่เติมราคาข้ามวันก่อน IPO",
    },
    {
        "id": "etf_proxies_feed",
        "name": "US Stock & ETF Broker Proxy Pool (UUP, DXJ, FXE, FXB, FXA, CPER, COPX, UNG, IBIT, MSTR)",
        "category": "Stock & ETF Substitutes for Forex / Commodities / BTC",
        "url": "https://finance.yahoo.com/",
        "license_badge": "Staggered Safe • Hourly Sync",
        "description_th": "ข้อมูลราคาปิดรายวันของ ETF และหุ้นสหรัฐฯ ที่ใช้แทน Forex / Commodity / Spot BTC (UUP, DXJ, FXE, FXB, FXA, CPER, COPX, UNG, IBIT, MSTR) อัปเดตอัตโนมัติพร้อมรอบ Auto-Sync",
    },
    {
        "id": "sec_edgar_fundamentals",
        "name": "US SEC EDGAR XBRL Point-in-Time Financial Statements (10-K / 10-Q)",
        "category": "Official Point-in-Time Financial Statements",
        "url": "https://www.sec.gov/edgar/searchedgar/companysearch",
        "license_badge": "US SEC EDGAR XBRL • 100% Free",
        "description_th": "งบการเงินทางการ (งบกำไรขาดทุน งบดุล และงบกระแสเงินสด) ของหุ้นสหรัฐฯ ทั้ง 73 บริษัทใน 11 อุตสาหกรรม GICS ตั้งแต่ปี 2009–ปัจจุบัน อ้างอิงวันที่ยื่นงบ (filed) ป้องกัน Look-Ahead Bias 100% สำหรับกลยุทธ์ Quant VI",
    },
]

BRANCHES = [
    {
        "id": "trend_following",
        "name_th": "ตามแนวโน้ม (Trend Following)",
        "name_en": "Trend Following",
        "icon": "trending-up",
        "color": "#38bdf8",
        "description_th": "จับจังหวะทิศทางราคาขาขึ้นด้วยเส้นค่าเฉลี่ยหรือโมเมนตัมเชิงเวลา ลดความเสี่ยงด้วยการพักเงินในพันธบัตรระยะสั้นเมื่อแนวโน้มกลับตัว",
    },
    {
        "id": "momentum_rotation",
        "name_th": "โมเมนตัมและหมุนเวียนสินทรัพย์ (Momentum & Rotation)",
        "name_en": "Momentum & Rotation",
        "icon": "repeat",
        "color": "#818cf8",
        "description_th": "จัดอันดับสินทรัพย์หรือกลุ่มอุตสาหกรรมที่แข็งแกร่งที่สุดเทียบกัน (Relative) ผสานตัวกรองแนวโน้มรวม (Absolute) เพื่อหมุนเวียนพอร์ตอัตโนมัติ",
    },
    {
        "id": "volatility_risk_parity",
        "name_th": "ความผันผวนและกระจายความเสี่ยง (Volatility & Risk Parity)",
        "name_en": "Volatility & Risk Parity",
        "icon": "shield",
        "color": "#10b981",
        "description_th": "ปรับสัดส่วนการถือครองให้สมดุลตามความผันผวน (Risk Budgeting) ลดขนาดพอร์ตเมื่อตลาดปั่นป่วนและคงระดับความเสี่ยงให้สม่ำเสมอ",
    },
    {
        "id": "mean_reversion",
        "name_th": "กลับสู่ค่าเฉลี่ย (Mean Reversion)",
        "name_en": "Mean Reversion",
        "icon": "activity",
        "color": "#f59e0b",
        "description_th": "อาศัยพฤติกรรมราคาที่แกว่งตัวเกินค่าเฉลี่ยระยะสั้น เข้าซื้อเมื่อเกิดภาวะขายมากเกินไป (Oversold) และทำกำไรเมื่อราคากลับสู่สมดุล",
    },
    {
        "id": "stat_arb",
        "name_th": "อาร์บิทราจเชิงสถิติ (Statistical Arbitrage)",
        "name_en": "Statistical Arbitrage",
        "icon": "git-compare",
        "color": "#ec4899",
        "description_th": "ซื้อขายคู่สินทรัพย์ที่มีความสัมพันธ์เชิงดุลยภาพระยะยาว (Cointegration / Pairs) ทำกำไรจากส่วนต่างราคาที่เบี่ยงเบนชั่วคราวแบบ Market-Neutral",
    },
    {
        "id": "adaptive_ml",
        "name_th": "กลยุทธ์ปรับตัวและ ML (Adaptive & Regime ML)",
        "name_en": "Adaptive & Regime ML",
        "icon": "cpu",
        "color": "#a855f7",
        "description_th": "ใช้แบบจำลองทางสถิติขั้นสูง เช่น Hidden Markov Model (HMM), Minimum-Variance และ FRED Macro Regime เพื่อปรับพอร์ตแบบไร้ Look-Ahead",
    },
    {
        "id": "exness_cfd_ls",
        "name_th": "Exness CFD สองฝั่ง (Long + Short)",
        "name_en": "Exness CFD Long/Short",
        "icon": "arrow-up-down",
        "color": "#f97316",
        "description_th": "กลยุทธ์เทรดสินทรัพย์บน Exness (XAUUSD, USOIL, EURUSD, USDJPY, US500, USTEC) ที่เปิดได้ทั้งฝั่งซื้อ (Long/Buy) และฝั่งขาย (Short/Sell) ในกลยุทธ์เดียว พร้อมควบคุม Margin และต้นทุน Spread",
    },
    {
        "id": "commodities_oil",
        "name_th": "สินค้าโภคภัณฑ์และน้ำมัน (Commodities & Oil)",
        "name_en": "Commodities & Oil",
        "icon": "flame",
        "color": "#eab308",
        "description_th": "กลยุทธ์เทรดน้ำมันดิบ (USOIL), ทองแดง (COPPER), ก๊าซธรรมชาติ (NATGAS), เกษตร (AGRI), พลังงาน (XLE) และทองคำ เพื่อกระจายความเสี่ยงเงินเฟ้อและทำกำไรนอกตลาดหุ้น",
    },
    {
        "id": "quant_value_vi",
        "name_th": "เน้นคุณค่าเชิงปริมาณ (Quant VI งบการเงิน)",
        "name_en": "Quant Value Investing (VI)",
        "icon": "gem",
        "color": "#14b8a6",
        "description_th": "แปลงงบการเงิน SEC EDGAR (10-K/10-Q Point-in-Time ไร้ Look-Ahead) เป็นค่าวัดเชิงปริมาณ: Earnings Yield, FCF Yield, ROIC, Novy-Marx GP/A, Piotroski F-Score, Altman Z-Score และ Buyback Yield เพื่อคัดหุ้นคุณค่าสูงและตัดกับดักหุ้นถูกอัตโนมัติ",
    },
]

BRANCH_MAP = {b["id"]: b for b in BRANCHES}

RISK_TIER_THRESHOLDS = {
    "vol_low_max": 8.5,
    "vol_med_max": 11.5,
    "dd_low_max": 20.0,
    "strict_dd_limit": 25.0,
    "rescue_min_cagr": 6.5,
}

RISK_TIERS = [
    {
        "id": "high_risk_high_dd",
        "name_en": "High Risk / High DD",
        "name_th": "ความเสี่ยงสูง • DD สูง",
        "icon": "🔥",
        "color": "#f43f5e",
        "rule": "Vol ≥ 11.5% • |MaxDD| > 20%",
        "investor_fit_th": "สายซิ่ง-เน้นเติบโตแรง รับเหวี่ยงหนักได้ (>20% DD) แนะนำแบ่งถือเป็นพอร์ตเสริม (Satellite)",
    },
    {
        "id": "high_risk_low_dd",
        "name_en": "High Risk / Low DD",
        "name_th": "ความเสี่ยงสูง • คุม DD ดี",
        "icon": "⚡",
        "color": "#f59e0b",
        "rule": "Vol ≥ 11.5% • |MaxDD| ≤ 20%",
        "investor_fit_th": "ความผันผวนสูงแต่มีกลไกตัดขาดทุน/คุม DD ไม่เกิน 20% เหมาะกับพอร์ตเน้นโตเร็วแบบมีเกราะ",
    },
    {
        "id": "med_risk_low_dd",
        "name_en": "Medium Risk / Low DD",
        "name_th": "ความเสี่ยงกลาง • คุม DD ดี",
        "icon": "⚖️",
        "color": "#10b981",
        "rule": "Vol 8.5–11.5% • |MaxDD| ≤ 20%",
        "investor_fit_th": "โซนสมดุลยอดนิยม (Sweet Spot): กำไรเด่น ความเสี่ยงพอดี และคุม DD ไม่เกิน 20%",
    },
    {
        "id": "med_risk_high_dd",
        "name_en": "Medium Risk / High DD",
        "name_th": "ความเสี่ยงกลาง • DD สูง",
        "icon": "🌊",
        "color": "#fb923c",
        "rule": "Vol 8.5–11.5% • |MaxDD| > 20%",
        "investor_fit_th": "ความผันผวนระดับกลางแต่มีหางเสี่ยงช่วงวิกฤต ควรลดขนาดพอร์ตหรือจับคู่กับพันธบัตร/ทองคำ",
    },
    {
        "id": "low_risk_low_dd",
        "name_en": "Low Risk / Low DD",
        "name_th": "ความเสี่ยงต่ำ • DD ต่ำ",
        "icon": "🛡️",
        "color": "#38bdf8",
        "rule": "Vol < 8.5% • |MaxDD| ≤ 20%",
        "investor_fit_th": "สายป้องกันเงินต้น: พอร์ตนิ่ง เหวี่ยงน้อย และคุม DD ต่ำ เหมาะเป็นแกนหลัก (Core Defensive)",
    },
    {
        "id": "low_risk_high_dd",
        "name_en": "Low Risk / High DD",
        "name_th": "ความเสี่ยงต่ำ • กับดัก DD สูง",
        "icon": "⚠️",
        "color": "#a855f7",
        "rule": "Vol < 8.5% • |MaxDD| > 20%",
        "investor_fit_th": "กลุ่มที่ดูเหมือนนิ่งแต่เกิดการขาดทุนสะสมลึก (เช่น ดอกเบี้ยขาขึ้นปี 2022) ควรศึกษาเป็นกรณีศึกษา",
    },
]

RISK_TIER_MAP = {t["id"]: t for t in RISK_TIERS}
