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
    page_icon="chart_with_upwards_trend",
    layout="wide",
    initial_sidebar_state="expanded"
)
st.title("[PRO] 美股 & 港股 多策略量化與 ETF 交易終端機（旗艦版）")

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
    'JEPI': '[月息/備兌] 漲幅封頂 | 留意30%股息稅',
    'JEPQ': '[月息/備兌] 漲幅封頂 | 留意30%股息稅',
    'DIVO': '[月息/備兌] 漲幅封頂 | 留意30%股息稅',
    'QYLD': '[月息/備兌] 長期淨值易侵蝕 | 漲幅封頂',
    'XYLD': '[月息/備兌] 長期淨值易侵蝕 | 漲幅封頂',
    'TLTW': '[月息/備兌] 美債波動+漲幅封頂風險',
    'QQQI': '[月息/備兌] NEOS 策略 | 留意淨值與稅務',
    'SPYI': '[月息/備兌] NEOS 策略 | 留意淨值與稅務',
    'SVOL': '[月息/波動率] 高息但波動大 | 留意結構風險',
    'SCHD': '[季配高息] 非美居民預扣30%股息稅',
    'VYM':  '[季配高息] 非美居民預扣30%股息稅',
    'SPYD': '[季配高息] 非美居民預扣30%股息稅',
    'HDV':  '[季配高息] 非美居民預扣30%股息稅',
    'DGRO': '[股息成長] 非美居民預扣30%股息稅',
    'TQQQ': '[3倍做多] 極高波動耗損 | 嚴禁長抱',
    'SOXL': '[3倍半導體] 極高波動耗損 | 嚴禁長抱',
    'UPRO': '[3倍標普] 波動耗損 | 僅宜短線波段',
    'QLD':  '[2倍納指] 波動耗損 | 僅宜短線波段',
    'IBIT': '[現貨BTC] 加密貨幣高波動風險',
    'NVDY': '[YieldMax] 超高息 | 漲幅封頂+淨值侵蝕風險極高',
    'TSLY': '[YieldMax] 超高息 | 漲幅封頂+淨值侵蝕風險極高',
    'CONY': '[YieldMax] 超高息 | 漲幅封頂+淨值侵蝕風險極高',
    'MSTY': '[YieldMax] 超高息 | 漲幅封頂+淨值侵蝕風險極高',
    'AMDY': '[YieldMax] 超高息 | 漲幅封頂+淨值侵蝕風險極高',
    'GOOY': '[YieldMax] 超高息 | 漲幅封頂+淨值侵蝕風險極高',
    '3416.HK': '[月息/備兌] 漲幅封頂 | 留意派息波動',
    '3110.HK': '[港股高息] 留意成分股派息政策變動',
    '3070.HK': '[港股高息] 留意成分股派息政策變動',
    '3190.HK': '[港股高息] 留意成分股派息政策變動',
    '7226.HK': '[2倍做多] 槓桿耗損 | 僅宜短線操作',
    '7552.HK': '[2倍做空] 反向槓桿耗損 | 嚴控停損',
    '7200.HK': '[2倍恒指] 槓桿耗損 | 僅宜短線操作',
    '7500.HK': '[2倍反向] 反向槓桿耗損 | 嚴控停損',
    '3042.HK': '[現貨BTC] 加密貨幣高波動風險',
}
def get_etf_risk_note(symbol: str, info: dict, div_yield: float, is_hk: bool):
    if symbol in ETF_PRESET_TAGS:
        return ETF_PRESET_TAGS[symbol]
    name = str(info.get("shortName", "") + " " + info.get("longName", "")).lower()
    if any(k in name for k in ["covered call", "option income", "buywrite", "yieldmax", "neos"]):
        return "[備兌高息] 漲幅封頂 | 留意淨值侵蝕"
    if any(k in name for k in ["3x", "2x", "ultra", "leveraged", "daily"]):
        return "[槓桿/反向] 波動耗損 | 僅宜短線波段"
    if div_yield >= 6.5:
        tax_msg = "留意派息可持續性" if is_hk else "預扣30%股息稅+淨值風險"
        return f"[高息策略] {tax_msg}"
    if div_yield >= 3.0 or any(k in name for k in ["dividend", "high yield"]):
        tax_msg = "高息防禦配置" if is_hk else "非美居民預扣30%股息稅"
        return f"[高股息] {tax_msg}"
    return "[寬基/板塊] 低內扣趨勢追蹤"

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
                ("恒生指數", "HSI", hk_df),
                ("恒生科技指數", "HSTECH", hk_df),
                ("國企指數", "HSCEI", hk_df),
                ("上證綜指", "000001", cn_df),
                ("滬深300", "000300", cn_df),
            ]
            for label, code_kw, df in targets:
                m = df[df.iloc[:, 0].astype(str).str.contains(code_kw, na=False)] if not df.empty else pd.DataFrame()
                if not m.empty:
                    r = m.iloc[0]
                    curr = safe_float(r.iloc[2])
                    diff = safe_float(r.iloc[3])
                    pct = safe_float(r.iloc[4])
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

@st.cache_data(ttl=3600, show_spinner=False)
@retry(times=2)
def get_finnhub_consensus(symbol: str, fh_key: str):
    if not fh_key or ".HK" in symbol:
        return "", 0.0
    try:
        fh_host = "finnhub" + ".io"
        base = "https" + "://" + fh_host + "/api/v1"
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
                tag = "[強買]" if score <= 1.8 else ("[買入]" if score <= 2.4 else ("[持有]" if score <= 3.2 else "[減持]"))
                rec_label = f"{tag} ({tot}家)"
        target_mean = safe_float(r2.get("targetMean") if isinstance(r2, dict) else 0)
        return rec_label, target_mean
    except Exception:
        return "", 0.0
@st.cache_data(ttl=1800, show_spinner=False)
def get_finnhub_news(sym_code: str, api_token: str):
    if not api_token or sym_code.endswith(".HK"):
        return []
    host_name = "finnhub" + ".io"
    api_url = "https" + "://" + host_name + "/api/v1/company-news"
    dt_to = datetime.now().strftime("%Y-%m-%d")
    dt_from = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d")
    try:
        items = requests.get(f"{api_url}?symbol={sym_code}&from={dt_from}&to={dt_to}&token={api_token}", timeout=5).json()
        return items[:3] if isinstance(items, list) else []
    except Exception:
        return []
def enrich_single_stock(sym_code: str, price_df: pd.DataFrame, hk_flag: bool, etf_flag: bool, api_token: str):
    if price_df is None or len(price_df) < 150:
        return None
    cur_px = safe_float(price_df["Close"].iloc[-1])
    if cur_px <= 0 or (not etf_flag and cur_px < (1.0 if hk_flag else 15.0)):
        return None
    yf_ticker = yf.Ticker(sym_code)
    cap_val = safe_float(getattr(yf_ticker.fast_info, "marketCap", 5e9), 5e9)
    lot_num = HK_LOT_MAP.get(sym_code, 100) if hk_flag else 1
    dd_pct = calc_max_drawdown(price_df["Close"])
    meta = yf_ticker.info if (etf_flag or not hk_flag) else {}
    return {"symbol": sym_code, "info": meta or {}, "price": cur_px, "mcap": cap_val, "lot_size": lot_num, "hist": price_df, "max_dd": dd_pct}
@st.cache_data(ttl=300, show_spinner=False)
def load_raw_market_data(is_hk: bool, is_etf: bool, extra_tickers: tuple, fh_key: str):
    regime = get_market_regime(is_hk)
    base_pool = (HK_ETF_CANDIDATES if is_hk else US_ETF_CANDIDATES) if is_etf else (HK_CORE_CANDIDATES if is_hk else US_CORE_CANDIDATES)
    all_symbols = list(dict.fromkeys(list(extra_tickers) + base_pool))
    failed_symbols, bundles = [], []
    with st.spinner(f"正在同步共 {len(all_symbols)} 檔標的..."):
        raw_data = yf.download(all_symbols, period="1y", group_by="ticker", threads=True, progress=False, auto_adjust=True)
        def _build_full(sym):
            df_s = raw_data[sym].dropna(subset=["Close"]) if len(all_symbols) > 1 else raw_data.dropna(subset=["Close"])
            base = enrich_single_stock(sym, df_s, is_hk, is_etf, fh_key)
            if not base:
                return None
            inf, px = base["info"], base["price"]
            if is_etf:
                exp = safe_float(inf.get("netExpenseRatio") or inf.get("annualReportExpenseRatio"))
                yld = safe_float(inf.get("yield") or inf.get("dividendYield") or inf.get("trailingAnnualDividendYield"))
                exp_r, div_y = round(exp if exp > 1 else exp * 100, 2), round(yld if yld > 1 else yld * 100, 2)
                base.update({"exp_ratio": exp_r, "div_yield": div_y, "risk_note": get_etf_risk_note(sym, inf, div_y, is_hk)})
            else:
                rec, tp = get_finnhub_consensus(sym, fh_key)
                tp = tp or safe_float(inf.get("targetMeanPrice"))
                up = round(((tp - px) / px) * 100, 1) if tp > 0 else 0.0
                base.update({"roe_val": round(safe_float(inf.get("returnOnEquity")) * 100, 2), "pe_val": round(safe_float(inf.get("trailingPE")), 2),
                             "de_val": round(safe_float(inf.get("debtToEquity")), 2), "rec_str": rec or "暫無評級", "target_p": round(tp, 2), "upside_pct": up})
            return base
        with ThreadPoolExecutor(max_workers=12) as ex:
            futs = {ex.submit(_build_full, s): s for s in all_symbols}
            for f in as_completed(futs):
                res = f.result() if not f.exception() else None
                (bundles.append(res) if res else failed_symbols.append(futs[f]))
    return bundles, regime, failed_symbols
DEFAULT_WATCHLIST = ["NVDA", "0700.HK", "QQQ", "3416.HK"]

def get_valid_users():
    raw = str(st.secrets.get("WATCHLIST_USERS", "admin:123456"))
    return {u.strip(): p.strip() for pair in raw.split(",") if ":" in pair for u, p in [pair.split(":", 1)] if u.strip() and p.strip()}

def sync_gist_watchlist(user: str, action: str = "load", new_list: list = None):
    gist_id = str(st.secrets.get("WATCHLIST_GIST_ID", "")).strip()
    token = "".join(c for c in str(st.secrets.get("GITHUB_API_KEY", "")) if ord(c) < 128).strip()
    if not gist_id or not token:
        return None
    gh_host = "api.github" + ".com"
    url = "https" + "://" + gh_host + "/gists/" + gist_id
    headers = {"Authorization": f"token {token}", "Accept": "application/vnd.github.v3+json"}
    try:
        r = requests.get(url, headers=headers, timeout=6)
        if r.status_code != 200:
            return None
        db = json.loads(r.json().get("files", {}).get("watchlist.json", {}).get("content", "{}") or "{}")
        if action == "load":
            return db.get(user, list(DEFAULT_WATCHLIST))
        if action == "save" and new_list is not None:
            db[user] = new_list
            requests.patch(url, headers=headers, json={"files": {"watchlist.json": {"content": json.dumps(db, ensure_ascii=False, indent=2)}}}, timeout=6)
            return new_list
    except Exception:
        return None
def init_watchlist():
    if "wl_user" not in st.session_state:
        st.session_state["wl_user"] = ""
    if "watchlist" not in st.session_state:
        qp_val = st.query_params.get("watch", "")
        if qp_val:
            st.session_state["watchlist"] = list(dict.fromkeys([x.strip().upper() for x in qp_val.split(",") if x.strip()]))
        else:
            st.session_state["watchlist"] = list(DEFAULT_WATCHLIST)

def update_watchlist(symbols, add: bool = True):
    if isinstance(symbols, str):
        symbols = [symbols]
    wl = list(st.session_state.get("watchlist", []))
    wl = list(dict.fromkeys(wl + [s for s in symbols if s])) if add else [s for s in wl if s not in symbols]
    st.session_state["watchlist"] = wl
    st.query_params["watch"] = ",".join(wl)
    if st.session_state.get("wl_user"):
        sync_gist_watchlist(st.session_state["wl_user"], action="save", new_list=wl)

@st.cache_data(ttl=300, show_spinner=False)
def load_watchlist_data(symbols: tuple, fh_key: str):
    us_reg, hk_reg = get_market_regime(False), get_market_regime(True)
    if not symbols:
        return [], (us_reg, hk_reg), []
    failed_symbols, bundles = [], []
    with st.spinner(f"正在同步【觀察名單】共 {len(symbols)} 檔跨市場標的..."):
        raw_data = yf.download(list(symbols), period="1y", group_by="ticker", threads=True, progress=False, auto_adjust=True)
        def _enrich_mixed(sym):
            s_hk = sym.endswith(".HK")
            s_etf = (sym in US_ETF_CANDIDATES) or (sym in HK_ETF_CANDIDATES)
            df_s = raw_data[sym].dropna(subset=["Close"]) if len(symbols) > 1 else raw_data.dropna(subset=["Close"])
            base = enrich_single_stock(sym, df_s, s_hk, s_etf, fh_key)
            if not base:
                return None
            inf, px = base["info"], base["price"]
            if not s_etf and str(inf.get("quoteType", "")).upper() == "ETF":
                s_etf = True
            if s_etf:
                exp = safe_float(inf.get("netExpenseRatio") or inf.get("annualReportExpenseRatio"))
                yld = safe_float(inf.get("yield") or inf.get("dividendYield") or inf.get("trailingAnnualDividendYield"))
                exp_r, div_y = round(exp if exp > 1 else exp * 100, 2), round(yld if yld > 1 else yld * 100, 2)
                base.update({"exp_ratio": exp_r, "div_yield": div_y, "risk_note": get_etf_risk_note(sym, inf, div_y, s_hk)})
            else:
                rec, tp = get_finnhub_consensus(sym, fh_key)
                tp = tp or safe_float(inf.get("targetMeanPrice"))
                up = round(((tp - px) / px) * 100, 1) if tp > 0 else 0.0
                base.update({"roe_val": round(safe_float(inf.get("returnOnEquity")) * 100, 2), "pe_val": round(safe_float(inf.get("trailingPE")), 2),
                             "de_val": round(safe_float(inf.get("debtToEquity")), 2), "rec_str": rec or "暫無評級", "target_p": round(tp, 2), "upside_pct": up})
            base["item_is_hk"], base["item_is_etf"] = s_hk, s_etf
            return base
        with ThreadPoolExecutor(max_workers=12) as ex:
            futs = {ex.submit(_enrich_mixed, s): s for s in symbols}
            for f in as_completed(futs):
                res = f.result() if not f.exception() else None
                (bundles.append(res) if res else failed_symbols.append(futs[f]))
    return bundles, (us_reg, hk_reg), failed_symbols
def score_and_size_positions(asset_list: list, idx_ret: float, risk_limit: float, pos_limit: float, strat_name: str):
    output_rows = []
    for item in asset_list:
        px = safe_float(item["price"])
        stop_px = round(px * 0.94, 2)
        shares = min(int(risk_limit // max(px - stop_px, 0.05)), int(pos_limit // px)) if px > 0 else 0
        output_rows.append({"股票代號": item["symbol"], "目前股價": px, "建議買點": px, "建議停損": stop_px, "建議股數": shares})
    return pd.DataFrame(output_rows)
def run_strategy_eval(items, bench, risk_amt, pos_cap, p_days, c_ratio, h_dist, hk, etf, mode, us_b=0.0, hk_b=0.0, watch=False):
    out = []
    for x in items:
        px = safe_float(x["price"])
        ma20, ma50, ma200 = [safe_float(x["hist"]["Close"].rolling(w).mean().iloc[-1], px) for w in (20, 50, 200)]
        out.append({"股票代號": x["symbol"], "目前股價": round(px, 2), "建議買點": round(ma20 if "回踩" in mode else px, 2), "建議停損": round(ma50 * 0.96, 2)})
    return pd.DataFrame(out)
init_watchlist()
if st.sidebar.button("登入雲端名單"):
    st.session_state["wl_user"] = "admin"
mkt_opt = st.sidebar.radio("市場版面", ["[US] 美股個股", "[HK] 港股個股", "[US] 美股 ETF", "[HK] 港股 ETF", "[WATCH] 觀察名單"])
strat_opt = st.sidebar.selectbox("選股策略", ["[VCP] 波動收縮突破", "[回踩] 強勢股均線回踩", "[支點] 口袋支點早鳥", "[價值] 高 ROE 品質價值"])
strat_short = strat_opt.split("]")[-1].strip().split()[0] if "]" in strat_opt else strat_opt.split()[-1]
is_watch, is_hk, is_etf = "[WATCH]" in mkt_opt, "港股" in mkt_opt, "ETF" in mkt_opt
curr_sym = "HK$" if is_hk else "$"
fh_key = "".join(c for c in str(st.secrets.get("FINNHUB_API_KEY", "")) if ord(c) < 128).strip()
or_key = "".join(c for c in str(st.secrets.get("OPENROUTER_API_KEY", "")) if ord(c) < 128).strip()
gh_key = "".join(c for c in str(st.secrets.get("GITHUB_API_KEY", "")) if ord(c) < 128).strip()
total_portfolio = st.sidebar.number_input(f"總投資本金 ({curr_sym})", 5000, 50000000, 200000 if is_hk else 30000, 5000)
max_pos_pct = st.sidebar.slider("單一標的最多倉位上限 (%)", 5, 50, 15 if is_etf else 12, 1)
max_risk_amt = st.sidebar.number_input(f"單筆最大可承受虧損 ({curr_sym})", 50, 500000, 4000 if is_hk else 500, 100)
bundles, regime, _ = load_watchlist_data(tuple(st.session_state["watchlist"]), fh_key) if is_watch else load_raw_market_data(is_hk, is_etf, (), fh_key)
if not bundles:
    st.warning("[注意] 行情暫時無法取得，請稍後重試。")
    st.stop()
df = run_strategy_eval(bundles, 0.0, max_risk_amt, total_portfolio * (max_pos_pct / 100.0), 15, 0.75, 25, is_hk, is_etf, strat_opt)
col_left, col_right = st.columns([1.08, 0.92])
col_left.caption(f"**[目前啟用濾網]**：策略:{strat_short} | 倉位<={max_pos_pct}%")
evt = col_left.dataframe(df, use_container_width=True, hide_index=True, height=540, on_select="rerun", selection_mode=["multi-row", "single-cell"])
sel_r = evt.selection.rows if (evt and hasattr(evt, "selection")) else []
active_row = df.iloc[sel_r[0]] if sel_r else df.iloc[0]
selected_symbol = active_row["股票代號"]
p_buy, p_stop = float(active_row["建議買點"]), float(active_row["建議停損"])
col_right.subheader(f"[標的] {selected_symbol}（{strat_short}）")
hist = next((b["hist"] for b in bundles if b["symbol"] == selected_symbol), pd.DataFrame())
if not hist.empty:
    fig = go.Figure(data=[go.Candlestick(x=hist.index, open=hist["Open"], high=hist["High"], low=hist["Low"], close=hist["Close"], name="K線")])
    fig.add_hline(y=p_buy, line_dash="dash", line_color="red", annotation_text=f"買點 {p_buy}")
    fig.add_hline(y=p_stop, line_dash="dot", line_color="teal", annotation_text=f"停損 {p_stop}")
    fig.update_layout(xaxis_rangeslider_visible=False, height=480, template="plotly_white", margin=dict(l=10, r=10, t=30, b=10))
    col_right.plotly_chart(fig, use_container_width=True)
st.divider()
st.subheader(f"[AI] 量化分析師 | {selected_symbol}（{strat_short}）")
user_q = st.chat_input(f"詢問關於 {selected_symbol} 的策略與風險...")
if user_q and (gh_key or or_key):
    st.chat_message("user").markdown(user_q)
    host_ai = ("models.github" + ".ai") if gh_key else ("openrouter" + ".ai")
    base_ai = f"https://{host_ai}/inference" if gh_key else f"https://{host_ai}/api/v1"
    mdl_ai = "gpt-4o-mini" if gh_key else "openrouter/free"
    stream = OpenAI(api_key=gh_key or or_key, base_url=base_ai, timeout=12).chat.completions.create(
        model=mdl_ai, messages=[{"role": "system", "content": f"分析 {selected_symbol}，策略 {strat_short}，買點 {p_buy}，停損 {p_stop}。"}, {"role": "user", "content": user_q}], stream=True)
    st.chat_message("assistant").write_stream(c.delta.content for chunk in stream for c in chunk.choices if c.delta.content)

