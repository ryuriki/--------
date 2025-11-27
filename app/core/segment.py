from __future__ import annotations

import re
from collections import OrderedDict
from typing import Iterable

HEADING_PATTERN = re.compile(r"^\s*(?:\d{1,2}\.\s+.+|[A-Z][A-Z0-9 \\-]{2,})\s*$")


def segment_document(page_texts: Iterable[str]) -> dict[str, str]:
    """簡易ヘッダ検出でテキストをセクションごとにまとめる。"""

    joined = "\n".join(page_texts)
    sections: OrderedDict[str, list[str]] = OrderedDict()
    current_heading = "Introduction"
    sections[current_heading] = []
    for line in joined.splitlines():
        if HEADING_PATTERN.match(line):
            heading = line.strip()
            if heading not in sections:
                sections[heading] = []
            current_heading = heading
            continue
        sections.setdefault(current_heading, []).append(line)
    normalized = {key: "\n".join(body).strip() for key, body in sections.items() if "\n".join(body).strip()}
    if not normalized:
        normalized["Full Paper"] = joined
    return normalized
