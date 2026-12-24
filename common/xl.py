"""Small helper for formula-driven Excel workbooks: blue = input, black = formula."""
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

INP, STD, HEAD, FILL = Font(name="Arial", size=10, color="0000FF"), Font(name="Arial", size=10), Font(name="Arial", size=10, bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1F3B4D")


def book():
    wb = Workbook(); wb.remove(wb.active); return wb


def put(wb, name, head, rows, fmt=None, width=16, first=30):
    """Write a table. Text starting with '=' is a formula; other numbers are inputs. fmt maps column number to number format."""
    ws = wb.create_sheet(name); ws.append(head)
    for r in rows: ws.append(list(r))
    for row in ws.iter_rows():
        for c in row:
            if c.row == 1: c.font, c.fill = HEAD, FILL; continue
            c.font = INP if isinstance(c.value, (int, float)) and not isinstance(c.value, bool) else STD
            if fmt and c.column in fmt: c.number_format = fmt[c.column]
    for i, _ in enumerate(head): ws.column_dimensions[ws.cell(1, i + 1).column_letter].width = first if i == 0 else width
    ws.freeze_panes = "B2"; return ws
