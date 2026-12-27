"""Render the website charts from the checked project records.

Sources: docs/logs/*.log (training curves), docs/评测结果汇总.md (per-class AP,
thresholds, capacity), agripest/qat_export/qat_eval_result.md (QAT), the
133-image paired weed PTQ evaluation, 文档/数据溯源审计.md (latency), and
configs/*.yml (architecture).
"""
from pathlib import Path
import re

import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Patch
import numpy as np

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / ".zcode-site/stage/assets/charts"
OUT.mkdir(parents=True, exist_ok=True)

# Site palette (assets/site.css): pest engine blue, weed engine green, rust for references.
INK, MUTED, LINE, GRID = "#172a22", "#496056", "#d8e2da", "#e7ece6"
PEST, PEST_SOFT = "#365c82", "#c9d6e3"
WEED, WEED_SOFT = "#1c5943", "#c5dccd"
RUST, GRAY = "#965032", "#8b9a91"
mpl.rcParams.update({
    "font.family": ["Microsoft YaHei", "DejaVu Sans"],
    "font.size": 13, "axes.titlesize": 14, "axes.labelsize": 13,
    "xtick.labelsize": 12, "ytick.labelsize": 13,
    "axes.labelcolor": MUTED, "axes.edgecolor": LINE, "axes.linewidth": 1,
    "axes.spines.right": False, "axes.spines.top": False, "axes.spines.left": False,
    "axes.axisbelow": True, "grid.color": GRID, "grid.linewidth": 1,
    "text.color": INK, "xtick.color": MUTED, "ytick.color": INK,
    "xtick.major.size": 0, "ytick.major.size": 0, "xtick.major.pad": 7, "ytick.major.pad": 8,
    "legend.frameon": False, "axes.unicode_minus": False,
})
W = 7.2  # inches; 1080 px at 150 dpi, shown at about 540 px in a half-width card


def save(fig, name):
    fig.savefig(OUT / f"{name}.webp", dpi=150, facecolor="white", pil_kwargs={"lossless": True})
    plt.close(fig)


def panel_title(ax, text, color=INK):
    ax.set_title(text, loc="left", fontweight="bold", color=color, pad=10)


def note(fig, text):
    fig.text(0.012, 0.012, text, color=MUTED, fontsize=11, ha="left", va="bottom")


def training_data(token):
    pairs, epoch = [], 0
    log = (REPO / "docs/logs" / f"train_{token}.log").read_text(encoding="utf-8", errors="replace")
    for line in log.splitlines():
        if match := re.search(r"Epoch:\s*\[(\d+)\]", line):
            epoch = int(match[1]) + 1
        if match := re.search(r"Best test bbox ap is (\d+\.\d+)", line):
            pairs.append((epoch, float(match[1])))
    return np.array(pairs).T


# 1. Training: best-so-far validation mAP@0.50:0.95, labelled at the line ends.
fig, panels = plt.subplots(2, 1, figsize=(W, 6.6), layout="constrained")
for ax, name, series, ylim in [
    (panels[0], "病虫害引擎", [("ppyoloe_s", "S", PEST), ("ppyoloe_m", "M", RUST)], (.32, .445)),
    (panels[1], "棉田杂草引擎", [("picodet_l_agriweed", "PicoDet-L", WEED)], (.34, .90)),
]:
    panel_title(ax, name)
    for token, label, color in series:
        x, y = training_data(token)
        first = int(np.argmax(y >= y.max()))
        ax.step(x, y, where="post", color=color, linewidth=2.4)
        ax.plot(x[first], y[first], "o", color=color, markersize=7)
        ax.annotate(f"{label}  {y.max():.3f}（第 {int(x[first])} 轮）", (x[first], y[first]),
                    xytext=(6, -16 if label == "S" else 8), textcoords="offset points",
                    color=color, fontsize=12, fontweight="bold")
    ax.set(ylim=ylim, ylabel="mAP@0.50:0.95")
    ax.grid(axis="y")
panels[0].set_xlim(0, 305)
panels[1].set_xlim(0, 152)
panels[1].set_xlabel("训练轮次")
note(fig, "纵轴为验证集历史最佳值；S / M 训练 100 / 300 轮，杂草模型在第 110 轮后早停。")
fig.get_layout_engine().set(h_pad=.12, rect=(0, .04, 1, .96))
save(fig, "training")

# 2. Capacity: training-chain validation best for the three pest models.
models = ["PicoDet-L\n前代基线", "PP-YOLOE+_S\n交付模型", "PP-YOLOE+_M\n约 3 倍参数"]
metrics = [("mAP@0.50", [.604, .639, .642], PEST, "o"), ("mAP@0.50:0.95", [.369, .421, .426], GRAY, "s")]
fig, ax = plt.subplots(figsize=(W, 4.6), layout="constrained")
x = np.arange(3)
for label, values, color, marker in metrics:
    ax.plot(x, values, color=color, linewidth=2.2, marker=marker, markersize=8)
    for xi, v in zip(x, values):
        ax.annotate(f"{v:.3f}", (xi, v), xytext=(0, 10), textcoords="offset points",
                    ha="center", color=color, fontsize=12)
    ax.annotate(label, (2, values[-1]), xytext=(14, 0), textcoords="offset points",
                va="center", color=color, fontsize=12, fontweight="bold")
for x0, text in [(.5, "换架构\n+3.5 / +5.2 点"), (1.5, "加参数\n+0.3 / +0.5 点")]:
    ax.text(x0, .515, text, ha="center", va="center", color=MUTED, fontsize=12, linespacing=1.4)
ax.set(xlim=(-.3, 2.95), ylim=(.33, .7), xticks=x, xticklabels=models, ylabel="验证集最佳成绩")
ax.tick_params(axis="x", labelcolor=INK)
ax.grid(axis="y")
note(fig, "训练链路验证集；三组训练设置不完全相同，仅作选型参考。")
fig.get_layout_engine().set(rect=(0, .05, 1, .95))
save(fig, "capacity")

# 3. Pest per-class AP50, deployment chain, val (1,324) vs test (658), sorted by val.
pest = [
    ("蝼蛄", .997, .983), ("叶蝉", .995, .989), ("玉米螟", .920, .897),
    ("蚜虫", .873, .837), ("甜菜夜蛾", .870, .908), ("玉米大斑病", .743, .901),
    ("番茄晚疫病", .721, .690), ("壳针孢叶斑", .633, .662), ("马铃薯晚疫病", .588, .310),
    ("健康叶", .493, .600), ("番茄叶霉", .386, .479), ("马铃薯早疫病", .327, .525),
    ("细菌性斑点", .288, .193), ("番茄早疫病", .243, .101),
]
labels, val, test = zip(*pest)
y = np.arange(len(labels))
fig, ax = plt.subplots(figsize=(W, 7.0), layout="constrained")
ax.axhspan(-.5, 4.5, color="#f3f6f1", zorder=0)
ax.hlines(y, val, test, color="#b8c5bd", linewidth=2.2, zorder=1)
ax.scatter(val, y, color=PEST, s=58, zorder=3)
ax.scatter(test, y, facecolor="white", edgecolor=RUST, linewidth=1.8, marker="D", s=46, zorder=4)
for row, (v, t) in enumerate(zip(val, test)):
    ax.text(1.11, row, f"{v:.3f}", ha="center", va="center", color=PEST, fontsize=12)
    ax.text(1.27, row, f"{t:.3f}", ha="center", va="center", color=RUST, fontsize=12)
ax.text(1.11, -1.05, "● 验证集", ha="center", color=PEST, fontsize=12, fontweight="bold")
ax.text(1.27, -1.05, "◇ 测试集", ha="center", color=RUST, fontsize=12, fontweight="bold")
ax.text(.015, 0, "害虫 5 类", va="center", color=MUTED, fontsize=11)
ax.text(.015, 5, "病害 8 类与健康叶", va="center", color=MUTED, fontsize=11)
ax.set(xlim=(0, 1.35), ylim=(len(y) - .45, -1.6), yticks=y, yticklabels=labels, xlabel="AP@0.50")
ax.set_xticks(np.arange(0, 1.01, .2), [f"{v:.1f}" for v in np.arange(0, 1.01, .2)])
ax.grid(axis="x")
ax.spines["bottom"].set_bounds(0, 1)
note(fig, "导出部署链路；测试集 658 张中有 52 张与训练集近重复（pHash≤4）。")
fig.get_layout_engine().set(rect=(0, .035, 1, .965))
save(fig, "pest-ap")

# 4. Weed per-class AP50 on the stratified 853-image test set.
weed = [
    ("镰荚决明", .979), ("牵牛花属", .954), ("鳢肠", .946), ("长序苋", .940),
    ("刺黄花稔", .936), ("长芒苋", .924), ("牛筋草", .911), ("斑地锦", .902),
    ("马齿苋", .891), ("裂叶酸浆", .881), ("豚草", .868), ("粟米草", .856),
]
labels, scores = zip(*weed)
overall = .9156
y = np.arange(len(labels))
fig, ax = plt.subplots(figsize=(10.8, 5.2), layout="constrained")
ax.vlines(overall, -.6, len(y) - .45, color=RUST, linewidth=1.6, zorder=1)
ax.text(overall, -1.0, f"整体 mAP@0.50 = {overall:.4f}", ha="center", color=RUST, fontsize=12, fontweight="bold")
ax.hlines(y, .80, scores, color=WEED_SOFT, linewidth=3, zorder=2)
ax.scatter(scores, y, color=WEED, s=70, zorder=3)
for row, score in enumerate(scores):
    left = score < overall < score + .006
    ax.annotate(f"{score:.3f}", (score, row), xytext=(-9 if left else 9, 0), textcoords="offset points",
                ha="right" if left else "left", va="center", fontsize=12)
ax.set(xlim=(.80, 1.0), ylim=(len(y) - .45, -1.55), yticks=y, yticklabels=labels, xlabel="AP@0.50")
ax.set_xticks(np.arange(.80, 1.001, .04), [f"{v:.2f}" for v in np.arange(.80, 1.001, .04)])
ax.grid(axis="x")
note(fig, "PP-PicoDet-L · 分层测试集 853 张 · 横轴从 0.80 开始 · 测试集与训练集含同批次采集图像。")
fig.get_layout_engine().set(rect=(0, .04, 1, .96))
save(fig, "weed-ap")

# 5. Quantization: FP32 -> INT8 on the same images, drop in percentage points.
fig, panels = plt.subplots(2, 1, figsize=(W, 5.6), layout="constrained")
for ax, name, color, soft, rows in [
    (panels[0], "病虫害 · QAT · 验证集 1,324 张", PEST, PEST_SOFT,
     [("mAP@0.50", .6483, .6393), ("mAP@0.50:0.95", .4267, .4160)]),
    (panels[1], "棉田杂草 · PTQ · 同一批 133 张测试图", WEED, WEED_SOFT,
     [("mAP@0.50", .9271227561, .2276071151), ("mAP@0.50:0.95", .8293494847, .1692845603)]),
]:
    panel_title(ax, name, color)
    for row, (metric, fp32, int8) in enumerate(rows):
        ax.barh(row, fp32, height=.62, color=soft, zorder=1)
        ax.plot([int8, int8], [row - .31, row + .31], color=color, linewidth=3, zorder=3)
        drop = (round(fp32, 4) - round(int8, 4)) * 100
        ax.text(1.04, row - .12, f"{fp32:.4f} → {int8:.4f}", va="center", fontsize=12)
        ax.text(1.04, row + .2, f"下降 {drop:.2f} 点", va="center", color=RUST if drop > 5 else MUTED,
                fontsize=12, fontweight="bold")
    ax.set(xlim=(0, 1.5), ylim=(1.55, -.55), yticks=[0, 1], yticklabels=[r[0] for r in rows])
    ax.set_xticks(np.arange(0, 1.01, .2), [f"{v:.1f}" for v in np.arange(0, 1.01, .2)])
    ax.spines["bottom"].set_bounds(0, 1)
    ax.grid(axis="x")
note(fig, "浅色条为 FP32，深色竖线为 INT8；病虫 QAT 体积 30.28 MB → 7.87 MB。")
fig.get_layout_engine().set(h_pad=.1, rect=(0, .045, 1, .955))
save(fig, "quantization")

# 6. Threshold: pest validation box-level precision and recall at IoU 0.50.
threshold = np.array([.20, .35, .50, .80])
precision = [.389, .678, .840, .958]
recall = [.905, .832, .744, .330]
fig, ax = plt.subplots(figsize=(W, 4.6), layout="constrained")
ax.axvspan(.335, .365, color="#f1f3e3", zorder=0)
ax.text(.35, 1.035, "默认 0.35", ha="center", color=MUTED, fontsize=12)
for scores, label, color, marker, offsets in [
    (precision, "精确率", PEST, "o", [-20, -20, 11, 11]),
    (recall, "召回率", RUST, "s", [11, 11, -21, -21]),
]:
    ax.plot(threshold, scores, marker=marker, markersize=8, linewidth=2.2, color=color)
    for a, b, off in zip(threshold, scores, offsets):
        ax.annotate(f"{b:.3f}", (a, b), xytext=(0, off), textcoords="offset points",
                    ha="center", color=color, fontsize=12)
    ax.annotate(label, (threshold[-1], scores[-1]), xytext=(14, 0), textcoords="offset points",
                va="center", color=color, fontsize=12, fontweight="bold")
ax.set(xlim=(.15, .9), ylim=(.25, 1.08), xticks=threshold, xticklabels=["0.20", "0.35", "0.50", "0.80"],
       xlabel="置信度阈值", ylabel="逐框比例")
ax.grid(axis="y")
note(fig, "病虫验证集 1,324 张，IoU ≥ 0.50 逐框匹配；点之间的连线仅示意走势。")
fig.get_layout_engine().set(rect=(0, .05, 1, .95))
save(fig, "threshold")

# 7. Latency: forward-only and full-chain timings are different measurements, shown separately.
rows = [
    ("病虫 PicoDet-L（前代）", 47.3, False, PEST, "mAP@0.50 0.6164 · val 部署链路"),
    ("病虫 PP-YOLOE+_S", 214, True, PEST, "mAP@0.50 0.648 · val 部署链路"),
    ("病虫 PP-YOLOE+_M", 290, False, PEST, "mAP@0.50 0.642 · val 训练链路"),
    ("杂草 PP-PicoDet-L", 45.6, False, WEED, "mAP@0.50 0.9156 · 分层 test"),
]
fig, ax = plt.subplots(figsize=(W, 4.6), layout="constrained")
y = np.arange(len(rows))
for row, (name, ms, full, color, acc) in zip(y, rows):
    ax.barh(row, ms, height=.56, color="white" if full else color, edgecolor=color,
            hatch="///" if full else None, linewidth=1.6)
    ax.text(ms + 6, row - .05, f"{ms:g} ms", va="center", fontsize=12, fontweight="bold", color=color)
    ax.text(ms + 6, row + .3, acc, va="center", fontsize=11, color=MUTED)
ax.set(xlim=(0, 560), ylim=(len(rows) - .4, -.6), yticks=y, yticklabels=[r[0] for r in rows],
       xlabel="CPU 延迟（ms / 图）")
ax.set_xticks(range(0, 301, 100))
ax.spines["bottom"].set_bounds(0, 300)
ax.grid(axis="x")
fig.legend(handles=[Patch(facecolor=GRAY, edgecolor=GRAY, label="纯前向 · 60 图中位数"),
                    Patch(facecolor="white", edgecolor=GRAY, hatch="///", label="全链路 · 含前后处理")],
           loc="upper left", ncol=2, fontsize=12, bbox_to_anchor=(.01, 1.0))
note(fig, "MKLDNN 4 线程，640×640；两种计时口径不可直接比较。")
fig.get_layout_engine().set(rect=(0, .05, 1, .9))
save(fig, "efficiency")


# 8-9. Architecture, from configs/*.yml: backbone, neck, detection levels and head.
def architecture(name, color, soft, backbone, neck, head, strides):
    fig, ax = plt.subplots(figsize=(W, 7.4))
    fig.subplots_adjust(0, 0, 1, 1)
    ax.set(xlim=(0, 10), ylim=(0, 12.4))
    ax.axis("off")

    def block(y, role, title, detail, h=1.25, hi=False):
        ax.add_patch(FancyBboxPatch((.5, y), 9, h, boxstyle="round,pad=0,rounding_size=.18",
                                    linewidth=1.2 if hi else .9, edgecolor=color if hi else LINE,
                                    facecolor=soft if hi else "#f7f9f6"))
        ax.text(.85, y + h / 2, role, va="center", fontsize=12, color=color, fontweight="bold")
        ax.text(3.0, y + h * .64, title, va="center", fontsize=14, fontweight="bold")
        ax.text(3.0, y + h * .27, detail, va="center", fontsize=12, color=MUTED)

    def arrow(y0, y1, x=5):
        ax.annotate("", (x, y1), (x, y0), arrowprops={"arrowstyle": "-|>", "color": color, "lw": 1.2})

    block(10.9, "输入", "RGB 图像 · 640 × 640", "缩放、归一化")
    arrow(10.9, 10.35)
    block(9.1, "主干", *backbone)
    arrow(9.1, 8.55)
    block(7.3, "特征融合", *neck)
    # Detection levels: square size follows the grid size (640 / stride).
    n = len(strides)
    centers = np.linspace(1.6, 8.4, n) if n == 4 else np.linspace(2.2, 7.8, n)
    for cx, s in zip(centers, strides):
        grid = 640 // s
        side = .35 + 1.25 * grid / 80
        ax.add_patch(FancyBboxPatch((cx - side / 2, 5.55 - side / 2), side, side,
                                    boxstyle="round,pad=0,rounding_size=.05",
                                    facecolor=soft, edgecolor=color, linewidth=1))
        ax.text(cx, 4.45, f"步长 {s}", ha="center", fontsize=12, fontweight="bold", color=color)
        ax.text(cx, 3.95, f"{grid} × {grid}", ha="center", fontsize=12, color=MUTED)
        ax.plot([5, cx], [7.3, 5.55 + side / 2], color=LINE, linewidth=1.2, zorder=0)
        ax.annotate("", (cx, 3.15), (cx, 3.75), arrowprops={"arrowstyle": "-|>", "color": color, "lw": 1})
    block(1.85, "检测头", *head, hi=True)
    arrow(1.85, 1.3)
    ax.text(5, .85, "NMS 去重 → 位置 / 类别 / 置信度", ha="center", va="center",
            fontsize=13, fontweight="bold", color=color)
    save(fig, name)


architecture("architecture-pest", PEST, "#eef3f8",
             ("CSPResNet", "depth 0.33 · width 0.50"),
             ("CustomCSPPAN", "含 SPP，融合 3 个尺度"),
             ("PPYOLOEHead", "14 类分类 + 边界框回归"), [8, 16, 32])
architecture("architecture-weed", WEED, "#eaf4ed",
             ("PP-LCNet × 2.0", "轻量深度可分离卷积"),
             ("LCPAN", "160 通道，扩展到 4 个尺度"),
             ("PicoHeadV2", "12 类分类 + 边界框回归"), [8, 16, 32, 64])
