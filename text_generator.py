"""图型模板注册表（modules/chart_templates.py）。

按 SPEC §4 固定顺序注册 8 个图型模板。所有面向用户的说明文字均遵守
SPEC §1「通俗语言铁律」：外行能照着整理自己的数据，统计术语首次出现
时紧跟白话解释。
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ChartTemplate:
    id: str                     # 全局唯一键
    name_cn: str                # 通俗名称
    one_liner_cn: str           # 一句话定位（什么时候选它）
    example_image: str          # assets/examples/xxx.png
    modes: tuple[str, ...]      # ("raw","summary") 子集
    raw_schema_cn: str          # 原始数据结构白话说明（列数/每列含义/示例片段）
    summary_schema_cn: str      # 绘图数据结构白话说明
    default_errorbar: str       # "sd"/"se"/"ci95"/"none"
    supports_scatter: bool = False
    notes_cn: str = ""          # 额外白话提醒


TEMPLATES: list[ChartTemplate] = [
    # 1 ───────────────────────────────────────────── grouped_pct_bar
    ChartTemplate(
        id="grouped_pct_bar",
        name_cn="百分比柱状图（分组/单组）",
        one_liner_cn="比较各组的“比例/发生率/应答率”，比如治疗组和安慰剂组各有多少比例的患者达标。",
        example_image="assets/examples/grouped_pct_bar.png",
        modes=("raw", "summary"),
        raw_schema_cn=(
            "需要 2 列：\n"
            "第 1 列是分组（如“治疗组/安慰剂组”）；\n"
            "第 2 列是结局（如“是/否”，表示这位患者是否达标）。\n"
            "每一行代表一位患者。软件会自动数出每组“是”的比例。\n\n"
            "示例片段：\n"
            "| group | outcome |\n"
            "|---|---|\n"
            "| 治疗A组 | 是 |\n"
            "| 安慰剂组 | 否 |\n"
            "| 治疗A组 | 否 |\n"
            "| 治疗B组 | 是 |"
        ),
        summary_schema_cn=(
            "需要 3 列（你已经自己统计好人数时使用）：\n"
            "第 1 列是分组名称；\n"
            "第 2 列是该组“发生结局的人数”（如达标人数）；\n"
            "第 3 列是该组“总人数”。\n"
            "每一行代表一个组，软件自动算出百分比。\n\n"
            "示例片段：\n"
            "| group | responders | total |\n"
            "|---|---|---|\n"
            "| 治疗A组 | 12 | 17 |\n"
            "| 治疗B组 | 9 | 17 |\n"
            "| 安慰剂组 | 4 | 16 |"
        ),
        default_errorbar="ci95",
        notes_cn="结局列只能有两种取值（如“是/否”）。若个别患者结局缺失，软件默认按“非缺失人数”为分母计算百分比。",
    ),
    # 2 ───────────────────────────────────────────── mean_bar_scatter
    ChartTemplate(
        id="mean_bar_scatter",
        name_cn="均值柱状图（可叠加数据点）",
        one_liner_cn="比较各组某个连续指标的平均水平，比如评分、血压、药物浓度。",
        example_image="assets/examples/mean_bar_scatter.png",
        modes=("raw", "summary"),
        raw_schema_cn=(
            "需要 2 列：\n"
            "第 1 列是分组（如“对照组/低剂量组/高剂量组”）；\n"
            "第 2 列是数值指标（如量表评分），必须是数字。\n"
            "每一行代表一位患者。软件自动计算每组的平均值和误差棒。\n\n"
            "示例片段：\n"
            "| group | score |\n"
            "|---|---|\n"
            "| 对照组 | 66.2 |\n"
            "| 低剂量组 | 73.5 |\n"
            "| 高剂量组 | 80.1 |\n"
            "| 对照组 | 71.8 |"
        ),
        summary_schema_cn=(
            "需要 4 列（你已经自己算好统计量时使用）：\n"
            "第 1 列是分组名称；\n"
            "第 2 列是该组的平均值（mean）；\n"
            "第 3 列是误差值：标准差（SD，反映数据本身的离散程度）或标准误（SE，反映平均值估计的精确度），选哪种在第 3 步声明；\n"
            "第 4 列是该组人数 n。\n"
            "每一行代表一个组。\n\n"
            "示例片段：\n"
            "| group | mean | sd | n |\n"
            "|---|---|---|---|\n"
            "| 对照组 | 67.8 | 8.6 | 15 |\n"
            "| 低剂量组 | 74.2 | 9.1 | 15 |\n"
            "| 高剂量组 | 79.5 | 8.2 | 15 |"
        ),
        default_errorbar="sd",
        supports_scatter=True,
        notes_cn="原始数据模式下可勾选“叠加数据点”，让读者看到每位患者的真实数值，期刊审稿人通常更喜欢。",
    ),
    # 3 ───────────────────────────────────────────── change_bar
    ChartTemplate(
        id="change_bar",
        name_cn="变化值柱状图",
        one_liner_cn="展示治疗前后“相对基线的变化量”，常为负值（柱子朝下），比如评分较治疗前下降了多少。",
        example_image="assets/examples/change_bar.png",
        modes=("raw", "summary"),
        raw_schema_cn=(
            "需要 3 列：\n"
            "第 1 列是分组（如“干预组/对照组”）；\n"
            "第 2 列是基线数值（治疗前的测量值）；\n"
            "第 3 列是治疗后数值（如第 12 周的测量值）。\n"
            "每一行代表一位患者，软件自动计算“治疗后 − 基线”的变化值。\n\n"
            "示例片段：\n"
            "| group | score_baseline | score_week12 |\n"
            "|---|---|---|\n"
            "| 干预组 | 52.3 | 43.1 |\n"
            "| 对照组 | 49.8 | 48.5 |\n"
            "| 干预组 | 47.6 | 41.2 |\n"
            "| 对照组 | 55.1 | 52.9 |"
        ),
        summary_schema_cn=(
            "需要 4 列（你已经自己算好统计量时使用）：\n"
            "第 1 列是分组名称；\n"
            "第 2 列是该组的平均变化值（负值表示较治疗前下降）；\n"
            "第 3 列是误差值：标准差（SD，反映数据离散程度）或标准误（SE，反映平均值估计的精确度），选哪种在第 3 步声明；\n"
            "第 4 列是该组人数 n。\n"
            "每一行代表一个组。\n\n"
            "示例片段：\n"
            "| group | mean_change | se | n |\n"
            "|---|---|---|---|\n"
            "| 干预组 | -8.2 | 1.3 | 15 |\n"
            "| 对照组 | -1.9 | 1.1 | 15 |"
        ),
        default_errorbar="se",
        notes_cn="变化值为负时柱子朝下，这是正常现象，表示指标较治疗前下降（很多场景下降代表好转）。",
    ),
    # 4 ───────────────────────────────────────────── waterfall
    ChartTemplate(
        id="waterfall",
        name_cn="瀑布图",
        one_liner_cn="每位患者一根柱，按变化大小从高到低排列，常见于肿瘤缩小程度展示。",
        example_image="assets/examples/waterfall.png",
        modes=("raw",),
        raw_schema_cn=(
            "需要 2 列，可选第 3 列：\n"
            "第 1 列是个体编号（如患者 ID，仅用于标识，不参与计算）；\n"
            "第 2 列是该个体的变化值（如肿瘤较基线缩小的百分比，缩小填负数、增大填正数）；\n"
            "第 3 列（可选）是亚组（如“肝转移/无肝转移”），用于给柱子着色。\n"
            "每一行代表一位患者。\n\n"
            "示例片段：\n"
            "| patient_id | change | subgroup |\n"
            "|---|---|---|\n"
            "| P01 | -62.5 | 无肝转移 |\n"
            "| P02 | -31.8 | 肝转移 |\n"
            "| P03 | 12.4 | 肝转移 |\n"
            "| P04 | -45.0 | 无肝转移 |"
        ),
        summary_schema_cn=(
            "本图型只支持“原始数据”：瀑布图必须一个个体一根柱，"
            "汇总后的平均值无法还原每根柱子，请改用个体级数据。"
        ),
        default_errorbar="none",
        notes_cn="柱子会按变化值从好到差自动排序；肿瘤研究常加一条 -30% 参考线（大致对应“部分缓解”的界值）。",
    ),
    # 5 ───────────────────────────────────────────── stacked_bar
    ChartTemplate(
        id="stacked_bar",
        name_cn="堆积柱状图（含百分比堆积）",
        one_liner_cn="展示构成比：每组内部各类别（如疗效评级）各占多少比例。",
        example_image="assets/examples/stacked_bar.png",
        modes=("raw", "summary"),
        raw_schema_cn=(
            "需要 2 列：\n"
            "第 1 列是分组（如不同治疗方案）；\n"
            "第 2 列是类别（如疗效评级：完全缓解/部分缓解/疾病稳定/疾病进展）。\n"
            "每一行代表一位患者，软件自动数出每组内每个类别的人数并堆叠。\n\n"
            "示例片段：\n"
            "| group | response |\n"
            "|---|---|\n"
            "| A方案 | 完全缓解 |\n"
            "| 对照组 | 疾病稳定 |\n"
            "| A方案 | 部分缓解 |\n"
            "| B方案 | 疾病进展 |"
        ),
        summary_schema_cn=(
            "需要 3 列（你已经自己数好人数时使用，即“交叉频数表”的长表形式）：\n"
            "第 1 列是分组名称；\n"
            "第 2 列是类别名称；\n"
            "第 3 列是“该组中属于该类别的人数”。\n"
            "每一行代表一种“组 × 类别”的组合（如 5 组 × 4 类 = 20 行）。\n\n"
            "示例片段：\n"
            "| group | category | count |\n"
            "|---|---|---|\n"
            "| A方案 | 完全缓解 | 3 |\n"
            "| A方案 | 部分缓解 | 4 |\n"
            "| 对照组 | 疾病进展 | 4 |\n"
            "| 对照组 | 疾病稳定 | 3 |"
        ),
        default_errorbar="none",
        notes_cn="可切换为“百分比堆积”（每组都拉满到 100%），便于比较构成比。注意：JAMA 期刊明确不接受堆积图，选该期刊时软件会提醒你换图型。",
    ),
    # 6 ───────────────────────────────────────────── histogram
    ChartTemplate(
        id="histogram",
        name_cn="直方图（分布图）",
        one_liner_cn="看一个连续指标的“分布形状”：数值集中在哪、是否大致对称、有没有极端值。",
        example_image="assets/examples/histogram.png",
        modes=("raw",),
        raw_schema_cn=(
            "只需要 1 列：\n"
            "一个连续数值指标（如 BMI、年龄、住院天数），必须是数字。\n"
            "每一行代表一位患者，软件自动把数值分成若干区间并数出每个区间有多少人。\n\n"
            "示例片段：\n"
            "| bmi |\n"
            "|---|\n"
            "| 23.4 |\n"
            "| 27.8 |\n"
            "| 21.9 |\n"
            "| 25.1 |"
        ),
        summary_schema_cn=(
            "本图型只支持“原始数据”：直方图需要每位患者的原始数值才能分区间计数，"
            "汇总数据无法绘制。"
        ),
        default_errorbar="none",
        notes_cn="用它判断数据是否大致呈“钟形”（中间多、两头少，即常说的正态分布），这决定后续该选平均值检验还是排序检验。",
    ),
    # 7 ───────────────────────────────────────────── simple_bar
    ChartTemplate(
        id="simple_bar",
        name_cn="简单描述柱状图",
        one_liner_cn="各类别数值的直接对比（如各年份病例数、各科室门诊量），不做统计检验。",
        example_image="assets/examples/simple_bar.png",
        modes=("summary",),
        raw_schema_cn=(
            "本图型只支持“绘图数据”：它只做描述性对比，不需要个体级原始数据，"
            "直接把每个类别的数值整理好上传即可。"
        ),
        summary_schema_cn=(
            "需要 2 列：\n"
            "第 1 列是类别名称（如年份、科室、地区）；\n"
            "第 2 列是该类别的数值（如病例数）。\n"
            "每一行代表一个类别。\n\n"
            "示例片段：\n"
            "| year | cases |\n"
            "|---|---|\n"
            "| 2005 | 132 |\n"
            "| 2006 | 145 |\n"
            "| 2007 | 128 |\n"
            "| 2008 | 160 |"
        ),
        default_errorbar="none",
        notes_cn="纯描述性展示，软件不会对它做统计检验，适合放在论文或报告的“基本情况”部分。",
    ),
    # 8 ───────────────────────────────────────────── rate_ci_hbar
    ChartTemplate(
        id="rate_ci_hbar",
        name_cn="率+95%置信区间横向条形图",
        one_liner_cn="比较各亚组某事件的“发生率”及其精确度（区间越窄说明估计越准）。",
        example_image="assets/examples/rate_ci_hbar.png",
        modes=("raw", "summary"),
        raw_schema_cn=(
            "需要 2 列：\n"
            "第 1 列是亚组（如“<65岁男性”“≥65岁女性”）；\n"
            "第 2 列是结局（如“是/否”，表示这位患者是否发生该事件）。\n"
            "每一行代表一位患者。软件自动为每个亚组算出发生率，并给出 95% 置信区间"
            "（95%CI，通俗说就是“真实发生率最可能落在的范围”）。\n\n"
            "示例片段：\n"
            "| subgroup | outcome |\n"
            "|---|---|\n"
            "| <65岁男性A中心 | 是 |\n"
            "| ≥65岁女性B中心 | 否 |\n"
            "| <65岁女性A中心 | 否 |\n"
            "| ≥65岁男性A中心 | 是 |"
        ),
        summary_schema_cn=(
            "需要 3 列（你已经自己统计好人数时使用）：\n"
            "第 1 列是亚组名称；\n"
            "第 2 列是该亚组“发生事件的人数 x”；\n"
            "第 3 列是该亚组“总人数 N”。\n"
            "每一行代表一个亚组，软件自动计算率（x/N）及 95% 置信区间。\n\n"
            "示例片段：\n"
            "| subgroup | x | N |\n"
            "|---|---|---|\n"
            "| <65岁男性A中心 | 2 | 6 |\n"
            "| ≥65岁女性B中心 | 1 | 6 |\n"
            "| ≥65岁男性A中心 | 3 | 6 |"
        ),
        default_errorbar="ci95",
        notes_cn="横向排列在亚组较多时更易读；通常会在“总体发生率”处加一条竖直参考线，方便看出哪些亚组高于或低于整体。",
    ),
]

TEMPLATE_MAP: dict[str, ChartTemplate] = {t.id: t for t in TEMPLATES}

# 供其他模块快速校验：注册表顺序必须与 SPEC §4 一致
EXPECTED_ORDER: tuple[str, ...] = (
    "grouped_pct_bar",
    "mean_bar_scatter",
    "change_bar",
    "waterfall",
    "stacked_bar",
    "histogram",
    "simple_bar",
    "rate_ci_hbar",
)
assert tuple(t.id for t in TEMPLATES) == EXPECTED_ORDER, "模板顺序与 SPEC §4 不一致"
