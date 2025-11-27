"""SQLite に保存される ORM モデル群。"""

from __future__ import annotations

import enum
from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


class SummarySection(str, enum.Enum):
    """サマリーカードのスロット名を列挙。"""

    overview = "overview"
    novelty = "novelty"
    method = "method"
    validation = "validation"
    discussion = "discussion"
    next_papers = "next_papers"
    diagram = "diagram"


def utcnow() -> datetime:
    """タイムゾーン付きの現在時刻を返却。"""

    return datetime.now(timezone.utc)


class Paper(Base):
    """論文そのものを表すルートテーブル。"""

    __tablename__ = "papers"

    id = Column(Integer, primary_key=True)
    title = Column(String(512), nullable=False)
    file_path = Column(String(1024), nullable=False)
    file_hash = Column(String(128), nullable=False, unique=True, index=True)
    pages = Column(Integer, nullable=False, default=0)
    tags = Column(String(512), nullable=False, default="")
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    summaries = relationship("Summary", back_populates="paper", cascade="all, delete-orphan")
    figures = relationship("Figure", back_populates="paper", cascade="all, delete-orphan")
    gen_images = relationship("GeneratedImage", back_populates="paper", cascade="all, delete-orphan")
    comments = relationship("Comment", back_populates="paper", cascade="all, delete-orphan")
    notion_links = relationship("NotionLink", back_populates="paper", cascade="all, delete-orphan")


class Summary(Base):
    """7 枚構成のサマリー内容を保持。"""

    __tablename__ = "summaries"

    id = Column(Integer, primary_key=True)
    paper_id = Column(Integer, ForeignKey("papers.id"), nullable=False)
    section = Column(String(32), nullable=False)
    content = Column(Text, nullable=False)

    paper = relationship("Paper", back_populates="summaries")

    __table_args__ = (
        UniqueConstraint("paper_id", "section", name="uq_summary_section"),
        Index("ix_summary_section", "section"),
    )


class Figure(Base):
    """PDF から抽出した図版のメタデータ。"""

    __tablename__ = "figures"

    id = Column(Integer, primary_key=True)
    paper_id = Column(Integer, ForeignKey("papers.id"), nullable=False)
    page = Column(Integer, nullable=False)
    image_path = Column(String(1024), nullable=False)
    caption = Column(Text, nullable=True)
    bbox = Column(String(128), nullable=True)

    paper = relationship("Paper", back_populates="figures")


class GeneratedImage(Base):
    """モック画像生成の結果や seed を記録。"""

    __tablename__ = "gen_images"

    id = Column(Integer, primary_key=True)
    paper_id = Column(Integer, ForeignKey("papers.id"), nullable=False)
    purpose = Column(String(64), nullable=False)
    prompt_en = Column(Text, nullable=False)
    seed = Column(Integer, nullable=False)
    provider_image_id = Column(String(128), nullable=False)
    image_path = Column(String(1024), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    paper = relationship("Paper", back_populates="gen_images")

    __table_args__ = (Index("ix_gen_paper_purpose", "paper_id", "purpose"),)


class Comment(Base):
    """ユーザーが入力するページ紐づきコメント。"""

    __tablename__ = "comments"

    id = Column(Integer, primary_key=True)
    paper_id = Column(Integer, ForeignKey("papers.id"), nullable=False)
    anchor_page = Column(Integer, nullable=False, default=1)
    text = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    paper = relationship("Paper", back_populates="comments")

    __table_args__ = (Index("ix_comment_paper", "paper_id"),)


class NotionLink(Base):
    """Notion 上のページ ID との対応表。"""

    __tablename__ = "notion_links"

    id = Column(Integer, primary_key=True)
    paper_id = Column(Integer, ForeignKey("papers.id"), nullable=False)
    notion_page_id = Column(String(128), nullable=False)
    synced_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    paper = relationship("Paper", back_populates="notion_links")

    __table_args__ = (UniqueConstraint("paper_id", name="uq_notion_paper"),)
