import streamlit as st
import streamlit.components.v1 as components
import yfinance as yf
from yfinance import EquityQuery
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta
from io import BytesIO
from openai import OpenAI
import requests
import akshare as ak
import time
import json
from functools import wraps

st.set_page_config(
    page_title="美股 & 港股 多策略量化與 ETF 交易終端機",
    layout="wide",
    initial_sidebar_state="expanded"
)
st.title("【PRO】美股 & 港股 多策略量化與 ETF 交易終端機（旗艦版）")

# ==================== 候選池 ====================
US_CORE_CANDIDATES = [
    'NVDA', 'AAPL', 'MSFT', 'GOOGL', 'META', 'AMZN', 'TSLA', 'AVGO', 'ORCL', 'CRM',
    'PLTR', 'APP', 'CELH', 'DUOL', 'CAVA', 'ANET', 'PANW', 'CRWD', 'SNOW', 'DDOG',
    'NET', 'ZS', 'TTD', 'HUBS', 'SHOP', 'COIN', 'HOOD', 'SOFI', 'NU', 'MELI',
    'UBER', 'ABNB', 'BKNG', 'NFLX', 'SPOT', 'LULU', 'DECK', 'ONON', 'ELF', 'SHAK',
    'CMG', 'COST', 'WMT', 'HD', 'TJX', 'LLY', 'NVO', 'UNH', 'ISRG', 'VRTX',
    'DXCM', 'AXON', 'HIMS', 'JPM', 'V', 'MA', 'GS', 'BLK', 'KKR', 'IBKR',
    'SPGI', 'FICO', 'CAT', 'URI', 'PWR', 'ETN', 'VRT', 'GEV', 'GE', 'FIX',
    'XOM', 'COP', 'EOG', 'CEG', 'VST', 'NEE', 'TSM', 'ASML', 'AMD', 'MU'
]
HK_CORE_CANDIDATES = [
    '0700.HK', '9988.HK', '3690.HK', '1810.HK', '1211.HK', '0981.HK', '2318.HK', '0388.HK',
    '0005.HK', '1299.HK', '0941.HK', '0883.HK', '0857.HK', '0386.HK', '1088.HK', '2899.HK',
    '3968.HK', '0939.HK', '1398.HK', '3988.HK', '2628.HK', '2382.HK', '2015.HK', '9868.HK',
    '9866.HK', '0175.HK', '2269.HK', '1177.HK', '1093.HK', '6160.HK', '9999.HK', '9618.HK',
    '9888.HK', '1024.HK', '6618.HK', '0241.HK', '9961.HK', '6690.HK', '2331.HK', '2020.HK',
    '9633.HK', '2319.HK', '0291.HK', '1929.HK', '1928.HK', '0027.HK', '1109.HK', '0688.HK',
    '0960.HK', '1997.HK', '0016.HK', '0001.HK', '0002.HK', '0003.HK', '0006.HK', '0011.HK',
    '0012.HK', '0066.HK', '0267.HK', '0288.HK', '0669.HK', '0762.HK', '0823.HK', '0914.HK',
    '0968.HK', '0992.HK', '1038.HK', '1044.HK', '1113.HK', '1209.HK', '1347.HK', '1876.HK',
    '2313.HK', '2333.HK', '2388.HK', '2688.HK', '3328.HK', '3888.HK', '6862.HK', '9992.HK'
]
US_ETF_CANDIDATES = [
    'SPY', 'QQQ', 'IWM', 'DIA', 'VOO', 'VTI',
    'XLK', 'SMH', 'SOXX', 'XLF', 'XLE', 'XLV', 'XLI', 'XLY', 'XLP', 'XLU', 'XLB', 'XLC',
    'ARKK', 'IBIT', 'GLD', 'SLV', 'TLT', 'IEF', 'HYG',
    'JEPI', 'JEPQ', 'DIVO', 'QYLD', 'XYLD', 'TLTW', 'QQQI', 'SPYI', 'SVOL',
    'SCHD', 'VYM', 'SPYD', 'HDV', 'DGRO',
    'TQQQ', 'SOXL', 'UPRO', 'QLD',
    'NVDY', 'TSLY', 'CONY', 'MSTY', 'AMDY', 'GOOY'
]
HK_ETF_CANDIDATES = [
    '2800.HK', '3033.HK', '3032.HK', '2828.HK', '3067.HK',
    '2822.HK', '2823.HK', '3188.HK', '2801.HK', '3010.HK',
    '3110.HK', '3416.HK', '3070.HK', '3190.HK',
    '2840.HK', '3042.HK', '3008.HK', '3191.HK', '2806.HK', '3069.HK',
    '7226.HK', '7552.HK', '7200.HK', '7500.HK'
]
HK_LOT_MAP = {
    '0700.HK': 100, '9988.HK': 100, '3690.HK': 100, '1810.HK': 200, '1211.HK': 500,
    '0981.HK': 500, '2318.HK': 500, '0388.HK': 100, '0005.HK': 400, '1299.HK': 200,
    '0941.HK': 500, '0883.HK': 1000, '2899.HK': 2000, '3968.HK': 500, '0939.HK': 1000,
    '1398.HK': 1000, '2382.HK': 100, '2015.HK': 100, '9868.HK': 100, '9866.HK': 10,
    '0175.HK': 1000, '2269.HK': 500, '6160.HK': 100, '9999.HK': 100, '9618.HK': 50,
    '9888.HK': 50, '1024.HK': 100, '9961.HK': 50, '2331.HK': 500, '2020.HK': 200,
    '9633.HK': 200, '0027.HK': 1000, '1928.HK': 400, '0669.HK': 500, '1347.HK': 1000,
    '3888.HK': 200, '9992.HK': 200,
    '2800.HK': 500, '3033.HK': 200, '3032.HK': 200, '2828.HK': 200, '3067.HK': 100,
    '2822.HK': 200, '2823.HK': 100, '3188.HK': 200, '2801.HK': 200, '3010.HK': 100,
    '3110.HK': 100, '3416.HK': 500, '3070.HK': 100, '3190.HK': 100, '2840.HK': 5,
    '3042.HK': 100, '3008.HK': 100, '3191.HK': 100, '2806.HK': 200, '3069.HK': 100,
    '7226.HK': 100, '7552.HK': 100, '7200.HK': 100, '7500.HK': 100
}
ETF_PRESET_TAGS = {
    'JEPI': '【月息/備兌】漲幅封頂 | 留意30%股息稅',
    'JEPQ': '【月息/備兌】漲幅封頂 | 留意30%股息稅',
    'DIVO': '【月息/備兌】漲幅封頂 | 留意30%股息稅',
    'QYLD': '【月息/備兌】長期淨值易侵蝕 | 漲幅封頂',
    'XYLD': '【月息/備兌】長期淨值易侵蝕 | 漲幅封頂',
    'TLTW': '【月息/備兌】美債波動+漲幅封頂風險',
    'QQQI': '【月息/備兌】NEOS 策略 | 留意淨值與稅務',
    'SPYI': '【月息/備兌】NEOS 策略 | 留意淨值與稅務',
    'SVOL': '【月息/波動率】高息但波動大 | 留意結構風險',
    'SCHD': '【季配高息】非美居民預扣30%股息稅',
    'VYM':  '【季配高息】非美居民預扣30%股息稅',
    'SPYD': '【季配高息】非美居民預扣30%股息稅',
    'HDV':  '【季配高息】非美居民預扣30%股息稅',
    'DGRO': '【股息成長】非美居民預扣30%股息稅',
    'TQQQ': '【3倍做多】極高波動耗損 | 嚴禁長抱',
    'SOXL': '【3倍半導體】極高波動耗損 | 嚴禁長抱',
    'UPRO': '【3倍標普】波動耗損 | 僅宜短線波段',
    'QLD':  '【2倍納指】波動耗損 | 僅宜短線波段',
    'IBIT': '【現貨BTC】加密貨幣高波動風險',
    'NVDY': '【YieldMax】超高息 | 漲幅封頂+淨值侵蝕風險極高',
    'TSLY': '【YieldMax】超高息 | 漲幅封頂+淨值侵蝕風險極高',
    'CONY': '【YieldMax】超高息 | 漲幅封頂+淨值侵蝕風險極高',
    'MSTY': '【YieldMax】超高息 | 漲幅封頂+淨值侵蝕風險極高',
    'AMDY': '【YieldMax】超高息 | 漲幅封頂+淨值侵蝕風險極高',
    'GOOY': '【YieldMax】超高息 | 漲幅封頂+淨值侵蝕風險極高',
    '3416.HK': '【月息/備兌】漲幅封頂 | 留意派息波動',
    '3110.HK': '【港股高息】留意成分股派息政策變動',
    '3070.HK': '【港股高息】留意成分股派息政策變動',
    '3190.HK': '【港股高息】留意成分股派息政策變動',
    '7226.HK': '【2倍做多】槓桿耗損 | 僅宜短線操作',
    '7552.HK': '【2倍做空】反向槓桿耗損 | 嚴控停損',
    '7200.HK': '【2倍恒指】槓桿耗損 | 僅宜短線操作',
    '7500.HK': '【2倍反向】反向槓桿耗損 | 嚴控停損',
    '3042.HK': '【現貨BTC】加密貨幣高波動風險',
}
# ==================== 工具函數 ====================
def normalize_hk_symbol(raw: str) -> str:
    s = raw.strip().upper().replace(".HK", "").replace(".hk", "")
    if not s:
        return ""
    if s.isdigit():
        return f"{s.zfill(4)}.HK"
    return f"{s}.HK" if not s.endswith(".HK") else s

def get_etf_risk_note(symbol: str, info: dict, div_yield: float, is_hk: bool):
    if symbol in ETF_PRESET_TAGS:
        return ETF_PRESET_TAGS[symbol]
    name = str(info.get("shortName", "") + " " + info.get("longName", "")).lower()
    if any(k in name for k in ["covered call", "option income", "buywrite", "yieldmax", "備兌", "neos"]):
        return "【備兌高息】漲幅封頂 | 留意淨值侵蝕"
    if any(k in name for k in ["3x", "2x", "ultra", "leveraged", "daily", "兩倍", "反向"]):
        return "【槓桿/反向】波動耗損 | 僅宜短線波段"
    if div_yield >= 6.5:
        tax_msg = "留意派息可持續性" if is_hk else "預扣30%股息稅+淨值風險"
        return f"【高息策略】{tax_msg}"
    if div_yield >= 3.0 or any(k in name for k in ["dividend", "high yield", "高股息", "高息"]):
        tax_msg = "高息防禦配置" if is_hk else "非美居民預扣30%股息稅"
        return f"【高股息】{tax_msg}"
    return "【寬基/板塊】低內扣趨勢追蹤"

def retry(times=2, delay=0.7):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_exc = None
            for i in range(times):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    last_exc = e
                    if i < times - 1:
                        time.sleep(delay * (i + 1))
            raise last_exc
        return wrapper
    return decorator

def safe_float(val, default=0.0):
    try:
        if val is None or (isinstance(val, float) and np.isnan(val)):
            return default
        res = float(val)
        return default if np.isnan(res) or np.isinf(res) else res
    except Exception:
        return default

def get_latest_stmt_val(df: pd.DataFrame, keywords: list):
    if df is None or df.empty:
        return 0.0
    matched = [r for r in df.index if any(k.lower() in str(r).lower() for k in keywords)]
    if not matched:
        return 0.0
    series = df.loc[matched[0]].dropna()
    if series.empty:
        return 0.0
    try:
        series = series.sort_index(ascending=False)
    except Exception:
        pass
    return safe_float(series.iloc[0])

def calc_max_drawdown(close_series):
    if close_series is None or len(close_series) < 20:
        return 0.0
    cummax = close_series.cummax()
    drawdown = (close_series - cummax) / cummax
    return round(abs(drawdown.min()) * 100, 1)
# ==================== 市場環境 ====================
@st.cache_data(ttl=600, show_spinner=False)
def get_market_regime(is_hk: bool):
    idx_3m_ret, vix_val, tnx_val = 0.0, 18.0, 4.2
    idx_above_50, idx_above_200 = True, True
    bench_ticker = "^HSI" if is_hk else "SPY"
    try:
        idx_hist = yf.Ticker(bench_ticker).history(period="1y")
        if len(idx_hist) >= 200:
            close = idx_hist["Close"].dropna()
            idx_close = safe_float(close.iloc[-1])
            idx_prev_63 = safe_float(close.iloc[-63])
            if idx_prev_63 > 0:
                idx_3m_ret = ((idx_close - idx_prev_63) / idx_prev_63) * 100
            idx_above_50 = idx_close > safe_float(close.rolling(50).mean().iloc[-1])
            idx_above_200 = idx_close > safe_float(close.rolling(200).mean().iloc[-1])
        vix_ticker = "^VHSI" if is_hk else "^VIX"
        vix_hist = yf.Ticker(vix_ticker).history(period="5d")
        if not vix_hist.empty:
            vix_val = round(safe_float(vix_hist["Close"].iloc[-1], 18.0), 2)
        if not is_hk:
            tnx_hist = yf.Ticker("^TNX").history(period="5d")
            if not tnx_hist.empty:
                tnx_val = round(safe_float(tnx_hist["Close"].iloc[-1], 4.2), 2)
    except Exception:
        pass
    return round(safe_float(idx_3m_ret), 2), vix_val, tnx_val, idx_above_50, idx_above_200

@st.cache_data(ttl=3600, show_spinner=False)
def get_major_indices(hk_mode: bool):
    if hk_mode:
        res = []
        try:
            hk_df = ak.stock_hk_index_spot_sina()
            cn_df = ak.stock_zh_index_spot_sina()
            targets = [
                ("恒生指數", "恒生指数", hk_df),
                ("恒生科技指數", "恒生科技", hk_df),
                ("國企指數", "国企指数", hk_df),
                ("上證綜指", "上证指数", cn_df),
                ("滬深300", "沪深300", cn_df),
            ]
            for label, kw, df in targets:
                name_col = "名称" if "名称" in df.columns else ("名稱" if "名稱" in df.columns else "")
                m = df[df[name_col].str.contains(kw, na=False)] if name_col else pd.DataFrame()
                if not m.empty:
                    r = m.iloc[0]
                    curr = safe_float(r.get("最新价") or r.get("最新價"))
                    diff = safe_float(r.get("涨跌额") or r.get("漲跌額"))
                    pct = safe_float(r.get("涨跌幅") or r.get("漲跌幅"))
                    res.append((label, f"{curr:,.0f}", f"{diff:+.0f} ({pct:+.2f}%)"))
                else:
                    res.append((label, "更新中", "0 (0.00%)"))
            if len(res) == 5 and res[0][1] != "更新中":
                return res
        except Exception:
            pass
        items = [("恒生指數", "^HSI"), ("恒生科技(換算)", "3033.HK"), ("國企指數", "^HSCE"),
                 ("上證綜指", "000001.SS"), ("滬深300", "000300.SS")]
    else:
        items = [("標普500", "^GSPC"), ("納斯達克100", "^NDX"), ("道瓊工業", "^DJI"),
                 ("羅素2000", "^RUT"), ("費城半導體", "^SOX")]
    res = []
    for name, sym in items:
        try:
            fi = yf.Ticker(sym).fast_info
            mult = 1000 if sym == "3033.HK" else 1
            curr = safe_float(fi.get("lastPrice")) * mult
            prev = safe_float(fi.get("previousClose")) * mult
            diff = curr - prev
            pct = (diff / prev * 100) if prev else 0
            res.append((name, f"{curr:,.0f}", f"{diff:+.0f} ({pct:+.2f}%)"))
        except Exception:
            res.append((name, "更新中", "0 (0.00%)"))
    return res
# ==================== Finnhub ====================
@st.cache_data(ttl=3600, show_spinner=False)
@retry(times=2)
def get_finnhub_consensus(symbol: str, fh_key: str):
    if not fh_key or ".HK" in symbol:
        return "", 0.0
    try:
        fh_sub = "finnhub"
        fh_dom = "io"
        base = "https" + "://" + fh_sub + "." + fh_dom + "/api/v1"
        r1 = requests.get(f"{base}/stock/recommendation?symbol={symbol}&token={fh_key}", timeout=4).json()
        r2 = requests.get(f"{base}/stock/price-target?symbol={symbol}&token={fh_key}", timeout=4).json()
        rec_label = ""
        if isinstance(r1, list) and r1:
            latest = r1[0]
            sb, b, h = latest.get("strongBuy", 0), latest.get("buy", 0), latest.get("hold", 0)
            s, ss = latest.get("sell", 0), latest.get("strongSell", 0)
            tot = sb + b + h + s + ss
            if tot > 0:
                score = (sb * 1 + b * 2 + h * 3 + s * 4 + ss * 5) / tot
                tag = "【強買】" if score <= 1.8 else ("【買入】" if score <= 2.4 else ("【持有】" if score <= 3.2 else "【減持】"))
                rec_label = f"{tag} ({tot}家)"
        target_mean = safe_float(r2.get("targetMean") if isinstance(r2, dict) else 0)
        return rec_label, target_mean
    except Exception:
        return "", 0.0

@st.cache_data(ttl=1800, show_spinner=False)
def get_finnhub_news(symbol: str, fh_key: str):
    if not fh_key or ".HK" in symbol:
        return []
    try:
        fh_sub = "finnhub"
        fh_dom = "io"
        base = "https" + "://" + fh_sub + "." + fh_dom + "/api/v1"
        today = datetime.now().strftime("%Y-%m-%d")
        week_ago = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d")
        data = requests.get(f"{base}/company-news?symbol={symbol}&from={week_ago}&to={today}&token={fh_key}", timeout=5).json()
        return data[:3] if isinstance(data, list) else []
    except Exception:
        return []

# ==================== 候選池擴展 ====================
@st.cache_data(ttl=3600, show_spinner=False)
def get_expanded_candidates(is_hk: bool, is_etf: bool, extra_tickers: list):
    if is_etf:
        base_pool = HK_ETF_CANDIDATES if is_hk else US_ETF_CANDIDATES
        return list(dict.fromkeys(extra_tickers + base_pool))
    if is_hk:
        hk_strong = []
        try:
            q = EquityQuery("and", [
                EquityQuery("eq", ["region", "hk"]),
                EquityQuery("gt", ["intradayprice", 2]),
                EquityQuery("gt", ["intradaymarketcap", 5_000_000_000]),
                EquityQuery("gt", ["avgdailyvol3m", 500000]),
            ])
            res = yf.screen(q, size=100, sortField="avgdailyvol3m", sortAsc=False)
            hk_strong = [item.get("symbol") for item in res.get("quotes", []) if item.get("symbol")]
        except Exception:
            pass
        return list(dict.fromkeys(extra_tickers + hk_strong + HK_CORE_CANDIDATES))[:150]
    dark_horses, leaders, active_backup = [], [], []
    try:
        q_horse = EquityQuery("and", [
            EquityQuery("eq", ["region", "us"]),
            EquityQuery("gt", ["intradayprice", 15]),
            EquityQuery("btwn", ["intradaymarketcap", 1_500_000_000, 20_000_000_000]),
            EquityQuery("gt", ["avgdailyvol3m", 350000]),
            EquityQuery("gt", ["quarterlyrevenuegrowth", 0.15]),
        ])
        res1 = yf.screen(q_horse, size=60, sortField="avgdailyvol3m", sortAsc=False)
        dark_horses = [item.get("symbol") for item in res1.get("quotes", []) if item.get("symbol")]
    except Exception:
        pass
    try:
        q_lead = EquityQuery("and", [
            EquityQuery("eq", ["region", "us"]),
            EquityQuery("gt", ["intradayprice", 15]),
            EquityQuery("gt", ["intradaymarketcap", 20_000_000_000]),
            EquityQuery("gt", ["avgdailyvol3m", 400000]),
        ])
        res2 = yf.screen(q_lead, size=60, sortField="percentchange", sortAsc=False)
        leaders = [item.get("symbol") for item in res2.get("quotes", []) if item.get("symbol")]
    except Exception:
        pass
    try:
        q_act = EquityQuery("and", [
            EquityQuery("eq", ["region", "us"]),
            EquityQuery("gt", ["intradayprice", 15]),
            EquityQuery("gt", ["intradaymarketcap", 1_000_000_000]),
            EquityQuery("gt", ["avgdailyvol3m", 300000]),
        ])
        res3 = yf.screen(q_act, size=60, sortField="avgdailyvol3m", sortAsc=False)
        active_backup = [item.get("symbol") for item in res3.get("quotes", []) if item.get("symbol")]
    except Exception:
        pass
    return list(dict.fromkeys(extra_tickers + dark_horses + leaders + active_backup + US_CORE_CANDIDATES))[:150]
# ==================== 單一標的 enrichment ====================
def enrich_single_stock(symbol: str, hist: pd.DataFrame, is_hk: bool, is_etf: bool, fh_key: str):
    if hist is None or len(hist) < 150:
        return None
    price = safe_float(hist["Close"].iloc[-1])
    if price <= 0 or (not is_etf and ((not is_hk and price < 15) or (is_hk and price < 1.0))):
        return None
    ticker = yf.Ticker(symbol)
    mcap = 5_000_000_000
    try:
        mcap = safe_float(ticker.fast_info.get("marketCap"), 5_000_000_000)
    except Exception:
        pass
    if not is_etf and not is_hk and mcap < 1_000_000_000:
        return None
    lot_size = HK_LOT_MAP.get(symbol, 100) if is_hk else 1
    max_dd = calc_max_drawdown(hist["Close"])
    info = {}
    if is_etf or not is_hk:
        try:
            info = ticker.info or {}
        except Exception:
            pass
    if is_etf:
        mcap = safe_float(info.get("totalAssets") or info.get("marketCap"), mcap)
        raw_exp = safe_float(info.get("netExpenseRatio") or info.get("annualReportExpenseRatio"))
        exp_ratio = round(raw_exp if raw_exp > 1 else raw_exp * 100, 2)
        raw_yld = safe_float(info.get("yield") or info.get("dividendYield") or info.get("trailingAnnualDividendYield"))
        div_yield = round(raw_yld if raw_yld > 1 else raw_yld * 100, 2)
        risk_note = get_etf_risk_note(symbol, info, div_yield, is_hk)
        return {
            "symbol": symbol, "info": info, "price": price, "mcap": mcap,
            "lot_size": lot_size, "exp_ratio": exp_ratio, "div_yield": div_yield,
            "risk_note": risk_note, "hist": hist, "max_dd": max_dd,
        }
    if is_hk:
        info_lot = int(safe_float(info.get("lotSize"), 0))
        if info_lot > 0:
            lot_size = info_lot
    roe_val = round(safe_float(info.get("returnOnEquity")) * 100, 2)
    pe_val = round(safe_float(info.get("trailingPE")), 2)
    de_val = round(safe_float(info.get("debtToEquity")), 2)
    if (roe_val == 0 or pe_val == 0 or de_val == 0) and not is_hk:
        try:
            inc = ticker.income_stmt
            bal = ticker.balance_sheet
            eq = get_latest_stmt_val(bal, ["Stockholders Equity", "Total Equity"])
            if roe_val == 0 and eq > 0:
                ni = get_latest_stmt_val(inc, ["Net Income"])
                roe_val = round((ni / eq) * 100, 2) if ni != 0 else 0.0
            if pe_val == 0:
                eps = get_latest_stmt_val(inc, ["Diluted EPS", "Basic EPS"])
                pe_val = round(price / eps, 2) if eps > 0 else 0.0
            if de_val == 0 and eq > 0:
                debt = get_latest_stmt_val(bal, ["Total Debt"])
                de_val = round((debt / eq) * 100, 2)
        except Exception:
            pass
    rec_str, target_p = get_finnhub_consensus(symbol, fh_key)
    if target_p <= 0:
        target_p = safe_float(info.get("targetMeanPrice") or info.get("targetMedianPrice") or info.get("targetHighPrice"))
    if target_p <= 0:
        try:
            apt = ticker.analyst_price_targets
            if isinstance(apt, dict):
                target_p = safe_float(apt.get("mean") or apt.get("median") or apt.get("current"))
        except Exception:
            pass
    if not rec_str:
        rec_map = {"strong_buy": "【強買】", "buy": "【買入】", "hold": "【持有】", "underperform": "【減持】", "sell": "【賣出】"}
        rec_str = rec_map.get(str(info.get("recommendationKey", "")).lower(), "暫無評級")
    upside_pct = round(((target_p - price) / price) * 100, 1) if target_p > 0 else 0.0
    return {
        "symbol": symbol, "info": info, "price": price, "mcap": mcap,
        "lot_size": lot_size, "roe_val": roe_val, "pe_val": pe_val, "de_val": de_val,
        "rec_str": rec_str, "target_p": round(target_p, 2), "upside_pct": upside_pct, "hist": hist,
        "max_dd": max_dd,
    }
# ==================== 載入市場資料 ====================
@st.cache_data(ttl=300, show_spinner=False)
def load_raw_market_data(is_hk: bool, is_etf: bool, extra_tickers: tuple, fh_key: str):
    regime = get_market_regime(is_hk)
    all_symbols = get_expanded_candidates(is_hk, is_etf, list(extra_tickers))
    mkt_name = ("港股 ETF 精選" if is_hk else "美股寬基/板塊/高息 ETF") if is_etf else ("港股通與恒指成分" if is_hk else "全美高成長黑馬 + 領頭羊 + 核心池")
    failed_symbols = []
    with st.spinner(f"正在多源同步【{mkt_name}】共 {len(all_symbols)} 檔..."):
        try:
            raw_data = yf.download(all_symbols, period="1y", group_by="ticker",
                                   threads=True, progress=False, auto_adjust=True)
        except Exception as e:
            st.warning(f"下載失敗：{e}")
            return [], regime, []
    valid_hists = {}
    for sym in all_symbols:
        try:
            df_sym = raw_data[sym].dropna(subset=["Close"]) if len(all_symbols) > 1 else raw_data.dropna(subset=["Close"])
            if len(df_sym) >= 150:
                valid_hists[sym] = df_sym
            else:
                failed_symbols.append(sym)
        except Exception:
            failed_symbols.append(sym)
            continue
    bundles = []
    with ThreadPoolExecutor(max_workers=12) as executor:
        futures = {executor.submit(enrich_single_stock, s, valid_hists.get(s), is_hk, is_etf, fh_key): s for s in valid_hists}
        for future in as_completed(futures):
            try:
                result = future.result()
                if result is not None:
                    bundles.append(result)
                else:
                    failed_symbols.append(futures[future])
            except Exception:
                failed_symbols.append(futures[future])
                continue
    return bundles, regime, failed_symbols

# ==================== 觀察名單相關 ====================
DEFAULT_WATCHLIST = ["NVDA", "0700.HK", "QQQ", "3416.HK"]

def get_valid_users():
    raw = str(st.secrets.get("WATCHLIST_USERS", "admin:123456"))
    users = {}
    for pair in raw.split(","):
        if ":" in pair:
            u, p = pair.split(":", 1)
            if u.strip() and p.strip():
                users[u.strip()] = p.strip()
    return users

def sync_gist_watchlist(user: str, action: str = "load", new_list: list = None):
    gist_id = str(st.secrets.get("WATCHLIST_GIST_ID", "")).strip()
    token = str(st.secrets.get("GITHUB_API_KEY", "")).strip()
    if not gist_id or not token:
        return None
    gh_sub = "api"
    gh_dom = "github.com"
    url = "https" + "://" + gh_sub + "." + gh_dom + "/gists/" + gist_id
    headers = {"Authorization": f"token {token}", "Accept": "application/vnd.github.v3+json"}
    try:
        r = requests.get(url, headers=headers, timeout=6)
        if r.status_code != 200:
            return None
        files = r.json().get("files", {})
        content_str = files.get("watchlist.json", {}).get("content", "{}")
        db = json.loads(content_str) if content_str.strip() else {}
        if not isinstance(db, dict):
            db = {}
        if action == "load":
            return db.get(user, list(DEFAULT_WATCHLIST))
        elif action == "save" and new_list is not None:
            db[user] = new_list
            payload = {"files": {"watchlist.json": {"content": json.dumps(db, ensure_ascii=False, indent=2)}}}
            requests.patch(url, headers=headers, json=payload, timeout=6)
            return new_list
    except Exception:
        return None
    return None
def init_watchlist():
    if "wl_user" not in st.session_state:
        st.session_state["wl_user"] = ""
    if "watchlist" not in st.session_state:
        qp_val = st.query_params.get("watch", "")
        if qp_val:
            items = [x.strip().upper() for x in qp_val.split(",") if x.strip()]
            st.session_state["watchlist"] = list(dict.fromkeys(items))
        else:
            st.session_state["watchlist"] = list(DEFAULT_WATCHLIST)

def update_watchlist(symbols, add: bool = True):
    if isinstance(symbols, str):
        symbols = [symbols]
    wl = list(st.session_state.get("watchlist", []))
    if add:
        for s in symbols:
            if s and s not in wl:
                wl.append(s)
    else:
        wl = [s for s in wl if s not in symbols]
    st.session_state["watchlist"] = wl
    st.query_params["watch"] = ",".join(wl)
    cur_user = st.session_state.get("wl_user", "")
    if cur_user:
        sync_gist_watchlist(cur_user, action="save", new_list=wl)

@st.cache_data(ttl=300, show_spinner=False)
def load_watchlist_data(symbols: tuple, fh_key: str):
    us_regime = get_market_regime(False)
    hk_regime = get_market_regime(True)
    if not symbols:
        return [], (us_regime, hk_regime), []
    failed_symbols = []
    with st.spinner(f"正在同步【觀察名單】共 {len(symbols)} 檔跨市場標的..."):
        try:
            raw_data = yf.download(list(symbols), period="1y", group_by="ticker",
                                   threads=True, progress=False, auto_adjust=True)
        except Exception as e:
            st.warning(f"下載失敗：{e}")
            return [], (us_regime, hk_regime), []
    valid_hists = {}
    for sym in symbols:
        try:
            df_sym = raw_data[sym].dropna(subset=["Close"]) if len(symbols) > 1 else raw_data.dropna(subset=["Close"])
            if len(df_sym) >= 150:
                valid_hists[sym] = df_sym
            else:
                failed_symbols.append(sym)
        except Exception:
            failed_symbols.append(sym)
    def _enrich_mixed(sym):
        s_hk = sym.endswith(".HK")
        s_etf = (sym in US_ETF_CANDIDATES) or (sym in HK_ETF_CANDIDATES)
        if not s_etf:
            try:
                if str(yf.Ticker(sym).fast_info.get("quoteType", "")).upper() == "ETF":
                    s_etf = True
            except Exception:
                pass
        res = enrich_single_stock(sym, valid_hists.get(sym), s_hk, s_etf, fh_key)
        if res is not None:
            res["item_is_hk"] = s_hk
            res["item_is_etf"] = s_etf
        return res
    bundles = []
    with ThreadPoolExecutor(max_workers=12) as executor:
        futures = {executor.submit(_enrich_mixed, s): s for s in valid_hists}
        for future in as_completed(futures):
            try:
                r = future.result()
                if r is not None:
                    bundles.append(r)
                else:
                    failed_symbols.append(futures[future])
            except Exception:
                failed_symbols.append(futures[future])
    return bundles, (us_regime, hk_regime), failed_symbols
# ==================== 策略評估核心 ====================
def evaluate_strategy_dynamic(bundles, bench_ret, max_risk_amt, max_pos_cap, pivot_days,
                              contraction_ratio, max_high_dist, is_hk, is_etf, strategy_mode,
                              us_bench=0.0, hk_bench=0.0, is_watch=False):
    rows = []
    for b in bundles:
        item_hk = b.get("item_is_hk", is_hk)
        item_etf = b.get("item_is_etf", is_etf)
        cur_bench = (hk_bench if item_hk else us_bench) if is_watch else bench_ret
        hist = b["hist"]
        close, high, low, vol = hist["Close"], hist["High"], hist["Low"], hist["Volume"]
        price = safe_float(b["price"])
        if price <= 0 or len(close) < 150:
            continue
        c_21 = safe_float(close.iloc[-21], price)
        c_63 = safe_float(close.iloc[-63], price)
        ret_1m = round(((price - c_21) / c_21) * 100, 1) if c_21 > 0 else 0.0
        ret_3m = round(((price - c_63) / c_63) * 100, 1) if c_63 > 0 else 0.0
        rs_vs_idx = round(safe_float(ret_3m - cur_bench), 2)
        sma20 = safe_float(close.rolling(20).mean().iloc[-1], price)
        sma50 = safe_float(close.rolling(50).mean().iloc[-1], price)
        sma150 = safe_float(close.rolling(150).mean().iloc[-1], price)
        sma200 = safe_float(close.rolling(200).mean().iloc[-1], price)
        sma200_prev = safe_float(close.rolling(200).mean().iloc[-20], sma200)
        high_52w = safe_float(high.max(), price)
        dist_from_high = ((high_52w - price) / high_52w) * 100 if high_52w > 0 else 100.0
        v_50 = safe_float(vol.iloc[-50:].mean(), 1.0)
        vol_ratio = round((safe_float(vol.iloc[-5:].mean()) / v_50) * 100, 0) if v_50 > 0 else 100.0
        c_60_30 = safe_float(close.iloc[-60:-30].mean(), price)
        c_30_10 = safe_float(close.iloc[-30:-10].mean(), price)
        c_10 = safe_float(close.iloc[-10:].mean(), price)
        range_t1 = (safe_float(high.iloc[-60:-30].max()) - safe_float(low.iloc[-60:-30].min())) / c_60_30 if c_60_30 > 0 else 1
        range_t2 = (safe_float(high.iloc[-30:-10].max()) - safe_float(low.iloc[-30:-10].min())) / c_30_10 if c_30_10 > 0 else 1
        range_t3 = (safe_float(high.iloc[-10:].max()) - safe_float(low.iloc[-10:].min())) / c_10 if c_10 > 0 else 1
        is_contracted = (range_t2 > 0 and range_t3 < (range_t2 * contraction_ratio) and range_t2 <= (range_t1 * 1.15))
        is_vol_dry = (vol_ratio <= 85)
        recent_13 = hist.iloc[-13:]
        down_vols = recent_13[recent_13["Close"] < recent_13["Close"].shift(1)]["Volume"]
        max_down_vol = safe_float(down_vols.max(), 0.0) if not down_vols.empty else 0.0
        last_3 = hist.iloc[-3:]
        up_days_3 = last_3[last_3["Close"] > last_3["Close"].shift(1)]
        has_pocket_pivot = (not up_days_3.empty and max_down_vol > 0 and safe_float(up_days_3["Volume"].max()) > max_down_vol)
        score = 0
        if "均線回踩" in strategy_mode:
            if price > sma50 > sma150 > sma200:
                score += 1
            if sma200 > sma200_prev:
                score += 1
            if rs_vs_idx > 0:
                score += 1
            near_sma20 = (price >= sma20 * 0.995) and ((price - sma20) / sma20 <= 0.025)
            near_sma50 = (price >= sma50 * 0.995) and ((price - sma50) / sma50 <= 0.03)
            if near_sma20 or near_sma50:
                score += 1
            if vol_ratio <= 90:
                score += 1
            support_ma = sma20 if price >= sma20 * 0.995 else sma50
            buy_price, stop_loss = round(support_ma, 2), round(support_ma * 0.96, 2)
        elif "口袋支點" in strategy_mode:
            if price > sma50 and price > sma200:
                score += 1
            if sma200 > sma200_prev:
                score += 1
            if dist_from_high <= max_high_dist:
                score += 1
            if has_pocket_pivot:
                score += 1
            if rs_vs_idx > 0:
                score += 1
            buy_price = round(price * 1.005, 2)
            stop_loss = round(safe_float(low.iloc[-10:].min(), price * 0.93) * 0.99, 2)
        elif "品質價值" in strategy_mode:
            if price > sma200:
                score += 1
            if sma200 > sma200_prev:
                score += 1
            if item_etf:
                if b["div_yield"] >= 3.0:
                    score += 1
                if 0 < b["exp_ratio"] <= 0.45:
                    score += 1
                if ret_3m > 0:
                    score += 1
            else:
                if b["roe_val"] >= 15.0:
                    score += 1
                if 0 < b["pe_val"] <= 28.0:
                    score += 1
                if b["de_val"] <= 100.0:
                    score += 1
            buy_price, stop_loss = round(price, 2), round(min(sma200, price * 0.92), 2)
        else:
            if price > sma50 > sma150 and price > sma200:
                score += 1
            if sma200 > sma200_prev:
                score += 1
            if dist_from_high <= max_high_dist:
                score += 1
            if item_etf:
                if price > sma20:
                    score += 1
                if rs_vs_idx > 0:
                    score += 1
            else:
                if is_contracted:
                    score += 1
                if is_vol_dry:
                    score += 1
            buy_price = round(safe_float(high.iloc[-pivot_days:].max(), price), 2)
            stop_loss = round(safe_float(low.iloc[-pivot_days:].min(), price * 0.92) * 0.99, 2)
        rating_str = f">> 強勢 ({score}/5)" if score >= 4 else (f"> 觀察 ({score}/5)" if score == 3 else f"- 一般 ({score}/5)")
        dist_to_buy = round(((buy_price - price) / price) * 100, 2)
        risk_per_share = max(buy_price - stop_loss, 0.05)
        stop_loss_pct = round((risk_per_share / buy_price) * 100, 1) if buy_price > 0 else 5.0
        raw_shares = min(int(max_risk_amt // risk_per_share), int(max_pos_cap // buy_price)) if buy_price > 0 else 0
        if item_hk:
            lot = b["lot_size"]
            max_lots = raw_shares // lot
            if max_lots < 1 and buy_price * lot <= max_pos_cap:
                max_lots = 1
            suggested_shares = max(0, max_lots * lot)
        else:
            suggested_shares = max(0, raw_shares)
        if has_pocket_pivot and is_contracted:
            sig_tag = "[+] 口袋支點+收斂"
        elif has_pocket_pivot:
            sig_tag = "[+] 口袋支點"
        elif is_contracted and is_vol_dry:
            sig_tag = "[*] VCP雙收斂"
        elif abs(price - sma20) / sma20 <= 0.025:
            sig_tag = "[v] 回踩20日線"
        else:
            sig_tag = "[-] 趨勢運行"
        mkt_badge = ("【港股ETF】" if item_hk else "【美股ETF】") if item_etf else ("【港股】" if item_hk else "【美股】")
        row = {
            "股票代號": b["symbol"], "市場類型": mkt_badge, "策略評級": rating_str, "策略分數": score,
            "型態訊號": sig_tag, "目前股價": round(price, 2), "建議買點": buy_price, "距買點(%)": dist_to_buy,
            "建議停損": stop_loss, "停損幅度(%)": stop_loss_pct, "建議股數": suggested_shares, "最大回撤(%)": b.get("max_dd", 0),
        }
        if is_watch:
            row["核心亮點與備註"] = f"{b['risk_note']} | 殖利率 {b['div_yield']}%" if item_etf else f"{b['rec_str']} | 目標空間 {b['upside_pct']}%"
            row["近3月(%)"] = ret_3m
            row["跑贏大盤(%)"] = rs_vs_idx
        elif item_etf:
            row.update({"特性與風險備註": b["risk_note"], "殖利率(%)": b["div_yield"], "費用率(%)": b["exp_ratio"], "近1月(%)": ret_1m, "近3月(%)": ret_3m})
        else:
            row.update({"投行共識": b["rec_str"], "目標價": b["target_p"] if b["target_p"] > 0 else None, "目標空間(%)": b["upside_pct"],
                        "ROE (%)": b["roe_val"], "本益比": b["pe_val"], "負債比(%)": b["de_val"], "量能比(%)": int(vol_ratio), "跑贏大盤(%)": rs_vs_idx})
        if item_hk and not is_watch:
            row["每手股數"] = b["lot_size"]
            row["每手入場費(HK$)"] = round(buy_price * b["lot_size"], 0)
        if not is_watch:
            row.pop("市場類型", None)
        rows.append(row)
    df = pd.DataFrame(rows)
    if not df.empty and "跑贏大盤(%)" in df.columns:
        df["跑贏大盤(%)"] = pd.to_numeric(df["跑贏大盤(%)"], errors="coerce").fillna(0.0)
        ranks = df["跑贏大盤(%)"].rank(ascending=False, method="min").fillna(999).astype(int)
        df["RS排名"] = ranks.apply(lambda x: f"前{x}名" if x <= 30 else f"第{x}名")
    return df
# ==================== 主程式開始 ====================
init_watchlist()
if "param_pivot_days" not in st.session_state:
    st.session_state["param_pivot_days"] = 15
if "param_contraction" not in st.session_state:
    st.session_state["param_contraction"] = 0.75
if "param_max_high_dist" not in st.session_state:
    st.session_state["param_max_high_dist"] = 25
if "param_max_pos_pct" not in st.session_state:
    st.session_state["param_max_pos_pct"] = 12
if "param_max_stop_pct" not in st.session_state:
    st.session_state["param_max_stop_pct"] = 12
if "param_max_risk" not in st.session_state:
    st.session_state["param_max_risk"] = 500
if "param_total_capital" not in st.session_state:
    st.session_state["param_total_capital"] = 30000

with st.sidebar.expander("【LOGIN】雲端觀察名單同步", expanded=not bool(st.session_state.get("wl_user"))):
    cur_u = st.session_state.get("wl_user", "")
    if cur_u:
        st.success(f":green[[ON]] 已連線雲端帳號：**{cur_u}**")
        if st.button("登出帳號", use_container_width=True):
            st.session_state["wl_user"] = ""
            st.rerun()
    else:
        u_in = st.text_input("使用者代號", placeholder="例如: admin", key="login_u")
        p_in = st.text_input("登入密碼", type="password", key="login_p")
        if st.button("登入並同步雲端名單", type="primary", use_container_width=True):
            valid_users = get_valid_users()
            if u_in.strip() in valid_users and valid_users[u_in.strip()] == p_in.strip():
                st.session_state["wl_user"] = u_in.strip()
                cloud_wl = sync_gist_watchlist(u_in.strip(), action="load")
                if cloud_wl is not None:
                    st.session_state["watchlist"] = cloud_wl
                    st.query_params["watch"] = ",".join(cloud_wl)
                st.rerun()
            else:
                st.error("帳號或密碼錯誤")

st.sidebar.header("1. 選擇交易市場與資產")
wl_count = len(st.session_state.get("watchlist", []))
market_choice = st.sidebar.radio(
    "切換掃描版面",
    ["【US】美股個股 (USD)", "【HK】港股個股 (HKD)", "【US】美股 ETF (USD)", "【HK】港股 ETF (HKD)", "【WATCH】觀察名單 (自選追蹤)"],
    key="market_radio"
)
st.sidebar.caption(f"【狀態】目前觀察名單共收藏 **{wl_count}** 檔標的")
is_watch = "【WATCH】" in market_choice
is_hk = "港股" in market_choice
is_etf = "ETF" in market_choice
curr_sym = "HK$" if is_hk else "$"

st.sidebar.header("2. 選擇量化選股型態")
strategy_mode = st.sidebar.selectbox(
    "切換選股策略（0秒瞬切）",
    ["【VCP】波動收縮突破", "【回踩】強勢股均線回踩低吸 (Pullback)", "【支點】口袋支點早鳥卡位 (Pocket Pivot)", "【價值】高 ROE 品質價值 (Quality Value)"]
)
strat_short = strategy_mode.split("】")[-1].split(" (")[0].strip()
st.sidebar.divider()
st.sidebar.header("3. 交易決策控制台")
custom_input = st.sidebar.text_input(
    "+ 額外港股代號（如 700, 3416）" if is_hk else "+ 額外美股代號（逗號分隔）",
    placeholder="例如: 2800, 3416, 700" if is_hk else "例如: TSLY, NVDY, SMH, QQQI"
)
if is_hk:
    custom_list = [normalize_hk_symbol(t) for t in custom_input.split(",") if t.strip()]
    custom_list = [s for s in custom_list if s]
else:
    custom_list = [t.strip().upper() for t in custom_input.split(",") if t.strip()]
max_lot_fee = st.sidebar.number_input("港股每手入場費上限 (HK$)", 1000, 200000, 30000, 1000) if is_hk else 999999999
if st.sidebar.button("【刷新】強制刷新最新行情", use_container_width=True):
    st.cache_data.clear()
    st.session_state["saved_symbol"] = ""
    st.session_state["table_nonce"] = st.session_state.get("table_nonce", 0) + 1
    st.rerun()

or_key = st.secrets.get("OPENROUTER_API_KEY", "")
gh_key = st.secrets.get("GITHUB_API_KEY", "")
fh_key = str(st.secrets.get("FINNHUB_API_KEY", "")).strip()
ai_mode = st.sidebar.selectbox("AI 極速分析師模式", ["雙引擎極速接力 (GitHub GPT-4o-mini 優先 -> OpenRouter)", "僅使用 OpenRouter", "僅使用 GitHub Models (GPT-4o-mini)"])

with st.sidebar.expander("技術與型態引擎參數", expanded=False):
    pivot_days = st.slider("樞紐突破與停損觀察天數", 10, 30, st.session_state["param_pivot_days"], 5, key="slider_pivot")
    contraction_ratio = st.slider("波動收縮嚴格度 (VCP專用)", 0.50, 0.95, st.session_state["param_contraction"], 0.05, key="slider_contraction")
    max_high_dist = st.slider("距 52 週高點最大距離 (%)", 15, 50, st.session_state["param_max_high_dist"], 5, key="slider_high_dist")
    st.session_state["param_pivot_days"] = pivot_days
    st.session_state["param_contraction"] = contraction_ratio
    st.session_state["param_max_high_dist"] = max_high_dist
    vcp_filter = st.radio("策略評級篩選", ["全部顯示 (依評分排序)", "僅顯示 >> 強勢符合 (4~5分)", "顯示 > 觀察中以上 (3~5分)"])
    near_buy_only = st.checkbox("僅顯示距買點 <= 3%", value=False)

with st.sidebar.expander(f"資金與倉位風控 ({curr_sym})", expanded=True):
    default_capital = 200000 if is_hk else st.session_state["param_total_capital"]
    total_portfolio = st.number_input(f"總投資本金 ({curr_sym})", 5000, 50000000, default_capital, 5000, key="input_capital")
    st.session_state["param_total_capital"] = total_portfolio
    max_pos_pct = st.slider("單一標的最多倉位上限 (%)", 5, 50, st.session_state["param_max_pos_pct"] if not is_etf else 15, 1, key="slider_pos")
    st.session_state["param_max_pos_pct"] = max_pos_pct
    max_pos_cap = total_portfolio * (max_pos_pct / 100.0)
    default_risk = 4000 if is_hk else st.session_state["param_max_risk"]
    max_risk_amt = st.number_input(f"單筆最大可承受虧損 ({curr_sym})", 50, 500000, default_risk, 100, key="input_risk")
    st.session_state["param_max_risk"] = max_risk_amt
    max_stop_pct = st.slider("最大可接受停損幅度上限 (%)", 3, 25, st.session_state["param_max_stop_pct"], 1, key="slider_stop")
    st.session_state["param_max_stop_pct"] = max_stop_pct

if is_etf:
    with st.sidebar.expander("ETF 篩選與高息濾網", expanded=False):
        min_yield = st.slider("最低殖利率要求 (%)", 0.0, 15.0, 0.0, 0.5)
        max_exp_ratio = st.slider("總費用率上限 (%，0=不限)", 0.0, 2.0, 0.0, 0.05)
        etf_type_filter = st.radio("ETF 策略分類", ["全部 ETF", "僅看 月息 / 高股息", "僅看 寬基 / 板塊趨勢"])
        only_beat_spy = st.checkbox("僅顯示「近3個月跑贏大盤」強勢 ETF", value=False)
    min_roe, max_de, max_pe = 0, 999, 0
else:
    with st.sidebar.expander("財報與強勢股門檻", expanded=False):
        min_roe = st.slider("最低 ROE 要求 (%)", 0, 50, 0)
        max_de = st.slider("負債比上限 (D/E %)", 0, 500, 300)
        max_pe = st.slider("本益比上限 (0=不限)", 0, 150, 0)
        only_beat_spy = st.checkbox("僅顯示「近3個月跑贏大盤」強勢股", value=False)
    min_yield, max_exp_ratio, etf_type_filter = 0.0, 0.0, "全部 ETF"
# ==================== 資料載入與策略計算 ====================
if is_watch:
    wl_tuple = tuple(st.session_state.get("watchlist", []))
    if not wl_tuple:
        st.info("【提示】觀察名單目前為空。請先至美股、港股或 ETF 版面勾選標的並按「[+] 批量加入觀察名單」。")
        st.stop()
    bundles, (us_reg, hk_reg), failed_list = load_watchlist_data(wl_tuple, fh_key)
    if not bundles:
        st.warning("【注意】觀察名單行情暫時無法取得，請點擊左側「【刷新】強制刷新最新行情」重試。")
        st.stop()
    bench_3m, us_vix, tnx_val, us_50, us_200 = us_reg
    hk_3m, hk_vix, _, hk_50, hk_200 = hk_reg
    idx_label = "美/港雙基準"
    market_banner = f"SPY 近3月 {bench_3m}% (VIX {us_vix}) | HSI 近3月 {hk_3m}% (VHSI {hk_vix})"
    st.info(f":green[[ON]] **觀察名單跨市場監控** | {market_banner}")
    df = evaluate_strategy_dynamic(bundles, bench_3m, max_risk_amt, max_pos_cap, pivot_days,
                                   contraction_ratio, max_high_dist, False, False, strategy_mode,
                                   us_bench=bench_3m, hk_bench=hk_3m, is_watch=True)
else:
    bundles, regime, failed_list = load_raw_market_data(is_hk, is_etf, tuple(custom_list), fh_key)
    if not bundles:
        st.warning("【注意】連線暫時繁忙，請點擊左側「【刷新】強制刷新最新行情」重試。")
        st.stop()
    bench_3m, vix_val, tnx_val, idx_above_50, idx_above_200 = regime
    idx_label = "恒生指數 (HSI)" if is_hk else "標普500 (SPY)"
    vix_label = f"VHSI：{vix_val}" if is_hk else f"VIX：{vix_val} | 10年美債：{tnx_val}%"
    if vix_val < 22 and idx_above_50:
        market_banner = f"{idx_label} 紅綠燈：多頭安全區 | {vix_label} | 大盤站穩50日線"
        st.success(f":green[[SAFE]] **{market_banner}**")
    elif vix_val > 28 and not idx_above_200:
        market_banner = f"{idx_label} 紅綠燈：高風險警戒區 | {vix_label} | 大盤跌破200日年線"
        st.error(f":red[[RISK]] **{market_banner}**")
    else:
        market_banner = f"{idx_label} 紅綠燈：震盪觀察區 | {vix_label} | 市場處於震盪整理期"
        st.warning(f":orange[[HOLD]] **{market_banner}**")
    risk_temp = min(100, max(0, int((vix_val - 12) / 0.3)))
    temp_color = "green" if vix_val < 18 else ("orange" if vix_val < 25 else "red")
    bar_str = "#" * (risk_temp // 10) + "-" * (10 - risk_temp // 10)
    st.caption(f"市場風險溫度：:{temp_color}[[{bar_str}]]  VIX/VHSI ~ {vix_val}")
    idx_cols = st.columns(5)
    for col, (i_name, i_val, i_delta) in zip(idx_cols, get_major_indices(is_hk)):
        col.metric(i_name, i_val, i_delta)
    df = evaluate_strategy_dynamic(bundles, bench_3m, max_risk_amt, max_pos_cap, pivot_days,
                                   contraction_ratio, max_high_dist, is_hk, is_etf, strategy_mode)
if failed_list:
    with st.sidebar.expander(f"【提示】本次載入失敗標的 ({len(failed_list)} 檔)", expanded=False):
        st.caption("、".join(failed_list[:30]) + ("..." if len(failed_list) > 30 else ""))
hist_map = {b["symbol"]: b["hist"] for b in bundles}

# ==================== 篩選與表格顯示 ====================
if is_watch:
    filtered_df = df.sort_values(by=["策略分數", "距買點(%)"], ascending=[False, True]).reset_index(drop=True) if not df.empty else pd.DataFrame()
else:
    filtered_df = df.copy()
    if is_etf:
        base_cond = (filtered_df["停損幅度(%)"] <= max_stop_pct) & (filtered_df["殖利率(%)"] >= min_yield)
        if max_exp_ratio > 0:
            base_cond = base_cond & (filtered_df["費用率(%)"] <= max_exp_ratio)
        if "月息" in etf_type_filter:
            base_cond = base_cond & (filtered_df["特性與風險備註"].str.contains("月息|高股息|高息|YieldMax|備兌", na=False))
        elif "寬基" in etf_type_filter:
            base_cond = base_cond & (filtered_df["特性與風險備註"].str.contains("寬基", na=False))
    else:
        base_cond = (filtered_df["停損幅度(%)"] <= max_stop_pct) & (filtered_df["ROE (%)"] >= min_roe) & (filtered_df["負債比(%)"] <= max_de)
        if max_pe > 0:
            base_cond = base_cond & (filtered_df["本益比"] <= max_pe)
    mask = filtered_df["股票代號"].isin(custom_list) | base_cond
    if is_hk:
        mask = filtered_df["股票代號"].isin(custom_list) | (mask & (filtered_df["每手入場費(HK$)"] <= max_lot_fee))
    if only_beat_spy and "跑贏大盤(%)" in filtered_df.columns:
        mask = filtered_df["股票代號"].isin(custom_list) | (mask & (filtered_df["跑贏大盤(%)"] > 0))
    if "強勢符合" in vcp_filter:
        mask = mask & (filtered_df["策略分數"] >= 4)
    elif "觀察中" in vcp_filter:
        mask = mask & (filtered_df["策略分數"] >= 3)
    if near_buy_only:
        mask = mask & (filtered_df["距買點(%)"].abs() <= 3.0)
    filtered_df = filtered_df[mask].sort_values(by=["策略分數", "距買點(%)"], ascending=[False, True]).reset_index(drop=True)

if is_watch and not filtered_df.empty:
    near_alert = filtered_df[filtered_df["距買點(%)"].abs() <= 1.5]
    if not near_alert.empty:
        alert_syms = near_alert["股票代號"].tolist()
        st.warning(f"[!] **觀察名單警報**：以下標的距買點 <= 1.5%，可關注進場機會 -> **{', '.join(alert_syms)}**")

c1, c2, c3, c4 = st.columns(4)
c1.metric("掃描優質池", f"{len(df)} 檔")
c2.metric("符合條件", f"{len(filtered_df)} 檔")
c3.metric(">> 強勢符合 (4~5分)", f"{len(filtered_df[filtered_df['策略分數'] >= 4]) if not filtered_df.empty else 0} 檔")
c4.metric(f"{idx_label} 近3月", f"{bench_3m}%")
st.divider()

col_left, col_right = st.columns([1.08, 0.92])
active_tags = [f"策略:{strat_short}", f"倉位<={max_pos_pct}%", f"停損<={max_stop_pct}%"]
if is_watch:
    active_tags.append("跨市場觀察名單")
elif is_etf:
    active_tags += [f"殖利率>={min_yield}%"]
    if max_exp_ratio > 0:
        active_tags.append(f"費用率<={max_exp_ratio}%")
    if etf_type_filter != "全部 ETF":
        active_tags.append(etf_type_filter.replace("僅看 ", ""))
else:
    active_tags += [f"ROE>={min_roe}%", f"負債<={max_de}%"]
    if max_pe > 0:
        active_tags.append(f"PE<={max_pe}")
if is_hk and not is_watch:
    active_tags.append(f"入場費<=HK${max_lot_fee:,.0f}")
if only_beat_spy and not is_watch:
    active_tags.append("跑贏大盤")
if near_buy_only and not is_watch:
    active_tags.append("距買點<=3%")
if "全部" not in vcp_filter and not is_watch:
    active_tags.append("評分>=4" if "強勢" in vcp_filter else "評分>=3")
col_left.caption("**【目前啟用濾網】**：" + " | ".join(active_tags))
raw_display = filtered_df.drop(columns=["策略分數", "建議股數"], errors="ignore") if not filtered_df.empty else pd.DataFrame()
if raw_display.empty:
    col_left.warning("【注意】篩選條件過嚴，暫無符合標的。已顯示前15名供參考。")
    table_source = df.drop(columns=["策略分數", "建議股數"], errors="ignore").head(15).reset_index(drop=True) if not df.empty else pd.DataFrame()
else:
    table_source = raw_display.reset_index(drop=True)

cur_wl = st.session_state.get("watchlist", [])
view_df = table_source.copy()
if not is_watch and not view_df.empty:
    view_df["股票代號"] = [f"[*] {s}" if s in cur_wl else str(s) for s in view_df["股票代號"]]
if "saved_symbol" not in st.session_state:
    st.session_state["saved_symbol"] = ""
if "table_nonce" not in st.session_state:
    st.session_state["table_nonce"] = 0
header_spot = col_left.empty()
action_spot = col_left.container()

fmt_dict = {
    "目前股價": "{:.2f}", "建議買點": "{:.2f}", "建議停損": "{:.2f}",
    "量能比(%)": "{:.0f}", "跑贏大盤(%)": "{:.1f}",
    "距買點(%)": "{:.2f}", "停損幅度(%)": "{:.1f}", "最大回撤(%)": "{:.1f}",
    "殖利率(%)": "{:.2f}", "費用率(%)": "{:.2f}", "近1月(%)": "{:.1f}", "近3月(%)": "{:.1f}",
    "目標空間(%)": "{:.1f}", "ROE (%)": "{:.1f}", "本益比": "{:.1f}", "負債比(%)": "{:.1f}"
}
if "目標價" in view_df.columns:
    fmt_dict["目標價"] = lambda x: f"{x:.2f}" if pd.notnull(x) and x > 0 else "暫無"
active_fmt = {k: v for k, v in fmt_dict.items() if k in view_df.columns}

def style_row(r):
    styles = []
    for c in r.index:
        if c == "距買點(%)" and abs(r[c]) <= 2.5:
            styles.append("background-color: #d4edda; color: #155724; font-weight: bold;")
        elif c == "停損幅度(%)" and r[c] > 10.0:
            styles.append("background-color: #f8d7da; color: #721c24; font-weight: bold;")
        elif c == "策略評級":
            if "強勢" in str(r[c]):
                styles.append("background-color: #c3e6cb; color: #155724; font-weight: bold;")
            elif "觀察" in str(r[c]):
                styles.append("background-color: #fff3cd; color: #856404; font-weight: bold;")
            else:
                styles.append("")
        else:
            styles.append("")
    return styles

styled_df = view_df.style.apply(style_row, axis=1).format(active_fmt)
col_cfg = {
    "距買點(%)": st.column_config.NumberColumn("距買點(%)", format="%.2f%%"),
    "最大回撤(%)": st.column_config.NumberColumn("最大回撤(%)", format="%.1f%%"),
}
if not is_watch:
    col_cfg["目前股價"] = st.column_config.NumberColumn("目前股價", format=f"{curr_sym}%.2f")
    col_cfg["建議買點"] = st.column_config.NumberColumn("建議買點", format=f"{curr_sym}%.2f")
    col_cfg["建議停損"] = st.column_config.NumberColumn("建議停損", format=f"{curr_sym}%.2f")
if "殖利率(%)" in view_df.columns:
    col_cfg["殖利率(%)"] = st.column_config.ProgressColumn("殖利率(%)", format="%.2f%%", min_value=0, max_value=15)
if "ROE (%)" in view_df.columns:
    col_cfg["ROE (%)"] = st.column_config.ProgressColumn("ROE (%)", format="%.1f%%", min_value=0, max_value=50)
if "目標價" in view_df.columns:
    col_cfg["目標價"] = st.column_config.NumberColumn("目標價", format=f"{curr_sym}%.2f")

table_event = col_left.dataframe(
    styled_df, use_container_width=True, hide_index=True, height=580,
    on_select="rerun", selection_mode=["multi-row", "single-cell"],
    column_config=col_cfg, key=f"vcp_table_{st.session_state['table_nonce']}"
)
sel_rows = table_event.selection.rows if (table_event and hasattr(table_event, "selection")) else []
sel_cells = table_event.selection.cells if (table_event and hasattr(table_event, "selection")) else []
checked_syms = [table_source.iloc[i]["股票代號"] for i in sel_rows if i < len(table_source)]
if checked_syms:
    with action_spot:
        if is_watch:
            if st.button(f"[-] 批量移出觀察名單 (已勾選 {len(checked_syms)} 檔)", type="primary", use_container_width=True):
                update_watchlist(checked_syms, add=False)
                st.session_state["table_nonce"] += 1
                st.rerun()
        else:
            ac1, ac2 = st.columns(2)
            if ac1.button(f"[+] 批量加入觀察名單 ({len(checked_syms)} 檔)", type="primary", use_container_width=True):
                update_watchlist(checked_syms, add=True)
                st.session_state["table_nonce"] += 1
                st.rerun()
            if ac2.button(f"[-] 批量移出名單 ({len(checked_syms)} 檔)", use_container_width=True):
                update_watchlist(checked_syms, add=False)
                st.session_state["table_nonce"] += 1
                st.rerun()
output = BytesIO()
with pd.ExcelWriter(output, engine="openpyxl") as writer:
    table_source.to_excel(writer, sheet_name="精選交易決策名單", index=False)
    df.drop(columns=["策略分數"], errors="ignore").to_excel(writer, sheet_name="全市場掃描總表", index=False)
mkt_tag = "觀察名單" if is_watch else (("港股ETF" if is_hk else "美股ETF") if is_etf else ("港股" if is_hk else "美股"))
if is_watch:
    dl1, dl2 = col_left.columns(2)
    dl1.download_button(
        "【下載】Excel 風控報表", data=output.getvalue(),
        file_name=f"{mkt_tag}_{strat_short}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        type="primary", use_container_width=True
    )
    tv_items = [f"HKEX:{s.replace('.HK', '').lstrip('0') or '0'}" if s.endswith(".HK") else s for s in table_source["股票代號"].tolist()]
    dl2.download_button(
        "【TV】匯出 TradingView 清單", data=",".join(tv_items),
        file_name=f"TradingView_{mkt_tag}.txt", mime="text/plain", use_container_width=True
    )
else:
    col_left.download_button(
        "【下載】匯出 Excel 交易風控報表", data=output.getvalue(),
        file_name=f"{mkt_tag}_{strat_short}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        type="primary", use_container_width=True
    )

if sel_cells:
    c_row = sel_cells[0][0] if isinstance(sel_cells[0], (list, tuple)) else sel_cells[0].get("row", 0)
    if 0 <= c_row < len(table_source):
        st.session_state["saved_symbol"] = table_source.iloc[c_row]["股票代號"]
elif len(sel_rows) == 1 and sel_rows[0] < len(table_source):
    st.session_state["saved_symbol"] = table_source.iloc[sel_rows[0]]["股票代號"]
saved_sym = st.session_state["saved_symbol"]
full_src = filtered_df if not filtered_df.empty else df
matched = full_src[full_src["股票代號"] == saved_sym] if not full_src.empty else pd.DataFrame()
if not matched.empty:
    active_row = matched.iloc[0]
elif not full_src.empty:
    active_row = full_src.iloc[0]
    st.session_state["saved_symbol"] = active_row["股票代號"]
else:
    st.warning("目前無可用標的資料")
    st.stop()
selected_symbol = active_row["股票代號"]
header_spot.subheader(f"精選名單（點代號看圖 | 目前檢視：{selected_symbol}）")

row_is_hk = selected_symbol.endswith(".HK")
row_is_etf = ("ETF" in str(active_row.get("市場類型", ""))) if is_watch else is_etf
curr_sym = "HK$" if row_is_hk else "$"
p_buy = float(active_row["建議買點"])
p_stop = float(active_row["建議停損"])
s_shares = int(active_row["建議股數"])
total_cost = round(p_buy * s_shares, 2)
pos_weight = round(total_cost / total_portfolio * 100, 1) if total_portfolio > 0 else 0.0
target_display = active_row["目標價"] if (not row_is_etf and pd.notnull(active_row.get("目標價")) and active_row["目標價"] > 0) else 0

score_val = int(active_row.get("策略分數", 0))
rating_text = active_row["策略評級"]
card_color = "#28a745" if score_val >= 4 else ("#ffc107" if score_val == 3 else "#6c757d")
card_bg = "#d4edda" if score_val >= 4 else ("#fff3cd" if score_val == 3 else "#e9ecef")
col_right.markdown(
    f'<div style="background-color:{card_bg}; border-left: 6px solid {card_color}; padding: 12px 16px; border-radius: 8px; margin-bottom: 12px;">'
    f'<div style="font-size: 14px; color: #666;">策略評級</div>'
    f'<div style="font-size: 26px; font-weight: bold; color: {card_color};">{rating_text}</div>'
    f'<div style="font-size: 13px; color: #555;">訊號：{active_row["型態訊號"]} | 最大回撤 {active_row.get("最大回撤(%)", 0)}%</div></div>',
    unsafe_allow_html=True
)
head_c1, head_c2 = col_right.columns([0.58, 0.42])
head_c1.subheader(f"【標的】{selected_symbol}")
if selected_symbol in st.session_state.get("watchlist", []):
    if head_c2.button("[-] 移出觀察名單", key=f"rm_{selected_symbol}", use_container_width=True):
        update_watchlist(selected_symbol, add=False)
        st.session_state["table_nonce"] += 1
        st.rerun()
else:
    if head_c2.button("[+] 加入觀察名單", key=f"add_{selected_symbol}", type="primary", use_container_width=True):
        update_watchlist(selected_symbol, add=True)
        st.session_state["table_nonce"] += 1
        st.rerun()

if row_is_etf:
    r_note = active_row.get("特性與風險備註") or active_row.get("核心亮點與備註", "")
    if any(k in r_note for k in ["月息", "備兌", "槓桿", "反向", "高息", "股息稅", "YieldMax"]):
        col_right.warning(f"**ETF 策略與風險提示**：{r_note}（最大回撤：{active_row.get('最大回撤(%)', 0)}%）")
    else:
        col_right.info(f"**ETF 屬性**：{r_note}（最大回撤：{active_row.get('最大回撤(%)', 0)}%）")

m1, m2, m3, m4 = col_right.columns(4)
m1.metric("建議買進價", f"{curr_sym}{p_buy}")
m2.metric("防守停損價", f"{curr_sym}{p_stop}", f"-{active_row['停損幅度(%)']}%", delta_color="inverse")
m3.metric("建議股數", f"{s_shares}", f"佔總資金 {pos_weight}%")
m4.metric("預計投入", f"{curr_sym}{total_cost:,.0f}")
if row_is_hk and total_cost > 0:
    est_fee = round(total_cost * 0.0028 + 30, 1)
    col_right.caption(f"【費用】港股交易成本粗估：約 **HK${est_fee:,.1f}**（印花稅+佣金）")

extra_plan = (
    f"屬性: {active_row.get('特性與風險備註', active_row.get('核心亮點與備註', ''))} | 最大回撤: {active_row.get('最大回撤(%)', 0)}%"
    if row_is_etf else f"目標: {curr_sym}{target_display} ({active_row.get('目標空間(%)', 0)}%) | 最大回撤: {active_row.get('最大回撤(%)', 0)}%"
)
plan_text = (
    f"【{mkt_tag} | {strat_short}】{selected_symbol} | 評級: {active_row['策略評級']}\n"
    f"買點: {curr_sym}{p_buy} | 停損: {curr_sym}{p_stop} (-{active_row['停損幅度(%)']}%) | {extra_plan}\n"
    f"建議股數: {s_shares} | 投入: {curr_sym}{total_cost:,.0f} (佔本金 {pos_weight}%) | 單筆風險上限: {curr_sym}{max_risk_amt}"
)
with col_right.expander("【複製】一鍵複製交易計畫", expanded=False):
    st.code(plan_text, language="text")

chart_mode = "【策略圖】買賣點標記"
if not row_is_hk:
    chart_mode = col_right.radio(
        "圖表引擎",
        ["【策略圖】買賣點標記", "【TradingView】專業互動看盤"],
        horizontal=True, label_visibility="collapsed", key="chart_engine_radio"
    )
else:
    hk_code = selected_symbol.replace(".HK", "").lstrip("0") or "0"
    tv_www = "www"
    tv_dom = "tradingview.com"
    tv_hk_url = "https" + "://" + tv_www + "." + tv_dom + "/symbols/HKEX-" + hk_code + "/"
    col_right.caption(f"【提示】港股因交易所權限自動使用策略圖 | [點此在 TradingView 官網開啟 {selected_symbol}]({tv_hk_url})")

if not row_is_hk and "TradingView" in chart_mode:
    tv_sub = "s3"
    tv_dom = "tradingview.com"
    tv_js = "https" + "://" + tv_sub + "." + tv_dom + "/tv.js"
    tv_html = (
        '<div class="tradingview-widget-container" style="height:540px;width:100%">'
        '<div id="tradingview_chart" style="height:540px;width:100%"></div>'
        f'<script type="text/javascript" src="{tv_js}"></script>'
        '<script type="text/javascript">new TradingView.widget({'
        f'"autosize":true,"symbol":"{selected_symbol}","interval":"D","timezone":"Asia/Hong_Kong",'
        '"theme":"dark","style":"1","locale":"zh_TW","enable_publishing":false,"allow_symbol_change":true,'
        '"studies":["MASimple@tv-basicstudies","RSI@tv-basicstudies"],"container_id":"tradingview_chart"'
        '});</script></div>'
    )
    with col_right:
        components.html(tv_html, height=550)
else:
    hist = hist_map.get(selected_symbol)
    hist = yf.Ticker(selected_symbol).history(period="1y") if (hist is None or hist.empty) else hist.copy()
    hist["SMA20"] = hist["Close"].rolling(20).mean()
    hist["SMA50"] = hist["Close"].rolling(50).mean()
    hist["SMA150"] = hist["Close"].rolling(150).mean()
    hist["SMA200"] = hist["Close"].rolling(200).mean()
    hist["Vol_MA50"] = hist["Volume"].rolling(50).mean()
    hist["Vol_15x"] = hist["Vol_MA50"] * 1.5
    delta = hist["Close"].diff()
    gain = delta.where(delta > 0, 0).rolling(14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(14).mean().replace(0, np.nan)
    hist["RSI"] = (100 - (100 / (1 + (gain / loss)))).fillna(100)
    recent_vol_surge = hist.iloc[-3:][hist.iloc[-3:]["Volume"] >= hist.iloc[-3:]["Vol_15x"]]
    fig = make_subplots(rows=3, cols=1, shared_xaxes=True, vertical_spacing=0.04, row_heights=[0.64, 0.18, 0.18],
                        subplot_titles=(f"{selected_symbol} 建議買點 {curr_sym}{p_buy} / 停損 {curr_sym}{p_stop}", "成交量 (含1.5倍放量線)", "RSI(14)"))
    fig.add_trace(go.Candlestick(x=hist.index, open=hist["Open"], high=hist["High"], low=hist["Low"], close=hist["Close"], name="K線"), row=1, col=1)
    fig.add_trace(go.Scatter(x=hist.index, y=hist["SMA20"], mode="lines", name="20", line=dict(color="purple", width=1, dash="dot")), row=1, col=1)
    fig.add_trace(go.Scatter(x=hist.index, y=hist["SMA50"], mode="lines", name="50", line=dict(color="orange", width=1.4)), row=1, col=1)
    fig.add_trace(go.Scatter(x=hist.index, y=hist["SMA150"], mode="lines", name="150", line=dict(color="green", width=1.4)), row=1, col=1)
    fig.add_trace(go.Scatter(x=hist.index, y=hist["SMA200"], mode="lines", name="200", line=dict(color="blue", width=2)), row=1, col=1)
    recent = hist.index[-pivot_days:]
    fig.add_trace(go.Scatter(x=recent, y=[p_buy]*len(recent), mode="lines", name="買點", line=dict(color="red", width=2, dash="dash")), row=1, col=1)
    fig.add_trace(go.Scatter(x=recent, y=[p_stop]*len(recent), mode="lines", name="停損", line=dict(color="teal", width=2, dash="dot")), row=1, col=1)
    fig.add_trace(go.Bar(x=hist.index, y=hist["Volume"], name="量", marker_color="rgba(100,149,237,0.45)"), row=2, col=1)
    fig.add_trace(go.Scatter(x=hist.index, y=hist["Vol_MA50"], mode="lines", name="量MA50", line=dict(color="darkblue", width=1.3)), row=2, col=1)
    fig.add_trace(go.Scatter(x=hist.index, y=hist["Vol_15x"], mode="lines", name="1.5x", line=dict(color="crimson", width=1, dash="dot")), row=2, col=1)
    if not recent_vol_surge.empty:
        fig.add_trace(go.Scatter(x=recent_vol_surge.index, y=recent_vol_surge["Volume"], mode="markers+text", text=["【放量】"]*len(recent_vol_surge),
                                 textposition="top center", marker=dict(color="red", size=9, symbol="triangle-up"), name="放量"), row=2, col=1)
    fig.add_trace(go.Scatter(x=hist.index, y=hist["RSI"], mode="lines", name="RSI", line=dict(color="purple", width=1.4)), row=3, col=1)
    fig.add_hline(y=70, line_dash="dash", line_color="red", row=3, col=1)
    fig.add_hline(y=30, line_dash="dash", line_color="green", row=3, col=1)
    fig.update_layout(xaxis_rangeslider_visible=False, height=540, template="plotly_white", showlegend=False, margin=dict(l=10, r=10, t=30, b=10))
    col_right.plotly_chart(fig, use_container_width=True)

news_list = get_finnhub_news(selected_symbol, fh_key)
with col_right.expander(f"【新聞】{selected_symbol} 最新新聞", expanded=False):
    if news_list:
        for n in news_list:
            st.markdown(f"- **[{n.get('headline','')}]({n.get('url','#')})** *({n.get('source','')})*")
    else:
        st.caption("暫無近期新聞或未設定 Finnhub Key")

st.divider()
st.subheader(f"【AI】量化分析師 | {selected_symbol}（{strat_short}）")
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []
q1, q2, q3 = st.columns(3)
quick_prompt = None
if q1.button(f"【健檢】深度健檢 {selected_symbol}", use_container_width=True):
    quick_prompt = (
        f"請結合【{strategy_mode}】策略，深度評估 {selected_symbol} 的趨勢強度、殖利率與費用率性價比，並詳細分析其結構性風險（如備兌漲幅封頂、淨值侵蝕或30%股息稅）。特別關注月息可持續性。"
        if row_is_etf else f"請結合【{strategy_mode}】策略，深度評估 {selected_symbol} 的型態訊號、RS排名、投行目標價、財務與大盤環境，分析進場勝率與主要風險。"
    )
if q2.button("【計畫】設計分批進出計畫", use_container_width=True):
    quick_prompt = f"在【{strategy_mode}】策略下，假設在 {curr_sym}{p_buy} 買進 {s_shares} 股（佔資金{pos_weight}%），停損 {curr_sym}{p_stop}，請設計買進確認、分批停利與移動停損計畫。"
if q3.button("【清除】清除對話", use_container_width=True):
    st.session_state.chat_history = []
    st.rerun()
user_typed = st.chat_input(f"詢問關於 {selected_symbol} 或市場的問題...")
active_prompt = quick_prompt or user_typed
for msg in st.session_state.chat_history:
    st.chat_message(msg["role"]).markdown(msg["content"])
st.caption("【免責聲明】本工具僅供學習研究，不構成投資建議。投資有風險，請自行判斷。")
if not active_prompt:
    st.stop()
or_clean = str(or_key).strip()
gh_clean = str(gh_key).strip()
if not or_clean and not gh_clean:
    st.warning("【注意】請先在 Streamlit Secrets 設定 AI 金鑰")
    st.stop()
st.session_state.chat_history.append({"role": "user", "content": active_prompt})
st.chat_message("user").markdown(active_prompt)
news_summary = "；".join(n.get("headline", "") for n in news_list) if news_list else "無近期新聞"
if row_is_etf:
    stock_context = (
        f"你是專業{'港股' if row_is_hk else '美股'}ETF量化與資產配置分析師，請用繁體中文清楚回答。目前策略：{strategy_mode}。"
        f"市場：{market_banner}。標的：{selected_symbol}。策略與風險屬性：{active_row.get('特性與風險備註', active_row.get('核心亮點與備註', ''))}。"
        f"評級：{active_row['策略評級']}，訊號：{active_row['型態訊號']}，最大回撤{active_row.get('最大回撤(%)', 0)}%。"
        f"現價{curr_sym}{active_row['目前股價']}，建議買點{curr_sym}{p_buy}，停損{curr_sym}{p_stop}（-{active_row['停損幅度(%)']}%），建議{s_shares}股（{pos_weight}%部位）。新聞：{news_summary}。"
    )
else:
    stock_context = (
        f"你是專業{'港股' if row_is_hk else '美股'}多策略量化分析師，請用繁體中文清楚回答。目前策略：{strategy_mode}。"
        f"市場：{market_banner}。標的：{selected_symbol}。評級：{active_row['策略評級']}，訊號：{active_row['型態訊號']}，RS：{active_row.get('RS排名', 'N/A')}。"
        f"現價{curr_sym}{active_row['目前股價']}，建議買點{curr_sym}{p_buy}（距{active_row['距買點(%)']}%），停損{curr_sym}{p_stop}（-{active_row['停損幅度(%)']}%），建議{s_shares}股（{pos_weight}%部位）。"
        f"投行：{active_row.get('投行共識', 'N/A')}，目標{curr_sym}{target_display}（空間{active_row.get('目標空間(%)', 0)}%）。最大回撤{active_row.get('最大回撤(%)', 0)}%。新聞：{news_summary}。"
    )
msgs = [{"role": "system", "content": stock_context}] + st.session_state.chat_history[-6:]
reply_text = ""
gh_sub = "models"
gh_dom = "github.ai"
gh_url = "https" + "://" + gh_sub + "." + gh_dom + "/inference"
or_sub = "openrouter"
or_dom = "ai"
or_url = "https" + "://" + or_sub + "." + or_dom + "/api/v1"
if "僅使用 OpenRouter" not in ai_mode and gh_clean:
    try:
        stream = OpenAI(api_key=gh_clean, base_url=gh_url, timeout=8).chat.completions.create(
            model="gpt-4o-mini", messages=msgs, stream=True)
        reply_text = st.chat_message("assistant").write_stream(
            c.delta.content for chunk in stream for c in chunk.choices if c.delta.content)
    except Exception:
        reply_text = ""
if not reply_text and "僅使用 GitHub" not in ai_mode and or_clean:
    try:
        stream = OpenAI(api_key=or_clean, base_url=or_url, timeout=15).chat.completions.create(
            model="openrouter/free", messages=msgs, stream=True)
        reply_text = st.chat_message("assistant").write_stream(
            c.delta.content for chunk in stream for c in chunk.choices if c.delta.content)
    except Exception as e:
        reply_text = f"【注意】AI 暫時無法回應（{e}）"
        st.chat_message("assistant").markdown(reply_text)
if reply_text:
    st.session_state.chat_history.append({"role": "assistant", "content": reply_text})
