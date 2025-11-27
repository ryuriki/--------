from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Tuple

from sqlalchemy.orm import Session

from app.config import settings
from app.core.models import GeneratedImage, NotionLink, Paper

try:
    from notion_client import Client
except ImportError:  # pragma: no cover - optional dependency
    Client = None


def sync_paper_to_notion(session: Session, paper_id: int) -> Tuple[bool, str]:
    """選択した論文レコードを Notion データベースへ同期する。"""
    if not Client:
        return False, "notion-client is not installed."
    if not settings.notion_configured():
        return False, "Missing NOTION_API_KEY or NOTION_DATABASE_ID."

    # 対象論文の存在を確認し、サマリーやタグなど必要なメタ情報を取得
    paper = session.query(Paper).filter(Paper.id == paper_id).one_or_none()
    if not paper:
        return False, "Paper not found."

    summaries = {summary.section: summary.content for summary in paper.summaries}
    overview = (summaries.get("overview") or "")[:300] or "Overview pending."
    novelty_lines = [line.strip() for line in (summaries.get("novelty") or "").splitlines() if line.strip()]
    novelty_text = "- " + "\n- ".join(novelty_lines[:3]) if novelty_lines else "Novelty pending."

    # 直近で生成された図版を 1 件だけ参照し、ローカルパスを file:// URI に変換
    diagram = (
        session.query(GeneratedImage)
        .filter(GeneratedImage.paper_id == paper_id, GeneratedImage.purpose == "diagram")
        .order_by(GeneratedImage.created_at.desc())
        .first()
    )
    diagram_url = Path(diagram.image_path).resolve().as_uri() if diagram else None
    tags = [tag.strip() for tag in (paper.tags or "").split(",") if tag.strip()]

    # Notion のデータベースプロパティへ値をマッピング
    properties = {
        "Name": {"title": [{"text": {"content": paper.title}}]},
        "Short overview": {"rich_text": [{"text": {"content": overview}}]},
        "Novelty bullets": {"rich_text": [{"text": {"content": novelty_text}}]},
        "Tags": {"multi_select": [{"name": tag} for tag in tags]},
        "Detail URL": {"url": f"http://localhost:8501/?paper_id={paper_id}"},
    }
    if diagram_url:
        properties["Diagram URL"] = {"url": diagram_url}

    client = Client(auth=settings.notion_api_key)
    link = session.query(NotionLink).filter(NotionLink.paper_id == paper_id).one_or_none()
    if link:
        # 既存ページがあれば更新し、最終同期日時を上書きする
        client.pages.update(page_id=link.notion_page_id, properties=properties)
        link.synced_at = datetime.now(timezone.utc)
        return True, "Updated Notion page."

    # 未リンクの場合は新しいページを作成し、page_id を永続化
    page = client.pages.create(parent={"database_id": settings.notion_database_id}, properties=properties)
    session.add(NotionLink(paper_id=paper_id, notion_page_id=page["id"]))
    return True, "Created Notion page."
