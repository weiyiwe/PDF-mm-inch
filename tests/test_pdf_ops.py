from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from reportlab.lib.pagesizes import landscape, A4
from reportlab.pdfgen import canvas
from pypdf import PdfReader, PdfWriter

from pdf_inch_converter.pdf_ops import convert_pdf, font_size_for_label, label_cover_rect, _pdftoppm_path
from pdf_inch_converter.dimensions import DimensionLabel
from pdf_inch_converter.extract import analyze_pdf


class PdfOpsTests(unittest.TestCase):
    def test_font_size_for_label_is_readable_for_cad_dimension_text(self):
        self.assertGreaterEqual(font_size_for_label(9.72), 7.0)
        self.assertGreaterEqual(font_size_for_label(16.21), 7.0)

    def test_label_cover_rect_stays_close_to_original_text_box(self):
        label = DimensionLabel("1700", 742.32, 357.05, 763.94, 366.77, page=1)

        x, y, width, height = label_cover_rect(label, page_height=842)

        self.assertLessEqual(width, label.width + 2.0)
        self.assertLessEqual(height, label.height + 2.0)
        self.assertAlmostEqual(x, label.x0 - 0.8)
        self.assertAlmostEqual(y, 842 - label.bottom - 0.6)

    def test_convert_pdf_creates_output_pdf_and_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            input_pdf = tmp_path / "sample.pdf"
            output_pdf = tmp_path / "sample-inch.pdf"
            output_log = tmp_path / "sample-inch-log.csv"

            c = canvas.Canvas(str(input_pdf), pagesize=landscape(A4))
            c.setFont("Helvetica", 8)
            c.drawString(120, 360, "1930")
            c.showPage()
            c.save()

            result = convert_pdf(input_pdf, output_pdf=output_pdf, log_path=output_log)

            self.assertTrue(result.output_pdf.exists())
            self.assertTrue(result.log_path.exists())
            log_text = result.log_path.read_text(encoding="utf-8")
            self.assertIn("1930", log_text)
            self.assertIn('76.0"', log_text)

    def test_convert_pdf_can_treat_source_numbers_as_centimeters(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            input_pdf = tmp_path / "sample-cm.pdf"
            output_pdf = tmp_path / "sample-cm-inch.pdf"
            output_log = tmp_path / "sample-cm-inch-log.csv"

            c = canvas.Canvas(str(input_pdf), pagesize=landscape(A4))
            c.setFont("Helvetica", 8)
            c.drawString(120, 360, "193")
            c.showPage()
            c.save()

            result = convert_pdf(input_pdf, output_pdf=output_pdf, log_path=output_log, source_unit="cm")

            output_text = PdfReader(str(result.output_pdf)).pages[0].extract_text()
            log_text = result.log_path.read_text(encoding="utf-8")
            self.assertIn('76.0"', output_text)
            self.assertIn("cm", log_text)
            self.assertIn('76.0"', log_text)

    def test_convert_pdf_preserves_original_pdf_text_layer(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            input_pdf = tmp_path / "vector.pdf"
            output_pdf = tmp_path / "vector-inch.pdf"

            c = canvas.Canvas(str(input_pdf), pagesize=landscape(A4))
            c.setFont("Helvetica", 8)
            c.drawString(120, 360, "1930")
            c.line(80, 350, 220, 350)
            c.showPage()
            c.save()

            result = convert_pdf(input_pdf, output_pdf=output_pdf)

            output_text = PdfReader(str(result.output_pdf)).pages[0].extract_text()
            self.assertIn("1930", output_text)
            self.assertIn('76.0"', output_text)

    def test_convert_pdf_normalizes_rotated_pages_before_overlay(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            base_pdf = tmp_path / "base.pdf"
            input_pdf = tmp_path / "rotated.pdf"
            output_pdf = tmp_path / "rotated-inch.pdf"

            c = canvas.Canvas(str(base_pdf), pagesize=landscape(A4))
            c.setFont("Helvetica", 8)
            c.drawString(120, 360, "1930")
            c.showPage()
            c.save()

            reader = PdfReader(str(base_pdf))
            page = reader.pages[0]
            page.rotate(270)
            writer = PdfWriter()
            writer.add_page(page)
            with input_pdf.open("wb") as handle:
                writer.write(handle)

            result = convert_pdf(input_pdf, output_pdf=output_pdf)

            output_page = PdfReader(str(result.output_pdf)).pages[0]
            self.assertEqual(output_page.rotation, 0)

    def test_convert_pdf_can_reuse_precomputed_analysis(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            input_pdf = tmp_path / "sample.pdf"
            output_pdf = tmp_path / "sample-inch.pdf"

            c = canvas.Canvas(str(input_pdf), pagesize=landscape(A4))
            c.setFont("Helvetica", 8)
            c.drawString(120, 360, "1930")
            c.showPage()
            c.save()

            analysis, page_sizes = analyze_pdf(input_pdf)
            result = convert_pdf(input_pdf, output_pdf=output_pdf, analysis=analysis, page_sizes=page_sizes)

            self.assertEqual(result.converted_count, analysis.converted_count)
            self.assertTrue(result.output_pdf.exists())

    def test_pdftoppm_path_can_come_from_environment(self):
        expected = Path("C:/tools/poppler/pdftoppm.exe")

        with patch.dict("os.environ", {"PDF_INCH_CONVERTER_PDFTOPPM": str(expected)}), patch(
            "pathlib.Path.exists", return_value=True
        ):
            self.assertEqual(_pdftoppm_path(), expected)


if __name__ == "__main__":
    unittest.main()
