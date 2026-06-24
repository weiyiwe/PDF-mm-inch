from __future__ import annotations

from dataclasses import dataclass
import csv
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas

from .analysis import DimensionAnalysis
from .dimensions import DimensionLabel
from .extract import analyze_pdf, extract_dimension_labels
from .units import make_output_path, source_value_to_inches_label


DEFAULT_DPI = 160


@dataclass(frozen=True)
class ConversionResult:
    output_pdf: Path
    log_path: Path
    converted_count: int


def convert_pdf(
    input_pdf: Path,
    output_pdf: Path | None = None,
    log_path: Path | None = None,
    dpi: int = DEFAULT_DPI,
    analysis: DimensionAnalysis | None = None,
    page_sizes: list[tuple[float, float]] | None = None,
    source_unit: str = "mm",
) -> ConversionResult:
    input_pdf = Path(input_pdf)
    output_pdf = _unique_path(output_pdf or make_output_path(input_pdf))
    log_path = _unique_path(log_path or output_pdf.with_name(f"{output_pdf.stem}-log.csv"))

    if analysis is not None:
        labels = analysis.convertible_labels
        if page_sizes is None:
            _, page_sizes = analyze_pdf(input_pdf)
    else:
        labels, page_sizes = extract_dimension_labels(input_pdf)
    if not labels:
        raise ValueError(f"No dimension labels found in {input_pdf}")

    merge_overlay_pdf(input_pdf, output_pdf, labels, page_sizes, source_unit=source_unit)

    write_log(log_path, labels, source_unit=source_unit)
    return ConversionResult(output_pdf=output_pdf, log_path=log_path, converted_count=len(labels))


def merge_overlay_pdf(
    input_pdf: Path,
    output_pdf: Path,
    labels: list[DimensionLabel],
    page_sizes: list[tuple[float, float]],
    source_unit: str = "mm",
) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        overlay_pdf = Path(tmp) / "overlay.pdf"
        build_overlay_pdf(overlay_pdf, labels, page_sizes, source_unit=source_unit)

        overlay = PdfReader(str(overlay_pdf))
        writer = PdfWriter(clone_from=str(input_pdf))
        for index, page in enumerate(writer.pages):
            page.transfer_rotation_to_content()
            if index < len(overlay.pages):
                page.merge_page(overlay.pages[index])
        with output_pdf.open("wb") as handle:
            writer.write(handle)


def build_overlay_pdf(
    overlay_pdf: Path,
    labels: list[DimensionLabel],
    page_sizes: list[tuple[float, float]],
    source_unit: str = "mm",
) -> None:
    c = canvas.Canvas(str(overlay_pdf), pagesize=page_sizes[0])
    for page_index, (page_width, page_height) in enumerate(page_sizes, start=1):
        if page_index > 1:
            c.setPageSize((page_width, page_height))
        for label in [item for item in labels if item.page == page_index]:
            _draw_overlay_label(c, label, page_height, source_unit=source_unit)
        c.showPage()
    c.save()


def _draw_overlay_label(c: canvas.Canvas, label: DimensionLabel, page_height: float, source_unit: str = "mm") -> None:
    x0 = label.x0
    y0 = page_height - label.bottom
    x1 = label.x1
    y1 = page_height - label.top
    width = max(1.0, x1 - x0)
    height = max(1.0, y1 - y0)
    font_size = font_size_for_label(height)
    replacement = source_value_to_inches_label(label.value_mm, source_unit)
    text_width = c.stringWidth(replacement, "Helvetica", font_size)

    c.saveState()
    c.setFillColorRGB(1, 1, 1)
    c.setStrokeColorRGB(1, 1, 1)
    cover_x, cover_y, cover_width, cover_height = label_cover_rect(label, page_height)
    c.rect(cover_x, cover_y, cover_width, cover_height, fill=1, stroke=0)
    c.setFillColorRGB(0, 0, 0)
    c.setFont("Helvetica", font_size)
    if label.rotated:
        center_y = y0 + height / 2
        c.translate(x0 + width * 0.72, center_y - text_width / 2)
        c.rotate(90)
        c.drawString(0, 0, replacement)
    else:
        center_x = x0 + width / 2
        baseline = y0 + max(0.8, height * 0.18)
        c.drawString(center_x - text_width / 2, baseline, replacement)
    c.restoreState()


def label_cover_rect(label: DimensionLabel, page_height: float) -> tuple[float, float, float, float]:
    x0 = label.x0
    y0 = page_height - label.bottom
    width = max(1.0, label.width)
    height = max(1.0, label.height)
    return (x0 - 0.8, y0 - 0.6, width + 1.6, height + 1.2)


def font_size_for_label(label_height: float) -> float:
    return max(7.0, min(8.8, label_height * 0.82))


def render_pdf_pages(input_pdf: Path, output_dir: Path, dpi: int = DEFAULT_DPI) -> list[Path]:
    pdftoppm = _pdftoppm_path()
    prefix = output_dir / "page"
    subprocess.run(
        [str(pdftoppm), "-png", "-r", str(dpi), str(input_pdf), str(prefix)],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    return sorted(output_dir.glob("page-*.png"))


def annotate_page(
    image: Image.Image,
    labels: list[DimensionLabel],
    page_width: float,
    page_height: float,
    source_unit: str = "mm",
) -> None:
    draw = ImageDraw.Draw(image)
    sx = image.width / page_width
    sy = image.height / page_height
    font = _load_font(max(8, round(image.height / 150)))
    for label in labels:
        x0 = int(label.x0 * sx)
        y0 = int(label.top * sy)
        x1 = int(label.x1 * sx)
        y1 = int(label.bottom * sy)
        pad_x = max(2, round((x1 - x0) * 0.35))
        pad_y = max(2, round((y1 - y0) * 0.45))
        box = (x0 - pad_x, y0 - pad_y, x1 + pad_x, y1 + pad_y)
        draw.rectangle(box, fill="white")
        replacement = source_value_to_inches_label(label.value_mm, source_unit)
        if label.rotated:
            _draw_rotated_text(image, replacement, box, font)
        else:
            draw.text((box[0] + 1, box[1]), replacement, fill="black", font=font)


def write_log(log_path: Path, labels: list[DimensionLabel], source_unit: str = "mm") -> None:
    with log_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["page", "x0", "top", "source_unit", "original_value", "converted_inches"])
        for label in labels:
            writer.writerow(
                [
                    label.page,
                    round(label.x0, 2),
                    round(label.top, 2),
                    source_unit,
                    label.value_mm,
                    source_value_to_inches_label(label.value_mm, source_unit),
                ]
            )


def _draw_rotated_text(
    image: Image.Image,
    text: str,
    box: tuple[int, int, int, int],
    font: ImageFont.ImageFont,
) -> None:
    text_bbox = ImageDraw.Draw(Image.new("RGB", (1, 1))).textbbox((0, 0), text, font=font)
    width = max(1, text_bbox[2] - text_bbox[0] + 4)
    height = max(1, text_bbox[3] - text_bbox[1] + 4)
    layer = Image.new("RGBA", (width, height), (255, 255, 255, 0))
    layer_draw = ImageDraw.Draw(layer)
    layer_draw.text((2, 1), text, fill="black", font=font)
    rotated = layer.rotate(90, expand=True)
    x = box[0] + max(0, (box[2] - box[0] - rotated.width) // 2)
    y = box[1] + max(0, (box[3] - box[1] - rotated.height) // 2)
    image.paste(rotated.convert("RGB"), (x, y), rotated)


def _load_font(size: int) -> ImageFont.ImageFont:
    for path in [
        Path("C:/Windows/Fonts/arial.ttf"),
        Path("C:/Windows/Fonts/calibri.ttf"),
    ]:
        if path.exists():
            return ImageFont.truetype(str(path), size=size)
    return ImageFont.load_default()


def _pdftoppm_path() -> Path:
    configured = os.environ.get("PDF_INCH_CONVERTER_PDFTOPPM")
    if configured:
        configured_path = Path(configured)
        if configured_path.exists():
            return configured_path
    found = shutil.which("pdftoppm")
    if found:
        return Path(found)
    raise FileNotFoundError(
        "pdftoppm was not found. Install Poppler or set PDF_INCH_CONVERTER_PDFTOPPM to pdftoppm.exe."
    )


def _unique_path(path: Path) -> Path:
    path = Path(path)
    if not path.exists():
        return path
    for index in range(2, 1000):
        candidate = path.with_name(f"{path.stem}-{index}{path.suffix}")
        if not candidate.exists():
            return candidate
    raise FileExistsError(f"Could not find an unused output path for {path}")
