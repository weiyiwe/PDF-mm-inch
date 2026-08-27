from __future__ import annotations

from pathlib import Path
from typing import Callable, Iterable

import pdfplumber

from .analysis import DimensionAnalysis, analyze_labels
from .dimensions import DimensionLabel, is_dimension_text, normalize_numeric_text, filter_dimension_labels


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
    candidate_words = [_normalized_word(word) for word in words if is_dimension_text(str(word.get("text", "")).strip())]
    candidate_words = _merge_adjacent_digit_words(candidate_words)
    rotated_columns = {
        round(float(word["x0"]))
        for word in candidate_words
        if _is_obviously_rotated(word)
    }
    labels: list[DimensionLabel] = []
    for word in candidate_words:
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


def _normalized_word(word: dict) -> dict:
    normalized = dict(word)
    normalized["text"] = normalize_numeric_text(str(word.get("text", "")).strip())
    return normalized


def _merge_adjacent_digit_words(words: list[dict]) -> list[dict]:
    merged: list[dict] = []
    pending_rows: dict[tuple[int, int], list[dict]] = {}
    passthrough: list[dict] = []

    for word in words:
        text = str(word.get("text", "")).strip()
        if len(text) == 1 and text.isdigit() and not _is_obviously_rotated(word):
            height = max(1.0, float(word["bottom"]) - float(word["top"]))
            row_key = (round(float(word["top"]) / max(1.0, height * 0.6)), round(height))
            pending_rows.setdefault(row_key, []).append(word)
        else:
            passthrough.append(word)

    for row_words in pending_rows.values():
        row_words.sort(key=lambda item: float(item["x0"]))
        current: list[dict] = []
        for word in row_words:
            if not current:
                current = [word]
                continue
            previous = current[-1]
            previous_width = max(1.0, float(previous["x1"]) - float(previous["x0"]))
            gap = float(word["x0"]) - float(previous["x1"])
            same_baseline = abs(float(word["top"]) - float(previous["top"])) <= max(
                2.0,
                (float(previous["bottom"]) - float(previous["top"])) * 0.35,
            )
            if 0 <= gap <= previous_width * 0.8 and same_baseline:
                current.append(word)
            else:
                merged.append(_join_words(current))
                current = [word]
        if current:
            merged.append(_join_words(current))

    return sorted([*passthrough, *merged], key=lambda item: (float(item["top"]), float(item["x0"])))


def _join_words(words: list[dict]) -> dict:
    if len(words) == 1:
        return words[0]
    joined = dict(words[0])
    joined["text"] = "".join(str(word.get("text", "")).strip() for word in words)
    joined["x0"] = min(float(word["x0"]) for word in words)
    joined["top"] = min(float(word["top"]) for word in words)
    joined["x1"] = max(float(word["x1"]) for word in words)
    joined["bottom"] = max(float(word["bottom"]) for word in words)
    return joined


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
