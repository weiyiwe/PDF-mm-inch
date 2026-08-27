import unittest

from pdf_inch_converter.dimensions import (
    DimensionLabel,
    filter_dimension_labels,
    is_dimension_text,
    normalize_numeric_text,
)


class DimensionFilteringTests(unittest.TestCase):
    def test_accepts_common_dimension_numbers(self):
        for text in ["4268", "3352", "1930", "1220", "860", "510", "400", "75", "30", "20", "4", "3", "2", "1"]:
            self.assertTrue(is_dimension_text(text), text)

    def test_accepts_diameter_dimensions(self):
        for text in ["\u00d8500", "\u00f8500", "\u03a6500", "\u03c6500", "\u2205500"]:
            self.assertTrue(is_dimension_text(text), text)
            self.assertEqual(DimensionLabel(text, 1, 2, 3, 4, page=1).value_mm, 500)

    def test_rejects_scales_and_non_dimensions(self):
        for text in ["1:10", "2026.06.23", "***"]:
            self.assertFalse(is_dimension_text(text), text)

    def test_normalizes_rotated_numbers_by_reversing_text(self):
        self.assertEqual(normalize_numeric_text("068", rotated=True), "860")
        self.assertEqual(normalize_numeric_text("004", rotated=True), "400")
        self.assertEqual(normalize_numeric_text("510", rotated=False), "510")

    def test_filters_title_block_without_size_limits(self):
        labels = [
            DimensionLabel("1930", 170, 220, 185, 232, page=1),
            DimensionLabel("1", 410, 338, 413, 344, page=1),
            DimensionLabel("40", 714, 240, 727, 248, page=1),
            DimensionLabel("1:10", 155, 343, 162, 347, page=1),
        ]

        kept = filter_dimension_labels(labels, page_width=842)

        self.assertEqual([label.text for label in kept], ["1930", "1"])

    def test_filtered_rotated_label_keeps_normalized_value(self):
        kept = filter_dimension_labels(
            [DimensionLabel("068", 80, 278, 85, 286, page=1, rotated=True)],
            page_width=842,
        )

        self.assertEqual(kept[0].value_mm, 860)
        self.assertTrue(kept[0].rotated)

    def test_keeps_far_right_drawing_dimensions_before_title_block(self):
        labels = [
            DimensionLabel("035", 1003, 430, 1013, 447, page=1, rotated=True),
            DimensionLabel("2026", 1078, 632, 1120, 641, page=1),
        ]

        kept = filter_dimension_labels(labels, page_width=1191)

        self.assertEqual([label.value_mm for label in kept], [530])


if __name__ == "__main__":
    unittest.main()
