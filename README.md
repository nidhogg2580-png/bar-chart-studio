"""app.py — BarChart Studio（柱状图绘制工作室）Streamlit 主入口【coder D】

SPEC §3 的 5 步向导：
    1. 选图型 → 2. 选数据形式并上传 → 3. 列角色 + 统计方法
    → 4. 图形细节 + 期刊样式 → 5. 出图、生成文字与下载

通俗语言铁律：长文案统一取自 modules/sop_texts.py；
任何异常都用 st.error 白话提示，不把 traceback 暴露给用户。
"""

from __future__ import annotations

import os
import traceback

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from modules import chart_templates as ct
from modules import data_handler as dh
from modules import journal_styles as js
from modules import plot_engine as pe
from modules import sop_texts as sop
from modules import stats_engine as se
from modules import text_generator as tg

st.set_page_config(page_title="柱状图绘制工作室", layout="wide")

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))

# 误差棒语义 → 界面标签
ERRORBAR_LABELS = {
    "sd": "SD（标准差，反映数据离散程度）",
    "se": "SE（标准误，反映平均值估计的精确度）",
    "ci95": "95%CI（95% 置信区间）",
    "iqr": "IQR（四分位距，中间一半数据的范围）",
}

# 显著性标注样式 → 界面标签
SIG_LABELS = {
    "stars": "星号（* P<.05，** P<.01，*** P<.001）",
    "pvalue": "直接显示 P 值数值",
    "none": "不标注",
}

# 导出格式 key → (说明文案 key, 扩展名, MIME)
EXPORT_META = {
    "png300": ("png", "png", "image/png"),
    "pdf": ("pdf", "pdf", "application/pdf"),
    "svg": ("svg", "svg", "image/svg+xml"),
    "tiff1200": ("tiff", "tiff", "image/tiff"),
}

NO_SELECT = "（不选）"

# 做统计检验有意义的模板（原始数据模式才出现检验推荐）
TESTABLE_TEMPLATES = {"grouped_pct_bar", "mean_bar_scatter", "change_bar",
                      "stacked_bar", "rate_ci_hbar"}


# ---------------------------------------------------------------------------
# 会话状态初始化
# ---------------------------------------------------------------------------

def _init_state() -> None:
    defaults = {
        "step": 1,
        "template_id": None,
        "mode": None,
        "df": None,
        "df_sig": None,          # (文件名, 大小) 避免重复读入
        "roles": {},             # 列角色映射（含 err_col/n_col 两个界面专用角色）
        "test_method": "auto",
        "recommend": None,       # (方法key, 白话理由)
        "errorbar_semantic": None,
        "journal": "nejm",
        "opts": {},
        "fig_title": None,
    }
    for k, v in defaults.items():
        st.session_state.setdefault(k, v)


def _reset_downstream(keep_template: bool = True) -> None:
    """更换图型/数据后，清空下游状态（已上传数据与期刊选择保留）。"""
    st.session_state.roles = {}
    st.session_state.test_method = "auto"
    st.session_state.recommend = None
    st.session_state.errorbar_semantic = None
    st.session_state.opts = {}
    st.session_state.fig_title = None
    if not keep_template:
        st.session_state.template_id = None
        st.session_state.mode = None
        st.session_state.df = None
        st.session_state.df_sig = None


# ---------------------------------------------------------------------------
# 通用小组件
# ---------------------------------------------------------------------------

def _sidebar() -> None:
    step = st.session_state.step
    with st.sidebar:
        st.header("步骤进度")
        for i in range(1, 6):
            title = sop.STEP_TITLES[i]
            if i == step:
                st.markdown(f"**➤ {title}**")
            elif i < step:
                st.markdown(f"~~{title}~~ ✅")
            else:
                st.markdown(f"◻ {title}")
        tid = st.session_state.template_id
        if tid:
            tpl = ct.TEMPLATE_MAP[tid]
            st.divider()
            st.caption(f"当前图型：{tpl.name_cn}")
            mode = st.session_state.mode
            if mode:
                label = sop.DATA_MODE_RAW_LABEL if mode == "raw" else sop.DATA_MODE_SUMMARY_LABEL
                st.caption(f"数据形式：{label}")
        st.divider()
        with st.expander("常见问题（点开看看，少走弯路）"):
            for item in sop.FAQ:
                st.markdown(f"**问：{item['q']}**")
                st.markdown(item["a"])


def _nav(can_next: bool, block_hint: str = "") -> None:
    """每步底部的 上一步/下一步 按钮。"""
    step = st.session_state.step
    st.divider()
    if not can_next and block_hint:
        st.info(block_hint)
    c1, c2, _ = st.columns([1, 1, 6])
    with c1:
        if step > 1 and st.button("← 上一步", key=f"back_{step}"):
            st.session_state.step = step - 1
            st.rerun()
    with c2:
        if step < 5 and st.button("下一步 →", key=f"next_{step}",
                                  type="primary", disabled=not can_next):
            st.session_state.step = step + 1
            st.rerun()


def _template_header() -> None:
    """第 2~5 步顶部：当前图型的示例图 + 白话说明（SPEC §3）。"""
    tid = st.session_state.template_id
    if not tid:
        return
    tpl = ct.TEMPLATE_MAP[tid]
    with st.expander(f"当前图型：{tpl.name_cn}（示例图与说明）", expanded=False):
        cols = st.columns([1, 2])
        with cols[0]:
            _show_example_image(tpl)
        with cols[1]:
            st.markdown(f"**什么时候选它：** {tpl.one_liner_cn}")
            if tpl.notes_cn:
                st.caption(f"提醒：{tpl.notes_cn}")


def _show_example_image(tpl: ct.ChartTemplate) -> None:
    path = tpl.example_image
    if not os.path.isabs(path):
        path = os.path.join(PROJECT_ROOT, path)
    if os.path.isfile(path):
        st.image(path, width="stretch")
    else:
        st.info("（示例图片暂未放入，不影响使用）")


def _friendly_error(prefix: str, exc: Exception) -> None:
    """统一的白话错误提示，不暴露 traceback。"""
    msg = str(exc).strip() or exc.__class__.__name__
    st.error(f"{prefix}：{msg}\n\n如果看不懂这条提示，可以截图后对照左侧「常见问题」，"
             "或检查数据文件后重试。")


def _mode_label(mode: str) -> str:
    return sop.DATA_MODE_RAW_LABEL if mode == "raw" else sop.DATA_MODE_SUMMARY_LABEL


# ---------------------------------------------------------------------------
# 列角色规格（按模板 × 数据形式动态生成）
# ---------------------------------------------------------------------------

def _role_specs(tid: str, mode: str) -> list[dict]:
    """返回列角色下拉框规格列表：key/label/kind("cat"|"num")/required。

    err_col / n_col 是界面专用角色：分析前把对应列改名为 plot_df 约定的
    err_low/err_high/n，不改变任何模块接口。
    """
    if tid == "grouped_pct_bar":
        if mode == "raw":
            return [
                dict(key="group_col", label="分组列（如治疗组/安慰剂组；单组比例可不选）",
                     kind="cat", required=False),
                dict(key="y_col", label="结局列（记录每位患者是否发生某事件，只有两种取值，如 是/否）",
                     kind="cat", required=True),
            ]
        return [
            dict(key="category_col", label="分组名称列", kind="cat", required=True),
            dict(key="y_col", label="发生数列（每组发生结局的人数）", kind="num", required=True),
            dict(key="baseline_col", label="总人数列（每组总人数）", kind="num", required=True),
        ]
    if tid == "mean_bar_scatter":
        if mode == "raw":
            return [
                dict(key="group_col", label="分组列（如对照组/低剂量组/高剂量组）",
                     kind="cat", required=False),
                dict(key="y_col", label="指标列（连续数值，如评分、浓度）", kind="num", required=True),
            ]
        return [
            dict(key="category_col", label="分组名称列", kind="cat", required=True),
            dict(key="y_col", label="均值列（每组平均值）", kind="num", required=True),
            dict(key="err_col", label="误差值列（SD 或 SE，含义在下方声明；可选）",
                 kind="num", required=False),
            dict(key="n_col", label="每组人数列（n；可选）", kind="num", required=False),
        ]
    if tid == "change_bar":
        if mode == "raw":
            return [
                dict(key="group_col", label="分组列（如干预组/对照组；单组可不选）",
                     kind="cat", required=False),
                dict(key="baseline_col", label="基线列（治疗前的测量值）", kind="num", required=True),
                dict(key="y_col", label="治疗后列（后一次测量值）", kind="num", required=True),
            ]
        return [
            dict(key="category_col", label="分组名称列", kind="cat", required=True),
            dict(key="y_col", label="平均变化值列（负值表示较治疗前下降）", kind="num", required=True),
            dict(key="err_col", label="误差值列（SD 或 SE，含义在下方声明；可选）",
                 kind="num", required=False),
            dict(key="n_col", label="每组人数列（n；可选）", kind="num", required=False),
        ]
    if tid == "waterfall":
        return [
            dict(key="y_col", label="变化值列（每个个体一个数值，缩小/好转填负数）",
                 kind="num", required=True),
            dict(key="group_col", label="亚组列（可选，用于给柱子着不同颜色）",
                 kind="cat", required=False),
        ]
    if tid == "stacked_bar":
        if mode == "raw":
            return [
                dict(key="group_col", label="分组列（每一根柱子，如不同治疗方案）",
                     kind="cat", required=True),
                dict(key="category_col", label="构成类别列（堆叠的每一段，如疗效评级）",
                     kind="cat", required=True),
            ]
        return [
            dict(key="group_col", label="分组名称列（每一根柱子）", kind="cat", required=True),
            dict(key="category_col", label="类别名称列（堆叠的每一段）", kind="cat", required=True),
            dict(key="y_col", label="人数列（该组中属于该类别的人数）", kind="num", required=True),
        ]
    if tid == "histogram":
        return [dict(key="y_col", label="指标列（连续数值，如 BMI、年龄）",
                     kind="num", required=True)]
    if tid == "simple_bar":
        return [
            dict(key="category_col", label="类别列（如年份、科室）", kind="cat", required=True),
            dict(key="y_col", label="数值列（该类别的数值）", kind="num", required=True),
        ]
    if tid == "rate_ci_hbar":
        if mode == "raw":
            return [
                dict(key="group_col", label="亚组列（如“<65岁男性”）", kind="cat", required=True),
                dict(key="y_col", label="结局列（是否发生某事件，只有两种取值）",
                     kind="cat", required=True),
            ]
        return [
            dict(key="category_col", label="亚组名称列", kind="cat", required=True),
            dict(key="y_col", label="发生数列（该亚组发生事件的人数 x）", kind="num", required=True),
            dict(key="baseline_col", label="总数列（该亚组总人数 N）", kind="num", required=True),
        ]
    return []


def _column_options(df: pd.DataFrame, kind: str) -> list[str]:
    """按角色类型给出候选列；实在没有匹配类型时退回全部列，避免用户被卡死。"""
    types = dh.infer_columns(df)
    if kind == "num":
        pool = [c for c in df.columns if types.get(c) == "numeric"]
        # 小表里每行都不同的整数计数列会被推断成“编号列”，数值角色也应允许选择
        pool += [c for c in df.columns
                 if types.get(c) == "id_like" and pd.api.types.is_integer_dtype(df[c])]
    else:
        pool = [c for c in df.columns if types.get(c) in ("categorical", "id_like")]
    return pool or list(df.columns)


def _build_stats_cfg(roles: dict, mode: str) -> se.StatsConfig:
    """由界面角色与第 3 步选择构造 StatsConfig（不改动模块接口）。"""
    return se.StatsConfig(
        y_col=roles.get("y_col") or "",
        group_col=roles.get("group_col") or None,
        category_col=roles.get("category_col") or None,
        baseline_col=roles.get("baseline_col") or None,
        test_method=st.session_state.get("test_method", "auto"),
        denominator=st.session_state.get("denominator", "nonmissing"),
        errorbar_semantic=st.session_state.get("errorbar_semantic") or "sd",
        mode=mode,
    )


def _analysis_df(df: pd.DataFrame, roles: dict) -> pd.DataFrame:
    """绘图数据模式：把用户指定的误差值列/人数列改名为引擎约定的列名。"""
    d = df.copy()
    err_col = roles.get("err_col")
    if err_col and err_col in d.columns:
        d["err_low"] = pd.to_numeric(d[err_col], errors="coerce")
        d["err_high"] = pd.to_numeric(d[err_col], errors="coerce")
    n_col = roles.get("n_col")
    if n_col and n_col in d.columns:
        d["n"] = pd.to_numeric(d[n_col], errors="coerce")
    return d


def _do_analysis() -> se.AnalysisResult:
    """按当前会话状态执行统计分析（调用方需 try/except）。"""
    tid = st.session_state.template_id
    mode = st.session_state.mode
    roles = st.session_state.roles
    df = _analysis_df(st.session_state.df, roles)
    cfg = _build_stats_cfg(roles, mode)
    return se.run_analysis(df, tid, cfg)


def _build_annotations(result: se.AnalysisResult, sig_style: str) -> list[dict]:
    """把检验结果转成 render 的 annotations（仅两组间比较可画括号）。"""
    if sig_style == "none":
        return []
    anns: list[dict] = []
    for t in result.tests or []:
        groups = t.get("groups")
        if not groups or len(groups) != 2:
            continue
        p = t.get("p")
        if sig_style == "stars":
            text = t.get("stars") or "ns"
        else:
            try:
                text = "P<0.001" if float(p) < 0.001 else f"P={float(p):.3f}"
            except (TypeError, ValueError):
                text = "P 值无法计算"
        anns.append({"x1": str(groups[0]), "x2": str(groups[1]), "text": text, "level": 0})
    return anns


def _current_options(title: str = "") -> pe.PlotOptions:
    o = dict(st.session_state.get("opts") or {})
    o["title"] = title
    return pe.PlotOptions(**o)


def _render_figure(title: str = ""):
    """分析 + 绘图，返回 (fig, result)；调用方需 try/except。"""
    result = _do_analysis()
    style = js.get_style(st.session_state.journal)
    opts = _current_options(title)
    anns = _build_annotations(result, opts.sig_style)
    fig = pe.render(result.plot_df, st.session_state.template_id, style, opts, anns)
    return fig, result


def _show_fig(fig) -> None:
    st.pyplot(fig, width="content")
    plt.close(fig)


# ---------------------------------------------------------------------------
# Step 1：选图型
# ---------------------------------------------------------------------------

def step1() -> None:
    st.markdown(sop.WELCOME_TEXT)
    st.divider()
    name_map = {t.id: t.name_cn for t in ct.TEMPLATES}
    current = st.session_state.template_id or ct.TEMPLATES[0].id
    chosen = st.radio(
        "请从下面 8 种图型中选一种（先看卡片再选）：",
        options=[t.id for t in ct.TEMPLATES],
        format_func=lambda k: name_map[k],
        index=[t.id for t in ct.TEMPLATES].index(current),
        key="step1_radio",
    )
    for tpl in ct.TEMPLATES:
        picked = " ✅ 已选中" if tpl.id == chosen else ""
        with st.container(border=True):
            cols = st.columns([1, 2])
            with cols[0]:
                _show_example_image(tpl)
            with cols[1]:
                st.markdown(f"### {tpl.name_cn}{picked}")
                st.markdown(f"**什么时候选它：** {tpl.one_liner_cn}")
                if tpl.notes_cn:
                    st.caption(f"提醒：{tpl.notes_cn}")
                modes = "、".join(_mode_label(m) for m in tpl.modes)
                st.caption(f"支持的数据形式：{modes}")

    can_next = bool(chosen)
    if st.button("确认选择这个图型", key="step1_confirm", type="primary"):
        if chosen != st.session_state.template_id:
            _reset_downstream()
            st.session_state.template_id = chosen
            st.session_state.mode = None
        st.session_state.step = 2
        st.rerun()
    _nav(can_next=False)


# ---------------------------------------------------------------------------
# Step 2：选数据形式 + 上传
# ---------------------------------------------------------------------------

def step2() -> None:
    tpl = ct.TEMPLATE_MAP[st.session_state.template_id]
    modes = list(tpl.modes)

    st.subheader("① 你的数据是哪种形式？")
    mode_labels = {m: _mode_label(m) for m in modes}
    mode = st.radio(
        "两种形式的区别见下方解释：",
        options=modes,
        format_func=lambda m: mode_labels[m],
        index=modes.index(st.session_state.mode) if st.session_state.mode in modes else 0,
        key="step2_mode",
    )
    st.info(f"**{sop.DATA_MODE_RAW_LABEL}**：{sop.DATA_MODE_RAW_EXPLAIN}\n\n"
            f"**{sop.DATA_MODE_SUMMARY_LABEL}**：{sop.DATA_MODE_SUMMARY_EXPLAIN}\n\n"
            f"{sop.DATA_MODE_PICK_TIP}")
    if mode != st.session_state.mode:
        st.session_state.mode = mode
        _reset_downstream()
        st.session_state.mode = mode  # _reset_downstream 不动 mode，这里保险

    st.subheader("② 对照下面的说明整理数据")
    st.markdown("**这种图型需要的数据结构（白话版）：**")
    schema = tpl.raw_schema_cn if mode == "raw" else tpl.summary_schema_cn
    st.markdown(schema)
    if tpl.notes_cn:
        st.caption(f"提醒：{tpl.notes_cn}")

    sample_path = dh.get_sample_csv(tpl.id, mode)
    if os.path.isfile(sample_path):
        with open(sample_path, "rb") as fh:
            st.download_button(
                f"下载示例 CSV（{mode_labels[mode]}），照着填最省事",
                data=fh.read(),
                file_name=os.path.basename(sample_path),
                mime="text/csv",
                key="step2_sample",
            )

    st.subheader("③ 上传你的数据文件（CSV 或 Excel）")
    uploaded = st.file_uploader(
        "支持 .csv / .xlsx / .xls；中文文件若乱码会自动换编码尝试",
        type=["csv", "xlsx", "xls"],
        key="step2_uploader",
    )
    if uploaded is not None:
        sig = (uploaded.name, uploaded.size)
        if sig != st.session_state.df_sig:
            try:
                st.session_state.df = dh.load_table(uploaded)
                st.session_state.df_sig = sig
                _reset_downstream()
            except Exception as exc:  # noqa: BLE001
                st.session_state.df = None
                st.session_state.df_sig = None
                _friendly_error("文件读取失败", exc)

    df = st.session_state.df
    can_next = df is not None and len(df) > 0
    if df is not None:
        for note in dh.get_cleaning_notes(df):
            st.info(note)
        st.markdown("**前 10 行预览（请核对是否和你的数据一致）：**")
        st.dataframe(df.head(10), width="stretch")
        types = dh.infer_columns(df)
        type_cn = {"numeric": "数值列", "categorical": "分类/文字列",
                   "id_like": "编号列（每行都不同，通常是 ID）"}
        st.markdown("**软件理解的各列类型（下一步选列角色时会用到）：**")
        st.dataframe(
            pd.DataFrame({"列名": list(types.keys()),
                          "类型": [type_cn.get(v, v) for v in types.values()]}),
            width="stretch", hide_index=True,
        )
    _nav(can_next, "请先上传一个能正常读取的数据文件，才能进入下一步。")


# ---------------------------------------------------------------------------
# Step 3：列角色 + 统计
# ---------------------------------------------------------------------------

def step3() -> None:
    tid = st.session_state.template_id
    mode = st.session_state.mode
    df = st.session_state.df
    tpl = ct.TEMPLATE_MAP[tid]

    st.subheader("① 告诉软件每一列扮演什么角色")
    roles: dict = dict(st.session_state.roles or {})
    for spec in _role_specs(tid, mode):
        options = _column_options(df, spec["kind"])
        if not spec["required"]:
            options = [NO_SELECT] + options
        prev = roles.get(spec["key"])
        if prev in options:
            index = options.index(prev)
        elif not spec["required"] and len(options) > 1:
            index = 1  # 可选角色默认预选第一个候选列，单组用户可手动改回“（不选）”
        else:
            index = 0
        picked = st.selectbox(spec["label"], options=options, index=index,
                              key=f"role_{tid}_{mode}_{spec['key']}")
        roles[spec["key"]] = None if picked == NO_SELECT else picked
    st.session_state.roles = roles

    # ② 统计方法（原始数据）或 误差棒声明（绘图数据）
    if mode == "raw":
        _step3_raw_stats(tid, df, roles, tpl)
    else:
        _step3_summary_errorbar(tid, tpl)

    # ③ 校验
    validate_roles = {k: v for k, v in roles.items()
                      if k in ("y_col", "group_col", "category_col", "baseline_col")}
    try:
        ok, issues = dh.validate_for_template(df, tid, mode, validate_roles)
    except Exception as exc:  # noqa: BLE001
        ok, issues = False, [f"校验时出现意外问题：{exc}"]
    if not ok:
        st.warning("还有这些问题需要解决，解决后才能进入下一步：")
        for i, issue in enumerate(issues, 1):
            st.markdown(f"{i}. {issue}")
    else:
        st.success("数据和列角色检查通过，可以进入下一步。")
    _nav(ok, "请根据上面的提示调整列角色或数据。")


def _step3_raw_stats(tid: str, df: pd.DataFrame, roles: dict, tpl) -> None:
    st.subheader("② 统计相关设置")
    # 误差棒含义（决定原始数据算出来的误差棒是哪种）
    if tpl.default_errorbar != "none":
        sem_keys = ["sd", "se", "ci95", "iqr"]
        default_sem = (st.session_state.errorbar_semantic
                       or (tpl.default_errorbar if tpl.default_errorbar in sem_keys else "sd"))
        sem = st.selectbox(
            "误差棒用哪种算法？（不确定就保持默认，图注会自动写明含义）",
            options=sem_keys,
            format_func=lambda k: ERRORBAR_LABELS[k],
            index=sem_keys.index(default_sem),
            key=f"sem_raw_{tid}",
        )
        st.session_state.errorbar_semantic = sem
        st.caption(sop.ERRORBAR_EXPLAIN[sem])
        st.caption(sop.ERRORBAR_UNCERTAIN_TIP)
    else:
        st.session_state.errorbar_semantic = "none"

    if tid == "grouped_pct_bar":
        denom = st.selectbox(
            "百分比的分母用哪个？（个别患者结局缺失时才有区别）",
            options=["nonmissing", "all"],
            format_func=lambda k: ("只按填了结局的人数算（推荐，最常用的做法）"
                                   if k == "nonmissing" else "按全组人数算（缺失也算进分母）"),
            index=0 if st.session_state.get("denominator", "nonmissing") == "nonmissing" else 1,
            key=f"denom_{tid}",
        )
        st.session_state.denominator = denom

    if tid not in TESTABLE_TEMPLATES:
        st.session_state.test_method = "auto"
        st.caption("这种图型只展示数据本身，不需要做统计检验。")
        return

    if st.button("获取统计方法推荐（附白话理由）", key=f"rec_btn_{tid}"):
        try:
            cfg = _build_stats_cfg(roles, "raw")
            cfg.test_method = "auto"
            method, reason = se.recommend_test(df, tid, cfg)
            st.session_state.recommend = (method, reason)
            st.session_state.test_method = method
        except Exception as exc:  # noqa: BLE001
            st.session_state.recommend = None
            _friendly_error("推荐统计方法时遇到问题", exc)

    rec = st.session_state.recommend
    if rec:
        st.info(f"**推荐方法：{se.METHOD_CN.get(rec[0], rec[0])}**\n\n推荐理由：{rec[1]}")

    method_options = list(sop.TEST_EXPLAIN.keys())
    current = st.session_state.test_method
    if current == "auto" or current not in method_options:
        current = rec[0] if rec else "none"
    picked = st.selectbox(
        "采用哪种统计检验？（可采纳推荐，也可以自己换；每种方法下有白话解释）",
        options=method_options,
        format_func=lambda k: se.METHOD_CN.get(k, k),
        index=method_options.index(current),
        key=f"method_{tid}",
    )
    st.session_state.test_method = picked
    st.caption(sop.TEST_EXPLAIN.get(picked, ""))


def _step3_summary_errorbar(tid: str, tpl) -> None:
    st.subheader("② 声明误差棒含义（必选）")
    if tid in ("stacked_bar", "simple_bar"):
        st.session_state.errorbar_semantic = "none"
        st.caption("这种图型没有误差棒，无需声明。")
        return
    if tid in ("grouped_pct_bar", "rate_ci_hbar"):
        # 这两类由软件根据 x/N 自动算 95%CI，含义固定
        st.session_state.errorbar_semantic = "ci95"
        st.info("这种图型的误差棒由软件按「发生数/总数」自动计算 95% 置信区间"
                "（95%CI，即真实值最可能落在的范围），无需手动声明。")
        return
    sem_keys = ["sd", "se", "ci95", "iqr"]
    default_sem = (st.session_state.errorbar_semantic
                   if st.session_state.errorbar_semantic in sem_keys
                   else (tpl.default_errorbar if tpl.default_errorbar in sem_keys else "sd"))
    picked = st.radio(
        "你上传的误差值列代表什么？（必须如实声明，软件会写进图注）",
        options=sem_keys,
        format_func=lambda k: ERRORBAR_LABELS[k],
        index=sem_keys.index(default_sem),
        key=f"sem_sum_{tid}",
    )
    st.session_state.errorbar_semantic = picked
    st.caption(sop.ERRORBAR_EXPLAIN[picked])
    st.caption(sop.ERRORBAR_UNCERTAIN_TIP)


# ---------------------------------------------------------------------------
# Step 4：图形细节 + 期刊样式
# ---------------------------------------------------------------------------

def step4() -> None:
    tid = st.session_state.template_id
    mode = st.session_state.mode
    tpl = ct.TEMPLATE_MAP[tid]
    opts: dict = dict(st.session_state.opts or {})

    st.subheader("① 选择目标期刊")
    st.caption(sop.JOURNAL_SELECT_GUIDE)
    j = st.selectbox(
        "目标期刊（字体、配色、导出格式会自动切换）：",
        options=js.JOURNAL_ORDER,
        format_func=lambda k: js.JOURNALS[k].name_cn,
        index=js.JOURNAL_ORDER.index(st.session_state.journal),
        key="journal_select",
    )
    st.session_state.journal = j
    style = js.get_style(j)
    st.info(f"**{style.name_cn} 的关键要求（白话摘要）：** {style.notes_cn}")

    st.subheader("② 图形细节开关")
    c1, c2 = st.columns(2)
    has_errorbar = tpl.default_errorbar != "none" or (
        mode == "summary" and tid in ("mean_bar_scatter", "change_bar"))
    with c1:
        opts["show_errorbar"] = st.checkbox(
            "显示误差棒", value=opts.get("show_errorbar", True),
            disabled=not has_errorbar, key="opt_errorbar")
        sig_keys = ["stars", "pvalue", "none"]
        testable = mode == "raw" and tid in TESTABLE_TEMPLATES
        opts["sig_style"] = st.selectbox(
            "显著性标注方式", options=sig_keys,
            format_func=lambda k: SIG_LABELS[k],
            index=sig_keys.index(opts.get("sig_style", "stars")),
            disabled=not testable, key="opt_sig")
        opts["show_value_labels"] = st.checkbox(
            "在柱子上显示数值标签", value=opts.get("show_value_labels", True),
            key="opt_labels")
    with c2:
        opts["show_n"] = st.checkbox(
            "在组名下方显示每组人数（n=…）", value=opts.get("show_n", True),
            key="opt_n")
        if tpl.supports_scatter and mode == "raw":
            opts["scatter_overlay"] = st.checkbox(
                "在柱子上叠加每位患者的数据点（审稿人通常更喜欢）",
                value=opts.get("scatter_overlay", False), key="opt_scatter")
        else:
            opts["scatter_overlay"] = False
        opts["show_grid"] = st.checkbox(
            "显示背景网格线（多数期刊禁止，开启后软件会提醒）",
            value=opts.get("show_grid", False), key="opt_grid")

    if tid == "stacked_bar":
        opts["percent_stacked"] = st.checkbox(
            "改成百分比堆积（每组都拉满到 100%，便于比较构成比）",
            value=opts.get("percent_stacked", False), key="opt_pct")
    else:
        opts.pop("percent_stacked", None)

    if tid == "waterfall":
        ref_text = st.text_input(
            "参考线（可选）：在哪些数值处画灰色虚线，多条用逗号隔开，例如 -30,-50",
            value=", ".join(str(v) for v in (opts.get("ref_lines") or [])),
            key="opt_reflines")
        try:
            opts["ref_lines"] = _parse_ref_lines(ref_text)
        except ValueError:
            st.error("参考线只认识数字和逗号，例如 -30,-50；请修改后再继续。")
            opts["ref_lines"] = []
    else:
        opts.pop("ref_lines", None)

    if tid == "histogram":
        opts["bins"] = st.slider(
            "分区间数量（区间越多柱子越细，一般 10~30 比较合适）",
            min_value=5, max_value=60, value=int(opts.get("bins", 20)), key="opt_bins")
    else:
        opts.pop("bins", None)

    if tid == "waterfall" and st.session_state.roles.get("group_col"):
        opts["color_by"] = "series"  # 亚组列 → plot_df 的 series 列
    else:
        opts.pop("color_by", None)

    st.session_state.opts = opts

    # ③ 合规校验
    st.subheader("③ 期刊合规检查")
    try:
        warnings = js.check_compliance(style, tid, {
            "show_grid": opts.get("show_grid", False),
        })
    except Exception as exc:  # noqa: BLE001
        warnings = [f"合规检查出现意外问题：{exc}"]
    if warnings:
        for w in warnings:
            st.warning(f"{sop.COMPLIANCE_WARN_PREFIX}{w}")
    else:
        st.success("当前选择符合该期刊的绘图规定。")

    # ④ 实时预览
    st.subheader("④ 实时预览")
    try:
        fig, _result = _render_figure(title="")
        _show_fig(fig)
    except Exception as exc:  # noqa: BLE001
        _friendly_error("绘图时遇到问题（可返回上一步检查列角色设置）", exc)

    _nav(True)


def _parse_ref_lines(text: str) -> list[float]:
    out: list[float] = []
    for part in (text or "").replace("，", ",").split(","):
        part = part.strip()
        if part:
            out.append(float(part))
    return out


# ---------------------------------------------------------------------------
# Step 5：出图与文本
# ---------------------------------------------------------------------------

def _refs_table(citations: list[dict]) -> None:
    if not citations:
        st.caption("（参考句式库未加载或该图型暂无来源，引用列表为空，请人工核对表述。）")
        return
    rows = [{
        "期刊": c.get("journal", ""),
        "年份": c.get("year", ""),
        "DOI": c.get("doi", ""),
        "图号": c.get("figure", ""),
        "说明": c.get("note", ""),
    } for c in citations]
    st.table(pd.DataFrame(rows))
    st.caption("以上是该段文字参考的真实文献句式来源。请务必核查 DOI、"
               "确认原文描述与你的研究设计一致后，再把生成的文字用于论文。")


def step5() -> None:
    tid = st.session_state.template_id
    mode = st.session_state.mode
    tpl = ct.TEMPLATE_MAP[tid]
    style = js.get_style(st.session_state.journal)

    # 自动图名（可编辑；换图型/列后重新生成默认值）
    cfg = _build_stats_cfg(st.session_state.roles, mode)
    try:
        default_title = tg.auto_title(tpl, cfg, style)
    except Exception:  # noqa: BLE001
        default_title = "统计图"
    if not st.session_state.fig_title:
        st.session_state.fig_title = default_title

    st.subheader("① 图名（自动生成，可直接修改）")
    st.session_state.fig_title = st.text_input(
        "图名会显示在图片顶部：", value=st.session_state.fig_title, key="title_input")

    # 出图
    try:
        fig, result = _render_figure(title=st.session_state.fig_title)
    except Exception as exc:  # noqa: BLE001
        _friendly_error("生成图片时遇到问题（可返回上一步调整设置）", exc)
        _nav(False, "请先解决上面的绘图问题。")
        return

    st.subheader("② 最终图片")
    _show_fig(fig)

    st.subheader("③ 投稿用文字（自动生成，可直接复制）")
    try:
        refs = tg.load_references()
    except Exception:  # noqa: BLE001
        refs = {}
    text_jobs = [
        ("方法描述（Methods 用）", lambda: tg.gen_method(tpl, result, mode, refs)),
        ("结果描述（Results 用）", lambda: tg.gen_result(tpl, result, refs)),
        (f"期刊化图注（按 {style.short_name} 要求组装）",
         lambda: tg.gen_legend(tpl, result, style, refs)),
    ]
    for title, fn in text_jobs:
        with st.expander(title, expanded=True):
            try:
                text, citations = fn()
            except Exception as exc:  # noqa: BLE001
                _friendly_error(f"生成{title}时遇到问题", exc)
                continue
            st.text_area("选中即可复制（含中文说明，投稿前请删掉中文说明段）：",
                         value=text, height=180, key=f"ta_{title}",
                         label_visibility="visible")
            st.markdown("**句式来源（请核查 DOI）：**")
            _refs_table(citations)

    st.subheader("④ 下载图片")
    allowed = style.export_formats
    st.caption(f"{style.short_name} 接受的导出格式：" + "、".join(allowed))
    cols = st.columns(len(allowed))
    safe_name = "".join(ch if ch.isalnum() else "_" for ch in st.session_state.fig_title)[:40] or "figure"
    for col, fmt in zip(cols, allowed):
        meta = EXPORT_META.get(fmt)
        if meta is None:
            continue
        explain_key, ext, mime = meta
        with col:
            try:
                data = pe.export_figure(fig, fmt, style)
            except Exception as exc:  # noqa: BLE001
                _friendly_error(f"导出 {fmt} 时遇到问题", exc)
                continue
            st.download_button(
                label=sop.EXPORT_FORMAT_EXPLAIN.get(explain_key, fmt),
                data=data,
                file_name=f"{safe_name}.{ext}",
                mime=mime,
                key=f"dl_{fmt}",
            )

    _nav(True)


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------

def main() -> None:
    _init_state()
    _sidebar()
    step = st.session_state.step
    st.title("柱状图绘制工作室")
    st.header(sop.STEP_TITLES[step])
    st.caption(sop.STEP_GUIDES[step])
    if step == 1:
        step1()
        return
    _template_header()
    if step == 2:
        step2()
    elif step == 3:
        step3()
    elif step == 4:
        step4()
    elif step == 5:
        step5()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # noqa: BLE001  最后一道兜底：绝不把 traceback 甩给用户
        st.error("页面出现了一个意料之外的问题，请刷新重试；"
                 f"若反复出现请截图反馈。简要信息：{exc}")
        traceback.print_exc()
