from pathlib import Path


SOURCE_UNITS = ("mm", "cm")


def source_value_to_inches_label(value: int | float, source_unit: str = "mm") -> str:
    if source_unit == "mm":
        value_mm = float(value)
    elif source_unit == "cm":
        value_mm = float(value) * 10
    else:
        raise ValueError(f"Unsupported source unit: {source_unit}")
    return mm_to_inches_label(value_mm)


def mm_to_inches_label(value_mm: int | float) -> str:
    inches = float(value_mm) / 25.4
    return f'{inches:.1f}"'


def make_output_path(input_path: Path) -> Path:
    return input_path.with_name(f"{input_path.stem}-inch{input_path.suffix}")
