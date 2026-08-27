import unittest
from pathlib import Path
import tempfile

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from pdf_inch_converter.extract import analyze_pdf, labels_from_words, raw_labels_from_words


class ExtractTests(unittest.TestCase):
    def test_labels_from_words_marks_tall_digit_runs_as_rotated(self):
        words = [
            {"text": "1930", "x0": 174.24, "top": 224.99, "x1": 184.32, "bottom": 230.03},
            {"text": "068", "x0": 80.27, "top": 278.28, "x1": 85.31, "bottom": 285.84},
            {"text": "1:10", "x0": 155.27, "top": 343.64, "x1": 161.11, "bottom": 346.88},
        ]

        labels = labels_from_words(words, page=1, page_width=842)

        self.assertEqual([(label.value_mm, label.rotated) for label in labels], [(1930, False), (860, True)])

    def test_labels_from_words_marks_short_numbers_in_rotated_column(self):
        words = [
            {"text": "57", "x0": 319.67, "top": 280.2, "x1": 324.71, "bottom": 285.24},
            {"text": "583", "x0": 319.67, "top": 299.4, "x1": 324.71, "bottom": 306.96},
        ]

        labels = labels_from_words(words, page=1, page_width=842)

        self.assertEqual([(label.value_mm, label.rotated) for label in labels], [(75, True), (385, True)])

    def test_raw_labels_from_words_keeps_title_block_candidates_for_analysis(self):
        words = [
            {"text": "035", "x0": 1003.17, "top": 430.98, "x1": 1012.89, "bottom": 447.2},
            {"text": "2026", "x0": 1078.56, "top": 631.86, "x1": 1120.08, "bottom": 641.10},
        ]

        labels = raw_labels_from_words(words, page=1)

        self.assertEqual([label.normalized_text for label in labels], ["530", "2026"])

    def test_raw_labels_from_words_accepts_diameter_dimensions(self):
        words = [
            {"text": "\u2205500", "x0": 100, "top": 100, "x1": 145, "bottom": 112},
        ]

        labels = raw_labels_from_words(words, page=1)

        self.assertEqual(labels[0].normalized_text, "500")
        self.assertEqual(labels[0].value_mm, 500)

    def test_raw_labels_from_words_merges_split_digit_words(self):
        words = [
            {"text": "3", "x0": 100, "top": 100, "x1": 110, "bottom": 112},
            {"text": "0", "x0": 111, "top": 100, "x1": 121, "bottom": 112},
        ]

        labels = raw_labels_from_words(words, page=1)

        self.assertEqual([label.normalized_text for label in labels], ["30"])
        self.assertEqual(labels[0].x0, 100)
        self.assertEqual(labels[0].x1, 121)

    def test_analyze_pdf_reports_page_progress(self):
        with tempfile.TemporaryDirectory() as tmp:
            pdf_path = Path(tmp) / "multi-page.pdf"
            c = canvas.Canvas(str(pdf_path), pagesize=A4)
            for value in ["100", "200", "300"]:
                c.drawString(100, 500, value)
                c.showPage()
            c.save()

            progress: list[tuple[int, int]] = []

            analyze_pdf(pdf_path, progress_callback=lambda page, total: progress.append((page, total)))

            self.assertEqual(progress, [(1, 3), (2, 3), (3, 3)])


if __name__ == "__main__":
    unittest.main()
