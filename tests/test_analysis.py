import unittest

from pdf_inch_converter.analysis import analyze_labels
from pdf_inch_converter.dimensions import DimensionLabel


class AnalysisTests(unittest.TestCase):
    def test_analysis_separates_convertible_labels_from_excluded_title_block(self):
        raw_labels = [
            DimensionLabel("1140", 822, 106, 844, 116, page=1),
            DimensionLabel("035", 1003, 430, 1013, 447, page=1, rotated=True),
            DimensionLabel("2026", 1078, 632, 1120, 641, page=1),
            DimensionLabel("1", 312, 317, 320, 330, page=1),
        ]

        analysis = analyze_labels(raw_labels, page_sizes=[(1191, 842)])

        self.assertEqual(analysis.candidate_count, 4)
        self.assertEqual([label.value_mm for label in analysis.convertible_labels], [1140, 530, 1])
        self.assertEqual(len(analysis.excluded_labels), 1)
        self.assertEqual(analysis.page_regions[1].convertible_x0, 0)
        self.assertGreaterEqual(analysis.page_regions[1].convertible_x1, 1003)
        self.assertLess(analysis.page_regions[1].convertible_x1, 1078)

    def test_analysis_summary_is_user_readable(self):
        analysis = analyze_labels(
            [
                DimensionLabel("1930", 170, 220, 185, 232, page=1),
                DimensionLabel("1", 410, 338, 413, 344, page=1),
            ],
            page_sizes=[(842, 595)],
        )

        self.assertIn("Candidates: 2", analysis.summary())
        self.assertIn("Will convert: 2", analysis.summary())
        self.assertIn("Excluded: 0", analysis.summary())


if __name__ == "__main__":
    unittest.main()
