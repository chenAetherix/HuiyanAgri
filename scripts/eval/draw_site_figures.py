"""Render the website charts from the checked project records."""
from pathlib import Path
import re

import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from matplotlib.ticker import FuncFormatter
import numpy as np

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / ".zcode-site/stage/assets/charts"
OUT.mkdir(parents=True, exist_ok=True)
INK, MUTED, GRID = "#172b23", "#4b6257", "#dfe7df"
GREEN, RUST, BLUE, GRAY = "#1f654e", "#965032", "#365c82", "#687971"
mpl.rcParams.update({
    "font.family": ["Microsoft YaHei", "DejaVu Sans"],
    "font.size": 11, "axes.labelcolor": MUTED, "axes.edgecolor": GRID,
    "axes.spines.right": False, "axes.spines.top": False,
    "axes.axisbelow": True, "grid.color": GRID,
    "text.color": INK, "xtick.color": MUTED, "ytick.color": MUTED,
    "legend.frameon": False, "axes.unicode_minus": False,
    "svg.fonttype": "none", "pdf.fonttype": 42,
})


def save(fig, name):
    fig.savefig(OUT / (name + ".webp"), dpi=150, pil_kwargs={"lossless": True})
    plt.close(fig)


def axis(ax, direction="y"):
    ax.grid(axis=direction, linewidth=.75)
    ax.tick_params(length=0, pad=7)


def title(ax, text):
    ax.set_title(text, loc="left", fontsize=13, fontweight="bold", pad=12)


def training_data(token):
    pairs = []
    log = (REPO / "docs/logs" / f"train_{token}.log").read_text(encoding="utf-8", errors="replace")
    for line in log.splitlines():
        if match := re.search(r"Epoch:\s*\[(\d+)\]", line):
            epoch = int(match[1]) + 1
        if match := re.search(r"Best test bbox ap is (\d+\.\d+)", line):
            pairs.append((epoch, float(match[1])))
    return np.array(pairs).T


# Current best is a running maximum. M and S had different training schedules.
fig, panels = plt.subplots(2, 1, figsize=(7.25, 6.55), layout="constrained")
for ax, name, series, limits in [
    (panels[0], "病虫害引擎", [
        ("ppyoloe_s", "PP-YOLOE+_S", BLUE, "o"),
        ("ppyoloe_m", "PP-YOLOE+_M", RUST, "D")], (.31, .45)),
    (panels[1], "棉田杂草引擎", [
        ("picodet_l_agriweed", "PP-PicoDet-L", GREEN, "o")], (.32, .91)),
]:
    title(ax, name)
    for token, label, color, marker in series:
        x, y = training_data(token)
        ax.step(x, y, where="post", color=color, linewidth=2.2, label=f"{label}  {y[-1]:.3f}")
        ax.scatter(x, y, color=color, marker=marker, s=12)
        if len(series) == 1:
            best = int(np.argmax(y))
            ax.annotate(f"第 {int(x[best])} 轮", (x[best], y[best]), xytext=(0, 9),
                        textcoords="offset points", ha="center", color=color, fontsize=10)
    ax.set(ylim=limits, xlabel="训练轮次（Epoch）", ylabel="验证集 mAP@0.50:0.95")
    ax.legend(loc="lower right")
    axis(ax)
save(fig, "training")

# Training-chain validation best, with exact reported rounding.
fig, ax = plt.subplots(figsize=(7.25, 4.1), layout="constrained")
x = np.arange(3)
for offset, values, label, color in [
    (-.17, [.604, .639, .642], "mAP@0.50", GREEN),
    (.17, [.369, .421, .426], "mAP@0.50:0.95", BLUE),
]:
    bars = ax.bar(x + offset, values, width=.31, color=color, label=label)
    ax.bar_label(bars, fmt="%.3f", padding=4, fontsize=11)
ax.set(ylim=(0, .76), xticks=x, xticklabels=["PicoDet-L\n前代基线", "PP-YOLOE+_S\n交付模型", "PP-YOLOE+_M\n容量对照"],
       ylabel="验证集最佳成绩")
ax.legend(loc="upper left", ncol=2, fontsize=10)
axis(ax)
save(fig, "capacity")

# The export-chain per-class AP50 values from the validation and test tables.
pest = [
    ("蝼蛄", .997, .983), ("叶蝉", .995, .989), ("玉米螟", .920, .897),
    ("蚜虫", .873, .837), ("甜菜夜蛾", .870, .908), ("玉米大斑病", .743, .901),
    ("番茄晚疫病", .721, .690), ("壳针孢叶斑", .633, .662), ("马铃薯晚疫病", .588, .310),
    ("健康叶", .493, .600), ("番茄叶霉", .386, .479), ("马铃薯早疫病", .327, .525),
    ("细菌性斑点", .288, .193), ("番茄早疫病", .243, .101),
]
labels, val, test = zip(*pest)
y = np.arange(len(labels))
fig, ax = plt.subplots(figsize=(7.25, 6.3), layout="constrained")
ax.hlines(y, val, test, color="#b9c6be", linewidth=1.8)
ax.scatter(val, y, color=BLUE, s=39, zorder=3)
ax.scatter(test, y, edgecolor=RUST, facecolor="white", marker="D", s=32, zorder=4)
ax.set(xlim=(0, 1.31), ylim=(len(y)-.35, -1.25), xlabel="AP@0.50", yticks=y, yticklabels=labels)
ax.set_xticks(np.arange(0, 1.01, .2))
ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.1f}"))
for values, head, column, color in [(val, "验证集", 1.08, BLUE), (test, "测试集", 1.235, RUST)]:
    ax.text(column, -.83, head, color=color, ha="center", va="center", fontsize=10, fontweight="bold")
    for row, score in enumerate(values):
        ax.text(column, row, f"{score:.3f}", color=color, ha="center", va="center", fontsize=9.5)
axis(ax, "x")
save(fig, "pest-ap")

# Independent class values from the stratified 853-image test set.
weed = [
    ("镰荚决明", .979), ("牵牛花属", .954), ("鳢肠", .946), ("长序苋", .940),
    ("刺黄花稔", .936), ("长芒苋", .924), ("牛筋草", .911), ("斑地锦", .902),
    ("马齿苋", .891), ("裂叶酸浆", .881), ("豚草", .868), ("粟米草", .856),
]
labels, scores = zip(*weed)
y = np.arange(len(labels))
fig, ax = plt.subplots(figsize=(7.25, 5.8), layout="constrained")
ax.axvline(.9156, linestyle="--", color=RUST, linewidth=1.4, label="mAP@0.50  0.9156")
ax.hlines(y, .84, scores, color="#bdd2c5", linewidth=2)
ax.scatter(scores, y, color=GREEN, s=37, zorder=3)
for row, score in enumerate(scores):
    offset = -8 if score < .9156 and score > .901 else 8
    ax.annotate(f"{score:.3f}", (score, row), xytext=(offset, 0), textcoords="offset points",
                ha="right" if offset < 0 else "left", va="center", fontsize=10)
ax.set(xlim=(.84, 1.005), xlabel="AP@0.50", yticks=y, yticklabels=labels)
ax.set_xticks(np.arange(.84, 1.001, .04))
ax.invert_yaxis()
ax.legend(loc="lower right", fontsize=10)
axis(ax, "x")
save(fig, "weed-ap")

# QAT uses deployment validation; PTQ uses the 133-image paired subset.
fig, panels = plt.subplots(2, 1, figsize=(7.25, 6.5), layout="constrained")
for ax, name, fp32, int8, digits in [
    (panels[0], "病虫害 · QAT（验证集）", [.648, .427], [.639, .416], 3),
    (panels[1], "棉田杂草 · PTQ（同一批 133 张测试图）", [.9271, .8293], [.2276, .1693], 4),
]:
    title(ax, name)
    y = np.array([1, 0])
    for offset, values, label, color in [
        (.16, fp32, "FP32", GREEN), (-.16, int8, "INT8", BLUE),
    ]:
        bars = ax.barh(y + offset, values, height=.26, label=label, color=color)
        ax.bar_label(bars, fmt=f"%.{digits}f", padding=5, fontsize=10)
    ax.set(xlim=(0, 1.065), ylim=(-.47, 1.48), yticks=y, yticklabels=["mAP@0.50", "mAP@0.50:0.95"])
    ax.legend(loc="lower right", ncol=2, fontsize=9)
    axis(ax, "x")
save(fig, "quantization")

threshold = np.array([.20, .35, .50, .80])
precision = [.389, .678, .840, .958]
recall = [.905, .832, .744, .330]
fig, ax = plt.subplots(figsize=(7.25, 4.15), layout="constrained")
ax.axvline(.35, color=GRAY, linewidth=1, linestyle=":")
for scores, label, color, marker, offsets in [
    (precision, "精确率", GREEN, "o", [-15, -15, 11, -15]),
    (recall, "召回率", BLUE, "s", [11, 11, -15, 11]),
]:
    ax.plot(threshold, scores, marker=marker, linewidth=2, color=color, label=label)
    for a, b, offset in zip(threshold, scores, offsets):
        ax.annotate(f"{b:.3f}", (a, b), xytext=(0, offset), textcoords="offset points",
                    color=color, ha="center", fontsize=10)
ax.set(xlabel="置信度阈值", ylabel="精确率 / 召回率（IoU ≥ 0.50）",
       xlim=(.15, .85), ylim=(.23, 1.025), xticks=threshold,
       xticklabels=["0.20", "0.35 · 默认", "0.50", "0.80"])
ax.legend(loc="upper center", bbox_to_anchor=(.5, 1.12), ncol=2)
axis(ax)
save(fig, "threshold")

# Separate full-chain latency from forward-only benchmarks and label AP splits.
fig, ax = plt.subplots(figsize=(7.25, 4.35), layout="constrained")
efficiency = [
    ("杂草 PicoDet-L · test", 45.6, .9156, 5.81, GREEN, (10, -16)),
    ("病虫前代 PicoDet-L · val", 47.3, .6164, 5.79, GRAY, (10, 9)),
    ("病虫 PP-YOLOE+_S · val", 214, .648, 7.93, BLUE, (-6, 17)),
    ("病虫 PP-YOLOE+_M · val", 290, .642, 23.5, RUST, (-4, -25)),
]
for name, ms, ap, params, color, offset in efficiency:
    full = ms == 214
    ax.scatter(ms, ap, s=params * 16, marker="s" if full else "o",
               facecolor="white" if full else color, edgecolor=color, linewidth=1.6, zorder=3)
    ax.annotate(name, (ms, ap), xytext=offset, textcoords="offset points",
                ha="left" if ms < 100 else "right", fontsize=10, color=color)
ax.set(xscale="log", xlim=(35, 360), ylim=(.53, .985),
       xlabel="CPU 延迟（ms/图，对数轴）", ylabel="mAP@0.50")
ax.set_xticks([40, 50, 100, 200, 300], labels=["40", "50", "100", "200", "300"])
ax.tick_params(axis="x", which="minor", bottom=False)
axis(ax)
save(fig, "efficiency")


def architecture(name, stages, color, pale, levels):
    fig, ax = plt.subplots(figsize=(5.65, 4.95), layout="constrained")
    ax.set(xlim=(0, 10), ylim=(0, 10))
    ax.axis("off")
    for i, (role, component, detail) in enumerate(stages):
        y = 8.18 - i * 1.96
        ax.add_patch(FancyBboxPatch((.52, y), 8.96, 1.31,
                                   boxstyle="round,pad=.07,rounding_size=.17",
                                   linewidth=.85, edgecolor=color if i == 3 else GRID,
                                   facecolor=pale if i == 3 else "#f7f9f6"))
        ax.text(.88, y + .83, role, fontsize=10, fontweight="bold", color=color)
        ax.text(3.00, y + .85, component, fontsize=13, fontweight="bold")
        ax.text(3.00, y + .34, detail, fontsize=10, color=MUTED)
        if i < len(stages) - 1:
            ax.annotate("", (5, y - .55), (5, y - .08),
                        arrowprops={"arrowstyle": "->", "color": color, "lw": 1.05})
    ax.text(.58, 1.4, levels, color=MUTED, fontsize=10)
    ax.text(.58, .72, "输出 · 位置 / 类别 / 置信度", color=color, fontsize=11, fontweight="bold")
    save(fig, name)


architecture("architecture-pest", [
    ("图像输入", "RGB  ·  640 × 640", "缩放与归一化"),
    ("主干特征", "CSPResNet", "提取 3 个尺度的特征"),
    ("特征融合", "CustomCSPPAN", "跨尺度汇合语义与定位信息"),
    ("检测头", "PPYOLOEHead", "14 类分类与边界框回归"),
], BLUE, "#eef3f8", "特征步长 · 8 / 16 / 32")

architecture("architecture-weed", [
    ("图像输入", "RGB  ·  640 × 640", "缩放与归一化"),
    ("主干特征", "PP-LCNet × 2.0", "轻量化深度可分离卷积"),
    ("特征融合", "LCPAN", "生成 4 个检测尺度"),
    ("检测头", "PicoHeadV2", "12 类分类与边界框回归"),
], GREEN, "#eaf4ed", "特征步长 · 8 / 16 / 32 / 64")
