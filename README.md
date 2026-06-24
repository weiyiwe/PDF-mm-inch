# PDF Inch Converter

Windows-friendly tool for converting CAD drawing PDF dimension labels from
millimeters or centimeters to inch-only labels with one decimal place.

## Features

- Desktop app with PDF file selection and drag-and-drop upload.
- Source unit switch for millimeters or centimeters.
- Two-step workflow: analyze the drawing first, then generate the inch PDF.
- Conversion log CSV for auditing converted labels.
- Preserves the original PDF and overlays inch labels on a new output file.

## Install

Use Python 3.12 or newer.

```powershell
python -m pip install -r requirements.txt
```

## Run The Desktop App

```powershell
python inch_converter_app.py
```

1. Choose or drag in a CAD PDF drawing.
2. Select the source unit in the top-right corner.
3. Click `Analyze PDF`.
4. Click `Generate inch PDF`.
5. Review the generated `*-inch.pdf` and `*-inch-log.csv`.

## Run From Command Line

```powershell
python convert_pdf_to_inches.py "drawing.pdf"
```

Use centimeter source dimensions:

```powershell
python convert_pdf_to_inches.py "drawing.pdf" --source-unit cm
```

Optional output paths:

```powershell
python convert_pdf_to_inches.py "drawing.pdf" --output "drawing-inch.pdf" --log "drawing-inch-log.csv"
```

## Conversion Rule

Millimeter source:

```text
inches = mm / 25.4
```

Centimeter source:

```text
inches = cm * 10 / 25.4
```

Example millimeter conversions:

- `1930` -> `76.0"`
- `1220` -> `48.0"`
- `860` -> `33.9"`
- `510` -> `20.1"`
- `400` -> `15.7"`

## Build EXE

```powershell
python -m PyInstaller --noconfirm --clean --onefile --windowed --name "PDF-Inch-Converter" --icon "assets\pdf-inch-converter-icon.ico" --add-data "assets;assets" --collect-all tkinterdnd2 inch_converter_app.py
```

The generated executable appears in `dist/`.

## Notes

This works best with CAD or Autodesk PDFs where dimension numbers are still
present as PDF text with coordinates. It avoids title blocks and scale values
such as `1:10`.
