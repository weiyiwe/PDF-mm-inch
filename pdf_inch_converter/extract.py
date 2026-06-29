from __future__ import annotations

from pathlib import Path
from typing import Callable, Iterable

import pdfplumber

from .analysis import DimensionAnalysis, analyze_labels
from .dimensions import DimensionLabel, filter_dimension_labels


def labels_from_words(
    words: Iterable[dict],
    page: int,
    page_width: float,
) -> list[DimensionLabel]:
    labels = raw_labels_from_words(words, page)
    return filter_dimension_labels(labels, page_width=page_width)


def raw_labels_from_words(
    words: Iterable[dict],
    page: int,
) -> list[DimensionLabel]:
    numeric_words = [word for word in words if str(word.get("text", "")).strip().isdigit()]
    rotated_columns = {
        round(float(word["x0"]))
        for word in numeric_words
        if _is_obviously_rotated(word)
    }
    labels: list[DimensionLabel] = []
    for word in numeric_words:
        text = str(word.get("text", "")).strip()
        x0 = float(word["x0"])
        top = float(word["top"])
        x1 = float(word["x1"])
        bottom = float(word["bottom"])
        rotated = _is_obviously_rotated(word) or (
            len(text) <= 2 and any(abs(round(x0) - column) <= 2 for column in rotated_columns)
        )
        labels.append(DimensionLabel(text, x0, top, x1, bottom, page, rotated))
    return labels


def _is_obviously_rotated(word: dict) -> bool:
    x0 = float(word["x0"])
    top = float(word["top"])
    x1 = float(word["x1"])
    bottom = float(word["bottom"])
    width = x1 - x0
    height = bottom - top
    return height > width * 1.2


def extract_dimension_labels(pdf_path: Path) -> tuple[list[DimensionLabel], list[tuple[float, float]]]:
    analysis, page_sizes = analyze_pdf(pdf_path)
    return analysis.convertible_labels, page_sizes


def analyze_pdf(
    pdf_path: Path,
    progress_callback: Callable[[int, int], None] | None = None,
) -> tuple[DimensionAnalysis, list[tuple[float, float]]]:
    labels: list[DimensionLabel] = []
    page_sizes: list[tuple[float, float]] = []
    with pdfplumber.open(str(pdf_path)) as pdf:
        total_pages = len(pdf.pages)
        for index, page in enumerate(pdf.pages, start=1):
            page_sizes.append((float(page.width), float(page.height)))
            words = page.extract_words(
                x_tolerance=1,
                y_tolerance=2,
                keep_blank_chars=False,
                use_text_flow=False,
            )
            labels.extend(raw_labels_from_words(words, page=index))
            if progress_callback is not None:
                progress_callback(index, total_pages)
    return analyze_labels(labels, page_sizes), page_sizes
