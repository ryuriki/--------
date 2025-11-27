from __future__ import annotations

import logging
from contextlib import contextmanager
from typing import Generator, Iterable

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import settings
from app.core.models import Base, Paper

logger = logging.getLogger(__name__)

engine = create_engine(settings.database_url, echo=False, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, future=True)


def init_db() -> None:
    """テーブルが無ければ作成し、DB 準備完了をログに残す。"""

    Base.metadata.create_all(bind=engine)
    logger.info("Database ready at %s", settings.database_url)


@contextmanager
def session_scope() -> Generator[Session, None, None]:
    """トランザクション境界つきのセッションを提供。"""

    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_paper_by_hash(session: Session, file_hash: str) -> Paper | None:
    """ファイルハッシュから既存論文を検索。"""

    return session.query(Paper).filter(Paper.file_hash == file_hash).one_or_none()


def list_papers(session: Session, search: str | None = None, limit: int = 25) -> Iterable[Paper]:
    """タイトル部分一致でのフィルタ付き履歴取得。"""

    query = session.query(Paper)
    if search:
        like = f"%{search}%"
        query = query.filter(Paper.title.ilike(like))
    return query.order_by(Paper.created_at.desc()).limit(limit).all()
