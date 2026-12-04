# -*- coding: utf-8 -*-
"""Generate the five figures for the delivery-route risk case study.

The script reads ``data/route_priority.csv`` and writes five 16:9 PNG files
to ``figures/``. It never modifies the result table.

Run from this case-study directory with ``python code/make_figures.py``.
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # 非交互式后端，保证脚本可在任意目录静默运行
import matplotlib.colors as mcolors
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

# ---------------------------------------------------------------------------
# 路径：全部基于脚本位置推导，不使用任何本机绝对路径
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parents[1]
DATA_FILE = ROOT / "data" / "route_priority.csv"
FIG_DIR = ROOT / "figures"

# ---------------------------------------------------------------------------
# 统一配色（科研红—白—蓝）
# ---------------------------------------------------------------------------
C = {
    "red_max": "#6A0624",
    "red_high": "#B80824",
    "red_mid": "#D71C2C",
    "red_light": "#FEAB88",
    "red_pale": "#FDD2BC",
    "blue_pale": "#C7E0ED",
    "blue_light": "#6FAFD2",
    "blue_mid": "#327DB7",
    "blue_deep": "#134B87",
    "blue_max": "#053061",
    "bg": "#FFFFFF",
    "panel": "#F7F8FA",
    "grid": "#D9DEE7",
    "text": "#263445",
    "muted": "#5E6875",
}

FULL_DIVERGING = [
    "#053061", "#134B87", "#327DB7", "#6FAFD2", "#C7E0ED", "#FFFFFF",
    "#FDD2BC", "#FEAB88", "#D71C2C", "#B80824", "#6A0624",
]
RWB_CMAP = mcolors.LinearSegmentedColormap.from_list("rwb", FULL_DIVERGING)
RWB_CMAP.set_bad("#E4E7EC")

# 线路身份色：同一线路在所有图中保持一致
ROUTE_COLOR = {
    "SP → RJ": C["red_high"],
    "SP → SP": C["blue_deep"],
}
SECOND_ROUTE_COLOR = C["red_mid"]

KEY_ROUTES = ["SP → RJ", "SP → SP", "SP → BA", "SP → CE", "PR → RJ"]

# ---------------------------------------------------------------------------
# 口径与核对基准
# ---------------------------------------------------------------------------
REQUIRED_COLUMNS = [
    "route", "seller_state", "customer_state", "order_count", "late_orders",
    "late_rate_pct", "avg_late_days", "reviewed_order_count",
    "low_review_orders", "low_review_rate_pct",
]
NUMERIC_COLUMNS = [
    "order_count", "late_orders", "late_rate_pct", "avg_late_days",
    "reviewed_order_count", "low_review_orders", "low_review_rate_pct",
]

EXPECTED_TOTAL = {"rows": 70, "order_count": 90069, "late_orders": 7345,
                  "reviewed_order_count": 89474, "low_review_orders": 10995}
# 由结果表重新计算：7,345 / 90,069 = 8.154859...%，展示为 8.15%
REF_LATE_RATE = 8.15
REF_LOW_REVIEW_RATE = 12.29
EXPECTED_KEY = {
    "SP → RJ": dict(order_count=8048, late_orders=1258, late_rate_pct=15.63,
                    avg_late_days=12.98, low_review_rate_pct=19.69),
    "SP → SP": dict(order_count=30313, late_orders=1907, late_rate_pct=6.29,
                    avg_late_days=6.48, low_review_rate_pct=10.24),
    "SP → BA": dict(order_count=2278, late_orders=345, late_rate_pct=15.14),
    "SP → CE": dict(order_count=961, late_orders=148, late_rate_pct=15.40),
    "PR → RJ": dict(order_count=951, late_orders=135, late_rate_pct=14.20),
}

# ---------------------------------------------------------------------------
# 通用格式与样式
# ---------------------------------------------------------------------------
plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Microsoft YaHei", "SimHei", "DejaVu Sans"],
    "axes.unicode_minus": False,          # 负号正常显示
    "figure.facecolor": C["bg"],
    "savefig.facecolor": C["bg"],
    "axes.facecolor": C["bg"],
    "axes.edgecolor": C["grid"],
    "axes.labelcolor": C["text"],
    "text.color": C["text"],
    "xtick.color": C["muted"],
    "ytick.color": C["muted"],
    "axes.grid": False,
    "figure.dpi": 120,
    "savefig.dpi": 200,
    "savefig.bbox": "tight",
    "savefig.pad_inches": 0.18,
})


def fmt_int(v) -> str:
    """整数千分位。"""
    return f"{int(round(v)):,}"


def fmt_pct(v) -> str:
    """百分比两位小数。"""
    return f"{v:.2f}%"


def add_header(fig, title: str) -> None:
    """图标题统一居中显示。"""
    fig.text(0.5, 0.955, title, fontsize=20, fontweight="bold",
             color=C["text"], ha="center", va="top")


def clean_axes(ax, grid_axis: str = "x") -> None:
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(C["grid"])
    ax.grid(axis=grid_axis, color=C["grid"], alpha=0.55, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=3, labelsize=10.5)


def emphasize_route_ticks(ax) -> None:
    """关键线路的刻度文字使用其身份色。"""
    for label in ax.get_yticklabels():
        name = label.get_text()
        if name in ROUTE_COLOR:
            label.set_color(ROUTE_COLOR[name])
            label.set_fontweight("bold")


# ---------------------------------------------------------------------------
# 1. 读取与校验
# ---------------------------------------------------------------------------
def load_and_validate() -> tuple[pd.DataFrame, dict]:
    print("=" * 68)
    print("一、数据读取与关键数字校验")
    print("=" * 68)

    if not DATA_FILE.exists():
        raise FileNotFoundError(
            f"找不到数据文件：{DATA_FILE}\n"
            f"请保持目录结构：delivery_route_risk/data/route_priority.csv"
        )

    df = pd.read_csv(DATA_FILE, encoding="utf-8-sig")
    print(f"[PASS] CSV 读取成功：{DATA_FILE.relative_to(ROOT).as_posix()}")

    # 字段检查
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise KeyError(f"CSV 缺少必需字段：{missing}")
    print(f"[PASS] 必需字段齐全（{len(REQUIRED_COLUMNS)} 个）")

    conflicts: list[str] = []

    # 数值字段是否被错误读取为文本
    bad_dtype = [c for c in NUMERIC_COLUMNS if not pd.api.types.is_numeric_dtype(df[c])]
    if bad_dtype:
        conflicts.append(f"以下数值字段被读取为文本：{bad_dtype}")
    else:
        print("[PASS] 数值字段类型正确：" + ", ".join(
            f"{c}={df[c].dtype}" for c in NUMERIC_COLUMNS))

    # CSV 行数
    print(f"[CHECK] CSV 行数（线路数）= {len(df)}（期望 {EXPECTED_TOTAL['rows']}）")
    if len(df) != EXPECTED_TOTAL["rows"]:
        conflicts.append(f"行数 {len(df)} ≠ 期望 {EXPECTED_TOTAL['rows']}")

    # 合计数
    sums = {
        "order_count": int(df["order_count"].sum()),
        "late_orders": int(df["late_orders"].sum()),
        "reviewed_order_count": int(df["reviewed_order_count"].sum()),
        "low_review_orders": int(df["low_review_orders"].sum()),
    }
    for k, v in sums.items():
        status = "PASS" if v == EXPECTED_TOTAL[k] else "CONFLICT"
        print(f"[{status}] 合计 {k} = {fmt_int(v)}（期望 {fmt_int(EXPECTED_TOTAL[k])}）")
        if v != EXPECTED_TOTAL[k]:
            conflicts.append(f"{k} 合计 {v} ≠ 期望 {EXPECTED_TOTAL[k]}")

    overall_late = 100.0 * sums["late_orders"] / sums["order_count"]
    overall_low = 100.0 * sums["low_review_orders"] / sums["reviewed_order_count"]
    print(f"[CHECK] 整体延迟率 = {overall_late:.4f}%"
          f"（展示口径 {REF_LATE_RATE:.2f}%，差 {abs(overall_late - REF_LATE_RATE):.4f} 个百分点）")
    print(f"[CHECK] 整体低评分率 = {overall_low:.4f}%"
          f"（展示口径 {REF_LOW_REVIEW_RATE:.2f}%，差 {abs(overall_low - REF_LOW_REVIEW_RATE):.4f} 个百分点）")
    if abs(overall_late - REF_LATE_RATE) > 0.02:
        conflicts.append(f"整体延迟率 {overall_late:.4f}% 与参考值 {REF_LATE_RATE}% 偏差超过 0.02 个百分点")
    if abs(overall_low - REF_LOW_REVIEW_RATE) > 0.02:
        conflicts.append(f"整体低评分率 {overall_low:.4f}% 与参考值 {REF_LOW_REVIEW_RATE}% 偏差超过 0.02 个百分点")

    # route 唯一性
    dup = df.loc[df["route"].duplicated(), "route"].tolist()
    if dup:
        conflicts.append(f"route 存在重复：{dup}")
    else:
        print(f"[PASS] route 唯一性：{len(df)} 行，去重后 {df['route'].nunique()} 个")

    # order_count >= 100
    small = df.loc[df["order_count"] < 100, ["route", "order_count"]]
    if len(small):
        conflicts.append(f"存在 order_count < 100 的线路：{small.to_dict('records')}")
    else:
        print(f"[PASS] 全部线路满足 order_count >= 100"
              f"（最小 {int(df['order_count'].min())}，最大 {int(df['order_count'].max())}）")

    # 重点线路逐项核对
    print("\n[CHECK] 五条重点线路全部指标：")
    print(f"  {'线路':<8}{'订单数':>8}{'延迟数':>8}{'延迟率':>9}"
          f"{'平均延迟天数':>13}{'有效评价':>10}{'低评分':>8}{'低评分率':>10}")
    for route in KEY_ROUTES:
        row = df.loc[df["route"] == route]
        if row.empty:
            conflicts.append(f"缺少重点线路：{route}")
            continue
        r = row.iloc[0]
        avg_days = "—" if pd.isna(r["avg_late_days"]) else f"{r['avg_late_days']:.2f}"
        print(f"  {route:<8}{fmt_int(r['order_count']):>8}{fmt_int(r['late_orders']):>8}"
              f"{r['late_rate_pct']:>8.2f}%{avg_days:>13}"
              f"{fmt_int(r['reviewed_order_count']):>10}{fmt_int(r['low_review_orders']):>8}"
              f"{r['low_review_rate_pct']:>9.2f}%")
        for field, expected in EXPECTED_KEY[route].items():
            actual = r[field]
            if pd.isna(actual) or abs(float(actual) - expected) > 1e-6:
                conflicts.append(f"{route} 的 {field} = {actual}，期望 {expected}")

    # 相关系数只用于图3注释，按 CSV 实际重新计算
    corr = float(np.corrcoef(df["late_rate_pct"], df["low_review_rate_pct"])[0, 1])
    print(f"[CHECK] 70 条线路层面 late_rate_pct 与 low_review_rate_pct 的 Pearson r = {corr:.4f}")
    if abs(corr - 0.82) > 0.01:
        print(f"  [NOTE] 与参考值 0.82 存在差异，图中以实际计算值 {corr:.2f} 标注。")

    if conflicts:
        print("\n" + "!" * 68)
        print("数据冲突清单（未修改 CSV，已停止绘图）：")
        for item in conflicts:
            print(f"  - {item}")
        print("!" * 68)
        sys.exit(1)

    print("\n[PASS] 关键数字校验通过，开始绘图。\n")

    stats = {
        "rows": len(df),
        "sums": sums,
        "overall_late": overall_late,
        "overall_low": overall_low,
        "corr": corr,
    }
    return df, stats


# ---------------------------------------------------------------------------
# 图1：延迟订单数量排名
# ---------------------------------------------------------------------------
def fig1_top_late_orders(df: pd.DataFrame) -> Path:
    top = df.nlargest(10, "late_orders").sort_values("late_orders")  # 升序绘制，最大值在顶部
    norm = mcolors.Normalize(vmin=0, vmax=float(df["late_rate_pct"].max()))

    fig = plt.figure(figsize=(12.8, 7.2))
    ax = fig.add_axes([0.205, 0.135, 0.622, 0.735])
    cax = fig.add_axes([0.862, 0.135, 0.014, 0.735])

    bar_colors = [ROUTE_COLOR.get(r, RWB_CMAP(norm(v)))
                  for r, v in zip(top["route"], top["late_rate_pct"])]
    bars = ax.barh(top["route"], top["late_orders"], color=bar_colors,
                   height=0.62, edgecolor=C["bg"], linewidth=0.9, zorder=3)

    # 条形末端标注：延迟订单数｜延迟率
    for bar, n, rate in zip(bars, top["late_orders"], top["late_rate_pct"]):
        ax.text(bar.get_width() + top["late_orders"].max() * 0.012,
                bar.get_y() + bar.get_height() / 2,
                f"{fmt_int(n)}｜{rate:.2f}%", va="center", ha="left",
                fontsize=10.5, color=C["text"], zorder=4)

    ax.set_xlim(0, top["late_orders"].max() * 1.19)
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{int(x):,}"))
    ax.set_xlabel("延迟订单数（笔）", fontsize=12, color=C["text"])
    ax.set_ylabel("配送线路", fontsize=12, color=C["text"])
    clean_axes(ax, grid_axis="x")
    ax.tick_params(axis="y", length=0)
    emphasize_route_ticks(ax)

    sm = plt.cm.ScalarMappable(norm=norm, cmap=RWB_CMAP)
    cb = fig.colorbar(sm, cax=cax)
    cb.set_label("延迟率（%）", fontsize=11, color=C["text"])
    cb.ax.tick_params(labelsize=9, colors=C["muted"])
    cb.outline.set_edgecolor(C["grid"])

    add_header(fig, "延迟订单数量最多的10条配送线路")

    out = FIG_DIR / "01_top_routes_by_late_orders.png"
    fig.savefig(out)
    plt.close(fig)
    return out


# ---------------------------------------------------------------------------
# 图2：配送线路优先级矩阵
# ---------------------------------------------------------------------------
def fig2_priority_matrix(df: pd.DataFrame) -> Path:
    k = 1200.0 / float(df["order_count"].max())  # 气泡面积与订单数成正比
    normal = df[~df["route"].isin(KEY_ROUTES)]

    fig = plt.figure(figsize=(12.8, 7.2))
    ax = fig.add_axes([0.085, 0.125, 0.700, 0.745])

    # 普通线路：统一浅蓝，弱化
    ax.scatter(normal["late_rate_pct"], normal["late_orders"],
               s=normal["order_count"] * k, c=C["blue_light"], alpha=0.58,
               edgecolors=C["blue_mid"], linewidths=0.7, zorder=2)

    # 重点线路：放在最上层，并按身份色区分
    for route in KEY_ROUTES:
        r = df.loc[df["route"] == route].iloc[0]
        color = ROUTE_COLOR.get(route, SECOND_ROUTE_COLOR)
        ax.scatter([r["late_rate_pct"]], [r["late_orders"]],
                   s=float(r["order_count"]) * k, c=color, alpha=0.9,
                   edgecolors=C["bg"], linewidths=1.5, zorder=6)

    ymax = float(df["late_orders"].max()) * 1.20
    ax.set_ylim(0, ymax)

    # 整体延迟率参考线
    ax.axvline(REF_LATE_RATE, color=C["muted"], linestyle="--", linewidth=1.2, zorder=1)
    ax.text(REF_LATE_RATE + 0.35, ymax * 0.90, "整体延迟率 8.15%",
            va="top", ha="left", fontsize=9.5, color=C["muted"])

    # 延迟订单数第75百分位分区线（仅用于内部比较）
    p75 = float(df["late_orders"].quantile(0.75))
    ax.axhline(p75, color="#9AA3AF", linestyle=":", linewidth=1.1, zorder=1)
    ax.text(float(df["late_rate_pct"].max()) * 0.995, p75 + 18,
            f"延迟订单数第75百分位（约 {fmt_int(p75)} 笔）",
            ha="right", va="bottom", fontsize=9, color=C["muted"])

    # 五条重点线路标签，手动错位避免重叠（标注坐标已按数据坐标给出）
    label_pos = {
        "SP → RJ": (16.18, 1338),
        "SP → SP": (5.00, 2088),
        "SP → BA": (15.59, 385),
        "SP → CE": (15.85, 203),
        "PR → RJ": (13.90, 65),
    }
    for route in KEY_ROUTES:
        r = df.loc[df["route"] == route].iloc[0]
        tx, ty = label_pos[route]
        ax.annotate(route,
                    xy=(float(r["late_rate_pct"]), float(r["late_orders"])),
                    xytext=(tx, ty), textcoords="data",
                    ha="left", va="center", fontsize=10.5, fontweight="bold",
                    color=ROUTE_COLOR.get(route, SECOND_ROUTE_COLOR),
                    zorder=7,
                    path_effects=[pe.withStroke(linewidth=3, foreground=C["bg"])])

    # 气泡大小图例（面积编码）
    size_values = [500, 3000, 10000, 30000]
    handles = [plt.scatter([], [], s=v * k, facecolor=C["blue_pale"],
                           edgecolor=C["blue_mid"], alpha=0.9, linewidths=0.8)
               for v in size_values]
    ax.legend(handles, [fmt_int(v) for v in size_values],
              title="订单规模（气泡面积）", loc="upper left",
              bbox_to_anchor=(1.015, 1.0), frameon=False,
              labelspacing=1.45, borderaxespad=0.0,
              handlelength=1.0, handletextpad=2.6,
              fontsize=9, title_fontsize=9.5)

    ax.set_xlabel("延迟率（%）", fontsize=12, color=C["text"])
    ax.set_ylabel("延迟订单数（笔）", fontsize=12, color=C["text"])
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{int(x):,}"))
    clean_axes(ax, grid_axis="both")

    add_header(fig, "配送线路排查优先级矩阵")

    out = FIG_DIR / "02_route_priority_matrix.png"
    fig.savefig(out)
    plt.close(fig)
    return out


# ---------------------------------------------------------------------------
# 图3：延迟率与低评分率关系
# ---------------------------------------------------------------------------
def fig3_late_vs_low_review(df: pd.DataFrame, stats: dict) -> Path:
    k = 1200.0 / float(df["order_count"].max())
    normal = df[~df["route"].isin(KEY_ROUTES)]

    fig = plt.figure(figsize=(12.8, 7.2))
    ax = fig.add_axes([0.085, 0.135, 0.800, 0.735])

    ax.scatter(normal["late_rate_pct"], normal["low_review_rate_pct"],
               s=normal["order_count"] * k, c=C["blue_light"], alpha=0.58,
               edgecolors=C["blue_mid"], linewidths=0.7, zorder=2)

    for route in KEY_ROUTES:
        r = df.loc[df["route"] == route].iloc[0]
        ax.scatter([r["late_rate_pct"]], [r["low_review_rate_pct"]],
                   s=float(r["order_count"]) * k,
                   c=ROUTE_COLOR.get(route, SECOND_ROUTE_COLOR), alpha=0.9,
                   edgecolors=C["bg"], linewidths=1.5, zorder=6)

    # 参考线
    ax.axvline(REF_LATE_RATE, color=C["muted"], linestyle="--", linewidth=1.0, zorder=1)
    ax.axhline(REF_LOW_REVIEW_RATE, color=C["muted"], linestyle="--", linewidth=1.0, zorder=1)
    ax.text(REF_LATE_RATE + 0.2, float(df["low_review_rate_pct"].max()) * 1.02,
            "整体延迟率 8.15%", rotation=90, va="top", ha="left",
            fontsize=9, color=C["muted"])
    ax.text(float(df["late_rate_pct"].max()) * 1.02, REF_LOW_REVIEW_RATE + 0.25,
            "整体低评分率 12.29%", ha="right", va="bottom",
            fontsize=9, color=C["muted"])

    # 趋势线：仅描述相关关系，不表示因果
    x = df["late_rate_pct"].to_numpy(dtype=float)
    y = df["low_review_rate_pct"].to_numpy(dtype=float)
    slope, intercept = np.polyfit(x, y, 1)
    x_line = np.linspace(x.min(), x.max(), 200)
    ax.plot(x_line, slope * x_line + intercept, color=C["red_max"],
            linewidth=1.8, linestyle="-", alpha=0.85, zorder=3)

    # 相关系数按 CSV 实际重算
    r = stats["corr"]
    ax.text(0.025, 0.965,
            f"线路层面 Pearson r = {r:.2f}（n = {len(df)}）",
            transform=ax.transAxes, ha="left", va="top",
            fontsize=10.5, color=C["text"],
            bbox=dict(boxstyle="round,pad=0.35", facecolor=C["bg"],
                      edgecolor=C["grid"], linewidth=0.8))

    # 相关不等于因果（必须出现的提示）
    ax.text(0.025, 0.045, "相关不等于因果",
            transform=ax.transAxes, ha="left", va="bottom",
            fontsize=11.5, fontweight="bold", color=C["red_high"],
            bbox=dict(boxstyle="round,pad=0.4", facecolor="#FFF7F7",
                      edgecolor=C["red_high"], linewidth=0.9))

    # 重点线路标签
    offsets = {
        "SP → RJ": ((8, 7), "left", "bottom"),
        "SP → SP": ((30, 0), "left", "center"),
        "SP → BA": ((-9, 6), "right", "bottom"),
        "SP → CE": ((10, 6), "left", "bottom"),
        "PR → RJ": ((-9, 8), "right", "bottom"),
    }
    for route in KEY_ROUTES:
        r_row = df.loc[df["route"] == route].iloc[0]
        (dx, dy), ha, va = offsets[route]
        ax.annotate(route,
                    xy=(float(r_row["late_rate_pct"]), float(r_row["low_review_rate_pct"])),
                    xytext=(dx, dy), textcoords="offset points",
                    ha=ha, va=va, fontsize=10.5, fontweight="bold",
                    color=ROUTE_COLOR.get(route, SECOND_ROUTE_COLOR), zorder=7,
                    path_effects=[pe.withStroke(linewidth=3, foreground=C["bg"])])

    ax.set_xlabel("延迟率（%）", fontsize=12, color=C["text"])
    ax.set_ylabel("低评分率（%）", fontsize=12, color=C["text"])
    ax.set_xlim(0, float(df["late_rate_pct"].max()) * 1.10)
    ax.set_ylim(float(df["low_review_rate_pct"].min()) * 0.80,
                float(df["low_review_rate_pct"].max()) * 1.12)
    clean_axes(ax, grid_axis="both")

    # 气泡大小图例
    size_values = [500, 3000, 10000, 30000]
    handles = [plt.scatter([], [], s=v * k, facecolor=C["blue_pale"],
                           edgecolor=C["blue_mid"], alpha=0.9, linewidths=0.8)
               for v in size_values]
    ax.legend(handles, [fmt_int(v) for v in size_values],
              title="订单规模（气泡面积）", loc="upper left",
              bbox_to_anchor=(1.015, 1.0), frameon=False,
              labelspacing=1.45, borderaxespad=0.0,
              handlelength=1.0, handletextpad=2.6,
              fontsize=9, title_fontsize=9.5)

    add_header(fig, "配送线路延迟率与低评分率的关系")

    out = FIG_DIR / "03_late_rate_vs_low_review_rate.png"
    fig.savefig(out)
    plt.close(fig)
    return out


# ---------------------------------------------------------------------------
# 图4：重点线路多指标对比
# ---------------------------------------------------------------------------
def fig4_key_routes_comparison(df: pd.DataFrame) -> Path:
    sub = df.set_index("route").loc[KEY_ROUTES].reset_index()

    fig = plt.figure(figsize=(12.8, 7.2))
    gs = fig.add_gridspec(1, 2, left=0.075, right=0.972, top=0.825,
                          bottom=0.105, wspace=0.30, width_ratios=[1.35, 1.0])
    ax1 = fig.add_subplot(gs[0, 0])
    ax2 = fig.add_subplot(gs[0, 1])

    # ---------------- 左图：延迟率与低评分率分组条形 ----------------
    x = np.arange(len(sub))
    w = 0.36
    b1 = ax1.bar(x - w / 2, sub["late_rate_pct"], w,
                 color=C["red_high"], label="延迟率", zorder=3)
    b2 = ax1.bar(x + w / 2, sub["low_review_rate_pct"], w,
                 color=C["blue_mid"], label="低评分率", zorder=3)
    for bars, values in ((b1, sub["late_rate_pct"]), (b2, sub["low_review_rate_pct"])):
        for bar, v in zip(bars, values):
            ax1.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.35,
                     f"{v:.2f}%", ha="center", va="bottom",
                     fontsize=9, color=C["text"], zorder=4)

    ax1.axhline(REF_LATE_RATE, color=C["muted"], linestyle="--", linewidth=1.1,
                zorder=2, label="整体延迟率 8.15%")
    ax1.axhline(REF_LOW_REVIEW_RATE, color=C["muted"], linestyle=":", linewidth=1.2,
                zorder=2, label="整体低评分率 12.29%")

    ax1.set_xticks(x)
    ax1.set_xticklabels(sub["route"], fontsize=10.5)
    ax1.set_ylim(0, 24.5)
    ax1.set_ylabel("百分比（%）", fontsize=12, color=C["text"])
    ax1.set_title("延迟率与低评分率", fontsize=13, color=C["text"], pad=8)
    clean_axes(ax1, grid_axis="y")
    ax1.tick_params(axis="x", length=0)
    for label in ax1.get_xticklabels():
        if label.get_text() in ROUTE_COLOR:
            label.set_color(ROUTE_COLOR[label.get_text()])
            label.set_fontweight("bold")

    # ---------------- 右图：延迟订单数量 ----------------
    right = sub.sort_values("late_orders")
    colors = []
    for r in right["route"]:
        if r == "SP → RJ":
            colors.append(C["red_high"])
        elif r == "SP → SP":
            colors.append(C["blue_deep"])
        else:
            colors.append(C["red_light"])
    bars = ax2.barh(right["route"], right["late_orders"], color=colors,
                    height=0.58, edgecolor=C["bg"], linewidth=0.9, zorder=3)
    for bar, v in zip(bars, right["late_orders"]):
        ax2.text(bar.get_width() + right["late_orders"].max() * 0.015,
                 bar.get_y() + bar.get_height() / 2, fmt_int(v),
                 va="center", ha="left", fontsize=10, color=C["text"], zorder=4)
    ax2.set_xlim(0, right["late_orders"].max() * 1.20)
    ax2.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{int(v):,}"))
    ax2.set_xlabel("延迟订单数（笔）", fontsize=12, color=C["text"])
    ax2.set_title("延迟订单数量", fontsize=13, color=C["text"], pad=8)
    clean_axes(ax2, grid_axis="x")
    ax2.tick_params(axis="y", length=0)
    emphasize_route_ticks(ax2)

    # 图例统一放在整图顶部，避免遮挡子图
    handles = [Patch(facecolor=C["red_high"], label="延迟率"),
               Patch(facecolor=C["blue_mid"], label="低评分率"),
               Line2D([0], [0], color=C["muted"], linestyle="--", label="整体延迟率 8.15%"),
               Line2D([0], [0], color=C["muted"], linestyle=":", label="整体低评分率 12.29%")]
    fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, 0.912),
               ncol=4, frameon=False, fontsize=9.5, handlelength=2.0,
               columnspacing=1.6)

    add_header(fig, "重点配送线路的风险与规模对比")

    out = FIG_DIR / "04_key_routes_metric_comparison.png"
    fig.savefig(out)
    plt.close(fig)
    return out


# ---------------------------------------------------------------------------
# 图5：重点线路指标热力图
# ---------------------------------------------------------------------------
def select_heatmap_routes(df: pd.DataFrame) -> list[str]:
    """选择规则（代码可复现，非主观挑选）：
    1) 必选五条重点线路；
    2) 延迟订单数前 6 条；
    3) 订单数 >= 300 的线路中延迟率前 4 条；
    4) 合并去重，不足 10 条按延迟订单数补足，超出 10 条优先保留必选线路。
    """
    key = list(KEY_ROUTES)
    picked: list[str] = []

    def add(items):
        for item in items:
            if item not in picked:
                picked.append(item)

    add(key)
    add(df.nlargest(6, "late_orders")["route"].tolist())
    add(df.loc[df["order_count"] >= 300].nlargest(4, "late_rate_pct")["route"].tolist())

    if len(picked) > 10:
        extra = df[df["route"].isin([r for r in picked if r not in key])]
        extra_sorted = extra.sort_values("late_orders", ascending=False)["route"].tolist()
        picked = key + extra_sorted
    if len(picked) < 10:
        for r in df.sort_values("late_orders", ascending=False)["route"]:
            if r not in picked:
                picked.append(r)
            if len(picked) == 10:
                break
    picked = picked[:10]

    # 展示顺序：延迟订单数降序
    order = df.set_index("route").loc[picked, "late_orders"].sort_values(ascending=False)
    return order.index.tolist()


def fig5_heatmap(df: pd.DataFrame) -> Path:
    routes = select_heatmap_routes(df)
    sub = df.set_index("route").loc[routes]
    cols = ["order_count", "late_orders", "late_rate_pct", "avg_late_days", "low_review_rate_pct"]
    matrix = sub[cols].astype(float)

    # 每列分别标准化（缺失值排除后再计算均值与标准差）
    z = matrix.copy()
    for col in cols:
        series = matrix[col]
        mu = series.mean(skipna=True)
        sd = series.std(skipna=True, ddof=0)
        z[col] = (series - mu) / sd if sd and not np.isnan(sd) else 0.0
    z = z.clip(-2.5, 2.5)
    z_masked = np.ma.masked_invalid(z.to_numpy(dtype=float))

    fig = plt.figure(figsize=(12.8, 7.2))
    ax = fig.add_axes([0.165, 0.135, 0.735, 0.735])
    cax = fig.add_axes([0.912, 0.135, 0.014, 0.735])

    im = ax.imshow(z_masked, cmap=RWB_CMAP, norm=mcolors.Normalize(-2.5, 2.5),
                   aspect="auto")

    # 单元格标注原始数值
    for i in range(len(routes)):
        for j, col in enumerate(cols):
            raw = matrix.iloc[i, j]
            zv = z.iloc[i, j]
            if pd.isna(raw):
                text, color = "—", C["muted"]
            else:
                if col in ("order_count", "late_orders"):
                    text = fmt_int(raw)
                elif col in ("late_rate_pct", "low_review_rate_pct"):
                    text = fmt_pct(raw)
                else:
                    text = f"{raw:.2f}"
                color = C["bg"] if abs(float(zv)) > 0.55 else C["text"]
            ax.text(j, i, text, ha="center", va="center",
                    fontsize=9.8, color=color)

    ax.set_xticks(np.arange(len(cols)))
    ax.set_xticklabels(["订单数", "延迟\n订单数", "延迟率\n(%)",
                        "平均延迟\n天数", "低评分率\n(%)"], fontsize=10)
    ax.set_yticks(np.arange(len(routes)))
    ax.set_yticklabels(routes, fontsize=10.5)
    ax.tick_params(length=0)

    for label in ax.get_yticklabels():
        if label.get_text() in ROUTE_COLOR:
            label.set_color(ROUTE_COLOR[label.get_text()])
            label.set_fontweight("bold")

    # 白色分隔线
    ax.set_xticks(np.arange(-0.5, len(cols), 1), minor=True)
    ax.set_yticks(np.arange(-0.5, len(routes), 1), minor=True)
    ax.grid(which="minor", color=C["bg"], linewidth=2.2)
    ax.tick_params(which="minor", length=0)
    for spine in ax.spines.values():
        spine.set_visible(False)

    cb = fig.colorbar(im, cax=cax)
    cb.set_label("列内标准化得分（z 值）", fontsize=10.5, color=C["text"])
    cb.ax.tick_params(labelsize=9, colors=C["muted"])
    cb.outline.set_edgecolor(C["grid"])

    add_header(fig, "重点配送线路指标对比")

    out = FIG_DIR / "05_key_routes_heatmap.png"
    fig.savefig(out)
    plt.close(fig)
    return out


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------
def main() -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    df, stats = load_and_validate()

    print("=" * 68)
    print("二、开始生成图表")
    print("=" * 68)

    tasks = [
        ("图1 延迟订单数量排名", lambda: fig1_top_late_orders(df)),
        ("图2 配送线路优先级矩阵", lambda: fig2_priority_matrix(df)),
        ("图3 延迟率与低评分率关系", lambda: fig3_late_vs_low_review(df, stats)),
        ("图4 重点线路多指标对比", lambda: fig4_key_routes_comparison(df)),
        ("图5 重点线路指标热力图", lambda: fig5_heatmap(df)),
    ]

    outputs: list[Path] = []
    for name, func in tasks:
        path = func()
        outputs.append(path)
        print(f"[完成] {name} → {path.relative_to(ROOT).as_posix()}")

    print("\n" + "=" * 68)
    print(f"三、共生成 {len(outputs)} 张图片（{FIG_DIR.name}/）：")
    for p in outputs:
        print(f"  - {p.name}")
    print("=" * 68)


if __name__ == "__main__":
    main()
