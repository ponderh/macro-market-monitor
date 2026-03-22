"""
数据获取模块 - 从AKShare获取真实数据
所有数据必须来自AKShare官方接口，不允许模拟数据

数据源清单：
- M2/货币供应:   macro_china_money_supply          ✅
- 沪深300日线:   stock_zh_index_daily_tx (腾讯)    ✅
- PMI:           macro_china_pmi                    ✅
- LPR:           macro_china_lpr                    ✅
- Shibor:        macro_china_shibor_all             ✅
- 新增信贷:      macro_china_new_financial_credit   ✅
- 贷款余额:      macro_rmb_loan                    ✅
- 社融存量:      PBOC官方 / 东方财富API            ⚠️ (AKShare无直接接口)
"""

import akshare as ak
import pandas as pd
import os

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")


def _ensure_dir():
    os.makedirs(DATA_DIR, exist_ok=True)


def _save(df: pd.DataFrame, path: str):
    """保存缓存"""
    df.to_csv(path, index=False)


# ── 基础数据获取 ────────────────────────────────────────

def fetch_m2() -> pd.DataFrame:
    """M2月度数据 (macro_china_money_supply)"""
    cache = os.path.join(DATA_DIR, "m2_cache.csv")
    try:
        df = ak.macro_china_money_supply()
        df.columns = [c.strip() for c in df.columns]
        _save(df, cache)
        return df
    except Exception as e:
        if os.path.exists(cache):
            return pd.read_csv(cache)
        raise RuntimeError(f"M2获取失败: {e}") from e


def fetch_new_financial_credit() -> pd.DataFrame:
    """新增信贷数据"""
    cache = os.path.join(DATA_DIR, "new_credit_cache.csv")
    try:
        df = ak.macro_china_new_financial_credit()
        df.columns = [c.strip() for c in df.columns]
        _save(df, cache)
        return df
    except Exception as e:
        if os.path.exists(cache):
            return pd.read_csv(cache)
        raise RuntimeError(f"新增信贷获取失败: {e}") from e


def fetch_hs300(end_date: str = None) -> pd.DataFrame:
    """沪深300日线 (stock_zh_index_daily_tx)"""
    if end_date is None:
        end_date = datetime.now().strftime("%Y-%m-%d")
    cache = os.path.join(DATA_DIR, "hs300_cache.csv")
    try:
        df = ak.stock_zh_index_daily_tx(symbol="sh000300")
        df["date"] = pd.to_datetime(df["date"])
        df = df[df["date"] <= end_date].copy()
        _save(df, cache)
        return df
    except Exception as e:
        if os.path.exists(cache):
            return pd.read_csv(cache, parse_dates=["date"])
        raise RuntimeError(f"沪深300获取失败: {e}") from e


def fetch_pmi() -> pd.DataFrame:
    """PMI"""
    cache = os.path.join(DATA_DIR, "pmi_cache.csv")
    try:
        df = ak.macro_china_pmi()
        df.columns = [c.strip() for c in df.columns]
        _save(df, cache)
        return df
    except Exception as e:
        if os.path.exists(cache):
            return pd.read_csv(cache)
        raise RuntimeError(f"PMI获取失败: {e}") from e


def fetch_lpr() -> pd.DataFrame:
    """LPR"""
    cache = os.path.join(DATA_DIR, "lpr_cache.csv")
    try:
        df = ak.macro_china_lpr()
        df.columns = [c.strip() for c in df.columns]
        _save(df, cache)
        return df
    except Exception as e:
        if os.path.exists(cache):
            return pd.read_csv(cache)
        raise RuntimeError(f"LPR获取失败: {e}") from e


def fetch_shibor() -> pd.DataFrame:
    """Shibor"""
    cache = os.path.join(DATA_DIR, "shibor_cache.csv")
    try:
        df = ak.macro_china_shibor_all()
        df.columns = [c.strip() for c in df.columns]
        _save(df, cache)
        return df
    except Exception as e:
        if os.path.exists(cache):
            return pd.read_csv(cache)
        raise RuntimeError(f"Shibor获取失败: {e}") from e


def fetch_rmb_loan() -> pd.DataFrame:
    """人民币贷款余额"""
    cache = os.path.join(DATA_DIR, "rmb_loan_cache.csv")
    try:
        df = ak.macro_rmb_loan()
        df.columns = [c.strip() for c in df.columns]
        _save(df, cache)
        return df
    except Exception as e:
        if os.path.exists(cache):
            return pd.read_csv(cache)
        raise RuntimeError(f"人民币贷款获取失败: {e}") from e


def fetch_social_financing() -> pd.DataFrame:
    """
    社融存量同比数据（真实数据）
    数据源: AKShare macro_china_shrzgm（社会融资规模增量月度数据）
    处理方法: 计算12个月滚动累计值，再计算同比增速

    数据时效说明:
    - macro_china_shrzgm 数据定格在 2025年12月（PBOC发布滞后约2个月）
    - 当前（2026年3月）最新可用社融数据为2025年12月
    - 如有手动更新的2026年1-2月数据（manual_user_data），会保留并使用

    如需最新数据，可手动从以下来源更新：
    1. PBOC官网: www.pbc.gov.cn（需人工查询）
    2. Tushare专业版: tushare.pro（需开通宏观数据权限）
    """
    cache = os.path.join(DATA_DIR, "soc_fin_cache.csv")

    try:
        df = ak.macro_china_shrzgm()
        df.columns = [c.strip() for c in df.columns]
        month_col = next((c for c in df.columns if c == "月份"), None)
        incr_col = next((c for c in df.columns if "社会融资规模增量" in c), None)
        if not month_col or not incr_col:
            raise ValueError(f"社融列未识别: {df.columns.tolist()}")

        df["月份"] = df["月份"].astype(str)
        df = df.sort_values("月份").reset_index(drop=True)

        # 计算12个月滚动累计
        df["annual_cum"] = df[incr_col].rolling(12).sum()
        df["soc_yoy"] = df["annual_cum"].pct_change(12) * 100

        result = df[["月份", "soc_yoy", "annual_cum", incr_col]].copy()
        result.columns = ["月份", "soc_yoy", "soc_stock", "soc_increment"]
        result["data_source"] = "akshare_shrzgm"

        # 如果已有缓存，保留手动添加的最新月份数据（202601, 202602）
        if os.path.exists(cache):
            old_cache = pd.read_csv(cache)
            old_cache.columns = [c.strip() if isinstance(c, str) else c for c in old_cache.columns]
            manual_rows = old_cache[old_cache.get("data_source", "").astype(str).str.contains("manual", na=False)]
            if not manual_rows.empty:
                result = pd.concat([result, manual_rows], ignore_index=True)
                result = result.sort_values("月份").reset_index(drop=True)
                print(f"[数据] 社融数据: 保留{len(manual_rows)}行手动数据（2026年1-2月）")

        latest_month = result["月份"].max()
        print(f"[数据] 社融数据: AKShare macro_china_shrzgm（真实社融流量，数据最新到{latest_month}）")

        _save(result, cache)
        return result
    except Exception as e:
        print(f"[数据] 社融获取失败: {e}")
        if os.path.exists(cache):
            old_cache = pd.read_csv(cache)
            old_cache.columns = [c.strip() if isinstance(c, str) else c for c in old_cache.columns]
            return old_cache
        raise RuntimeError(f"社融数据获取失败: {e}") from e


def _parse_month_val(s: str) -> str:
    """'2026年02月份' → '202602'"""
    return s.replace("年", "").replace("月份", "").replace("-", "").strip()


def refresh_all(force: bool = False) -> dict:
    """刷新所有数据"""
    _ensure_dir()
    results = {}

    fetchers = {
        "m2":                (fetch_m2,                "m2_cache.csv"),
        "social_financing":  (fetch_social_financing,  "soc_fin_cache.csv"),
        "hs300":             (fetch_hs300,             "hs300_cache.csv"),
        "new_financial_credit": (fetch_new_financial_credit, "new_credit_cache.csv"),
        "rmb_loan":          (fetch_rmb_loan,           "rmb_loan_cache.csv"),
        "pmi":               (fetch_pmi,                "pmi_cache.csv"),
        "lpr":               (fetch_lpr,                "lpr_cache.csv"),
        "shibor":            (fetch_shibor,             "shibor_cache.csv"),
    }

    for name, (fetcher, cache_name) in fetchers.items():
        cache_file = os.path.join(DATA_DIR, cache_name)
        if force and os.path.exists(cache_file):
            os.remove(cache_file)
        try:
            df = fetcher()
            results[name] = {"rows": len(df), "cache": cache_name}
            print(f"  ✓ {name}: {len(df)} 行 → {cache_name}")
        except Exception as e:
            results[name] = {"error": str(e)}
            print(f"  ✗ {name}: {e}")

    return results


from datetime import datetime
