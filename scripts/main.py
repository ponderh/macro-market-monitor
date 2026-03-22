#!/usr/bin/env python3
"""
宏观市场监测 - 主入口
数据来源: AKShare（全部真实数据，不使用模拟数据）
"""

import sys, os

sys.path.insert(0, os.path.dirname(__file__))

from fetch_data import refresh_all
from analyze import (
    compute_scissors,
    compute_hs300_monthly,
    compute_hs300_latest,
    compute_latest_indicators,
    determine_market_state,
    compute_historical_backtest,
)
from visualize import generate_all_charts

from datetime import datetime


def main():
    print("=" * 60)
    print(f"宏观市场监测  |  运行时间: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print("=" * 60)

    # Step 1: 数据获取
    print("\n[Step 1] 获取数据...")
    results = refresh_all()
    ok_count = sum(1 for r in results.values() if "error" not in r)
    print(f"  成功 {ok_count}/{len(results)} 个数据源")
    for name, info in results.items():
        if "error" in info:
            print(f"  ! {name}: {info['error']}")
    print()

    # Step 2: 计算指标
    print("[Step 2] 计算指标...")
    try:
        indicators = compute_latest_indicators()
    except Exception as e:
        print(f"  ! 指标计算失败: {e}")
        indicators = {}

    # Step 3: 判断状态
    print("[Step 3] 判断市场状态...")
    try:
        market_state = determine_market_state(indicators)
    except Exception as e:
        print(f"  ! 状态判断失败: {e}")
        market_state = {
            "state": "未知", "confidence": "unknown",
            "warnings": [], "summary": "", "scissors_trend": "unknown"
        }

    # Step 4: 生成图表
    print("[Step 4] 生成图表...")
    try:
        charts = generate_all_charts(indicators, market_state)
        print(f"  成功生成 {len(charts)} 张图表")
    except Exception as e:
        print(f"  ! 图表生成失败: {e}")
        charts = {}

    # Step 5: 输出报告
    print("\n" + "=" * 60)
    print("📊 宏观市场监测报告")
    print("=" * 60)
    _print_report(indicators, market_state, charts)

    # Step 6: 飞书通知
    _notify_feishu(indicators, market_state, charts)

    return indicators, market_state, charts


def _print_report(indicators: dict, market_state: dict, charts: dict):
    """打印文字报告"""

    print(f"\n🔍 当前市场状态：【{market_state.get('state', '未知')}】")
    print(f"   信号强度: {market_state.get('confidence', 'unknown')}")
    print(f"   剪刀差趋势: {market_state.get('scissors_trend', 'unknown')}")

    # 数据来源说明
    soc_src = indicators.get("soc_data_source", "unknown")
    if soc_src == "akshare_shrzgm":
        print("   ✓ 社融数据: AKShare macro_china_shrzgm（真实社融流量，12个月累计同比）")
    elif "manual" in soc_src:
        print("   ⚠️ 社融数据含手动更新内容")
    m2_month = indicators.get("月份_m2", "")
    soc_month = indicators.get("月份_soc", "")
    if m2_month and soc_month and m2_month != soc_month:
        print(f"   ⚠️ 数据时滞: M2({m2_month}) vs 社融({soc_month})")
    print()

    # 核心指标
    print("━━━ 核心指标 ━━━")
    m2_yoy = indicators.get("m2_yoy", 0)
    soc_yoy = indicators.get("soc_yoy", 0)
    sc_diff = indicators.get("scissors_diff", 0)
    sc_pct = indicators.get("scissors_percentile", 0)

    def fmt(v): return f"{v:.1f}%" if isinstance(v, float) else str(v)
    def fmtpd(v): return f"{v:+.1f} 百分点" if isinstance(v, float) else str(v)

    print(f"  M2同比增速:      {fmt(m2_yoy)} （{indicators.get('月份_m2', 'N/A')}）")
    print(f"  社融同比增速:    {fmt(soc_yoy)} （{indicators.get('月份_soc', 'N/A')}）")
    print(f"  剪刀差:          {fmtpd(sc_diff)}")
    print(f"  剪刀差历史分位:  {fmt(sc_pct)} (近{indicators.get('scissors_percentile_year', 10)}年)")
    print(f"  剪刀差数据月份:  {indicators.get('月份_剪刀差', 'N/A')}")
    print()

    print("━━━ 沪深300 ━━━")
    print(f"  最新收盘:        {indicators.get('hs300_close', 'N/A'):.2f}")
    print(f"  20日均线:        {indicators.get('hs300_ma20', 'N/A'):.2f}")
    vs_ma20 = indicators.get("hs300_vs_ma20", "unknown")
    arrow = "↑ 高于" if vs_ma20 == "above" else "↓ 低于" if vs_ma20 == "below" else "? 未知"
    print(f"  与MA20关系:      {arrow}")
    print(f"  最新日期:        {indicators.get('hs300_date', 'N/A')}")
    print()

    # PMI
    pmi = indicators.get("pmi", {})
    if pmi:
        print("━━━ PMI ━━━")
        pmi_val = pmi.get("pmi", "N/A")
        if isinstance(pmi_val, float):
            status = "扩张区间" if pmi_val >= 50 else "收缩区间"
            print(f"  制造业PMI:      {pmi_val:.1f} ({status})")
        else:
            print(f"  制造业PMI:      {pmi_val}")
        print()

    # 极值预警
    warnings = market_state.get("warnings", [])
    if warnings:
        print("━━━ ⚠️ 预警 ━━━")
        for w in warnings:
            print(f"  {w}")
        print()

    # 历史回测
    try:
        stats = compute_historical_backtest()
        if stats.empty:
            print("━━━ 历史回测 ━━━")
            print("  (数据不足，无法计算)")
        else:
            print("━━━ 历史回测（剪刀差分位 vs 次月收益） ━━━")
            for _, row in stats.iterrows():
                ret = float(row["avg_return"])
                sign = "+" if ret > 0 else ""
                n_val = int(row["n"]) if "n" in row else int(row.get("样本数", 0))
                print(f"  第{int(row['quintile'])}分位: "
                      f"次月平均收益 {sign}{ret*100:.2f}%, 样本{n_val}个月")
        print()
    except Exception as e:
        print(f"  (历史回测异常: {e})")
        print()

    # 图表
    if charts:
        print("━━━ 图表 ━━━")
        for name, path in charts.items():
            print(f"  {name}: {path}")
        print()


def _notify_feishu(indicators: dict, market_state: dict, charts: dict = None):
    """发送飞书：优先发PDF报告，附带宏观总览图预览"""
    # 发PDF报告
    try:
        from feishu_writer import send_file
        pdf_path = charts.get("PDF报告") if charts else None
        if not pdf_path or not os.path.exists(pdf_path):
            # 找不到PDF
            print(f"\n[跳过] PDF不存在")
        else:
            pdf_name = os.path.basename(pdf_path)
            r = send_file(pdf_path, file_name=pdf_name)
            if r.get("code") == 0:
                print("\n✓ 飞书PDF报告已发送")
            else:
                print(f"\n✗ 飞书PDF失败: {r.get('msg')}")
    except Exception as pdf_err:
        print(f"\n✗ 飞书PDF失败: {pdf_err}")

    # 发宏观总览图预览
    try:
        from feishu_writer import send_image
        img_path = charts.get("宏观总览") or os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "..", "output", "macro_overview.png"
        )
        if os.path.exists(img_path):
            r2 = send_image(img_path)
            if r2.get("code") == 0:
                print("✓ 飞书宏观总览图已发送")
            else:
                print(f"✗ 飞书图片失败: {r2.get('msg')}")
    except Exception as img_err:
        print(f"✗ 飞书图片失败: {img_err}")

    except Exception as e:
        print(f"\n✗ 飞书通知失败: {e}")


if __name__ == "__main__":
    main()
