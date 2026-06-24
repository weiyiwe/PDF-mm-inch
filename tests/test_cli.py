import unittest

import convert_pdf_to_inches


class CliTests(unittest.TestCase):
    def test_parser_accepts_input_and_optional_output(self):
        parser = convert_pdf_to_inches.build_parser()

        args = parser.parse_args(["drawing.pdf", "--output", "drawing-inch.pdf"])

        self.assertEqual(args.input_pdf, "drawing.pdf")
        self.assertEqual(args.output, "drawing-inch.pdf")

    def test_parser_accepts_source_unit_choice(self):
        parser = convert_pdf_to_inches.build_parser()

        args = parser.parse_args(["drawing.pdf", "--source-unit", "cm"])

        self.assertEqual(args.source_unit, "cm")


if __name__ == "__main__":
    unittest.main()
