import unittest
from pathlib import Path

import inch_converter_app


class AppResourceTests(unittest.TestCase):
    def test_icon_resource_exists_for_runtime_window_icon(self):
        icon_path = inch_converter_app.resource_path("assets/pdf-inch-converter-icon.ico")

        self.assertTrue(icon_path.exists())
        self.assertEqual(icon_path.suffix.lower(), ".ico")

    def test_app_has_customer_facing_title(self):
        self.assertEqual(inch_converter_app.APP_TITLE, "PDF Inch Converter")

    def test_app_guides_user_to_analyze_before_generate(self):
        self.assertEqual(inch_converter_app.ANALYZE_FIRST_HINT, "Click Analyze PDF before generating.")

    def test_success_message_includes_output_paths_and_count(self):
        message = inch_converter_app.build_success_message(
            output_pdf=Path("C:/drawings/bench-inch.pdf"),
            log_path=Path("C:/drawings/bench-inch-log.csv"),
            converted_count=47,
        )

        self.assertIn("Conversion complete", message)
        self.assertNotIn("47", message)
        self.assertNotIn(str(Path("C:/drawings/bench-inch.pdf")), message)
        self.assertNotIn(str(Path("C:/drawings/bench-inch-log.csv")), message)

    def test_drop_data_parser_accepts_windows_pdf_paths(self):
        dropped = "{C:/drawings/long sofa.pdf} C:/drawings/spec.txt"

        self.assertEqual(
            inch_converter_app.first_pdf_from_drop_data(dropped),
            Path("C:/drawings/long sofa.pdf"),
        )

    def test_drop_data_parser_ignores_non_pdf_files(self):
        self.assertIsNone(inch_converter_app.first_pdf_from_drop_data("C:/drawings/spec.txt"))


if __name__ == "__main__":
    unittest.main()
