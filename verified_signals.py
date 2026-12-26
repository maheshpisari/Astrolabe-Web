import streamlit as st
import pandas as pd
import swisseph as swe
from datetime import date, datetime, timedelta, time as dt_time

# ==============================================================================
# VERIFIED QUANTITATIVE ASTRO MODULE (TRACK A V3 + TRACK B STEP 4 SURVIVORS)
# Zero MySQL dependency — runs natively on Streamlit Cloud via Swiss Moshier
# ==============================================================================
RASHIS = [
    "Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
    "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"
]
NAKSHATRAS = [
    "Ashwini", "Bharani", "Krittika", "Rohini", "Mrigashira", "Ardra",
    "Punarvasu", "Pushya", "Ashlesha", "Magha", "Purva Phalguni", "Uttara Phalguni",
    "Hasta", "Chitra", "Swati", "Vishakha", "Anuradha", "Jyeshtha",
    "Mula", "Purva Ashadha", "Uttara Ashadha", "Shravana", "Dhanishta", "Shatabhisha",
    "Purva Bhadrapada", "Uttara Bhadrapada", "Revati"
]
NAK_LORDS = [
    "Ketu", "Venus", "Sun", "Moon", "Mars", "Rahu", "Jupiter", "Saturn", "Mercury"
] * 3

BEARISH_MOON_RASHIS = {2, 5, 9, 10}  # Gemini, Virgo, Capricorn, Aquarius


def _ang_diff(a: float, b: float) -> float:
    d = abs(a - b) % 360.0
    return min(d, 360.0 - d)


def _calc_sidereal_positions(jd_ut: float) -> dict:
    swe.set_sid_mode(swe.SIDM_LAHIRI)
    flags = swe.FLG_MOSEPH | swe.FLG_SIDEREAL
    ids = {
        "Sun": swe.SUN, "Moon": swe.MOON, "Mars": swe.MARS,
        "Jupiter": swe.JUPITER, "Saturn": swe.SATURN, "Rahu": swe.MEAN_NODE
    }
    pos = {}
    for name, pid in ids.items():
        lon = swe.calc_ut(jd_ut, pid, flags)[0][0] % 360.0
        pos[name] = {"lon": lon, "sign": int(lon // 30), "deg": lon % 30.0}
    ketu_lon = (pos["Rahu"]["lon"] + 180.0) % 360.0
    pos["Ketu"] = {"lon": ketu_lon, "sign": int(ketu_lon // 30), "deg": ketu_lon % 30.0}
    return pos


def _is_vishti_at_jd(jd_ut: float) -> bool:
    swe.set_sid_mode(swe.SIDM_LAHIRI)
    flags = swe.FLG_MOSEPH | swe.FLG_SIDEREAL
    m_lon = swe.calc_ut(jd_ut, swe.MOON, flags)[0][0] % 360.0
    s_lon = swe.calc_ut(jd_ut, swe.SUN, flags)[0][0] % 360.0
    diff_ms = (m_lon - s_lon) % 360.0
    k_half = int(diff_ms // 6.0)
    # Exact Vedic Vishti (Bhadra) occurs at k_half = 7, 14, 21, 28, 35, 42, 49, 56
    return (1 <= k_half <= 56) and (k_half % 7 == 0)


@st.cache_data(ttl=3600)
def compute_verified_day_profile(target_date: date) -> dict:
    """Computes Track A V3 Macro Risk & Track B Verified Intraday Rules for NSE (09:15 IST)."""
    jd_open = swe.julday(target_date.year, target_date.month, target_date.day, 3.75)  # 09:15 IST
    p = _calc_sidereal_positions(jd_open)

    sun_lon = p["Sun"]["lon"]
    moon_lon = p["Moon"]["lon"]
    moon_sign = p["Moon"]["sign"]
    nak_idx = int(moon_lon // (360.0 / 27.0))
    nak_name = NAKSHATRAS[nak_idx]
    nak_lord = NAK_LORDS[nak_idx]
    moon_pada = int((moon_lon % (360.0 / 27.0)) // (360.0 / 108.0)) + 1

    # --- TRACK A V3 MACRO SIGNALS (26-Year Audited) ---
    near_node = min(_ang_diff(sun_lon, p["Rahu"]["lon"]), _ang_diff(sun_lon, p["Ketu"]["lon"])) <= 16.5
    near_syzygy = (_ang_diff(moon_lon, sun_lon) <= 26.0) or (abs(_ang_diff(moon_lon, sun_lon) - 180.0) <= 26.0)
    is_eclipse = near_node and near_syzygy
    mars_jup_conj = _ang_diff(p["Mars"]["lon"], p["Jupiter"]["lon"]) <= 8.0
    mars_sat_conj = _ang_diff(p["Mars"]["lon"], p["Saturn"]["lon"]) <= 6.0
    is_panchak = (nak_name == "Dhanishta" and moon_pada >= 3) or (
        nak_name in {"Shatabhisha", "Purva Bhadrapada", "Uttara Bhadrapada", "Revati"}
    )
    aqua_panchak = is_panchak and (moon_sign in BEARISH_MOON_RASHIS)
    exalted_rohini = (moon_sign == 1 and nak_name == "Rohini")

    macro_risks = []
    macro_boosts = []
    if is_eclipse:
        macro_risks.append("Eclipse Corridor (High Volatility / CIT)")
    if mars_jup_conj:
        macro_risks.append("Mars-Jupiter Conjunction (<=8 deg Risk-Off)")
    if aqua_panchak:
        macro_risks.append("Aquarius Panchak (Bearish Drag)")
    if mars_sat_conj and not (is_eclipse or mars_jup_conj):
        macro_boosts.append("Mars-Saturn Conjunction (Historical Bullish Rebound)")
    if exalted_rohini and not (is_eclipse or mars_jup_conj):
        macro_boosts.append("Exalted Rohini Moon (Supportive Tailwind)")

    # --- TRACK B EXACT INTRADAY VISHTI WINDOW (09:30 - 14:15 IST in 5m steps) ---
    vishti_times = []
    cur_dt = datetime.combine(target_date, dt_time(9, 30))
    end_dt = datetime.combine(target_date, dt_time(14, 15))
    while cur_dt <= end_dt:
        utc_hr = (cur_dt.hour * 60 + cur_dt.minute - 330.0) / 60.0
        jd_bar = swe.julday(target_date.year, target_date.month, target_date.day, utc_hr)
        if _is_vishti_at_jd(jd_bar):
            vishti_times.append(cur_dt.strftime("%H:%M"))
        cur_dt += timedelta(minutes=5)

    vishti_window_str = f"{vishti_times[0]} - {vishti_times[-1]}" if vishti_times else "None"

    return {
        "date": target_date,
        "moon_rashi": RASHIS[moon_sign],
        "nak_open": nak_name,
        "nak_lord": nak_lord,
        "pada_open": moon_pada,
        "macro_risks": macro_risks,
        "macro_boosts": macro_boosts,
        "vishti_times": set(vishti_times),
        "vishti_window": vishti_window_str,
        "has_vishti": len(vishti_times) > 0,
        # Exact Step 4 Survivor Flags
        "is_purva_bhadra": (nak_name == "Purva Bhadrapada"),
        "is_sun_nak": (nak_lord == "Sun"),
        "is_saturn_nak": (nak_lord == "Saturn"),
        "is_pada_1": (moon_pada == 1),
    }


@st.cache_data(ttl=3600)
def build_30day_macro_calendar(start_date: date) -> pd.DataFrame:
    rows = []
    for i in range(30):
        d = start_date + timedelta(days=i)
        if d.weekday() >= 5:
            continue
        prof = compute_verified_day_profile(d)
        tags = []
        if prof["macro_risks"]:
            tags.append("RISK: " + ", ".join(x.split(" (")[0] for x in prof["macro_risks"]))
        if prof["macro_boosts"]:
            tags.append("BOOST: " + ", ".join(x.split(" (")[0] for x in prof["macro_boosts"]))
        intra = []
        if prof["is_purva_bhadra"]:
            intra.append("SHORT: Purva Bhadra (PF 2.42)")
        if prof["is_sun_nak"]:
            intra.append("LONG: Sun Nak (PF 1.48)")
        if prof["is_saturn_nak"]:
            intra.append("TREND ±0.4%: Saturn Nak")
        if prof["has_vishti"]:
            intra.append(f"SHORT <-0.4%: Vishti ({prof['vishti_window']})")
        if prof["is_pada_1"]:
            intra.append("LONG >+0.4%: Pada 1")

        rows.append({
            "Date": d.strftime("%Y-%m-%d (%a)"),
            "09:15 Nakshatra": f"{prof['nak_open']} P{prof['pada_open']} ({prof['nak_lord']})",
            "Macro Regime (Track A V3)": " | ".join(tags) if tags else "Neutral",
            "Armed Intraday Rules (Hold to 15:15)": " | ".join(intra) if intra else "No Armed Setup"
        })
    return pd.DataFrame(rows)


def render_verified_signal_panel(selected_date: date, selected_time: dt_time):
    """Drop-in Streamlit dashboard panel for Astrolabe-Web/app.py."""
    st.markdown("---")
    st.subheader("Verified Quantitative Astro-Signal Desk (Track A V3 + Track B EOD 15:15)")

    prof = compute_verified_day_profile(selected_date)

    # 1. TRACK A V3 MACRO RISK-AWARENESS BANNER
    if prof["macro_risks"]:
        st.error(
            "**Macro Risk-Off Alert (Track A V3 — 26-Yr Audited):** "
            + " | ".join(prof["macro_risks"])
            + " — Tighten stops / throttle swing sizing to 50% (watch 200 DMA)."
        )
    elif prof["macro_boosts"]:
        st.success(
            "**Macro Tailwind (Track A V3 — 26-Yr Audited):** "
            + " | ".join(prof["macro_boosts"])
        )
    else:
        st.info(
            f"**Macro Regime (Track A V3):** Neutral — Standard 200 DMA trend rules apply. "
            f"| **09:15 Open Moon:** {prof['moon_rashi']} · {prof['nak_open']} Pada {prof['pada_open']} (Lord: {prof['nak_lord']})"
        )

    # 2. PRE-MARKET ARMED RULES + LIVE CONFLUENCE CALCULATOR
    c_rules, c_live = st.columns([1.35, 1.0], gap="large")

    # Determine selected time rounded to 5m for live Vishti check
    sel_5m = f"{selected_time.hour:02d}:{(selected_time.minute // 5) * 5:02d}"
    vishti_now = sel_5m in prof["vishti_times"]

    with c_rules:
        st.markdown("**Today's Armed Intraday Rules (Entry `09:30–14:15` -> Exit `15:15` EOD)**")
        rule_rows = [
            {
                "Verified Rule": "1. Purva Bhadrapada (Standalone)",
                "Bias": "SHORT",
                "Condition": "Active from 09:30 (No price filter)",
                "10.5Y EOD PF": "2.42 (60.6% W)",
                "Status": "ARMED TODAY" if prof["is_purva_bhadra"] else "Inactive"
            },
            {
                "Verified Rule": "2. Sun Nakshatra Lord (Standalone)",
                "Bias": "LONG",
                "Condition": "Active from 09:30 (Krittika/U.Phal/U.Ash)",
                "10.5Y EOD PF": "1.48 (53.9% W)",
                "Status": "ARMED TODAY" if prof["is_sun_nak"] else "Inactive"
            },
            {
                "Verified Rule": "3. Vishti (Bhadra) + Weak Tape",
                "Bias": "SHORT",
                "Condition": f"Nifty < Open -0.4% during {prof['vishti_window']}",
                "10.5Y EOD PF": "1.44 (54.7% W)",
                "Status": ("LIVE NOW" if vishti_now else "ARMED WINDOW") if prof["has_vishti"] else "Inactive"
            },
            {
                "Verified Rule": "4. Saturn Nak Lord + Strong Tape",
                "Bias": "LONG",
                "Condition": "Nifty > Open +0.4% (Pushya/Anuradha/U.Bhadra)",
                "10.5Y EOD PF": "1.74 (55.3% W)",
                "Status": "ARMED TODAY" if prof["is_saturn_nak"] else "Inactive"
            },
            {
                "Verified Rule": "5. Saturn Nak Lord + Weak Tape",
                "Bias": "SHORT",
                "Condition": "Nifty < Open -0.4% (Trend Extension)",
                "10.5Y EOD PF": "1.26 (54.7% W)",
                "Status": "ARMED TODAY" if prof["is_saturn_nak"] else "Inactive"
            },
            {
                "Verified Rule": "6. Moon Pada 1 + Strong Tape",
                "Bias": "LONG",
                "Condition": "Nifty > Open +0.4% (Secondary filter)",
                "10.5Y EOD PF": "1.60 (55.9% W)",
                "Status": "ARMED TODAY" if prof["is_pada_1"] else "Inactive"
            },
        ]
        st.dataframe(pd.DataFrame(rule_rows), use_container_width=True, hide_index=True)

    with c_live:
        st.markdown("**Live Price-Confluence & Volatility Check**")
        in1, in2, in3 = st.columns(3)
        nifty_open = in1.number_input("Nifty 09:15 Open", min_value=1000.0, value=24500.0, step=10.0, key="vs_open")
        nifty_ltp  = in2.number_input("Current Nifty LTP", min_value=1000.0, value=24500.0, step=10.0, key="vs_ltp")
        atr_5m_pts = in3.number_input("5m ATR(14) Pts", min_value=1.0, value=28.0, step=1.0, key="vs_atr")

        ret_open_pct = ((nifty_ltp / nifty_open) - 1.0) * 100.0
        up_trig_lvl  = nifty_open * 1.004
        dn_trig_lvl  = nifty_open * 0.996
        atr_pct      = (atr_5m_pts / nifty_ltp) * 100.0

        m1, m2, m3 = st.columns(3)
        m1.metric("Move vs Open", f"{ret_open_pct:+.2f}%")
        m2.metric("+0.4% Long Lvl", f"{up_trig_lvl:,.1f}")
        m3.metric("-0.4% Short Lvl", f"{dn_trig_lvl:,.1f}")

        # Compute Exact Test 3 Combined Vote (1.38 Sharpe / 1.57 PF EOD Logic)
        vote = 0
        fired = []
        in_window = (dt_time(9, 30) <= selected_time <= dt_time(14, 15))

        if prof["is_purva_bhadra"]:
            vote -= 1
            fired.append("Purva Bhadrapada (-1)")
        if prof["is_sun_nak"]:
            vote += 1
            fired.append("Sun Nak Lord (+1)")
        if vishti_now and ret_open_pct < -0.40:
            vote -= 1
            fired.append("Vishti + DnOpen (-1)")
        if prof["is_saturn_nak"] and ret_open_pct > 0.40:
            vote += 1
            fired.append("Saturn Nak + UpOpen (+1)")
        if prof["is_saturn_nak"] and ret_open_pct < -0.40:
            vote -= 1
            fired.append("Saturn Nak + DnOpen (-1)")
        if prof["is_pada_1"] and ret_open_pct > 0.40:
            vote += 1
            fired.append("Pada 1 + UpOpen (+1)")

        if not in_window:
            st.warning(f"Selected time `{selected_time.strftime('%H:%M')}` is outside the verified `09:30–14:15` entry window (hold open trades to `15:15`).")
        elif vote > 0:
            st.success(f"**LIVE SIGNAL: LONG -> Hold to 15:15 EOD** (Vote: `+{vote}`)  \nFired: {', '.join(fired)}")
        elif vote < 0:
            st.error(f"**LIVE SIGNAL: SHORT -> Hold to 15:15 EOD** (Vote: `{vote}`)  \nFired: {', '.join(fired)}")
        elif fired:
            st.warning(f"**CONFLICT -> STAY FLAT** (Opposing signals cancelled: {', '.join(fired)})")
        else:
            st.info("**STATUS: WAIT / FLAT** — No verified trigger active at current LTP & time.")

        # Volatility Regime Meter (0.7467 OOS AUC — ATR dominates breakout lift)
        if atr_pct >= 0.16:
            vol_lbl = f"HIGH Expansion Regime (`5m ATR = {atr_pct:.2f}%`) — Favor breakouts / option buying"
        elif atr_pct >= 0.09:
            vol_lbl = f"NORMAL Volatility (`5m ATR = {atr_pct:.2f}%`) — Standard sizing"
        else:
            vol_lbl = f"LOW / Coiled Tape (`5m ATR = {atr_pct:.2f}%`) — Watch for range chop"
        st.caption(f"Intraday Volatility Meter: {vol_lbl}")

    # 3. EXPANDABLE 30-DAY FORWARD PLAYBOOK CALENDAR
    with st.expander("Upcoming 30-Day Verified Astro Playbook (Macro + Armed Intraday Rules)", expanded=False):
        st.dataframe(build_30day_macro_calendar(selected_date), use_container_width=True, hide_index=True)
