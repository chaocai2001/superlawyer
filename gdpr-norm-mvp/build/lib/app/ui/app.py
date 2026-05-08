from __future__ import annotations

import html
import os
import sys
from pathlib import Path

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.schemas import MaterialType, ReviewDecision, ReviewDecisionCreate, ReviewRevisionCreate, SubmissionCreate
from app.services.document_parser import DocumentParseError, parse_uploaded_document
from app.services.review_service import ReviewService
from app.ui.diff_utils import build_revision_diff_html


HIGHLIGHT_COLORS = {
    "high": "#ffd9d9",
    "medium": "#fff0bf",
    "low": "#dcf5e4",
}


def inject_theme() -> None:
    st.markdown(
        """
        <style>
            @import url('https://fonts.googleapis.com/css2?family=Libre+Baskerville:wght@400;700&family=Inter:wght@400;500;600;700&display=swap');

            :root {
                --tb-grey: #5c5c5c;
                --tb-red: #c61236;
                --tb-navy: #1f2a44;
                --tb-cream: #f4f0e6;
                --tb-white: #ffffff;
                --tb-ink: #1f2a44; /* Changed from black to TB Navy */
                --tb-line: #d1d1d1;
                --tb-shadow: rgba(0, 0, 0, 0.05);
            }

            .stApp {
                background-color: var(--tb-cream);
                color: var(--tb-ink);
            }

            .block-container {
                max-width: 1080px;
                padding-top: 3rem;
                padding-bottom: 5rem;
            }

            h1, h2, h3, h4, h5, h6 {
                font-family: "Libre Baskerville", Georgia, serif;
                color: var(--tb-ink);
                letter-spacing: -0.01em;
            }

            /* Markdown text rendering override for Streamlit */
            .stMarkdown, .stMarkdown p, div.stText, span, .stMarkdown span {
                color: var(--tb-ink) !important;
            }

            p, label, .stMarkdown, .stCaption, .stTextInput, .stTextArea, .stSelectbox,
            .st-emotion-cache-1wivap2, .st-emotion-cache-1629p8f, .st-emotion-cache-1104kel {
                font-family: "Inter", -apple-system, BlinkMacSystemFont, sans-serif;
                color: var(--tb-ink) !important;
            }

            /* Override all st-emotion-cache base colors */
            div[class*="st-emotion-cache"] {
                color: var(--tb-ink);
            }

            /* Forms & Cards - Thom Browne Boxy Tailoring */
            [data-testid="stForm"],
            [data-testid="stVerticalBlock"] > [data-testid="stHorizontalBlock"]:has([data-testid="stTabs"]),
            [data-testid="stExpander"],
            div[data-testid="stFileUploader"] {
                background: var(--tb-white);
                border: 2px solid var(--tb-line);
                border-radius: 0px !important; /* Sharp corners */
                box-shadow: 6px 6px 0px 0px var(--tb-line); /* Hard shadow */
                transition: transform 0.1s ease, box-shadow 0.1s ease;
            }
            
            [data-testid="stForm"] {
                padding: 2rem;
                margin-bottom: 2rem;
            }

            div[data-testid="stFileUploader"] {
                padding: 1rem 1.5rem;
                margin-bottom: 1.5rem;
            }

            /* Inputs */
            [data-testid="stTextInputRootElement"] input,
            [data-testid="stTextArea"] textarea,
            [data-baseweb="select"] > div {
                border-radius: 0px !important;
                border: 1px solid var(--tb-grey) !important;
                background: var(--tb-cream) !important;
                box-shadow: inset 2px 2px 0px 0px rgba(0,0,0,0.03) !important;
                color: var(--tb-ink) !important;
                font-family: "Inter", sans-serif !important;
            }

            [data-testid="stTextInputRootElement"] input:focus,
            [data-testid="stTextArea"] textarea:focus,
            [data-baseweb="select"] > div:focus-within {
                border-color: var(--tb-navy) !important;
                background: var(--tb-white) !important;
                box-shadow: none !important;
            }

            /* Buttons */
            .stButton > button,
            .stFormSubmitButton > button {
                border-radius: 0px !important;
                border: 2px solid var(--tb-navy) !important;
                background: var(--tb-white);
                color: var(--tb-navy);
                font-family: "Inter", sans-serif;
                font-weight: 700;
                text-transform: uppercase;
                letter-spacing: 0.1em;
                padding: 0.8rem 1.8rem;
                box-shadow: 4px 4px 0px 0px var(--tb-navy);
                transition: all 0.1s ease;
            }

            .stButton > button:hover,
            .stFormSubmitButton > button:hover {
                transform: translate(2px, 2px);
                box-shadow: 2px 2px 0px 0px var(--tb-navy);
                border-color: var(--tb-red) !important;
                color: var(--tb-red) !important;
            }

            .stButton > button:active,
            .stFormSubmitButton > button:active {
                transform: translate(4px, 4px);
                box-shadow: 0px 0px 0px 0px var(--tb-navy);
            }

            /* Tabs */
            [data-testid="stTabs"] [role="tablist"] {
                gap: 0;
                background: transparent;
                border-bottom: 2px solid var(--tb-navy);
                padding: 0;
            }

            [data-testid="stTabs"] [role="tab"] {
                border-radius: 0;
                padding: 0.75rem 1.5rem;
                font-family: "Inter", sans-serif;
                font-weight: 600;
                text-transform: uppercase;
                letter-spacing: 0.05em;
                color: var(--tb-grey);
                background: transparent;
                border: 2px solid transparent;
                border-bottom: none;
            }

            [data-testid="stTabs"] [aria-selected="true"] {
                color: var(--tb-navy);
                background: var(--tb-white);
                border-color: var(--tb-navy);
            }

            [data-testid="stExpander"] {
                border-radius: 0px;
                margin-bottom: 1rem;
                border: 2px solid var(--tb-grey);
                box-shadow: 4px 4px 0px 0px var(--tb-line);
            }
            
            [data-testid="stExpander"] summary {
                font-family: "Inter", sans-serif;
                font-weight: 600;
            }

            /* TB Hero Section */
            .tb-hero {
                position: relative;
                padding: 1.5rem 1.8rem;
                margin-bottom: 2rem;
                border: 1px solid var(--tb-navy);
                background: var(--tb-white);
                box-shadow: 4px 4px 0px 0px var(--tb-navy);
                text-align: left;
                display: flex;
                flex-direction: column;
                align-items: flex-start;
            }

            .tb-grosgrain-ribbon {
                display: flex;
                height: 8px;
                width: 100%;
                margin-bottom: 1.2rem;
                border: 1px solid var(--tb-ink);
            }
            .tb-grosgrain-ribbon > div {
                height: 100%;
            }
            .tb-stripe-blue { width: 33.33%; background-color: var(--tb-navy); }
            .tb-stripe-white { width: 33.33%; background-color: #ffffff; border-left: 1px solid var(--tb-ink); border-right: 1px solid var(--tb-ink); }
            .tb-stripe-red { width: 33.33%; background-color: var(--tb-red); }

            .tb-hero h1 {
                margin: 0;
                font-size: 1.7rem;
                text-transform: uppercase;
                letter-spacing: 0.1em;
                color: var(--tb-navy);
                font-family: "Inter", sans-serif; /* Modernist sharp heading */
                font-weight: 700;
            }

            .tb-hero p {
                margin: 0.5rem 0 0;
                color: var(--tb-grey);
                font-size: 0.95rem;
                line-height: 1.5;
                font-family: "Libre Baskerville", serif; /* Classic contrast */
                font-style: italic;
            }

            .tb-section-title {
                margin-top: 2.5rem;
                margin-bottom: 0.5rem;
                padding-bottom: 0.5rem;
                font-family: "Inter", sans-serif;
                font-size: 1.05rem;
                font-weight: 700;
                text-transform: uppercase;
                letter-spacing: 0.1em;
                color: var(--tb-navy);
                border-bottom: 2px solid var(--tb-line);
            }

            .tb-section-note {
                margin-bottom: 1.5rem;
                color: var(--tb-grey);
                font-size: 0.9rem;
                font-family: "Libre Baskerville", serif;
                font-style: italic;
            }

            /* Metrics */
            .tb-metric {
                padding: 1.25rem;
                border: 2px solid var(--tb-grey);
                background: var(--tb-white);
                text-align: center;
                box-shadow: 4px 4px 0px 0px var(--tb-line);
                margin-bottom: 1rem;
            }

            .tb-metric-label {
                color: var(--tb-grey);
                font-size: 0.7rem;
                text-transform: uppercase;
                letter-spacing: 0.12em;
                font-weight: 700;
                font-family: "Inter", sans-serif;
            }

            .tb-metric-value {
                margin-top: 0.4rem;
                font-family: "Libre Baskerville", Georgia, serif;
                font-size: 1.5rem;
                color: var(--tb-navy);
            }

            /* Document Review Box override */
            .tb-document-box {
                white-space: pre-wrap;
                line-height: 1.8;
                font-family: "Inter", -apple-system, sans-serif;
                font-size: 0.94rem;
                color: var(--tb-ink);
                background: var(--tb-white);
                border: 2px solid var(--tb-line);
                padding: 2rem;
                box-shadow: 4px 4px 0px 0px var(--tb-line);
            }

            /* Tooltips & Highlights override */
            .tb-hl-high { background-color: var(--tb-cream); border: 2px solid var(--tb-red); color: var(--tb-red); }
            .tb-hl-med { background-color: var(--tb-cream); border: 2px solid #d97706; color: #d97706; }
            .tb-hl-low { background-color: var(--tb-cream); border: 2px solid var(--tb-navy); color: var(--tb-navy); }
            
            .tb-diff-del {
                text-decoration: line-through;
                text-decoration-color: var(--tb-red);
                text-decoration-thickness: 2px;
                color: var(--tb-grey);
                padding: 0 4px;
            }
            .tb-diff-add {
                border-bottom: 2px dashed var(--tb-navy);
                color: var(--tb-navy);
                font-weight: 600;
                padding: 0 4px;
                margin-left: 4px;
            }
            .tb-diff-insert {
                display: inline-block;
                border: 2px solid var(--tb-navy);
                padding: 0.2rem 0.4rem;
                margin: 0.2rem 0;
                color: var(--tb-navy);
                font-weight: 600;
                font-size: 0.85em;
                background: var(--tb-white);
            }
            
            .stInfo {
                background-color: var(--tb-white);
                border: 2px solid var(--tb-navy);
                border-radius: 0;
                color: var(--tb-ink);
                border-left: 8px solid var(--tb-navy);
            }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_hero() -> None:
    st.markdown(
        """
        <section class="tb-hero">
            <div class="tb-grosgrain-ribbon">
                <div class="tb-stripe-blue"></div>
                <div class="tb-stripe-white"></div>
                <div class="tb-stripe-red"></div>
            </div>
            <h1>GDPR / DSGVO Review</h1>
            <p>
                A systematic approach to data protection compliance.
            </p>
        </section>
        """,
        unsafe_allow_html=True,
    )


def render_section_heading(title: str, note: str) -> None:
    st.markdown(f'<div class="tb-section-title">{html.escape(title)}</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="tb-section-note">{html.escape(note)}</div>', unsafe_allow_html=True)


def render_record_metrics(record) -> None:
    metrics = [
        ("Overall Risk", record.report.overall_risk.value),
        ("Findings", str(len(record.report.findings))),
        ("Source Review", record.parent_submission_id or "Root"),
        ("Revision Reruns", str(sum(1 for item in records if item.parent_submission_id == record.submission_id))),
    ]
    columns = st.columns(4)
    for column, (label, value) in zip(columns, metrics):
        column.markdown(
            f"""
            <div class="tb-metric">
                <div class="tb-metric-label">{html.escape(label)}</div>
                <div class="tb-metric-value">{html.escape(value)}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def find_root_record(record, record_lookup: dict[str, object]):
    current = record
    seen: set[str] = set()
    while current.parent_submission_id and current.parent_submission_id not in seen:
        seen.add(current.submission_id)
        parent = record_lookup.get(current.parent_submission_id)
        if parent is None:
            break
        current = parent
    return current


def format_revision_tab_label(revision, version_number: int) -> str:
    return f"{revision.generated_at.strftime('%m-%d %H:%M')} · V{version_number}"


def build_modification_suggestion_html(content: str, findings: list) -> tuple[str, bool]:
    segments: list[tuple[int, int, str, str, str]] = []
    additions: list[tuple[str, str, str, str]] = []
    
    for finding in findings:
        if finding.start_offset is None or finding.end_offset is None:
            if finding.suggested_replacement:
                additions.append((finding.matched_text, finding.suggested_replacement, finding.risk_level.value, finding.title))
            continue
        if finding.start_offset == finding.end_offset:
            # 这是一个在原文中指定位置插入的建议（不是替换）
            segments.append((
                finding.start_offset,
                finding.end_offset,
                finding.risk_level.value,
                finding.title,
                finding.suggested_replacement or "",
            ))
            continue
        if finding.start_offset > finding.end_offset:
            continue
            
        segments.append((
            finding.start_offset,
            finding.end_offset,
            finding.risk_level.value,
            finding.title,
            finding.suggested_replacement or "",
        ))

    if not segments and not additions:
        body = html.escape(content)
        has_modifications = False
    else:
        has_modifications = True
        chunks: list[str] = []
        
        if segments:
            segments.sort(key=lambda item: (item[0], item[1]))
            merged: list[tuple[int, int, str, str, str]] = []
            cursor_end = -1
            for start, end, risk, title, replacement in segments:
                if start < cursor_end and start != end:
                    continue
                merged.append((start, end, risk, title, replacement))
                cursor_end = max(cursor_end, end)

            last = 0
            for start, end, risk, title, replacement in merged:
                if last < start:
                    chunks.append(html.escape(content[last:start]))
                color = HIGHLIGHT_COLORS.get(risk, "#dcf5e4")
                original_snippet = html.escape(content[start:end])
                tooltip = html.escape(f"{risk.upper()} | {title}")
                
                if start == end:
                    # 插入模式
                    if replacement:
                        chunks.append(
                            f"<div style='margin:8px 0;'><span title='{tooltip}' class='tb-diff-insert'>"
                            f"+ INSERT: {html.escape(replacement)}"
                            f"</span></div>"
                        )
                else:
                    # 替换/修改模式
                    if replacement:
                        chunks.append(
                            f"<span title='{tooltip}' class='tb-diff-del'>{original_snippet}</span>"
                        )
                        chunks.append(
                            f"<span class='tb-diff-add'>{html.escape(replacement)}</span>"
                        )
                    else:
                        chunks.append(
                            f"<span title='{tooltip}' class='tb-diff-del'>{original_snippet}</span>"
                        )
                last = end
            if last < len(content):
                chunks.append(html.escape(content[last:]))
        else:
            chunks.append(html.escape(content))
        
        if additions:
            chunks.append("<br><br><div style='margin-top:2rem; padding-top:1.5rem; border-top:2px solid var(--tb-navy);'><strong style='color:var(--tb-navy); font-family:\"Inter\", sans-serif; text-transform:uppercase; letter-spacing:0.1em;'>REQUIRED ADDITIONS</strong></div>")
            for req_text, replacement, risk, title in additions:
                tooltip = html.escape(f"MISSING | {title}")
                chunks.append(
                    f"<div style='margin-top: 1rem;'>"
                    f"<span title='{tooltip}' class='tb-diff-insert'>"
                    f"ADD: {html.escape(replacement)}"
                    f"</span></div>"
                )
        
        body = "".join(chunks)

    html_block = f"""
    <div class="tb-document-box">{body}</div>
    """
    return html_block, has_modifications


def build_revised_content(content: str, findings: list) -> str:
    segments: list[tuple[int, int, str]] = []
    additions: list[str] = []
    
    for finding in findings:
        if finding.start_offset is None or finding.end_offset is None:
            if finding.suggested_replacement:
                additions.append(finding.suggested_replacement)
            continue
        
        if finding.suggested_replacement is not None:
            segments.append((finding.start_offset, finding.end_offset, finding.suggested_replacement))
            
    if not segments and not additions:
        return content
        
    segments.sort(key=lambda item: (item[0], item[1]))
    merged: list[tuple[int, int, str]] = []
    cursor_end = -1
    
    for start, end, replacement in segments:
        if start < cursor_end and start != end:
            continue
        merged.append((start, end, replacement))
        cursor_end = max(cursor_end, end)
        
    chunks: list[str] = []
    last = 0
    for start, end, replacement in merged:
        if last < start:
            chunks.append(content[last:start])
        chunks.append(replacement)
        last = end
        
    if last < len(content):
        chunks.append(content[last:])
        
    revised = "".join(chunks)
    
    if additions:
        revised += "\n\n--- 建议补充缺失条款 ---\n"
        for item in additions:
            revised += f"\n- {item}"
            
    return revised

def render_modification_suggestion(content: str, findings: list) -> bool:
    html_block, has_modifications = build_modification_suggestion_html(content, findings)
    st.markdown(html_block, unsafe_allow_html=True)
    return has_modifications


st.set_page_config(page_title="GDPR Norm MVP", layout="wide")
service = ReviewService(os.getenv("RULE_PACK_PATH", "./config/rules/eu_gdpr/privacy_review_rules.yaml"))

inject_theme()
render_hero()
st.info("当前 MVP 支持直接粘贴文本，或上传 .pdf / .docx 文档后自动提取正文进行审阅。图片、截图和扫描件 PDF 暂不支持。")

if "review_content" not in st.session_state:
    st.session_state.review_content = ""

if "selected_review_id" not in st.session_state:
    st.session_state.selected_review_id = None

if "pending_selected_review_id" in st.session_state:
    st.session_state.selected_review_id = st.session_state.pending_selected_review_id
    del st.session_state["pending_selected_review_id"]

if "pending_success_message" in st.session_state:
    st.success(st.session_state.pending_success_message)
    del st.session_state["pending_success_message"]

main_new_tab, main_history_tab = st.tabs(["新任务", "历史任务"])

with main_new_tab:
    render_section_heading("审查材料", "先导入材料，再进入结构化审查。")

    uploaded_file = st.file_uploader("上传文档（可选）", type=["pdf", "docx"])
    if uploaded_file is not None:
        file_bytes = uploaded_file.getvalue()
        file_signature = (uploaded_file.name, len(file_bytes))
        if st.session_state.get("uploaded_file_signature") != file_signature:
            try:
                st.session_state.review_content = parse_uploaded_document(uploaded_file.name, file_bytes)
            except DocumentParseError as exc:
                st.session_state.upload_error = str(exc)
                st.session_state.uploaded_file_signature = None
            else:
                st.session_state.upload_error = None
                st.session_state.uploaded_file_signature = file_signature
        if st.session_state.get("uploaded_file_signature") == file_signature and not st.session_state.get("upload_error"):
            st.caption(f"已从 {uploaded_file.name} 提取正文，并填充到下方“材料内容”框。")

    if st.session_state.get("upload_error"):
        st.error(st.session_state.upload_error)

    with st.form("review_form"):
        title = st.text_input("材料标题", value="GDPR 隐私说明")
        material_type = st.selectbox("材料类型", options=list(MaterialType), format_func=lambda x: x.value)
        audience_hint = st.text_input("处理场景", value="customer data processing")
        content = st.text_area("材料内容", height=220, key="review_content")
        submitted = st.form_submit_button("开始审查")

    if submitted:
        try:
            payload = SubmissionCreate(
                title=title,
                content=content,
                material_type=material_type,
                audience_hint=audience_hint,
                system_name="gdpr-review",
            )
            record = service.create_review(payload)
        except DocumentParseError as exc:
            st.error(str(exc))
        else:
            st.success(f"审查完成，submission_id: {record.submission_id}")

with main_history_tab:
    records = service.list_reviews()
    if records:
        record_lookup = {item.submission_id: item for item in records}
        render_section_heading("历史审查记录", "选择任意一次历史任务，查看风险摘要、修订建议与人工复核信息。")
        record_ids = [item.submission_id for item in records]
        if st.session_state.selected_review_id not in record_ids:
            st.session_state.selected_review_id = record_ids[0]
        selected_id = st.selectbox("选择记录", options=record_ids, key="selected_review_id")
        record = service.get_review(selected_id)
    else:
        record = None
        record_lookup = {}
        st.caption("暂无历史任务。")

    if record and record.report:
        render_record_metrics(record)
        st.markdown(f"**总体风险：** {record.report.overall_risk.value}")
        st.markdown(f"**摘要：** {record.report.summary}")
        st.markdown("### 修改建议")
        tab1, tab2 = st.tabs(["🔍 原文高亮对比", "📄 修改后全文参考"])
        
        with tab1:
            has_modifications = render_modification_suggestion(record.content, record.report.findings)
            if has_modifications:
                st.caption("显示说明：红色划除=需删除内容，绿色下划线/虚线框=建议新增/补充内容。鼠标悬停可查看风险类别。")
            else:
                st.caption("当前记录的原文未发现需要修改的禁止性表述。")
                
        with tab2:
            revised_text = build_revised_content(record.content, record.report.findings)
            st.text_area("您可以直接复制修改后的内容：", value=revised_text, height=500, disabled=False)
            
        st.markdown("### 风险问题")
        for finding in record.report.findings:
            with st.expander(f"[{finding.risk_level.value}] {finding.title} - {finding.matched_text}"):
                st.write(f"规则ID：{finding.rule_id}")
                st.write(f"修改位置：{finding.location_label}")
                if finding.start_offset is not None and finding.end_offset is not None:
                    st.write(f"字符区间：{finding.start_offset}-{finding.end_offset}")
                st.write(f"原因：{finding.rationale}")
                st.write(f"修改建议：{finding.suggested_fix}")
                if finding.suggested_replacement:
                    st.code(finding.suggested_replacement, language="text")
        st.markdown("### 建议修改清单")
        if record.report.revision_instructions:
            for item in record.report.revision_instructions:
                st.write(f"- {item}")
        else:
            st.write("- 暂无结构化修改清单（旧记录可能未包含此字段）")
        st.markdown("### 缺失要求")
        st.write(record.report.missing_requirements or ["未检测到明显缺失"])

        st.markdown("### 人工复核")
        with st.form("decision_form"):
            reviewer = st.text_input("复核人")
            decision = st.selectbox("结论", options=list(ReviewDecision), format_func=lambda x: x.value)
            comment = st.text_area("备注")
            decision_submitted = st.form_submit_button("提交复核结果")
        if decision_submitted:
            updated = service.add_decision(
                record.submission_id,
                ReviewDecisionCreate(reviewer=reviewer, decision=decision, comment=comment),
            )
            if updated:
                record = updated
                st.success("复核结果已保存")

        if record.decisions:
            st.markdown("### 已保存复核记录")
            for item in record.decisions:
                st.write(f"{item.decided_at} | {item.reviewer} | {item.decision.value} | {item.comment or ''}")

        st.markdown("### AI 结合人工意见迭代修改")
        latest_saved_comment = next((item.comment for item in reversed(record.decisions) if item.comment), "") if record.decisions else ""
        with st.form(f"revision_form_{record.submission_id}"):
            revision_comment = st.text_area(
                "人工 review comments",
                value=latest_saved_comment,
                help="默认带出最近一次人工复核备注，也可继续补充后再生成。",
            )
            revision_submitted = st.form_submit_button("生成 AI 迭代稿")
        if revision_submitted:
            updated = service.generate_revision(
                record.submission_id,
                ReviewRevisionCreate(comment=revision_comment),
            )
            if updated:
                record = updated
                st.success("AI 迭代稿已生成并保存到历史记录")

        if record.revisions:
            latest_revision = record.revisions[-1]
            root_record = find_root_record(record, record_lookup)
            previous_revision_content = record.revisions[-2].revised_content if len(record.revisions) > 1 else root_record.content
            st.markdown("### AI 迭代稿浏览")
            latest_tab, history_tab = st.tabs(["最新版本", "历史版本"])

            with latest_tab:
                latest_body_tab, latest_root_tab, latest_previous_tab, latest_comment_tab = st.tabs(["正文", "相对最初原稿", "相对上一版", "comments"])
                with latest_body_tab:
                    st.text_area(
                        "最新 AI 迭代稿",
                        value=latest_revision.revised_content,
                        height=420,
                        disabled=False,
                    )
                    st.caption(f"最近生成时间：{latest_revision.generated_at}")
                    if st.button("将最新 AI 迭代稿发起新一轮审查", key=f"re_review_{record.submission_id}"):
                        rerun_record = service.rerun_review_from_revision(record.submission_id)
                        if rerun_record:
                            st.session_state.pending_selected_review_id = rerun_record.submission_id
                            st.session_state.pending_success_message = f"已基于最新 AI 迭代稿创建新审查：{rerun_record.submission_id}"
                            st.rerun()
                with latest_root_tab:
                    revision_diff_html, has_revision_diff = build_revision_diff_html(root_record.content, latest_revision.revised_content)
                    st.markdown(revision_diff_html, unsafe_allow_html=True)
                    if has_revision_diff:
                        st.caption(f"对比基线：最初原稿 {root_record.submission_id}。红色删除表示原稿被移除，蓝色下划线表示当前 AI 迭代稿新增或替换的内容。")
                    else:
                        st.caption("最新 AI 迭代稿与最初原稿相比暂无可识别差异。")
                with latest_previous_tab:
                    previous_diff_html, has_previous_diff = build_revision_diff_html(previous_revision_content, latest_revision.revised_content)
                    st.markdown(previous_diff_html, unsafe_allow_html=True)
                    if has_previous_diff:
                        st.caption("该视图只展示最近一轮迭代相对上一版带来的变化。")
                    else:
                        st.caption("最新 AI 迭代稿与上一版相比暂无可识别差异。")
                with latest_comment_tab:
                    st.write(f"生成时间：{latest_revision.generated_at}")
                    st.write(f"comments: {latest_revision.comment or '无'}")

            with history_tab:
                historical_revisions = record.revisions[:-1]
                if not historical_revisions:
                    st.caption("暂无较早版本历史。")
                else:
                    history_labels = [
                        format_revision_tab_label(item, index + 1)
                        for index, item in enumerate(historical_revisions)
                    ]
                    for revision_tab, version_number, item in zip(
                        st.tabs(list(reversed(history_labels))),
                        range(len(record.revisions) - 1, 0, -1),
                        reversed(historical_revisions),
                    ):
                        with revision_tab:
                            previous_version_content = root_record.content if version_number == 1 else record.revisions[version_number - 2].revised_content
                            body_tab, root_tab, previous_tab, comment_tab = st.tabs(["正文", "相对最初原稿", "相对上一版", "comments"])
                            with body_tab:
                                st.text_area(
                                    f"revision_history_{record.submission_id}_{version_number}",
                                    value=item.revised_content,
                                    height=320,
                                    disabled=False,
                                    label_visibility="collapsed",
                                )
                            with root_tab:
                                root_diff_html, has_root_diff = build_revision_diff_html(root_record.content, item.revised_content)
                                st.markdown(root_diff_html, unsafe_allow_html=True)
                                if has_root_diff:
                                    st.caption(f"第 {version_number} 版相对最初原稿的累计变化。")
                                else:
                                    st.caption(f"第 {version_number} 版与最初原稿暂无可识别差异。")
                            with previous_tab:
                                previous_version_diff_html, has_previous_version_diff = build_revision_diff_html(previous_version_content, item.revised_content)
                                st.markdown(previous_version_diff_html, unsafe_allow_html=True)
                                if has_previous_version_diff:
                                    if version_number == 1:
                                        st.caption("第 1 版以最初原稿为上一版基线。")
                                    else:
                                        st.caption(f"第 {version_number} 版相对第 {version_number - 1} 版的变化。")
                                else:
                                    if version_number == 1:
                                        st.caption("第 1 版与最初原稿暂无可识别差异。")
                                    else:
                                        st.caption(f"第 {version_number} 版与第 {version_number - 1} 版暂无可识别差异。")
                            with comment_tab:
                                st.write(f"生成时间：{item.generated_at}")
                                st.write(f"comments: {item.comment or '无'}")
