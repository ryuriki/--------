from __future__ import annotations

import hashlib
import random
from pathlib import Path
from typing import Tuple

from PIL import Image, ImageDraw, ImageFont


def generate_single_page(prompt_en: str, seed: int, output_dir: Path) -> Tuple[str, Path]:
    """モックの一枚絵を生成し、image_id と画像パスを返す。"""

    output_dir.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha1(f"{prompt_en}|{seed}".encode("utf-8")).hexdigest()[:12]
    provider_image_id = f"mock-{digest}"
    filename = f"{provider_image_id}_{seed}.png"
    image_path = output_dir / filename

    rng = random.Random(seed)
    background = (rng.randint(160, 220), rng.randint(180, 235), rng.randint(180, 240))
    image = Image.new("RGB", (1200, 900), background)
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default()

    y = 50
    lines = [
        "One-Page Diagram",
        f"Image ID: {provider_image_id}",
        f"Seed: {seed}",
        "",
        "Prompt:",
    ]
    lines.extend(prompt_en.strip().splitlines() or ["(empty prompt)"])
    for line in lines[:20]:
        draw.text((60, y), line, fill=(20, 20, 20), font=font)
        y += 30

    image.save(image_path, "PNG")
    return provider_image_id, image_path
