import pandas as pd
from data_fetcher import safe_float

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
