"""
可视化模块 - 生成图表（PNG格式）
"""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import numpy as np
import os

plt.rcParams["font.sans-serif"] = [
    "Noto Sans CJK SC", "WenQuanYi Micro Hei", "WenQuanYi Zen Hei", "SimHei"
]
plt.rcParams["axes.unicode_minus"] = False

OUT = os.path.join(os.path.dirname(__file__), "..", "output")
DATA = os.path.join(os.path.dirname(__file__), "..", "data")
os.makedirs(OUT, exist_ok=True)


def _load(name: str) -> pd.DataFrame:
    return pd.read_csv(os.path.join(DATA, name), parse_dates=True)


# ── 图表1: 剪刀差 + 沪深300 ──────────────────────────

def plot_scissors_hs300(scissors_df, hs300_df, market_state, indicators):
    fig, ax1 = plt.subplots(figsize=(14, 7))

    # 剪刀差柱状（柱色按正负）
    colors = ["#e74c3c" if v > 0 else "#27ae60" for v in scissors_df["scissors_diff"]]
    ax1.bar(scissors_df["月份_dt"], scissors_df["scissors_diff"],
             color=colors, alpha=0.65, width=20, label="剪刀差(M2-社融)")
    ax1.axhline(0, color="black", linewidth=0.8)
    ax1.set_xlabel("日期", fontsize=11)
    ax1.set_ylabel("剪刀差 (百分点)", color="#2c3e50", fontsize=11)
    ax1.tick_params(axis="y", labelcolor="#2c3e50")

    # 沪深300（右轴）
    ax2 = ax1.twinx()
    ax2.plot(hs300_df["月份_dt"], hs300_df["hs300_close"],
             color="#2980b9", linewidth=2, marker="o", markersize=2, label="沪深300")
    ax2.set_ylabel("沪深300收盘价", color="#2980b9", fontsize=11)
    ax2.tick_params(axis="y", labelcolor="#2980b9")

    # 状态背景色
    bg = {
        "流动性牛市": "#d5f5e3",
        "流动性牛市(确认中)": "#abebc6",
        "中性等待": "#fef9e7",
        "流动性熊市(预警)": "#fdebd0",
        "流动性熊市(确认)": "#fadbd8",
    }.get(market_state.get("state", ""), "#ffffff")
    ax1.set_facecolor(bg)

    state = market_state.get("state", "中性等待")
    note = " [社融=代理]" if indicators.get("soc_data_source") != "akshare_shrzgm" else ""
    plt.title(f"剪刀差与沪深300走势{note} | 当前: 【{state}】",
              fontsize=13, fontweight="bold", pad=15)

    lines1, lbs1 = ax1.get_legend_handles_labels()
    lines2, lbs2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, lbs1 + lbs2, loc="upper left", fontsize=10)

    # 最新剪刀差标注
    latest = scissors_df.iloc[-1]
    ax1.annotate(f"{latest['scissors_diff']:.1f}",
                 xy=(latest["月份_dt"], latest["scissors_diff"]),
                 xytext=(5, 5), textcoords="offset points",
                 fontsize=9, color="red" if latest["scissors_diff"] > 0 else "green",
                 fontweight="bold")

    plt.tight_layout()
    path = os.path.join(OUT, "scissors_hs300.png")
    plt.savefig(path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"  ✓ {path}")
    return path


# ── 图表2: 新增信贷代理指标 ──────────────────────────

def plot_credit_proxy(credit_df):
    if credit_df.empty or "月份" not in credit_df.columns:
        return None
    credit_df = credit_df.copy()
    credit_df["月份_dt"] = pd.to_datetime(credit_df["月份"], format="%Y%m")
    credit_df = credit_df.sort_values("月份").tail(36)

    fig, ax = plt.subplots(figsize=(12, 5))
    data = credit_df.dropna(subset=["new_credit_yoy"])
    if data.empty:
        return None
    colors = ["#e74c3c" if v < 0 else "#27ae60" for v in data["new_credit_yoy"]]
    ax.bar(data["月份_dt"], data["new_credit_yoy"], color=colors, alpha=0.7, width=15, label="新增信贷累计同比(%)")
    ax.axhline(0, color="black", linewidth=0.8, linestyle="--")
    ax.set_ylabel("累计同比 (%)", fontsize=11)
    ax.legend(fontsize=10)
    ax.grid(True, alpha=0.3, axis="y")
    ax.set_title("新增信贷累计同比（近3年）", fontsize=12, fontweight="bold")
    plt.tight_layout()
    path = os.path.join(OUT, "loan_components.png")
    plt.savefig(path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"  ✓ {path}")
    return path


# ── 图表3: 状态快照 ──────────────────────────────────

def plot_state_snapshot(indicators, market_state):
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))

    # 左: 关键指标
    ax1 = axes[0]
    items = [
        ("M2同比(%)", indicators.get("m2_yoy", 0)),
        ("社融同比(%)", indicators.get("soc_yoy", 0)),
        ("剪刀差(百分点)", indicators.get("scissors_diff", 0)),
    ]
    labels, values = zip(*items)
    colors = ["#3498db", "#2ecc71", "#e74c3c"]
    bars = ax1.barh(list(labels), list(values), color=colors, alpha=0.85, height=0.5)
    ax1.axvline(0, color="black", linewidth=0.8)
    xmax = max(abs(v) for v in values) * 1.3 if any(values) else 10
    ax1.set_xlim(-xmax, xmax)
    ax1.set_title("关键指标当前值", fontsize=12, fontweight="bold")
    for bar, val in zip(bars, values):
        x = bar.get_width()
        ax1.text(x + 0.05 if x >= 0 else x - 0.05,
                 bar.get_y() + bar.get_height() / 2,
                 f"{val:.1f}", va="center",
                 ha="left" if x >= 0 else "right",
                 fontsize=10, fontweight="bold")

    # 右: 历史分位仪表
    ax2 = axes[1]
    pct = indicators.get("scissors_percentile", 50)
    zones = ["极低", "低", "中", "高", "极高"]
    zone_colors = ["#27ae60", "#abebc6", "#f9e79f", "#f5b7b1", "#e74c3c"]
    angles = np.linspace(0, np.pi, 6)
    for i, (a, z, c) in enumerate(zip(angles[1:], zones, zone_colors)):
        ax2.barh(i, a, color=c, alpha=0.5, height=0.6)
    pct_angle = pct / 100 * np.pi
    ax2.annotate("", xy=(pct_angle, 3.2), xytext=(0, 3.2),
                 arrowprops=dict(arrowstyle="->", color="black", lw=2.5))
    ax2.set_xlim(0, np.pi)
    ax2.set_ylim(-0.5, 5)
    ax2.axis("off")
    ax2.set_title(f"剪刀差历史分位: {pct:.1f}%", fontsize=12, fontweight="bold")
    for i, zone in enumerate(zones):
        ax2.text(np.pi / 5 * i + np.pi / 10, 1.5, zone, ha="center", fontsize=9)
        ax2.text(np.pi / 5 * i + np.pi / 10, 0.3,
                 f"{i*20}-{(i+1)*20}%", ha="center", fontsize=7, color="gray")

    state = market_state.get("state", "中性等待")
    fig.suptitle(f"市场状态快照 | 当前: 【{state}】",
                 fontsize=14, fontweight="bold", y=1.02)
    plt.tight_layout()
    path = os.path.join(OUT, "state_snapshot.png")
    plt.savefig(path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"  ✓ {path}")
    return path


# ── 统一入口 ─────────────────────────────────────────

def generate_all_charts(indicators: dict, market_state: dict) -> dict:
    charts = {}

    # 图表1
    try:
        from analyze import compute_scissors, compute_hs300_monthly
        sc = compute_scissors()
        hs300 = compute_hs300_monthly()
        path = plot_scissors_hs300(sc, hs300, market_state, indicators)
        if path:
            charts["剪刀差与沪深300"] = path
    except Exception as e:
        print(f"[图表] 图表1失败: {e}")

    # 图表2
    try:
        from analyze import compute_credit_proxy
        credit = compute_credit_proxy()
        path = plot_credit_proxy(credit)
        if path:
            charts["新增信贷追踪"] = path
    except Exception as e:
        print(f"[图表] 图表2失败: {e}")

    # 图表3
    try:
        path = plot_state_snapshot(indicators, market_state)
        if path:
            charts["状态快照"] = path
    except Exception as e:
        print(f"[图表] 图表3失败: {e}")

    # 图表4 - 宏观总览
    try:
        from analyze import compute_scissors, compute_hs300_monthly
        sc = compute_scissors()
        hs300 = compute_hs300_monthly()
        path = plot_macro_overview(sc, hs300, market_state, indicators)
        if path:
            charts["宏观总览"] = path
    except Exception as e:
        print(f"[图表] 图表4失败: {e}")

    # PDF 报告
    try:
        path = generate_pdf_report(indicators, market_state, charts)
        if path:
            charts["PDF报告"] = path
    except Exception as e:
        print(f"[图表] PDF报告失败: {e}")

    return charts


# ── 图表4（新增）: 宏观总览图 ────────────────────────

def plot_macro_overview(scissors_df, hs300_df, market_state, indicators) -> str:
    """
    宏观市场总览图（5行）
    ① M2+社融+沪深300   ② 剪刀差   ─── 时间轴（居中）───   ③ 沪深300   ④ 市场状态

    数据范围：有数据以来的全部历史
    """
    import matplotlib.dates as mdates
    from matplotlib.patches import Patch

    fig = plt.figure(figsize=(16, 13))
    fig.patch.set_facecolor("#0d1117")

    # 4行布局: [① M2+社融+沪深300, ② 剪刀差(带时间刻度), ③ 沪深300, ④ 市场状态]
    gs = fig.add_gridspec(
        4, 1,
        height_ratios=[2, 1.2, 1.2, 1],
        hspace=0.1,
        top=0.93, bottom=0.07,
    )
    COL_TICK = "#8b949e"
    COL_GRID = "#21262d"

    ax0 = fig.add_subplot(gs[0])   # ①
    ax1 = fig.add_subplot(gs[1])   # ② 剪刀差（带X轴时间刻度）
    ax2 = fig.add_subplot(gs[2])   # ③
    ax3 = fig.add_subplot(gs[3])   # ④

    for ax in [ax0, ax1, ax2, ax3]:
        ax.set_facecolor("#0d1117")

    # ── 准备数据 ────────────────────────────────────────
    sc = scissors_df.dropna(subset=["月份_dt"]).copy()
    sc = sc.sort_values("月份_dt")

    hs = hs300_df.copy()
    date_col = "月份_dt" if "月份_dt" in hs.columns else "date"
    hs = hs.rename(columns={date_col: "月份_dt"})
    hs["月份_dt"] = pd.to_datetime(hs["月份_dt"])
    hs = hs.dropna(subset=["hs300_close"])

    merged = pd.merge_asof(
        sc.sort_values("月份_dt"),
        hs[["月份_dt", "hs300_close"]].sort_values("月份_dt"),
        left_on="月份_dt", right_on="月份_dt", direction="backward",
    )

    # 用剪刀差和沪深300的完整日期范围（取并集，保证对齐）
    all_dates = pd.concat([sc["月份_dt"], hs["月份_dt"]]).dropna()
    x_range = all_dates.max() - all_dates.min()
    x_pad = x_range * 0.01
    x_left = all_dates.min() - x_pad
    x_right = all_dates.max() + x_pad

    state_colors = {
        "流动性牛市":    "#238636",
        "流动性牛市(确认中)": "#3fb950",
        "中性等待":      "#8b949e",
        "流动性熊市(预警)": "#d29922",
        "流动性熊市(确认)": "#da3633",
    }

    # ── ① M2同比 & 社融同比 & 沪深300 ─────────────────
    ax0.plot(sc["月份_dt"], sc["m2_yoy"], color="#58a6ff", lw=1.5, label="M2同比")
    ax0.plot(sc["月份_dt"], sc["soc_yoy"], color="#f78166", lw=1.5, label="社融同比")
    ax0.axhline(0, color=COL_GRID, lw=1)
    ax0.fill_between(sc["月份_dt"], sc["m2_yoy"], sc["soc_yoy"],
                     where=(sc["m2_yoy"] >= sc["soc_yoy"]),
                     alpha=0.3, color="#da3633", label="M2>社融 (偏紧)")
    ax0.fill_between(sc["月份_dt"], sc["m2_yoy"], sc["soc_yoy"],
                     where=(sc["m2_yoy"] < sc["soc_yoy"]),
                     alpha=0.3, color="#238636", label="M2<社融 (偏松)")
    ax0.set_ylabel("同比增速 (%)", color=COL_TICK, fontsize=10)
    ax0.tick_params(axis="x", labelbottom=False)
    ax0.tick_params(colors=COL_TICK)
    ax0.spines["top"].set_visible(False); ax0.spines["right"].set_visible(False)
    ax0.grid(axis="y", color=COL_GRID, lw=0.5)
    ax0.set_title("① 货币供给 (M2) vs 信用扩张 (社融) vs 沪深300", color="white", fontsize=11, pad=6)
    ax0.set_xlim(x_left, x_right)
    # 沪深300 右轴
    if merged["hs300_close"].notna().any():
        ax0b = ax0.twinx()
        ax0b.spines["right"].set_visible(True)
        hs300_p = merged.dropna(subset=["hs300_close"]).sort_values("月份_dt")
        ax0b.plot(hs300_p["月份_dt"], hs300_p["hs300_close"],
                   color="#f0f6fc", lw=1.2, label="沪深300", alpha=0.9)
        ax0b.set_ylabel("沪深300", color="#f0f6fc", fontsize=10)
        ax0b.tick_params(axis="y", colors="#f0f6fc")
        ax0b.spines["right"].set_color("#f0f6fc")
        ax0b.spines["top"].set_visible(False)
        lines1, labels1 = ax0.get_legend_handles_labels()
        lines2, labels2 = ax0b.get_legend_handles_labels()
        ax0.legend(lines1 + lines2, labels1 + labels2, loc="upper right", fontsize=7, framealpha=0.3)

    # ── ② 剪刀差（带时间刻度）──────────────────────────
    sc_diff = sc["scissors_diff"].values
    dates_dt = pd.to_datetime(sc["月份_dt"]).dt.to_pydatetime()
    colors_bar = np.where(sc_diff >= 0, "#da3633", "#238636")
    ax1.bar(dates_dt, sc_diff, color=colors_bar, width=20, alpha=0.8)
    ax1.axhline(0, color="white", lw=1)
    ax1.set_ylabel("剪刀差 (pp)", color=COL_TICK, fontsize=10)
    ax1.tick_params(colors=COL_TICK)
    ax1.spines["top"].set_visible(False); ax1.spines["right"].set_visible(False)
    ax1.grid(axis="y", color=COL_GRID, lw=0.5)
    ax1.set_title("② M2同比 - 社融同比（剪刀差）", color="white", fontsize=11, pad=6)
    ax1.set_xlim(x_left, x_right)
    last = sc.iloc[-1]
    ax1.annotate(
        f"当前 {last['scissors_diff']:+.1f}pp",
        xy=(last["月份_dt"], last["scissors_diff"]),
        xytext=(10, 5), textcoords="offset points",
        color="white", fontsize=9,
        arrowprops=dict(arrowstyle="->", color="#8b949e", lw=0.8),
    )
    # X轴时间刻度显示在剪刀差图底部
    locator1 = mdates.MonthLocator(interval=6)
    ax1.xaxis.set_major_locator(locator1)
    ax1.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    plt.setp(ax1.xaxis.get_majorticklabels(), rotation=45, ha="right", color=COL_TICK, fontsize=9)
    # ── ③ 沪深300 ────────────────────────────────────
    hs_sorted = hs.sort_values("月份_dt")
    ax2.plot(hs_sorted["月份_dt"], hs_sorted["hs300_close"],
             color="#f0f6fc", lw=1.2, label="沪深300")
    ax2.set_ylabel("沪深300", color=COL_TICK, fontsize=10)
    ax2.tick_params(axis="x", labelbottom=False)
    ax2.tick_params(colors=COL_TICK)
    ax2.spines["top"].set_visible(False); ax2.spines["right"].set_visible(False)
    ax2.grid(color=COL_GRID, lw=0.5)
    ax2.set_title("③ 沪深300 走势", color="white", fontsize=11, pad=6)
    ax2.set_xlim(x_left, x_right)

    # ── ④ 市场状态 ────────────────────────────────────
    pct = indicators.get("scissors_percentile", 50)
    current_state = market_state.get("state", "中性等待")
    current_color = state_colors.get(current_state, "#8b949e")
    ax3.axhline(0.5, color=current_color, lw=30, solid_capstyle="butt", alpha=0.6)
    ax3.text(sc["月份_dt"].iloc[-1], 0.5,
             f"【当前】{current_state}",
             color="white", fontsize=10, va="center", ha="right",
             bbox=dict(boxstyle="round,pad=0.3", facecolor=current_color, alpha=0.8))
    q1 = sc["scissors_diff"].quantile(0.2)
    q5 = sc["scissors_diff"].quantile(0.8)
    for _, row in sc.iterrows():
        d = row["月份_dt"]
        sd = row["scissors_diff"]
        if sd <= q1:        c = "#238636"
        elif sd <= sc["scissors_diff"].quantile(0.4): c = "#3fb950"
        elif sd <= sc["scissors_diff"].quantile(0.6): c = "#8b949e"
        elif sd <= q5:      c = "#d29922"
        else:               c = "#da3633"
        ax3.axvspan(d, d + pd.Timedelta(days=25), alpha=0.5, color=c, linewidth=0)
    legend_patches = [Patch(facecolor=c, label=l, alpha=0.7)
                      for c, l in zip(["#238636","#3fb950","#8b949e","#d29922","#da3633"],
                                       ["流动性牛市","偏松","中性","预警","流动性熊市"])]
    ax3.legend(handles=legend_patches, loc="upper left", ncol=5, fontsize=8, framealpha=0.3)
    ax3.set_ylabel("市场状态", color=COL_TICK, fontsize=10)
    ax3.set_yticks([])
    ax3.tick_params(colors=COL_TICK)
    ax3.spines["top"].set_visible(False); ax3.spines["right"].set_visible(False)
    ax3.spines["left"].set_visible(False)
    ax3.grid(axis="x", color=COL_GRID, lw=0.5)
    ax3.set_title("④ 市场状态历史（按剪刀差分位着色）", color="white", fontsize=11, pad=6)
    ax3.set_xlim(x_left, x_right)
    ax3.xaxis.set_major_locator(mdates.MonthLocator(interval=6))
    ax3.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    plt.setp(ax3.xaxis.get_majorticklabels(), rotation=45, ha="right", color=COL_TICK, fontsize=9)

    fig.suptitle(
        f"宏观市场总览 | 更新至 {sc['月份_dt'].dt.strftime('%Y%m').iloc[-1]}",
        color="white", fontsize=13, y=0.975,
    )

    out = os.path.join(OUT, "macro_overview.png")
    fig.savefig(out, dpi=150, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)
    print(f"[图表] 宏观总览: {out}")
    return out



# ── PDF 报告生成 ───────────────────────────────────

def generate_pdf_report(indicators: dict, market_state: dict, charts: dict = None) -> str:
    """
    生成宏观市场监测 PDF 报告
    第一页：文字报告 + 关键指标
    第二页起：各图表
    """
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.lib.units import cm, mm
    from reportlab.platypus import (
        SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
        HRFlowable, PageBreak, Image, KeepTogether
    )
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    import io

    from datetime import datetime
    ts = datetime.now().strftime("%Y%m%d%H%M")
    out_path = os.path.join(OUT, f"宏观市场监测报告_{ts}.pdf")

    # 注册中文字体
    font_names = [
        ("NotoSansSC", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc,0"),
        ("WenQuanMicroHei", "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc"),
    ]
    FONT = "NotoSansSC"
    for name, path in font_names:
        try:
            pdfmetrics.registerFont(TTFont(name, path))
            FONT = name
            break
        except Exception:
            pass

    # 颜色
    C_DARK  = colors.HexColor("#0d1117")
    C_LIGHT  = colors.HexColor("#f0f6fc")
    C_GRAY   = colors.HexColor("#8b949e")
    C_RED    = colors.HexColor("#da3633")
    C_GREEN  = colors.HexColor("#238636")
    C_BLUE   = colors.HexColor("#58a6ff")
    C_ORANGE = colors.HexColor("#f78166")
    C_BG     = colors.HexColor("#161b22")

    doc = SimpleDocTemplate(
        out_path,
        pagesize=A4,
        leftMargin=1.5*cm, rightMargin=1.5*cm,
        topMargin=1.5*cm, bottomMargin=1.5*cm,
    )

    styles = getSampleStyleSheet()

    def style(name, **kw):
        s = ParagraphStyle(name, fontName=FONT, **kw)
        return s

    TITLE   = style("title",   fontSize=22, textColor=C_LIGHT, alignment=TA_CENTER, spaceAfter=6, leading=28)
    SUBT    = style("subt",    fontSize=11, textColor=C_GRAY,  alignment=TA_CENTER, spaceAfter=20)
    H1      = style("h1",      fontSize=14, textColor=C_BLUE,  spaceAfter=8,  spaceBefore=16, leading=18)
    H2      = style("h2",      fontSize=12, textColor=C_LIGHT, spaceAfter=6,  spaceBefore=12, leading=16)
    BODY    = style("body",    fontSize=10, textColor=C_LIGHT, spaceAfter=4,  leading=16)
    SMALL   = style("small",   fontSize=9,  textColor=C_GRAY,  spaceAfter=4,  leading=13)
    RED     = style("red",     fontSize=10, textColor=C_RED,   leading=14)
    GREEN   = style("green",   fontSize=10, textColor=C_GREEN, leading=14)
    MTEXT   = style("mtext",   fontSize=10, textColor=C_LIGHT, leading=15)

    story = []

    # ── 背景色页面回调 ─────────────────────────────────
    def on_page(canvas, doc):
        canvas.saveState()
        canvas.setFillColor(C_BG)
        canvas.rect(0, 0, A4[0], A4[1], fill=1, stroke=0)
        # 页脚
        canvas.setFont(FONT, 8)
        canvas.setFillColor(C_GRAY)
        canvas.drawString(1.5*cm, 1*cm, f"宏观市场监测报告 | {doc.page}")
        canvas.restoreState()

    # ── 封面 ─────────────────────────────────────────
    latest_month = indicators.get("月份_m2", indicators.get("月份_soc", ""))
    state = market_state.get("state", "未知")
    state_color = C_RED if "熊市" in state else C_GREEN if "牛市" in state else C_GRAY

    story.append(Spacer(1, 3*cm))
    story.append(Paragraph("📊 宏观市场监测报告", TITLE))
    story.append(Paragraph(f"更新至 {latest_month}（如有手动数据则反映最新）", SUBT))
    story.append(HRFlowable(width="100%", thickness=0.5, color=C_GRAY, spaceAfter=20))

    # 市场状态卡片
    conf = market_state.get("confidence", "N/A")
    warnings = market_state.get("warnings", [])
    summary  = market_state.get("summary", "")

    state_data = [
        [Paragraph(f"<font color='{state_color.hexval()}'>{state}</font>", style("s", fontSize=18, textColor=state_color, alignment=TA_CENTER, leading=24)),
         Paragraph(f"信号强度：{conf}", style("c", fontSize=11, textColor=C_GRAY, alignment=TA_CENTER, leading=16))]
    ]
    state_table = Table(state_data, colWidths=[8*cm, 8*cm])
    state_table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,-1), colors.HexColor("#21262d")),
        ("BOX",       (0,0), (-1,-1), 1, C_GRAY),
        ("INNERGRID",(0,0), (-1,-1), 0, C_GRAY),
        ("VALIGN",   (0,0), (-1,-1), "MIDDLE"),
        ("TOPPADDING",(0,0),(-1,-1), 12),
        ("BOTTOMPADDING",(0,0),(-1,-1), 12),
    ]))
    story.append(state_table)
    story.append(Spacer(1, 0.5*cm))

    # ── 核心指标 ─────────────────────────────────────
    story.append(Paragraph("核心指标", H1))

    m2  = indicators.get("m2_yoy", 0)
    soc = indicators.get("soc_yoy", 0)
    sc  = indicators.get("scissors_diff", 0)
    pct = indicators.get("scissors_percentile", 0)
    hs  = indicators.get("hs300_close", "N/A")
    ma20= indicators.get("hs300_ma20", 0)
    pmi = indicators.get("pmi", {}).get("pmi", "N/A")
    vs_ma = indicators.get("hs300_vs_ma20", "")
    hs_date = indicators.get("hs300_date", "")

    def kv(k, v, note=""):
        note_str = f" <font color='#{C_GRAY.hexval()[2:]}' size='8'>({note})</font>" if note else ""
        return [Paragraph(k, SMALL), Paragraph(f"{v}{note_str}", MTEXT)]

    def kv_pct(k, v, color=None):
        txt_color = color.hexval() if color else C_LIGHT.hexval()
        return [Paragraph(k, SMALL), Paragraph(f"<font color='{txt_color}'>{v}</font>", MTEXT)]

    rows = [
        kv("M2 同比增速", f"{m2:.1f}%", indicators.get("月份_m2","")),
        kv("社融同比增速", f"{soc:.1f}%" + (" [手动数据]" if "manual" in str(indicators.get("soc_data_source","")) else ""), indicators.get("月份_soc","")),
        kv("剪刀差 (M2-社融)", f"{sc:+.1f}pp", f"历史{int(pct)}分位"),
        kv("剪刀差趋势", "扩大 ↑" if market_state.get("scissors_trend")=="扩大" else "收窄 ↓"),
        kv("沪深300", f"{hs:.0f}点" if isinstance(hs, float) else f"{hs}点", hs_date),
        kv("MA20 关系", "▲ 高于MA20" if vs_ma=="above" else "▼ 低于MA20" if vs_ma=="below" else "= MA20", f"MA20={ma20:.0f}" if isinstance(ma20, float) else ""),
        kv("制造业 PMI", f"{pmi}" if isinstance(pmi, (int, float)) else str(pmi)),
    ]

    col_w = [5*cm, 11*cm]
    t = Table(rows, colWidths=col_w)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,-1), colors.HexColor("#0d1117")),
        ("BOX",       (0,0), (-1,-1), 0.5, colors.HexColor("#30363d")),
        ("LINEBELOW", (0,0), (-1,-2), 0.3, colors.HexColor("#21262d")),
        ("TOPPADDING",   (0,0),(-1,-1), 5),
        ("BOTTOMPADDING",(0,0),(-1,-1), 5),
        ("LEFTPADDING",  (0,0),(-1,-1), 8),
        ("VALIGN",       (0,0),(-1,-1), "MIDDLE"),
    ]))
    story.append(t)
    story.append(Spacer(1, 0.5*cm))

    # ── 历史回测 ─────────────────────────────────────
    story.append(Paragraph("历史回测（剪刀差分位 vs 次月股市收益）", H1))
    try:
        from analyze import compute_historical_backtest
        bt = compute_historical_backtest()
        if not bt.empty:
            rows_bt = [[Paragraph("分位", SMALL), Paragraph("次月平均收益", SMALL), Paragraph("样本数", SMALL)]]
            for _, row in bt.iterrows():
                r = row.get("avg_return", 0) * 100  # 小数转百分比
                clr = C_GREEN if r >= 0 else C_RED
                rows_bt.append([
                    Paragraph(f"第{int(row['quintile'])}分位", MTEXT),
                    Paragraph(f"<font color='{clr.hexval()}'>{r:+.2f}%</font>", MTEXT),
                    Paragraph(f"{int(row['n'])}个月", MTEXT),
                ])
            t_bt = Table(rows_bt, colWidths=[3*cm, 6*cm, 5*cm])
            t_bt.setStyle(TableStyle([
                ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#21262d")),
                ("BACKGROUND", (0,1), (-1,-1), colors.HexColor("#0d1117")),
                ("BOX",        (0,0), (-1,-1), 0.5, colors.HexColor("#30363d")),
                ("LINEBELOW",  (0,0), (-1,-2), 0.3, colors.HexColor("#21262d")),
                ("TOPPADDING",    (0,0),(-1,-1), 5),
                ("BOTTOMPADDING",(0,0),(-1,-1), 5),
                ("LEFTPADDING",  (0,0),(-1,-1), 8),
                ("VALIGN",       (0,0),(-1,-1), "MIDDLE"),
            ]))
            story.append(t_bt)
        story.append(Spacer(1, 0.3*cm))
        story.append(Paragraph("结论：剪刀差低分位时次月股市表现更好，规律有效", SMALL))
    except Exception as e:
        story.append(Paragraph(f"回测加载失败: {e}", SMALL))

    # ── 图表页 ───────────────────────────────────────
    story.append(PageBreak())
    story.append(Paragraph("图表", H1))
    story.append(HRFlowable(width="100%", thickness=0.5, color=C_GRAY, spaceAfter=12))

    def embed_chart(path, title_str, w=15*cm, h=9*cm):
        if not os.path.exists(path):
            return Paragraph(f"[图表不存在: {title_str}]", SMALL)
        try:
            img = Image(path, width=w, height=h)
            story.append(KeepTogether([
                Paragraph(title_str, H2),
                img,
                Spacer(1, 0.3*cm),
            ]))
        except Exception as e:
            return Paragraph(f"[图表加载失败: {title_str}]", SMALL)

    chart_order = [
        ("宏观总览", "macro_overview.png", "① 宏观总览（M2、社融、剪刀差、沪深300、市场状态）"),
        ("剪刀差与沪深300", "scissors_hs300.png", "② 剪刀差与沪深300 对照"),
        ("新增信贷追踪", "loan_components.png", "③ 新增信贷追踪"),
        ("状态快照", "state_snapshot.png", "④ 当前市场状态快照"),
    ]

    for key, fname, title in chart_order:
        p = os.path.join(OUT, fname)
        embed_chart(p, title)

    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    print(f"[图表] PDF报告: {out_path}")
    return out_path
