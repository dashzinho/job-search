"""The workbook he checks: book.py DATA.json OUT.xlsx. Sheets: Applications, Accounts, Needs you, the fits by region, Passed over. Nothing personal: his answers stay in his profile.
Run by jobs.py (in a Python that has openpyxl). Never holds a password: an account's row says where the password is."""
import json, sys

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

d = json.load(open(sys.argv[1], encoding="utf-8"))
wb = Workbook()
first = True
for name, head, rows in d["sheets"]:
    ws = wb.active if first else wb.create_sheet()
    first = False
    ws.title = name
    ws.append(head)
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="1F3864")
    for r in rows:
        ws.append(["" if v is None else v for v in r])
    for i, h in enumerate(head, 1):
        longest = max([len(str(h))] + [len(str(r[i - 1] or "")) for r in rows[:300]])
        ws.column_dimensions[get_column_letter(i)].width = max(10, min(60, longest + 2))
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(vertical="top", wrap_text=len(str(c.value or "")) > 60)
            if isinstance(c.value, str) and c.value.startswith("http"):
                c.hyperlink = c.value
                c.font = Font(color="0563C1", underline="single")
    ws.freeze_panes = "A2"
    if rows:
        ws.auto_filter.ref = ws.dimensions
wb.save(sys.argv[2])
print(json.dumps({"ok": True}))
