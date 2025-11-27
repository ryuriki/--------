from __future__ import annotations

import hashlib
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Iterable

logger = logging.getLogger(__name__)


def compute_file_hash(data: bytes) -> str:
    """PDF の重複判定に使う SHA1 ハッシュを計算。"""
    return hashlib.sha1(data).hexdigest()


def save_json(path: Path, payload: dict) -> None:
    """セクション情報などを UTF-8 の JSON として保存。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, ensure_ascii=False)


def load_json(path: Path, default: dict | None = None) -> dict:
    """JSON ファイルを読み込み、無ければ既定値を返す。"""
    if not path.exists():
        return default or {}
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def write_ingest_log(log_dir: Path, paper_id: int, message: str) -> None:
    """簡単なテキストログを追記し、INFO ログでも残す。"""
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / f"paper_{paper_id}.log"
    timestamp = datetime.utcnow().isoformat()
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(f"[{timestamp}] {message}\n")
    logger.info("paper_id=%s %s", paper_id, message)


def shorten_text(text: str, limit: int = 200) -> str:
    """長いキャプションを任意文字数でトリミング。"""
    if len(text) <= limit:
        return text
    return text[: limit - 3].rstrip() + "..."


def normalize_tags(raw_tags: str) -> list[str]:
    """カンマ区切りタグ文字列をリスト化。"""
    tags: list[str] = []
    for tag in raw_tags.split(","):
        clean = tag.strip()
        if clean:
            tags.append(clean)
    return tags


def join_tags(tags: Iterable[str]) -> str:
    """タグのリストをカンマ連結して保存可能な形へ戻す。"""
    return ", ".join(tag.strip() for tag in tags if tag.strip())
