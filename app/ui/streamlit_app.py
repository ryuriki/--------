from __future__ import annotations

import base64
import logging
import sys
from pathlib import Path
from typing import Dict, List, Optional

import streamlit as st

# ルートディレクトリを import パスに追加して app パッケージを解決
ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.append(str(ROOT_DIR))

from app.config import settings
from app.core import figures, genimage, notion_sync, pdf, segment, storage, summarize, utils
from app.core.models import Comment, Figure, GeneratedImage, Paper

# Streamlit 実行時に見やすいよう INFO ログを標準出力へ
logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(name)s | %(message)s")
logger = logging.getLogger(__name__)

storage.init_db()
st.set_page_config(page_title="論文サマリーくん", layout="wide")

# 画面間で選択状態を保持するためのセッションステート初期化
if "selected_paper_id" not in st.session_state:
    st.session_state["selected_paper_id"] = None
if "nav_page" not in st.session_state:
    st.session_state["nav_page"] = "Home / Upload"


def main() -> None:
    """サイドバーのナビに応じてページコンポーネントを切り替える。"""
    nav = st.sidebar.radio(
        "Navigation",
        ("Home / Upload", "Paper Detail"),
        index=0 if st.session_state["nav_page"] == "Home / Upload" else 1,
    )
    st.session_state["nav_page"] = nav
    if nav == "Home / Upload":
        render_home_page()
    else:
        render_detail_page()


def render_home_page() -> None:
    """アップロード + 履歴一覧のトップ画面。"""
    st.title("論文サマリーくん")
    uploaded = st.file_uploader("Upload research PDF", type=["pdf"])
    title_input = st.text_input("Title (optional)")
    seed_value = st.number_input("Seed (summary & diagram)", value=42, step=1)
    analyze_clicked = st.button("Analyze", use_container_width=True, disabled=uploaded is None)

    if analyze_clicked and uploaded:
        try:
            # PDF の保存とテキスト抽出
            with st.spinner("Ingesting PDF..."):
                paper_id, created = ingest_pdf(uploaded, title_input or uploaded.name)
            # セクションベースの決定論的サマリーを生成
            with st.spinner("Generating deterministic summary..."):
                run_summary(paper_id, int(seed_value))
            st.session_state["selected_paper_id"] = paper_id
            st.session_state["nav_page"] = "Paper Detail"
            st.success("Paper processed." if created else "Duplicate detected — refreshed summary only.")
            st.rerun()
        except Exception as err:  # pragma: no cover - streamlit runtime
            logger.exception("Failed to ingest PDF")
            st.error(f"Ingestion failed: {err}")

    st.divider()
    st.subheader("History")
    search = st.text_input("Search by title")
    if st.button("Sync selected to Notion", disabled=not st.session_state.get("selected_paper_id")):
        handle_notion_sync()

    with storage.session_scope() as session:
        papers = list(storage.list_papers(session, search=search, limit=20))
    for paper in papers:
        cols = st.columns([4, 1])
        cols[0].markdown(f"**{paper.title}**  \nPages: {paper.pages} • Added {paper.created_at.date()}")
        if cols[1].button("Open", key=f"open-{paper.id}"):
            st.session_state["selected_paper_id"] = paper.id
            st.session_state["nav_page"] = "Paper Detail"
            st.rerun()


def render_detail_page() -> None:
    paper_id = st.session_state.get("selected_paper_id")
    if not paper_id:
        st.info("Select a paper from the home screen to inspect it.")
        return
    with storage.session_scope() as session:
        paper = session.get(Paper, paper_id)
        if not paper:
            st.warning("Paper not found.")
            return
        # ORM オブジェクトから UI 向けに辞書へ整形
        summaries = {s.section: s.content for s in paper.summaries}
        figure_records = [
            {"id": fig.id, "page": fig.page, "image_path": fig.image_path, "caption": fig.caption or ""}
            for fig in paper.figures
        ]
        comments = [
            {
                "id": comment.id,
                "page": comment.anchor_page,
                "text": comment.text,
                "created_at": comment.created_at,
            }
            for comment in paper.comments
        ]
        diagram_row = (
            session.query(GeneratedImage)
            .filter(GeneratedImage.paper_id == paper.id, GeneratedImage.purpose == "diagram")
            .order_by(GeneratedImage.created_at.desc())
            .first()
        )
        diagram = (
            {
                "id": diagram_row.id,
                "image_path": diagram_row.image_path,
                "seed": diagram_row.seed,
                "provider_image_id": diagram_row.provider_image_id,
                "prompt": diagram_row.prompt_en,
            }
            if diagram_row
            else None
        )
        paper_data = {
            "id": paper.id,
            "title": paper.title,
            "pages": paper.pages,
            "file_path": paper.file_path,
            "created_at": paper.created_at,
            "tags": paper.tags or "",
        }

    st.header(paper_data["title"])
    sidebar = st.sidebar
    sidebar.subheader("Metadata")
    sidebar.write(f"Pages: **{paper_data['pages']}**")
    sidebar.write(f"Stored file: `{paper_data['file_path']}`")
    sidebar.write(f"Created: {paper_data['created_at'].isoformat()}")
    tags_value = sidebar.text_input("Tags (comma separated)", paper_data["tags"], key="tags-input")
    if sidebar.button("Save tags"):
        with storage.session_scope() as session:
            db_paper = session.get(Paper, paper_data["id"])
            if db_paper:
                db_paper.tags = tags_value
        st.success("Tags updated.")
    sidebar.write("---")
    sidebar.write("Notion sync")
    sidebar.caption("Set NOTION_API_KEY and NOTION_DATABASE_ID in .env to enable.")
    sidebar.button(
        "Sync to Notion",
        key="notion-sidebar",
        disabled=not settings.notion_configured(),
        on_click=handle_notion_sync,
        kwargs={"paper_id": paper_data["id"]},
    )

    tabs = st.tabs(["Summary", "Figures", "Diagram", "Comments"])
    with tabs[0]:
        render_summary_tab(paper_data, summaries)
    with tabs[1]:
        render_figures_tab(figure_records)
    with tabs[2]:
        render_diagram_tab(paper_data, diagram)
    with tabs[3]:
        render_comments_tab(paper_data, comments)

    st.subheader("PDF Preview")
    render_pdf_preview(Path(paper_data["file_path"]), paper_data["pages"])


def ingest_pdf(uploaded_file, title: str) -> tuple[int, bool]:
    """PDF を保存し、重複チェックと図版抽出までを一度に行う。"""
    file_bytes = uploaded_file.getvalue()
    file_hash = utils.compute_file_hash(file_bytes)
    pdf_path = settings.pdf_dir / f"{file_hash}.pdf"
    if not pdf_path.exists():
        pdf.save_pdf_bytes(file_bytes, pdf_path)

    with storage.session_scope() as session:
        existing = storage.get_paper_by_hash(session, file_hash)
        if existing:
            return existing.id, False
        paper = Paper(title=title, file_path=str(pdf_path), file_hash=file_hash, pages=0)
        session.add(paper)
        session.flush()
        page_texts = pdf.extract_page_texts(pdf_path)
        paper.pages = len(page_texts)
        sections = segment.segment_document(page_texts)
        utils.save_json(settings.sections_path(paper.id), sections)
        extracted = figures.extract_figures(pdf_path, settings.figures_dir, paper.id)
        for record in extracted:
            session.add(
                Figure(
                    paper_id=paper.id,
                    page=record.page,
                    image_path=str(record.image_path),
                    caption=record.caption,
                    bbox=record.bbox_as_text(),
                )
            )
        utils.write_ingest_log(settings.ingest_log_dir, paper.id, "Ingestion complete.")
        return paper.id, True


def run_summary(paper_id: int, seed: int) -> Dict[str, str]:
    """セクション JSON を読み、決定論的スタブ LLM で 7 枚カードを生成。"""
    sections = utils.load_json(settings.sections_path(paper_id), default={})
    with storage.session_scope() as session:
        paper = session.get(Paper, paper_id)
        if not paper:
            raise ValueError("Paper not found.")
        if not sections:
            page_texts = pdf.extract_page_texts(Path(paper.file_path))
            sections = segment.segment_document(page_texts)
            utils.save_json(settings.sections_path(paper.id), sections)
        return summarize.generate_and_store(session, paper, sections, seed)


def handle_notion_sync(paper_id: Optional[int] = None) -> None:
    """選択中の論文を Notion と同期し、結果をトースト表示。"""
    target_id = paper_id or st.session_state.get("selected_paper_id")
    if not target_id:
        st.warning("No paper selected.")
        return
    with storage.session_scope() as session:
        success, message = notion_sync.sync_paper_to_notion(session, target_id)
    (st.success if success else st.warning)(message)


def render_summary_tab(paper: dict, summaries: Dict[str, str]) -> None:
    """7 セクションの内容を expander で一覧表示。"""
    seed = st.number_input("Seed", value=42, step=1, key="summary-seed")
    if st.button("Regenerate summary", key="regenerate-summary"):
        run_summary(paper["id"], int(seed))
        st.rerun()
    for section in summarize.SUMMARY_ORDER:
        label = summarize.SUMMARY_LABELS[section]
        content = summaries.get(section)
        with st.expander(label, expanded=True):
            if content:
                st.write(content)
            else:
                st.info("No summary yet. Use the regenerate button above.")


def render_figures_tab(records: List[dict]) -> None:
    """抽出済みの図版サムネイルとキャプションを並べる。"""
    if not records:
        st.info("No figures detected.")
        return
    for record in records:
        cols = st.columns([2, 3])
        if Path(record["image_path"]).exists():
            cols[0].image(record["image_path"], caption=f"Page {record['page']}")
        else:
            cols[0].warning("Image missing on disk.")
        cols[1].write(record["caption"] or "No caption available.")


def render_diagram_tab(paper: dict, diagram: Optional[dict]) -> None:
    """生成済み図のプレビューと再生成フォーム。"""
    if diagram and Path(diagram["image_path"]).exists():
        st.image(diagram["image_path"], caption=f"{diagram['provider_image_id']} (seed {diagram['seed']})")
        st.caption(f"Prompt: {diagram['prompt']}")
    else:
        st.info("Generate the first diagram below.")
    with st.form("diagram-form"):
        prompt = st.text_area("Diagram prompt", value=f"Summarize '{paper['title']}' into a single-page explainer.")
        seed = st.number_input("Seed", value=42, step=1, key="diagram-seed")
        submitted = st.form_submit_button("Generate diagram")
        if submitted:
            provider_id, image_path = genimage.generate_single_page(prompt, int(seed), settings.gen_dir)
            with storage.session_scope() as session:
                session.add(
                    GeneratedImage(
                        paper_id=paper["id"],
                        purpose="diagram",
                        prompt_en=prompt,
                        seed=int(seed),
                        provider_image_id=provider_id,
                        image_path=str(image_path),
                    )
                )
            st.success("Diagram generated.")
            st.rerun()


def render_comments_tab(paper: dict, comments: List[dict]) -> None:
    """コメント一覧 + 追加/削除フォーム。"""
    if not comments:
        st.info("No comments yet.")
    for comment in comments:
        cols = st.columns([4, 1])
        cols[0].markdown(f"Page {comment['page']} • {comment['created_at'].date()}  \n{comment['text']}")
        if cols[1].button("Delete", key=f"delete-comment-{comment['id']}"):
            with storage.session_scope() as session:
                db_comment = session.get(Comment, comment["id"])
                if db_comment:
                    session.delete(db_comment)
            st.success("Comment deleted.")
            st.rerun()
    with st.form("add-comment"):
        page = st.number_input("Page", min_value=1, value=1)
        text = st.text_area("Comment")
        submitted = st.form_submit_button("Add comment")
        if submitted and text.strip():
            with storage.session_scope() as session:
                session.add(Comment(paper_id=paper["id"], anchor_page=int(page), text=text.strip()))
            st.success("Comment added.")
            st.rerun()


def render_pdf_preview(pdf_path: Path, pages: int) -> None:
    """簡易的な PDF 埋め込みビューを表示。"""
    if not pdf_path.exists():
        st.warning("PDF not found on disk.")
        return
    encoded = base64.b64encode(pdf_path.read_bytes()).decode("utf-8")
    st.markdown(
        f'<iframe src="data:application/pdf;base64,{encoded}" width="100%" height="500px"></iframe>',
        unsafe_allow_html=True,
    )
    st.caption(f"Previewing {pages} pages.")


if __name__ == "__main__":  # pragma: no cover
    main()
else:
    main()
