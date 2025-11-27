from __future__ import annotations

import random
from typing import Dict

from sqlalchemy.orm import Session

from app.core.models import Paper, Summary, SummarySection

SUMMARY_ORDER = [
    SummarySection.overview.value,
    SummarySection.novelty.value,
    SummarySection.method.value,
    SummarySection.validation.value,
    SummarySection.discussion.value,
    SummarySection.next_papers.value,
    SummarySection.diagram.value,
]

SUMMARY_LABELS = {
    SummarySection.overview.value: "Overview",
    SummarySection.novelty.value: "Novelty vs prior work",
    SummarySection.method.value: "Key method or technique",
    SummarySection.validation.value: "How it is validated",
    SummarySection.discussion.value: "Discussion & limitations",
    SummarySection.next_papers.value: "Next papers to read",
    SummarySection.diagram.value: "Diagram prompt",
}


class SummaryLLMStub:
    """決定論的に 7 枚のサマリーを生成するスタブ。"""

    def __init__(self, paper_title: str, sections_text: dict[str, str]) -> None:
        self.paper_title = paper_title
        self.sections_text = sections_text or {"Full Paper": "Content pending."}

    def generate(self, seed: int) -> Dict[str, str]:
        """seed に応じて同じ文章を再現できるようにする。"""

        rnd = random.Random(seed)
        corpus = " ".join(self.sections_text.values()).split()
        if not corpus:
            corpus = [self.paper_title, "summary", "placeholder"]
        outputs: Dict[str, str] = {}
        for section in SUMMARY_ORDER:
            window = rnd.randint(28, 64)
            start = 0 if len(corpus) <= window else rnd.randint(0, len(corpus) - window)
            excerpt = " ".join(corpus[start : start + window])
            prefix = SUMMARY_LABELS[section]
            text = f"{prefix} (seed {seed}): {excerpt or 'Awaiting real model.'}"
            if section == SummarySection.diagram.value:
                text = (
                    f"Create a single-page explainer diagram for '{self.paper_title}'. "
                    f"Highlight workflow, key metrics, and limitations. Seed={seed}."
                )
            outputs[section] = text
        return outputs


def generate_and_store(session: Session, paper: Paper, sections_text: dict[str, str], seed: int) -> Dict[str, str]:
    """スタブ LLM を呼び出し結果を summaries テーブルへ保存。"""

    generator = SummaryLLMStub(paper.title, sections_text)
    payload = generator.generate(seed)
    for section, content in payload.items():
        summary = (
            session.query(Summary)
            .filter(Summary.paper_id == paper.id, Summary.section == section)
            .one_or_none()
        )
        if summary:
            summary.content = content
        else:
            session.add(Summary(paper_id=paper.id, section=section, content=content))
    return payload
