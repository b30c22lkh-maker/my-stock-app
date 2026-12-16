import streamlit as st
import yfinance as yf
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
from config import DEFAULT_WATCHLIST, US_ETF_CANDIDATES, HK_ETF_CANDIDATES
from data_fetcher import _HTTP_SESSION, get_market_regime, enrich_single_stock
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
        st.sidebar.warning("【提示】未設定 WATCHLIST_GIST_ID 或 GITHUB_API_KEY，目前僅本機暫存")
        return None
    gh_sub = "api"
    gh_dom = "github.com"
    url = "https" + "://" + gh_sub + "." + gh_dom + "/gists/" + gist_id
    headers = {"Authorization": f"token {token}", "Accept": "application/vnd.github.v3+json"}
    try:
        r = _HTTP_SESSION.get(url, headers=headers, timeout=6)
        if r.status_code != 200:
            st.sidebar.error(f"【雲端錯誤】讀取 Gist 失敗 (HTTP {r.status_code})")
            return None
        files = r.json().get("files", {})
        target_file = "watchlist.json" if "watchlist.json" in files else next(iter(files.keys()), "watchlist.json")
        content_str = files.get(target_file, {}).get("content", "{}")
        db = json.loads(content_str) if content_str.strip() else {}
        if not isinstance(db, dict):
            db = {}
        if action == "load":
            if user in db and isinstance(db[user], list):
                return db[user]
            cur_local = st.session_state.get("watchlist", list(DEFAULT_WATCHLIST))
            db[user] = cur_local
            payload = {"files": {target_file: {"content": json.dumps(db, ensure_ascii=False, indent=2)}}}
            _HTTP_SESSION.patch(url, headers=headers, json=payload, timeout=6)
            return cur_local
        elif action == "save" and new_list is not None:
            db[user] = new_list
            payload = {"files": {target_file: {"content": json.dumps(db, ensure_ascii=False, indent=2)}}}
            pr = _HTTP_SESSION.patch(url, headers=headers, json=payload, timeout=6)
            if pr.status_code != 200:
                st.sidebar.error(f"【雲端錯誤】寫入 Gist 失敗 (HTTP {pr.status_code})，請確認 Token 含 gist 權限")
                return None
            return new_list
    except Exception as e:
        st.sidebar.error(f"【雲端錯誤】Gist 連線異常：{e}")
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
    def _fetch_and_enrich(sym):
        try:
            df_sym = yf.Ticker(sym).history(period="1y", auto_adjust=True)
            if df_sym is None or df_sym.empty or "Close" not in df_sym.columns:
                return None
            df_sym = df_sym.dropna(subset=["Close"])
            if len(df_sym) < 150:
                return None
            s_hk = sym.endswith(".HK")
            s_etf = (sym in US_ETF_CANDIDATES) or (sym in HK_ETF_CANDIDATES)
            if not s_etf:
                try:
                    q_type = str(yf.Ticker(sym).fast_info.get("quoteType", "")).upper()
                    if q_type == "ETF":
                        s_etf = True
                except Exception:
                    pass
            res = enrich_single_stock(sym, df_sym, s_hk, s_etf, fh_key)
            if res is not None:
                res["item_is_hk"] = s_hk
                res["item_is_etf"] = s_etf
            return res
        except Exception:
            return None
    bundles = []
    with st.spinner(f"正在同步【觀察名單】共 {len(symbols)} 檔跨市場標的..."):
        with ThreadPoolExecutor(max_workers=8) as executor:
            futures = {executor.submit(_fetch_and_enrich, s): s for s in symbols}
            for future in as_completed(futures):
                sym = futures[future]
                try:
                    r = future.result()
                    if r is not None:
                        bundles.append(r)
                    else:
                        failed_symbols.append(sym)
                except Exception:
                    failed_symbols.append(sym)
    return bundles, (us_regime, hk_regime), failed_symbols


