from __future__ import annotations

from dataclasses import dataclass

from .dimensions import DimensionLabel, is_dimension_text


@dataclass(frozen=True)
class PageRegion:
    page: int
    width: float
    height: float
    convertible_x0: float
    convertible_x1: float


@dataclass(frozen=True)
class DimensionAnalysis:
    convertible_labels: list[DimensionLabel]
    excluded_labels: list[DimensionLabel]
    page_regions: dict[int, PageRegion]

    @property
    def candidate_count(self) -> int:
        return len(self.convertible_labels) + len(self.excluded_labels)

    @property
    def converted_count(self) -> int:
        return len(self.convertible_labels)

    @property
    def excluded_count(self) -> int:
        return len(self.excluded_labels)

    def summary(self) -> str:
        lines = [
            f"Candidates: {self.candidate_count}",
            f"Will convert: {self.converted_count}",
            f"Excluded: {self.excluded_count}",
        ]
        for page, region in sorted(self.page_regions.items()):
            lines.append(
                f"Page {page}: conversion region x={region.convertible_x0:.0f}-{region.convertible_x1:.0f}"
            )
        return "\n".join(lines)


def analyze_labels(
    raw_labels: list[DimensionLabel],
    page_sizes: list[tuple[float, float]],
) -> DimensionAnalysis:
    regions = {
        page: _infer_page_region(page, size, raw_labels)
        for page, size in enumerate(page_sizes, start=1)
    }
    convertible: list[DimensionLabel] = []
    excluded: list[DimensionLabel] = []
    seen: set[tuple[int, str, int, int]] = set()

    for label in raw_labels:
        normalized = label.normalized_text
        normalized_label = DimensionLabel(
            label.text,
            label.x0,
            label.top,
            label.x1,
            label.bottom,
            label.page,
            label.rotated,
        )
        region = regions.get(label.page)
        key = (label.page, normalized, round(label.x0), round(label.top))
        if key in seen:
            continue
        seen.add(key)
        if (
            region is not None
            and is_dimension_text(normalized)
            and region.convertible_x0 <= label.x0 < region.convertible_x1
        ):
            convertible.append(normalized_label)
        else:
            excluded.append(normalized_label)

    return DimensionAnalysis(
        convertible_labels=convertible,
        excluded_labels=excluded,
        page_regions=regions,
    )


def _infer_page_region(
    page: int,
    page_size: tuple[float, float],
    labels: list[DimensionLabel],
) -> PageRegion:
    width, height = page_size
    page_labels = [label for label in labels if label.page == page]
    right_candidates = [
        label.x0
        for label in page_labels
        if label.x0 >= width * 0.82 and not is_dimension_text(label.normalized_text)
    ]
    if right_candidates:
        convertible_x1 = max(width * 0.78, min(right_candidates) - 12)
    else:
        convertible_x1 = width * (0.88 if width >= 1000 else 0.78)
    convertible_x1 = min(width, max(width * 0.5, convertible_x1))
    return PageRegion(
        page=page,
        width=width,
        height=height,
        convertible_x0=0,
        convertible_x1=convertible_x1,
    )
