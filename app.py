import streamlit as st
import streamlit.components.v1 as components
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from io import BytesIO
from openai import OpenAI
from data_fetcher import (
    normalize_hk_symbol, get_major_indices,
    get_finnhub_news, load_raw_market_data
)
from watchlist_sync import (
    get_valid_users, sync_gist_watchlist,
    init_watchlist, update_watchlist, load_watchlist_data
)
from strategy import evaluate_strategy_dynamic

st.set_page_config(
    page_title="美股 & 港股 多策略量化與 ETF 交易終端機",
    layout="wide",
    initial_sidebar_state="expanded"
)
st.title("【PRO】美股 & 港股 多策略量化與 ETF 交易終端機（旗艦版）")

init_watchlist()
for k, v in [
    ("param_pivot_days", 15), ("param_contraction", 0.75),
    ("param_max_high_dist", 25), ("param_max_pos_pct", 12),
    ("param_max_stop_pct", 12), ("param_max_risk", 500),
    ("param_total_capital", 30000)
]:
    if k not in st.session_state:
        st.session_state[k] = v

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
if is_watch:
    with st.container():
        wl_c1, wl_c2 = st.columns([0.78, 0.22])
        manual_wl_in = wl_c1.text_input(
            "手動加入自選代號（支援美股與港股混合輸入，逗號分隔）",
            placeholder="例如: AAPL, MSFT, 700, 3416, 9988",
            key="manual_watch_input"
        )
        wl_c2.markdown("<div style='height: 28px;'></div>", unsafe_allow_html=True)
        if wl_c2.button("[+] 立即加入名單", type="primary", use_container_width=True, key="btn_manual_add"):
            raw_items = [x.strip() for x in manual_wl_in.split(",") if x.strip()]
            parsed_syms = []
            for item in raw_items:
                clean_s = item.upper()
                if clean_s.endswith(".HK") or clean_s.isdigit():
                    norm_hk = normalize_hk_symbol(clean_s)
                    if norm_hk:
                        parsed_syms.append(norm_hk)
                else:
                    parsed_syms.append(clean_s)
            if parsed_syms:
                update_watchlist(parsed_syms, add=True)
                st.session_state["table_nonce"] = st.session_state.get("table_nonce", 0) + 1
                st.rerun()
    wl_tuple = tuple(st.session_state.get("watchlist", []))
    if not wl_tuple:
        st.info("【提示】觀察名單目前為空。請在上方輸入股票代號加入，或至其他版面勾選加入。")
        st.stop()
    bundles, (us_reg, hk_reg), failed_list = load_watchlist_data(wl_tuple, fh_key)
    if not bundles:
        st.warning("【注意】觀察名單行情暫時無法取得，請確認代號是否正確，或點擊左側「【刷新】強制刷新最新行情」重試。")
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
    styled_df, use_container_width=True, hide_index=True, height=760,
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
    f'<div style="background-color:{card_bg}; border-left: 6px solid {card_color}; padding: 8px 14px; border-radius: 6px; margin-bottom: 8px; display: flex; justify-content: space-between; align-items: center;">'
    f'<span style="font-size: 20px; font-weight: bold; color: {card_color};">{rating_text}</span>'
    f'<span style="font-size: 13px; color: #333;">{active_row["型態訊號"]} | 最大回撤 {active_row.get("最大回撤(%)", 0)}%</span></div>',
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
        '<div class="tradingview-widget-container" style="height:450px;width:100%">'
        '<div id="tradingview_chart" style="height:450px;width:100%"></div>'
        f'<script type="text/javascript" src="{tv_js}"></script>'
        '<script type="text/javascript">new TradingView.widget({'
        f'"autosize":true,"symbol":"{selected_symbol}","interval":"D","timezone":"Asia/Hong_Kong",'
        '"theme":"dark","style":"1","locale":"zh_TW","enable_publishing":false,"allow_symbol_change":true,'
        '"studies":["MASimple@tv-basicstudies","RSI@tv-basicstudies"],"container_id":"tradingview_chart"'
        '});</script></div>'
    )
    with col_right:
        components.html(tv_html, height=460)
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
    fig.update_layout(xaxis_rangeslider_visible=False, height=450, template="plotly_white", showlegend=False, margin=dict(l=10, r=10, t=30, b=10))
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

