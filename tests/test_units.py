from pathlib import Path
import unittest

from pdf_inch_converter.units import make_output_path, source_value_to_inches_label, mm_to_inches_label


class UnitConversionTests(unittest.TestCase):
    def test_mm_to_inches_label_keeps_one_decimal_place(self):
        self.assertEqual(mm_to_inches_label(1930), '76.0"')
        self.assertEqual(mm_to_inches_label(1220), '48.0"')
        self.assertEqual(mm_to_inches_label(860), '33.9"')
        self.assertEqual(mm_to_inches_label(510), '20.1"')
        self.assertEqual(mm_to_inches_label(400), '15.7"')

    def test_source_value_to_inches_label_supports_centimeters(self):
        self.assertEqual(source_value_to_inches_label(193, "cm"), '76.0"')
        self.assertEqual(source_value_to_inches_label(86, "cm"), '33.9"')
        self.assertEqual(source_value_to_inches_label(1930, "mm"), '76.0"')

    def test_make_output_path_adds_inch_suffix(self):
        source = Path("C:/drawings/bench.pdf")

        self.assertEqual(
            make_output_path(source),
            Path("C:/drawings/bench-inch.pdf"),
        )


if __name__ == "__main__":
    unittest.main()
