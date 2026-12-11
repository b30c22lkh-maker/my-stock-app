import streamlit as st
import yfinance as yf
from yfinance import EquityQuery
import pandas as pd
import numpy as np
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta
import requests
import time
from functools import wraps
from config import (
    US_CORE_CANDIDATES, HK_CORE_CANDIDATES,
    US_ETF_CANDIDATES, HK_ETF_CANDIDATES,
    HK_LOT_MAP, ETF_PRESET_TAGS
)

_HTTP_SESSION = requests.Session()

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
        items = [("恒生指數", "^HSI"), ("恒生科技(換算)", "3033.HK"), ("國企指數", "^HSCE"),
                 ("上證綜指", "000001.SS"), ("滬深300", "000300.SS")]
    else:
        items = [("標普500", "^GSPC"), ("納斯達克100", "^NDX"), ("道瓊工業", "^DJI"),
                 ("羅素2000", "^RUT"), ("費城半導體", "^SOX")]
    syms = [s for _, s in items]
    res = []
    try:
        df_all = yf.download(syms, period="5d", group_by="ticker", threads=True, progress=False, auto_adjust=True)
        for name, sym in items:
            try:
                sub = df_all[sym]["Close"].dropna()
                mult = 1000 if sym == "3033.HK" else 1
                curr = safe_float(sub.iloc[-1]) * mult
                prev = safe_float(sub.iloc[-2]) * mult if len(sub) >= 2 else curr
                diff = curr - prev
                pct = (diff / prev * 100) if prev else 0.0
                res.append((name, f"{curr:,.0f}", f"{diff:+.0f} ({pct:+.2f}%)"))
            except Exception:
                res.append((name, "更新中", "0 (0.00%)"))
        return res
    except Exception:
        return [(name, "更新中", "0 (0.00%)") for name, _ in items]

@st.cache_data(ttl=3600, show_spinner=False)
@retry(times=2)
def get_finnhub_consensus(symbol: str, fh_key: str):
    if not fh_key or ".HK" in symbol:
        return "", 0.0
    try:
        fh_sub = "finnhub"
        fh_dom = "io"
        base = "https" + "://" + fh_sub + "." + fh_dom + "/api/v1"
        r1 = _HTTP_SESSION.get(f"{base}/stock/recommendation?symbol={symbol}&token={fh_key}", timeout=4).json()
        r2 = _HTTP_SESSION.get(f"{base}/stock/price-target?symbol={symbol}&token={fh_key}", timeout=4).json()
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
        data = _HTTP_SESSION.get(f"{base}/company-news?symbol={symbol}&from={week_ago}&to={today}&token={fh_key}", timeout=5).json()
        return data[:3] if isinstance(data, list) else []
    except Exception:
        return []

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
@st.cache_data(ttl=3600, show_spinner=False)
def fetch_symbol_fundamentals(symbol: str, price: float, is_hk: bool, is_etf: bool, fh_key: str):
    ticker = yf.Ticker(symbol)
    mcap = 5_000_000_000
    try:
        mcap = safe_float(ticker.fast_info.get("marketCap"), 5_000_000_000)
    except Exception:
        pass
    if not is_etf and not is_hk and mcap < 1_000_000_000:
        return None
    lot_size = HK_LOT_MAP.get(symbol, 100) if is_hk else 1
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
        return {"mcap": mcap, "lot_size": lot_size, "exp_ratio": exp_ratio, "div_yield": div_yield, "risk_note": risk_note}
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
    if not rec_str:
        rec_map = {"strong_buy": "【強買】", "buy": "【買入】", "hold": "【持有】", "underperform": "【減持】", "sell": "【賣出】"}
        rec_str = rec_map.get(str(info.get("recommendationKey", "")).lower(), "暫無評級")
    return {"mcap": mcap, "lot_size": lot_size, "roe_val": roe_val, "pe_val": pe_val, "de_val": de_val, "rec_str": rec_str, "target_p": round(target_p, 2)}

def enrich_single_stock(symbol: str, hist: pd.DataFrame, is_hk: bool, is_etf: bool, fh_key: str):
    if hist is None or len(hist) < 150:
        return None
    price = safe_float(hist["Close"].iloc[-1])
    if price <= 0 or (not is_etf and ((not is_hk and price < 15) or (is_hk and price < 1.0))):
        return None
    meta = fetch_symbol_fundamentals(symbol, round(price, 2), is_hk, is_etf, fh_key)
    if meta is None:
        return None
    max_dd = calc_max_drawdown(hist["Close"])
    res = {"symbol": symbol, "price": price, "hist": hist, "max_dd": max_dd, **meta}
    if not is_etf:
        tp = res.get("target_p", 0.0)
        res["upside_pct"] = round(((tp - price) / price) * 100, 1) if tp > 0 else 0.0
    return res

@st.cache_data(ttl=300, show_spinner=False)
def load_raw_market_data(is_hk: bool, is_etf: bool, extra_tickers: tuple, fh_key: str):
    regime = get_market_regime(is_hk)
    all_symbols = get_expanded_candidates(is_hk, is_etf, list(extra_tickers))
    mkt_name = ("港股 ETF 精選" if is_hk else "美股寬基/板塊/高息 ETF") if is_etf else ("港股通與恒指成分" if is_hk else "全美高成長黑馬 + 領頭羊 + 核心池")
    failed_symbols = []
    with st.spinner(f"正在多源同步【{mkt_name}】共 {len(all_symbols)} 檔..."):
        try:
            raw_data = yf.download(all_symbols, period="1y", group_by="ticker", threads=True, progress=False, auto_adjust=True)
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
    bundles = []
    with ThreadPoolExecutor(max_workers=12) as executor:
        futures = {executor.submit(enrich_single_stock, s, valid_hists.get(s), is_hk, is_etf, fh_key): s for s in valid_hists}
        for future in as_completed(futures):
            try:
                r = future.result()
                if r is not None:
                    bundles.append(r)
                else:
                    failed_symbols.append(futures[future])
            except Exception:
                failed_symbols.append(futures[future])
    return bundles, regime, failed_symbols
