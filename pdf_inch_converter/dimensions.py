from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DimensionLabel:
    text: str
    x0: float
    top: float
    x1: float
    bottom: float
    page: int
    rotated: bool = False

    @property
    def normalized_text(self) -> str:
        return normalize_numeric_text(self.text, self.rotated)

    @property
    def value_mm(self) -> int:
        return int(self.text)

    @property
    def width(self) -> float:
        return self.x1 - self.x0

    @property
    def height(self) -> float:
        return self.bottom - self.top


def normalize_numeric_text(text: str, rotated: bool = False) -> str:
    clean = text.strip()
    if rotated and clean.isdigit():
        return clean[::-1]
    return clean


def is_dimension_text(text: str) -> bool:
    clean = text.strip()
    if not clean.isdigit():
        return False
    if len(clean) > 4:
        return False
    value = int(clean)
    return 20 <= value <= 3000


def filter_dimension_labels(
    labels: list[DimensionLabel],
    page_width: float,
    title_block_start_ratio: float | None = None,
) -> list[DimensionLabel]:
    kept: list[DimensionLabel] = []
    if title_block_start_ratio is None:
        title_block_start_ratio = 0.88 if page_width >= 1000 else 0.78
    title_block_x = page_width * title_block_start_ratio
    seen: set[tuple[int, str, int, int]] = set()
    for label in labels:
        normalized = label.normalized_text
        if not is_dimension_text(normalized):
            continue
        if label.x0 >= title_block_x:
            continue
        key = (label.page, normalized, round(label.x0), round(label.top))
        if key in seen:
            continue
        seen.add(key)
        kept.append(
            DimensionLabel(
                normalized,
                label.x0,
                label.top,
                label.x1,
                label.bottom,
                label.page,
                label.rotated,
            )
        )
    return kept
