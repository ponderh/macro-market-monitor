"""
分析模块 - 计算剪刀差、各分项指标、判断市场状态

数据来源: fetch_data.py (全部真实数据)
剪刀差 = M2同比 - 社融同比
"""

import pandas as pd
import numpy as np
import os


DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")


def _load(name: str) -> pd.DataFrame:
    return pd.read_csv(os.path.join(DATA_DIR, name))


def _parse_month(s) -> str:
    """'2026年02月份' → '202602'"""
    return str(s).replace("年", "").replace("月份", "").replace("-", "").strip()


def _latest_month(df: pd.DataFrame) -> str:
    """返回数据中最新月份的字符串值（数据已按最新优先排序）"""
    return df.iloc[0]["月份"]


# ── M2 同比 ────────────────────────────────────────────

def compute_m2() -> pd.DataFrame:
    m2 = _load("m2_cache.csv")
    m2.columns = [c.strip() for c in m2.columns]

    month_col = next((c for c in m2.columns if "月份" in c), None)
    yoy_col = next((c for c in m2.columns if "M2" in c and "同比" in c), None)

    if not month_col or not yoy_col:
        raise ValueError(f"M2列未识别: {m2.columns.tolist()}")

    result = pd.DataFrame({
        "月份": [_parse_month(v) for v in m2[month_col]],
        "m2_yoy": pd.to_numeric(m2[yoy_col], errors="coerce"),
    }).dropna()
    # 升序排列（200801 → 202602），最新数据在最后
    result = result.sort_values("月份").reset_index(drop=True)
    return result


# ── 社融同比 ──────────────────────────────────────────

def compute_soc_fin() -> pd.DataFrame:
    """
    社融同比数据
    返回: 月份, soc_yoy(12个月累计同比), soc_stock, soc_increment, data_source
    """
    soc = _load("soc_fin_cache.csv")
    soc.columns = [c.strip() for c in soc.columns]

    data_source = "unknown"
    if "data_source" in soc.columns:
        first_valid = soc["data_source"].dropna()
        if len(first_valid) > 0:
            data_source = str(first_valid.iloc[0])

    if "月份" not in soc.columns:
        raise ValueError(f"社融列未识别: {soc.columns.tolist()}")

    result = pd.DataFrame({
        "月份": [_parse_month(v) for v in soc["月份"]],
        "soc_yoy": pd.to_numeric(soc.get("soc_yoy", soc.get("soc_yoy", float("nan"))), errors="coerce"),
        "data_source": data_source,
    })
    if "soc_stock" in soc.columns:
        result["soc_stock"] = pd.to_numeric(soc["soc_stock"], errors="coerce")
    if "soc_increment" in soc.columns:
        result["soc_increment"] = pd.to_numeric(soc["soc_increment"], errors="coerce")
    return result.dropna(subset=["soc_yoy"])


def compute_scissors() -> pd.DataFrame:
    """
    合并 M2 和社融，计算剪刀差
    注意: 社融数据通常比M2晚2个月，
    因此取两者共同最新月份进行配对
    """
    m2 = compute_m2()
    soc = compute_soc_fin()

    merged = pd.merge(m2, soc, on="月份", how="inner")
    merged["scissors_diff"] = merged["m2_yoy"] - merged["soc_yoy"]
    merged["月份_dt"] = pd.to_datetime(merged["月份"], format="%Y%m")
    # 按时间升序排列（2008→2026），最新数据在最后
    merged = merged.sort_values("月份_dt").reset_index(drop=True)
    return merged


# ── 沪深300 ───────────────────────────────────────────

def compute_hs300_monthly() -> pd.DataFrame:
    hs300 = _load("hs300_cache.csv")
    hs300["date"] = pd.to_datetime(hs300["date"])
    hs300["month"] = hs300["date"].dt.to_period("M").astype(str).str.replace("-", "")
    monthly = hs300.groupby("month").agg(close=("close", "last")).reset_index()
    monthly.columns = ["月份", "hs300_close"]
    monthly["月份_dt"] = pd.to_datetime(monthly["月份"], format="%Y%m")
    return monthly


def compute_hs300_latest() -> dict:
    hs300 = _load("hs300_cache.csv")
    hs300["date"] = pd.to_datetime(hs300["date"])
    hs300 = hs300.sort_values("date")
    latest = hs300.iloc[-1]
    ma20 = float(hs300["close"].rolling(20).mean().iloc[-1])
    close = float(latest["close"])
    return {
        "close": close,
        "ma20": ma20,
        "date": str(latest["date"].date()),
        "vs_ma20": "above" if close > ma20 else "below",
    }


# ── PMI ──────────────────────────────────────────────

def compute_pmi_latest() -> dict:
    try:
        pmi = _load("pmi_cache.csv")
        pmi.columns = [c.strip() for c in pmi.columns]
        month_col = next((c for c in pmi.columns if "月份" in c), None)
        pmi_col = next((c for c in pmi.columns if "制造业" in c and "指数" in c), None)
        if month_col and pmi_col:
            latest = pmi.iloc[0]
            return {"月份": str(latest[month_col]), "pmi": float(latest[pmi_col])}
    except Exception as e:
        print(f"[分析] PMI解析失败: {e}")
    return {}


# ── 新增信贷（代理指标） ─────────────────────────────

def compute_credit_proxy() -> pd.DataFrame:
    """新增信贷累计同比，作为信用环境代理指标"""
    credit = _load("new_credit_cache.csv")
    credit.columns = [c.strip() for c in credit.columns]
    month_col = next((c for c in credit.columns if "月份" in c), None)
    if not month_col:
        return pd.DataFrame()
    result = pd.DataFrame({
        "月份": [_parse_month(v) for v in credit[month_col]],
        "new_credit_yoy": pd.to_numeric(credit["累计-同比增长"], errors="coerce"),
    }).dropna()
    return result


# ── 综合指标计算 ────────────────────────────────────

def compute_latest_indicators() -> dict:
    indicators = {}

    # M2 最新（单独取，因为社融可能更旧）
    try:
        m2_df = compute_m2()
        latest_m2 = m2_df.iloc[-1]
        indicators["m2_yoy"] = float(latest_m2["m2_yoy"])
        indicators["月份_m2"] = str(latest_m2["月份"])
    except Exception as e:
        print(f"[分析] M2计算失败: {e}")

    # 社融最新（单独取）
    try:
        soc_df = compute_soc_fin()
        if not soc_df.empty:
            latest_soc = soc_df.iloc[-1]
            indicators["soc_yoy"] = float(latest_soc["soc_yoy"])
            indicators["月份_soc"] = str(latest_soc["月份"])
            indicators["soc_data_source"] = latest_soc.get("data_source", "unknown")
            if "soc_stock" in soc_df.columns:
                indicators["soc_stock"] = float(latest_soc["soc_stock"])
    except Exception as e:
        print(f"[分析] 社融计算失败: {e}")

    # 剪刀差（两者共同月份）
    try:
        sc = compute_scissors()
        if not sc.empty:
            latest = sc.iloc[-1]
            indicators["scissors_diff"] = float(latest["scissors_diff"])
            indicators["月份_剪刀差"] = str(latest["月份"])
    except Exception as e:
        print(f"[分析] 剪刀差计算失败: {e}")

    # 历史分位
    try:
        sc = compute_scissors()
        diff_series = sc["scissors_diff"].dropna()
        current = indicators.get("scissors_diff", diff_series.iloc[-1] if len(diff_series) > 0 else 0)
        pct = float((diff_series < current).mean()) * 100
        indicators["scissors_percentile"] = round(pct, 1)
        indicators["scissors_percentile_year"] = max(1, int(round((100 - pct) / 100 * 10)))
    except Exception as e:
        print(f"[分析] 分位计算失败: {e}")

    # 沪深300（最新月线）
    try:
        monthly = compute_hs300_monthly()
        indicators["hs300_close"] = float(monthly.iloc[-1]["hs300_close"])
        indicators["月份_沪深300"] = str(monthly.iloc[-1]["月份"])
    except Exception as e:
        print(f"[分析] 沪深300月度失败: {e}")

    try:
        hs = compute_hs300_latest()
        indicators["hs300_ma20"] = hs["ma20"]
        indicators["hs300_vs_ma20"] = hs["vs_ma20"]
        indicators["hs300_date"] = hs["date"]
    except Exception as e:
        print(f"[分析] 沪深300 MA20失败: {e}")

    # PMI
    try:
        indicators["pmi"] = compute_pmi_latest()
    except Exception as e:
        print(f"[分析] PMI失败: {e}")

    return indicators


# ── 市场状态判断 ────────────────────────────────────

def determine_market_state(indicators: dict) -> dict:
    m2_yoy = indicators.get("m2_yoy", 0)
    soc_yoy = indicators.get("soc_yoy", 0)
    scissors = indicators.get("scissors_diff", 0)
    scissors_pct = indicators.get("scissors_percentile", 50)
    vs_ma20 = indicators.get("hs300_vs_ma20", "unknown")

    narrowing = soc_yoy > m2_yoy  # 社融增速 > M2增速 = 收窄

    if narrowing:
        state = "流动性牛市" if vs_ma20 == "above" else "流动性牛市(确认中)"
        confidence = "high" if vs_ma20 == "above" else "medium"
    else:
        state = "流动性熊市(确认)" if vs_ma20 == "below" else "流动性熊市(预警)"
        confidence = "high" if vs_ma20 == "below" else "medium"

    warnings = []
    if scissors_pct >= 90:
        warnings.append("⚠️ 剪刀差 >90%分位：货币空转严重，警惕流动性陷阱")
    if scissors_pct <= 10:
        warnings.append("⚠️ 剪刀差 <10%分位：信用传导接近拐点")
    if not narrowing and vs_ma20 == "below" and scissors > 0:
        warnings.append("⚠️ 剪刀差扩大 + 沪深300低于MA20：熊市确认")

    summary = (
        f"M2同比 {m2_yoy:.1f}% / 社融同比 {soc_yoy:.1f}% / "
        f"剪刀差 {scissors:+.1f}个百分点 (历史{scissors_pct:.0f}分位, "
        f"{'收窄' if narrowing else '扩大'}) / "
        f"沪深300 {indicators.get('hs300_close', 0):.0f}点。"
    )

    return {
        "state": state,
        "confidence": confidence,
        "warnings": warnings,
        "scissors_trend": "收窄" if narrowing else "扩大",
        "summary": summary,
    }


# ── 历史回测 ────────────────────────────────────────

def compute_historical_backtest() -> pd.DataFrame:
    """
    剪刀差分位 vs 次月股市收益
    验证指标预测效力
    """
    try:
        sc = compute_scissors()
        hs300 = compute_hs300_monthly()
        df = pd.merge(
            sc[["月份", "scissors_diff", "m2_yoy", "soc_yoy", "月份_dt"]],
            hs300[["月份", "hs300_close", "月份_dt"]],
            on="月份", how="inner"
        ).sort_values("月份")
        df["next_return"] = df["hs300_close"].shift(-1) / df["hs300_close"] - 1
        df = df.dropna(subset=["scissors_diff", "next_return"])
        if len(df) < 20:
            return pd.DataFrame()
        df["quintile"] = pd.qcut(df["scissors_diff"], 5, labels=[1, 2, 3, 4, 5], duplicates="drop")
        stats = df.groupby("quintile")["next_return"].agg(avg_return="mean", n="count")
        return stats.reset_index()
    except Exception as e:
        print(f"[分析] 历史回测失败: {e}")
        return pd.DataFrame()
