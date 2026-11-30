from collections import defaultdict
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter


source = next(p for p in Path(r"C:\Users\user\Desktop").glob("Экспорт списка заявок*.xlsx"))
target = Path(r"C:\Users\user\Desktop\Данные_SLA_по_каждому_типу_полгода_с_процентами.xlsx")

COL_STATUS = 1
COL_CREATED = 3
COL_TYPE = 5
COL_FACT_DONE = 20

active_statuses = {
    "Новая",
    "Назначена",
    "В работе",
    "На паузе",
    "На подтверждении",
    "Возвращена",
}
excluded_types = {
    "Плановое обслуживание",
    "Прочее",
    "Осмотр",
    "Уборка (ПРИМЕР, НЕ ИСПОЛЬЗОВАТЬ)",
}
months = [
    (2025, 11, "Ноябрь"),
    (2025, 12, "Декабрь"),
    (2026, 1, "Январь"),
    (2026, 2, "Февраль"),
    (2026, 3, "Март"),
    (2026, 4, "Апрель"),
    (2026, 5, "Май"),
]
month_keys = [(year, month) for year, month, _ in months]


def parse_dt(value):
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    text = str(value).strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%d.%m.%Y %H:%M:%S", "%d.%m.%Y %H:%M"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            pass
    return None


def main_type(value):
    text = str(value).strip() if value is not None else ""
    return (text.split("->", 1)[0].strip() if text else "Не указан") or "Не указан"


def bucket():
    return {"days": 0.0, "count": 0}


avg_data = defaultdict(lambda: defaultdict(bucket))
source_wb = load_workbook(source, read_only=True, data_only=True)
source_ws = source_wb.active

for row in source_ws.iter_rows(min_row=2, values_only=True):
    status = str(row[COL_STATUS]).strip() if row[COL_STATUS] is not None else ""
    if status in active_statuses:
        continue

    created = parse_dt(row[COL_CREATED])
    fact = parse_dt(row[COL_FACT_DONE])
    if not created or not fact:
        continue

    month_key = (fact.year, fact.month)
    if month_key not in month_keys:
        continue

    ticket_type = main_type(row[COL_TYPE])
    if ticket_type in excluded_types:
        continue

    days = (fact - created).total_seconds() / 86400
    avg_data[ticket_type][month_key]["days"] += days
    avg_data[ticket_type][month_key]["count"] += 1


wb = load_workbook(target)
ws = wb.worksheets[0]

for row_idx in range(1, ws.max_row + 1):
    if ws.cell(row_idx, 1).value == "Средний срок закрытия, дней":
        ws.delete_rows(row_idx, ws.max_row - row_idx + 1)
        break

header_fill = PatternFill("solid", fgColor="1F4E78")
section_fill = PatternFill("solid", fgColor="D9EAF7")
white_bold = Font(color="FFFFFF", bold=True)
bold = Font(bold=True)
thin = Side(style="thin", color="D9D9D9")
border = Border(left=thin, right=thin, top=thin, bottom=thin)

start_row = ws.max_row + 4
ws.cell(start_row, 1, "Средний срок закрытия, дней")
ws.cell(start_row, 1).font = bold
ws.cell(start_row, 1).fill = section_fill

header_row = start_row + 1
ws.cell(header_row, 1, "Тип заявки")
for col_idx, (_, _, label) in enumerate(months, start=2):
    ws.cell(header_row, col_idx, label)
total_col = 2 + len(months)
ws.cell(header_row, total_col, "Среднее за период")

for cell in ws[header_row]:
    if cell.column <= total_col:
        cell.fill = header_fill
        cell.font = white_bold
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border

type_order = []
for row_idx in range(3, 19):
    value = ws.cell(row_idx, 1).value
    if value:
        type_order.append(value)

data_start = header_row + 1
for offset, ticket_type in enumerate(type_order):
    row_idx = data_start + offset
    ws.cell(row_idx, 1, ticket_type)
    total_days = 0.0
    total_count = 0
    for col_idx, month_key in enumerate(month_keys, start=2):
        bucket_value = avg_data[ticket_type][month_key]
        if bucket_value["count"]:
            value = bucket_value["days"] / bucket_value["count"]
            ws.cell(row_idx, col_idx, value)
            total_days += bucket_value["days"]
            total_count += bucket_value["count"]
        else:
            ws.cell(row_idx, col_idx, 0)
    ws.cell(row_idx, total_col, total_days / total_count if total_count else 0)

for row in ws.iter_rows(min_row=data_start, max_row=data_start + len(type_order) - 1, min_col=1, max_col=total_col):
    for cell in row:
        cell.border = border
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        if cell.column > 1:
            cell.number_format = "0.0"

for col_idx in range(1, total_col + 1):
    letter = get_column_letter(col_idx)
    max_len = max(len(str(cell.value)) if cell.value is not None else 0 for cell in ws[letter])
    ws.column_dimensions[letter].width = min(max(max_len + 2, 12), 35)

notes = wb["Пояснения"] if "Пояснения" in wb.sheetnames else wb.create_sheet("Пояснения")
notes.append(["Средний срок закрытия", "Добавлен на лист По типам: среднее количество дней от Дата создания до Фактический срок выполнения, по тем же фильтрам и периоду."])
last_row = notes.max_row
for cell in notes[last_row]:
    cell.border = border
    cell.alignment = Alignment(vertical="top", wrap_text=True)
notes.cell(last_row, 1).font = bold

wb.save(target)
print(target)
