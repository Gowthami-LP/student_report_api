import csv
from pathlib import Path
from xml.sax.saxutils import escape

from openpyxl import Workbook
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

OUTPUT_DIR = Path(__file__).resolve().parents[2] / "generated_reports"
FIELDS = ("name", "age", "gender", "course")
HEADERS = ("Name", "Age", "Gender", "Course")


def _safe_csv_value(value: str | int) -> str | int:
    if isinstance(value, str) and value.lstrip(" \t\r\n").startswith(
        ("=", "+", "-", "@")
    ):
        return f"'{value}"
    return value


def create_excel(records: list[dict], report_folder: Path) -> Path:
    report_folder.mkdir(parents=True, exist_ok=True)
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Student Details"
    sheet.append(HEADERS)
    for record in records:
        sheet.append([record[field] for field in FIELDS])
        for column, field in enumerate(FIELDS, start=1):
            if field != "age":
                sheet.cell(row=sheet.max_row, column=column).data_type = "s"

    file_path = report_folder / "students.xlsx"
    workbook.save(file_path)
    return file_path


def create_csv(records: list[dict], report_folder: Path) -> Path:
    report_folder.mkdir(parents=True, exist_ok=True)
    file_path = report_folder / "students.csv"
    with file_path.open("w", newline="", encoding="utf-8-sig") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(
            {
                field: _safe_csv_value(record[field])
                for field in FIELDS
            }
            for record in records
        )
    return file_path


def create_pdf(records: list[dict], report_folder: Path) -> Path:
    report_folder.mkdir(parents=True, exist_ok=True)
    file_path = report_folder / "students.pdf"
    document = SimpleDocTemplate(
        str(file_path),
        pagesize=landscape(A4),
        rightMargin=15 * mm,
        leftMargin=15 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
    )
    styles = getSampleStyleSheet()
    table_data = [
        [Paragraph(f"<b>{header}</b>", styles["BodyText"]) for header in HEADERS]
    ]
    for record in records:
        table_data.append(
            [
                Paragraph(escape(str(record[field])), styles["BodyText"])
                for field in FIELDS
            ]
        )

    table = Table(table_data, repeatRows=1, hAlign="LEFT")
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#d9eaf7")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.whitesmoke]),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    document.build([Paragraph("Student Details", styles["Title"]), Spacer(1, 8), table])
    return file_path


def generate_all_reports(
    records: list[dict], report_id: str
) -> dict[str, Path]:
    report_folder = OUTPUT_DIR / report_id
    report_folder.mkdir(parents=True, exist_ok=True)
    return {
        "excel": create_excel(records, report_folder),
        "csv": create_csv(records, report_folder),
        "pdf": create_pdf(records, report_folder),
    }