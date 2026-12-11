"""Generate a formula-driven, Google Sheets-compatible Excel performance report."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from src.config import (
    DEFAULT_OUTPUT_REPORT,
    TARGET_MAX_COST_PER_VALID_LEAD,
    TARGET_VALID_LEADS_PER_DAY,
)

# Color palette (clean agency navy & slate theme)
NAVY_FILL = PatternFill("solid", fgColor="1B365D")
SUBHEADER_FILL = PatternFill("solid", fgColor="2C5282")
SECTION_FILL = PatternFill("solid", fgColor="EDF2F7")
TOTAL_FILL = PatternFill("solid", fgColor="E2E8F0")
ZEBRA_FILL = PatternFill("solid", fgColor="F8FAFC")

GREEN_FILL = PatternFill("solid", fgColor="DCFCE7")
GREEN_FONT = Font(name="Calibri", size=10, bold=True, color="166534")
AMBER_FILL = PatternFill("solid", fgColor="FEF3C7")
AMBER_FONT = Font(name="Calibri", size=10, bold=True, color="92400E")
RED_FILL = PatternFill("solid", fgColor="FEE2E2")
RED_FONT = Font(name="Calibri", size=10, bold=True, color="991B1B")
BLUE_FILL = PatternFill("solid", fgColor="DBEAFE")
BLUE_FONT = Font(name="Calibri", size=10, bold=True, color="1E40AF")

TITLE_FONT = Font(name="Calibri", size=14, bold=True, color="FFFFFF")
SUBTITLE_FONT = Font(name="Calibri", size=10, italic=True, color="334155")
SECTION_FONT = Font(name="Calibri", size=11, bold=True, color="1B365D")
HEADER_FONT = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
BODY_FONT = Font(name="Calibri", size=10, color="0F172A")
BOLD_FONT = Font(name="Calibri", size=10, bold=True, color="0F172A")

THIN_SIDE = Side(style="thin", color="CBD5E1")
MED_NAVY_SIDE = Side(style="medium", color="1B365D")
CELL_BORDER = Border(
    left=THIN_SIDE, right=THIN_SIDE, top=THIN_SIDE, bottom=THIN_SIDE
)
TOTAL_BORDER = Border(
    left=THIN_SIDE, right=THIN_SIDE, top=MED_NAVY_SIDE, bottom=MED_NAVY_SIDE
)

FMT_INR = "₹#,##0"
FMT_INR_DEC = "₹#,##0.00"
FMT_INT = "#,##0"
FMT_PCT_1 = "0.0%"
FMT_PCT_2 = "0.00%"
FMT_DEC_2 = "0.00"
FMT_DATE = "yyyy-mm-dd"


def _style_header_row(ws, row_idx: int, num_cols: int) -> None:
    ws.row_dimensions[row_idx].height = 28
    for col_idx in range(1, num_cols + 1):
        cell = ws.cell(row=row_idx, column=col_idx)
        cell.fill = SUBHEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(
            horizontal="center", vertical="center", wrap_text=True
        )
        cell.border = CELL_BORDER


def _auto_fit_columns(ws, min_width: int = 10, max_width: int = 38) -> None:
    for col in ws.columns:
        col_letter = get_column_letter(col[0].column)
        max_len = 0
        for cell in col:
            val = cell.value
            if val is None:
                continue
            val_str = str(val)
            if val_str.startswith("="):
                # Approximate displayed width for formula cells
                max_len = max(max_len, 14)
            else:
                lines = val_str.split("\n")
                max_len = max(max_len, max(len(line) for line in lines))
        ws.column_dimensions[col_letter].width = max(
            min_width, min(max_len + 3, max_width)
        )


def _write_crm_leads_sheet(
    wb: Workbook, classified_crm_df: pd.DataFrame
) -> int:
    ws = wb.create_sheet("CRM Leads")
    ws.views.sheetView[0].showGridLines = True

    headers = [
        "Lead ID",
        "Date",
        "Time",
        "Source",
        "Name",
        "Phone",
        "Email",
        "City",
        "Course Interested",
        "Message",
        "Cleaned Phone",
        "Label",
        "Interest",
        "Classification Reason",
    ]
    hitl_cols = [
        "Predicted Label",
        "Predicted Interest",
        "AI Suggested Interest",
        "Review Status",
        "Human Label",
        "Human Interest",
        "Reviewer",
        "Review Notes",
        "Reviewed At",
    ]
    include_hitl = "Predicted Label" in classified_crm_df.columns
    if include_hitl:
        headers.extend(hitl_cols)

    ws.append(headers)
    _style_header_row(ws, 1, len(headers))

    for row_idx, (_, rec) in enumerate(classified_crm_df.iterrows(), start=2):
        date_val = (
            rec["Date"].to_pydatetime()
            if hasattr(rec["Date"], "to_pydatetime")
            else rec["Date"]
        )
        values = [
            rec["Lead ID"],
            date_val,
            rec["Time"],
            rec["Source"],
            rec["Name"],
            "" if pd.isna(rec["Phone"]) else str(rec["Phone"]),
            "" if pd.isna(rec["Email"]) else str(rec["Email"]),
            rec["City"],
            rec["Course Interested"],
            "" if pd.isna(rec["Message"]) else str(rec["Message"]),
            "" if pd.isna(rec["Cleaned Phone"]) else str(rec["Cleaned Phone"]),
            rec["Label"],
            "" if pd.isna(rec["Interest"]) else str(rec["Interest"]),
            rec["Classification Reason"],
        ]
        if include_hitl:
            values.extend(
                [
                    "" if pd.isna(rec.get(col)) else str(rec.get(col))
                    for col in hitl_cols
                ]
            )
        for col_idx, val in enumerate(values, start=1):
            cell = ws.cell(row=row_idx, column=col_idx, value=val)
            cell.font = BODY_FONT
            cell.border = CELL_BORDER
            if row_idx % 2 == 1:
                cell.fill = ZEBRA_FILL
            if col_idx == 2:
                cell.number_format = FMT_DATE
                cell.alignment = Alignment(horizontal="center", vertical="center")
            elif col_idx in (1, 3, 6, 11, 12, 13, 15, 16, 17, 18, 19, 20):
                if col_idx in (6, 11):
                    cell.number_format = "@"
                cell.alignment = Alignment(horizontal="center", vertical="center")
            else:
                cell.alignment = Alignment(
                    horizontal="left", vertical="center", wrap_text=(col_idx in (10, 14, 22))
                )

    end_row = len(classified_crm_df) + 1
    ws.freeze_panes = "A2"
    last_col_letter = get_column_letter(len(headers))
    ws.auto_filter.ref = f"A1:{last_col_letter}{end_row}"

    # Conditional formatting for Label (L) and Interest (M)
    ws.conditional_formatting.add(
        f"L2:L{end_row}",
        CellIsRule(operator="equal", formula=['"Valid"'], fill=GREEN_FILL, font=GREEN_FONT),
    )
    ws.conditional_formatting.add(
        f"L2:L{end_row}",
        CellIsRule(operator="equal", formula=['"Duplicate"'], fill=AMBER_FILL, font=AMBER_FONT),
    )
    ws.conditional_formatting.add(
        f"L2:L{end_row}",
        CellIsRule(operator="equal", formula=['"Junk"'], fill=RED_FILL, font=RED_FONT),
    )
    ws.conditional_formatting.add(
        f"M2:M{end_row}",
        CellIsRule(operator="equal", formula=['"Hot"'], fill=RED_FILL, font=RED_FONT),
    )
    ws.conditional_formatting.add(
        f"M2:M{end_row}",
        CellIsRule(operator="equal", formula=['"Warm"'], fill=AMBER_FILL, font=AMBER_FONT),
    )
    ws.conditional_formatting.add(
        f"M2:M{end_row}",
        CellIsRule(operator="equal", formula=['"Cold"'], fill=BLUE_FILL, font=BLUE_FONT),
    )

    _auto_fit_columns(ws, min_width=10, max_width=42)
    ws.column_dimensions["J"].width = 34
    ws.column_dimensions["N"].width = 42
    return end_row


def _write_campaign_data_sheet(
    wb: Workbook, campaign_df: pd.DataFrame, crm_end_row: int
) -> int:
    ws = wb.create_sheet("Campaign Data")
    ws.views.sheetView[0].showGridLines = True

    headers = [
        "Date",
        "Platform",
        "Campaign",
        "Bid Strategy",
        "Target CPA (₹)",
        "Max CPC (₹)",
        "Daily Budget (₹)",
        "Impressions",
        "Clicks",
        "Cost (₹)",
        "Leads (platform)",
        "Search Impr. Share (%)",
        "Impr. Share Lost – Budget (%)",
        "Impr. Share Lost – Rank (%)",
        "Frequency",
        "CTR (%)",
        "Platform Conv. Rate (%)",
        "Cost / Platform Lead (₹)",
        "Budget Utilisation (%)",
        "Valid CRM Leads",
        "Cost / Valid Lead (₹)",
    ]
    ws.append(headers)
    _style_header_row(ws, 1, len(headers))

    for row_idx, (_, rec) in enumerate(campaign_df.iterrows(), start=2):
        date_val = (
            rec["Date"].to_pydatetime()
            if hasattr(rec["Date"], "to_pydatetime")
            else rec["Date"]
        )
        raw_vals = [
            date_val,
            rec["Platform"],
            rec["Campaign"],
            rec["Bid Strategy"],
            None if pd.isna(rec["Target CPA (₹)"]) else float(rec["Target CPA (₹)"]),
            None if pd.isna(rec["Max CPC (₹)"]) else float(rec["Max CPC (₹)"]),
            float(rec["Daily Budget (₹)"]),
            int(rec["Impressions"]),
            int(rec["Clicks"]),
            float(rec["Cost (₹)"]),
            int(rec["Leads (platform)"]),
            None
            if pd.isna(rec["Search Impr. Share (%)"])
            else float(rec["Search Impr. Share (%)"]),
            None
            if pd.isna(rec["Impr. Share Lost – Budget (%)"])
            else float(rec["Impr. Share Lost – Budget (%)"]),
            None
            if pd.isna(rec["Impr. Share Lost – Rank (%)"])
            else float(rec["Impr. Share Lost – Rank (%)"]),
            None if pd.isna(rec["Frequency"]) else float(rec["Frequency"]),
            f"=IFERROR(I{row_idx}/H{row_idx}, 0)",
            f"=IFERROR(K{row_idx}/I{row_idx}, 0)",
            f'=IFERROR(J{row_idx}/K{row_idx}, "")',
            f"=IFERROR(J{row_idx}/G{row_idx}, 0)",
            (
                f"=COUNTIFS('CRM Leads'!$B$2:$B${crm_end_row}, A{row_idx}, "
                f"'CRM Leads'!$D$2:$D${crm_end_row}, C{row_idx}, "
                f"'CRM Leads'!$L$2:$L${crm_end_row}, \"Valid\")"
            ),
            f'=IFERROR(J{row_idx}/T{row_idx}, "")',
        ]
        for col_idx, val in enumerate(raw_vals, start=1):
            cell = ws.cell(row=row_idx, column=col_idx, value=val)
            cell.font = BODY_FONT
            cell.border = CELL_BORDER
            if row_idx % 2 == 1:
                cell.fill = ZEBRA_FILL

            if col_idx == 1:
                cell.number_format = FMT_DATE
                cell.alignment = Alignment(horizontal="center", vertical="center")
            elif col_idx in (5, 6, 7, 10):
                cell.number_format = FMT_INR
                cell.alignment = Alignment(horizontal="right", vertical="center")
            elif col_idx in (8, 9, 11, 20):
                cell.number_format = FMT_INT
                cell.alignment = Alignment(horizontal="right", vertical="center")
            elif col_idx in (12, 13, 14, 15):
                cell.number_format = FMT_DEC_2
                cell.alignment = Alignment(horizontal="right", vertical="center")
            elif col_idx in (16, 17):
                cell.number_format = FMT_PCT_2
                cell.alignment = Alignment(horizontal="right", vertical="center")
            elif col_idx == 19:
                cell.number_format = FMT_PCT_1
                cell.alignment = Alignment(horizontal="right", vertical="center")
            elif col_idx in (18, 21):
                cell.number_format = FMT_INR_DEC
                cell.alignment = Alignment(horizontal="right", vertical="center")
            else:
                cell.alignment = Alignment(horizontal="left", vertical="center")

    end_row = len(campaign_df) + 1
    ws.freeze_panes = "D2"
    ws.auto_filter.ref = f"A1:U{end_row}"

    # Conditional formatting: Budget Utilisation > 120%, Cost / Valid Lead > 800, Platform Leads = 0
    ws.conditional_formatting.add(
        f"S2:S{end_row}",
        CellIsRule(operator="greaterThan", formula=["1.2"], fill=RED_FILL, font=RED_FONT),
    )
    ws.conditional_formatting.add(
        f"U2:U{end_row}",
        CellIsRule(
            operator="greaterThan",
            formula=[str(TARGET_MAX_COST_PER_VALID_LEAD)],
            fill=RED_FILL,
            font=RED_FONT,
        ),
    )
    ws.conditional_formatting.add(
        f"K2:K{end_row}",
        CellIsRule(operator="equal", formula=["0"], fill=AMBER_FILL, font=AMBER_FONT),
    )

    _auto_fit_columns(ws, min_width=11, max_width=32)
    return end_row


def _write_daily_performance_sheet(
    wb: Workbook,
    dates: list[pd.Timestamp],
    camp_end_row: int,
    crm_end_row: int,
) -> tuple[int, int]:
    ws = wb.create_sheet("Daily Performance")
    ws.views.sheetView[0].showGridLines = True

    ws.merge_cells("A1:R1")
    ws["A1"] = "Nova Institute of Management, Pune — Daily Performance (16–29 Nov 2026)"
    ws["A1"].fill = NAVY_FILL
    ws["A1"].font = TITLE_FONT
    ws["A1"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 30

    ws.merge_cells("A2:R2")
    ws["A2"] = (
        f"Objectives: >= {TARGET_VALID_LEADS_PER_DAY} Valid Leads/Day | "
        f"<= ₹{int(TARGET_MAX_COST_PER_VALID_LEAD)} Cost Per Valid Lead | "
        "All values formula-driven from Campaign Data & CRM Leads"
    )
    ws["A2"].font = SUBTITLE_FONT
    ws["A2"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[2].height = 20

    headers = [
        "Date",
        "Daily Budget (₹)",
        "Total Spend (₹)",
        "Budget Utilisation (%)",
        "Impressions",
        "Clicks",
        "CTR (%)",
        "Platform Leads",
        "CRM Enquiries",
        "Valid Leads",
        "Junk Leads",
        "Duplicate Leads",
        "Hot Leads",
        "Warm Leads",
        "Cold Leads",
        "Cost / Valid Lead (₹)",
        "Lead Goal Met (>=25)",
        "CPL Goal Met (<=₹800)",
    ]
    header_row = 4
    for col_idx, h in enumerate(headers, start=1):
        ws.cell(row=header_row, column=col_idx, value=h)
    _style_header_row(ws, header_row, len(headers))

    start_row = 5
    for offset, dt in enumerate(dates):
        r = start_row + offset
        dt_val = dt.to_pydatetime() if hasattr(dt, "to_pydatetime") else dt
        row_formulas = [
            dt_val,
            f"=SUMIF('Campaign Data'!$A$2:$A${camp_end_row}, A{r}, 'Campaign Data'!$G$2:$G${camp_end_row})",
            f"=SUMIF('Campaign Data'!$A$2:$A${camp_end_row}, A{r}, 'Campaign Data'!$J$2:$J${camp_end_row})",
            f"=IFERROR(C{r}/B{r}, 0)",
            f"=SUMIF('Campaign Data'!$A$2:$A${camp_end_row}, A{r}, 'Campaign Data'!$H$2:$H${camp_end_row})",
            f"=SUMIF('Campaign Data'!$A$2:$A${camp_end_row}, A{r}, 'Campaign Data'!$I$2:$I${camp_end_row})",
            f"=IFERROR(F{r}/E{r}, 0)",
            f"=SUMIF('Campaign Data'!$A$2:$A${camp_end_row}, A{r}, 'Campaign Data'!$K$2:$K${camp_end_row})",
            f"=COUNTIF('CRM Leads'!$B$2:$B${crm_end_row}, A{r})",
            f"=COUNTIFS('CRM Leads'!$B$2:$B${crm_end_row}, A{r}, 'CRM Leads'!$L$2:$L${crm_end_row}, \"Valid\")",
            f"=COUNTIFS('CRM Leads'!$B$2:$B${crm_end_row}, A{r}, 'CRM Leads'!$L$2:$L${crm_end_row}, \"Junk\")",
            f"=COUNTIFS('CRM Leads'!$B$2:$B${crm_end_row}, A{r}, 'CRM Leads'!$L$2:$L${crm_end_row}, \"Duplicate\")",
            f"=COUNTIFS('CRM Leads'!$B$2:$B${crm_end_row}, A{r}, 'CRM Leads'!$L$2:$L${crm_end_row}, \"Valid\", 'CRM Leads'!$M$2:$M${crm_end_row}, \"Hot\")",
            f"=COUNTIFS('CRM Leads'!$B$2:$B${crm_end_row}, A{r}, 'CRM Leads'!$L$2:$L${crm_end_row}, \"Valid\", 'CRM Leads'!$M$2:$M${crm_end_row}, \"Warm\")",
            f"=COUNTIFS('CRM Leads'!$B$2:$B${crm_end_row}, A{r}, 'CRM Leads'!$L$2:$L${crm_end_row}, \"Valid\", 'CRM Leads'!$M$2:$M${crm_end_row}, \"Cold\")",
            f'=IFERROR(C{r}/J{r}, "")',
            f'=IF(J{r}>={TARGET_VALID_LEADS_PER_DAY}, "Yes", "No")',
            f'=IF(J{r}=0, "No", IF(P{r}<={int(TARGET_MAX_COST_PER_VALID_LEAD)}, "Yes", "No"))',
        ]
        for col_idx, val in enumerate(row_formulas, start=1):
            cell = ws.cell(row=r, column=col_idx, value=val)
            cell.font = BODY_FONT
            cell.border = CELL_BORDER
            if r % 2 == 1:
                cell.fill = ZEBRA_FILL

            if col_idx == 1:
                cell.number_format = FMT_DATE
                cell.alignment = Alignment(horizontal="center", vertical="center")
            elif col_idx in (2, 3):
                cell.number_format = FMT_INR
                cell.alignment = Alignment(horizontal="right", vertical="center")
            elif col_idx == 4:
                cell.number_format = FMT_PCT_1
                cell.alignment = Alignment(horizontal="right", vertical="center")
            elif col_idx == 7:
                cell.number_format = FMT_PCT_2
                cell.alignment = Alignment(horizontal="right", vertical="center")
            elif col_idx == 16:
                cell.number_format = FMT_INR_DEC
                cell.alignment = Alignment(horizontal="right", vertical="center")
            elif col_idx in (17, 18):
                cell.alignment = Alignment(horizontal="center", vertical="center")
            else:
                cell.number_format = FMT_INT
                cell.alignment = Alignment(horizontal="right", vertical="center")

    end_row = start_row + len(dates) - 1
    total_row = end_row + 1

    totals_formulas = [
        "Total / Overall",
        f"=SUM(B{start_row}:B{end_row})",
        f"=SUM(C{start_row}:C{end_row})",
        f"=IFERROR(C{total_row}/B{total_row}, 0)",
        f"=SUM(E{start_row}:E{end_row})",
        f"=SUM(F{start_row}:F{end_row})",
        f"=IFERROR(F{total_row}/E{total_row}, 0)",
        f"=SUM(H{start_row}:H{end_row})",
        f"=SUM(I{start_row}:I{end_row})",
        f"=SUM(J{start_row}:J{end_row})",
        f"=SUM(K{start_row}:K{end_row})",
        f"=SUM(L{start_row}:L{end_row})",
        f"=SUM(M{start_row}:M{end_row})",
        f"=SUM(N{start_row}:N{end_row})",
        f"=SUM(O{start_row}:O{end_row})",
        f'=IFERROR(C{total_row}/J{total_row}, "")',
        f'=COUNTIF(Q{start_row}:Q{end_row}, "Yes")&" / "&COUNTA(A{start_row}:A{end_row})&" days"',
        f'=IF(P{total_row}<={int(TARGET_MAX_COST_PER_VALID_LEAD)}, "Yes", "No")',
    ]
    for col_idx, val in enumerate(totals_formulas, start=1):
        cell = ws.cell(row=total_row, column=col_idx, value=val)
        cell.fill = TOTAL_FILL
        cell.font = BOLD_FONT
        cell.border = TOTAL_BORDER
        if col_idx == 1:
            cell.alignment = Alignment(horizontal="left", vertical="center")
        elif col_idx in (2, 3):
            cell.number_format = FMT_INR
            cell.alignment = Alignment(horizontal="right", vertical="center")
        elif col_idx == 4:
            cell.number_format = FMT_PCT_1
            cell.alignment = Alignment(horizontal="right", vertical="center")
        elif col_idx == 7:
            cell.number_format = FMT_PCT_2
            cell.alignment = Alignment(horizontal="right", vertical="center")
        elif col_idx == 16:
            cell.number_format = FMT_INR_DEC
            cell.alignment = Alignment(horizontal="right", vertical="center")
        elif col_idx in (17, 18):
            cell.alignment = Alignment(horizontal="center", vertical="center")
        else:
            cell.number_format = FMT_INT
            cell.alignment = Alignment(horizontal="right", vertical="center")

    # Conditional formatting
    ws.conditional_formatting.add(
        f"J{start_row}:J{end_row}",
        CellIsRule(
            operator="greaterThanOrEqual",
            formula=[str(TARGET_VALID_LEADS_PER_DAY)],
            fill=GREEN_FILL,
            font=GREEN_FONT,
        ),
    )
    ws.conditional_formatting.add(
        f"J{start_row}:J{end_row}",
        CellIsRule(
            operator="lessThan",
            formula=[str(TARGET_VALID_LEADS_PER_DAY)],
            fill=AMBER_FILL,
            font=AMBER_FONT,
        ),
    )
    ws.conditional_formatting.add(
        f"P{start_row}:P{end_row}",
        CellIsRule(
            operator="greaterThan",
            formula=[str(TARGET_MAX_COST_PER_VALID_LEAD)],
            fill=RED_FILL,
            font=RED_FONT,
        ),
    )
    ws.conditional_formatting.add(
        f"P{start_row}:P{end_row}",
        CellIsRule(
            operator="lessThanOrEqual",
            formula=[str(TARGET_MAX_COST_PER_VALID_LEAD)],
            fill=GREEN_FILL,
            font=GREEN_FONT,
        ),
    )
    ws.conditional_formatting.add(
        f"Q{start_row}:R{end_row}",
        CellIsRule(operator="equal", formula=['"Yes"'], fill=GREEN_FILL, font=GREEN_FONT),
    )
    ws.conditional_formatting.add(
        f"Q{start_row}:R{end_row}",
        CellIsRule(operator="equal", formula=['"No"'], fill=RED_FILL, font=RED_FONT),
    )

    # Dual-axis combo chart: Daily Spend (Bar) vs Valid Leads (Line on secondary axis)
    bar_chart = BarChart()
    bar_chart.type = "col"
    bar_chart.title = "Daily Ad Spend (₹) vs. Valid CRM Leads (16–29 Nov 2026)"
    bar_chart.style = 10
    bar_chart.y_axis.title = "Total Spend (₹)"
    bar_chart.x_axis.title = "Date"
    bar_chart.y_axis.majorGridlines = None

    spend_data = Reference(ws, min_col=3, min_row=header_row, max_row=end_row)
    date_cats = Reference(ws, min_col=1, min_row=start_row, max_row=end_row)
    bar_chart.add_data(spend_data, titles_from_data=True)
    bar_chart.set_categories(date_cats)
    bar_chart.series[0].graphicalProperties.solidFill = "2C5282"

    line_chart = LineChart()
    leads_data = Reference(ws, min_col=10, min_row=header_row, max_row=end_row)
    line_chart.add_data(leads_data, titles_from_data=True)
    line_chart.y_axis.axId = 200
    line_chart.y_axis.title = "Valid Leads"
    line_chart.y_axis.crosses = "max"
    line_chart.series[0].graphicalProperties.line.solidFill = "DC2626"
    line_chart.series[0].graphicalProperties.line.width = 28000
    line_chart.series[0].marker.symbol = "circle"
    line_chart.series[0].marker.size = 6

    bar_chart += line_chart
    bar_chart.width = 24
    bar_chart.height = 12
    bar_chart.legend.position = "b"
    ws.add_chart(bar_chart, f"A{total_row + 2}")

    ws.freeze_panes = "B5"
    _auto_fit_columns(ws, min_width=11, max_width=24)
    return start_row, total_row


def _write_summary_sheet(
    wb: Workbook,
    campaigns: list[str],
    camp_end_row: int,
    crm_end_row: int,
    daily_start_row: int,
    daily_total_row: int,
) -> None:
    # Create Summary as the first sheet
    ws = wb.create_sheet("Summary", index=0)
    ws.views.sheetView[0].showGridLines = True

    ws.merge_cells("A1:T1")
    ws["A1"] = "Nova Institute of Management, Pune — Marketing Performance Summary"
    ws["A1"].fill = NAVY_FILL
    ws["A1"].font = TITLE_FONT
    ws["A1"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 32

    ws.merge_cells("A2:T2")
    ws["A2"] = (
        "Campaign Period: 16–29 Nov 2026 (14 Days) | "
        f"Goals: >= {TARGET_VALID_LEADS_PER_DAY} Valid Leads/Day & <= ₹{int(TARGET_MAX_COST_PER_VALID_LEAD)} Cost Per Valid Lead"
    )
    ws["A2"].font = SUBTITLE_FONT
    ws["A2"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[2].height = 20

    # Section 1: Portfolio Scorecard (Rows 4-7)
    ws["A4"] = "PORTFOLIO KPI SCORECARD"
    ws["A4"].font = SECTION_FONT

    daily_end_row = daily_total_row - 1
    camp_table_start = 11
    camp_table_total = camp_table_start + len(campaigns)

    kpi_cards = [
        ("Total Ad Spend", f"=F{camp_table_total}", FMT_INR),
        ("Budget Utilisation", f"=G{camp_table_total}", FMT_PCT_1),
        ("Platform Leads (Reported)", f"=K{camp_table_total}", FMT_INT),
        ("Total CRM Enquiries", f"=N{camp_table_total}", FMT_INT),
        ("Valid CRM Leads", f"=O{camp_table_total}", FMT_INT),
        (
            "Avg Valid Leads / Day (Goal >= 25)",
            f"=O{camp_table_total}/COUNTA('Daily Performance'!A{daily_start_row}:A{daily_end_row})",
            FMT_DEC_2,
        ),
        ("Cost / Valid Lead (Goal <= ₹800)", f"=S{camp_table_total}", FMT_INR_DEC),
        (
            "Days Meeting >=25 Valid Leads",
            f"=COUNTIF('Daily Performance'!Q{daily_start_row}:Q{daily_end_row}, \"Yes\")",
            FMT_INT,
        ),
    ]

    for idx, (label, formula, num_fmt) in enumerate(kpi_cards):
        col = 1 + (idx * 2)
        ws.merge_cells(start_row=5, start_column=col, end_row=5, end_column=col + 1)
        ws.merge_cells(start_row=6, start_column=col, end_row=6, end_column=col + 1)
        lbl_cell = ws.cell(row=5, column=col, value=label)
        lbl_cell.fill = SECTION_FILL
        lbl_cell.font = Font(name="Calibri", size=9, bold=True, color="334155")
        lbl_cell.alignment = Alignment(horizontal="center", vertical="center")
        lbl_cell.border = CELL_BORDER
        ws.cell(row=5, column=col + 1).border = CELL_BORDER

        val_cell = ws.cell(row=6, column=col, value=formula)
        val_cell.font = Font(name="Calibri", size=12, bold=True, color="1B365D")
        val_cell.alignment = Alignment(horizontal="center", vertical="center")
        val_cell.number_format = num_fmt
        val_cell.border = CELL_BORDER
        ws.cell(row=6, column=col + 1).border = CELL_BORDER

    ws.row_dimensions[5].height = 22
    ws.row_dimensions[6].height = 26

    # Section 2: Campaign-Wise Performance Table
    ws["A9"] = "CAMPAIGN-WISE KEY PERFORMANCE METRICS"
    ws["A9"].font = SECTION_FONT

    headers = [
        "Campaign",
        "Platform",
        "Bid Strategy",
        "Daily Budget (₹)",
        "Total Budget (₹)",
        "Total Spend (₹)",
        "Budget Utilisation (%)",
        "Impressions",
        "Clicks",
        "CTR (%)",
        "Platform Leads",
        "Platform Conv. Rate (%)",
        "Cost / Platform Lead (₹)",
        "CRM Enquiries",
        "Valid CRM Leads",
        "Junk Leads",
        "Duplicate Leads",
        "Valid CRM Conv. Rate (%)",
        "Cost Per Valid Lead (₹)",
        "CPL Goal Met (<=₹800)",
    ]
    header_row = 10
    for col_idx, h in enumerate(headers, start=1):
        ws.cell(row=header_row, column=col_idx, value=h)
    _style_header_row(ws, header_row, len(headers))

    for idx, camp_name in enumerate(campaigns):
        r = camp_table_start + idx
        row_vals = [
            camp_name,
            f"=INDEX('Campaign Data'!$B$2:$B${camp_end_row}, MATCH(A{r}, 'Campaign Data'!$C$2:$C${camp_end_row}, 0))",
            f"=INDEX('Campaign Data'!$D$2:$D${camp_end_row}, MATCH(A{r}, 'Campaign Data'!$C$2:$C${camp_end_row}, 0))",
            f"=AVERAGEIF('Campaign Data'!$C$2:$C${camp_end_row}, A{r}, 'Campaign Data'!$G$2:$G${camp_end_row})",
            f"=SUMIF('Campaign Data'!$C$2:$C${camp_end_row}, A{r}, 'Campaign Data'!$G$2:$G${camp_end_row})",
            f"=SUMIF('Campaign Data'!$C$2:$C${camp_end_row}, A{r}, 'Campaign Data'!$J$2:$J${camp_end_row})",
            f"=IFERROR(F{r}/E{r}, 0)",
            f"=SUMIF('Campaign Data'!$C$2:$C${camp_end_row}, A{r}, 'Campaign Data'!$H$2:$H${camp_end_row})",
            f"=SUMIF('Campaign Data'!$C$2:$C${camp_end_row}, A{r}, 'Campaign Data'!$I$2:$I${camp_end_row})",
            f"=IFERROR(I{r}/H{r}, 0)",
            f"=SUMIF('Campaign Data'!$C$2:$C${camp_end_row}, A{r}, 'Campaign Data'!$K$2:$K${camp_end_row})",
            f"=IFERROR(K{r}/I{r}, 0)",
            f'=IFERROR(F{r}/K{r}, "")',
            f"=COUNTIF('CRM Leads'!$D$2:$D${crm_end_row}, A{r})",
            f"=COUNTIFS('CRM Leads'!$D$2:$D${crm_end_row}, A{r}, 'CRM Leads'!$L$2:$L${crm_end_row}, \"Valid\")",
            f"=COUNTIFS('CRM Leads'!$D$2:$D${crm_end_row}, A{r}, 'CRM Leads'!$L$2:$L${crm_end_row}, \"Junk\")",
            f"=COUNTIFS('CRM Leads'!$D$2:$D${crm_end_row}, A{r}, 'CRM Leads'!$L$2:$L${crm_end_row}, \"Duplicate\")",
            f"=IFERROR(O{r}/I{r}, 0)",
            f'=IFERROR(F{r}/O{r}, "")',
            f'=IF(O{r}=0, "No", IF(S{r}<={int(TARGET_MAX_COST_PER_VALID_LEAD)}, "Yes", "No"))',
        ]
        for col_idx, val in enumerate(row_vals, start=1):
            cell = ws.cell(row=r, column=col_idx, value=val)
            cell.font = BODY_FONT
            cell.border = CELL_BORDER
            if r % 2 == 0:
                cell.fill = ZEBRA_FILL

            if col_idx in (4, 5, 6):
                cell.number_format = FMT_INR
                cell.alignment = Alignment(horizontal="right", vertical="center")
            elif col_idx == 7:
                cell.number_format = FMT_PCT_1
                cell.alignment = Alignment(horizontal="right", vertical="center")
            elif col_idx in (10, 12, 18):
                cell.number_format = FMT_PCT_2
                cell.alignment = Alignment(horizontal="right", vertical="center")
            elif col_idx in (13, 19):
                cell.number_format = FMT_INR_DEC
                cell.alignment = Alignment(horizontal="right", vertical="center")
            elif col_idx in (8, 9, 11, 14, 15, 16, 17):
                cell.number_format = FMT_INT
                cell.alignment = Alignment(horizontal="right", vertical="center")
            elif col_idx == 20:
                cell.alignment = Alignment(horizontal="center", vertical="center")
            else:
                cell.alignment = Alignment(horizontal="left", vertical="center")

    camp_end = camp_table_start + len(campaigns) - 1
    total_vals = [
        "Portfolio Total / Overall",
        "All Platforms",
        "-",
        f"=SUM(D{camp_table_start}:D{camp_end})",
        f"=SUM(E{camp_table_start}:E{camp_end})",
        f"=SUM(F{camp_table_start}:F{camp_end})",
        f"=IFERROR(F{camp_table_total}/E{camp_table_total}, 0)",
        f"=SUM(H{camp_table_start}:H{camp_end})",
        f"=SUM(I{camp_table_start}:I{camp_end})",
        f"=IFERROR(I{camp_table_total}/H{camp_table_total}, 0)",
        f"=SUM(K{camp_table_start}:K{camp_end})",
        f"=IFERROR(K{camp_table_total}/I{camp_table_total}, 0)",
        f'=IFERROR(F{camp_table_total}/K{camp_table_total}, "")',
        f"=SUM(N{camp_table_start}:N{camp_end})",
        f"=SUM(O{camp_table_start}:O{camp_end})",
        f"=SUM(P{camp_table_start}:P{camp_end})",
        f"=SUM(Q{camp_table_start}:Q{camp_end})",
        f"=IFERROR(O{camp_table_total}/I{camp_table_total}, 0)",
        f'=IFERROR(F{camp_table_total}/O{camp_table_total}, "")',
        f'=IF(S{camp_table_total}<={int(TARGET_MAX_COST_PER_VALID_LEAD)}, "Yes", "No")',
    ]
    for col_idx, val in enumerate(total_vals, start=1):
        cell = ws.cell(row=camp_table_total, column=col_idx, value=val)
        cell.fill = TOTAL_FILL
        cell.font = BOLD_FONT
        cell.border = TOTAL_BORDER
        if col_idx in (4, 5, 6):
            cell.number_format = FMT_INR
            cell.alignment = Alignment(horizontal="right", vertical="center")
        elif col_idx == 7:
            cell.number_format = FMT_PCT_1
            cell.alignment = Alignment(horizontal="right", vertical="center")
        elif col_idx in (10, 12, 18):
            cell.number_format = FMT_PCT_2
            cell.alignment = Alignment(horizontal="right", vertical="center")
        elif col_idx in (13, 19):
            cell.number_format = FMT_INR_DEC
            cell.alignment = Alignment(horizontal="right", vertical="center")
        elif col_idx in (8, 9, 11, 14, 15, 16, 17):
            cell.number_format = FMT_INT
            cell.alignment = Alignment(horizontal="right", vertical="center")
        elif col_idx == 20:
            cell.alignment = Alignment(horizontal="center", vertical="center")
        else:
            cell.alignment = Alignment(horizontal="left", vertical="center")

    # Conditional formatting on Summary Campaign Table
    ws.conditional_formatting.add(
        f"S{camp_table_start}:S{camp_table_total}",
        CellIsRule(
            operator="greaterThan",
            formula=[str(TARGET_MAX_COST_PER_VALID_LEAD)],
            fill=RED_FILL,
            font=RED_FONT,
        ),
    )
    ws.conditional_formatting.add(
        f"S{camp_table_start}:S{camp_table_total}",
        CellIsRule(
            operator="lessThanOrEqual",
            formula=[str(TARGET_MAX_COST_PER_VALID_LEAD)],
            fill=GREEN_FILL,
            font=GREEN_FONT,
        ),
    )
    ws.conditional_formatting.add(
        f"T{camp_table_start}:T{camp_table_total}",
        CellIsRule(operator="equal", formula=['"Yes"'], fill=GREEN_FILL, font=GREEN_FONT),
    )
    ws.conditional_formatting.add(
        f"T{camp_table_start}:T{camp_table_total}",
        CellIsRule(operator="equal", formula=['"No"'], fill=RED_FILL, font=RED_FONT),
    )

    # Section 3: CRM Lead Quality & Interest Breakdown (side-by-side summary tables)
    sec3_row = camp_table_total + 2
    ws.cell(row=sec3_row, column=1, value="CRM LEAD CLASSIFICATION BREAKDOWN").font = SECTION_FONT
    ws.cell(row=sec3_row, column=6, value="VALID LEAD INTEREST BREAKDOWN").font = SECTION_FONT

    q_headers = ["Classification Label", "Count", "% of Total CRM"]
    for i, h in enumerate(q_headers, start=1):
        ws.cell(row=sec3_row + 1, column=i, value=h)
    _style_header_row(ws, sec3_row + 1, 3)

    i_headers = ["Interest Level (Valid Only)", "Count", "% of Valid Leads"]
    for i, h in enumerate(i_headers, start=6):
        ws.cell(row=sec3_row + 1, column=i, value=h)
        c = ws.cell(row=sec3_row + 1, column=i)
        c.fill = SUBHEADER_FILL
        c.font = HEADER_FONT
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = CELL_BORDER

    for offset, lbl in enumerate(["Valid", "Junk", "Duplicate"], start=2):
        rr = sec3_row + offset
        ws.cell(row=rr, column=1, value=lbl).font = BOLD_FONT
        ws.cell(row=rr, column=1).border = CELL_BORDER
        c_cnt = ws.cell(
            row=rr,
            column=2,
            value=f"=COUNTIF('CRM Leads'!$L$2:$L${crm_end_row}, A{rr})",
        )
        c_cnt.number_format = FMT_INT
        c_cnt.font = BODY_FONT
        c_cnt.border = CELL_BORDER
        c_pct = ws.cell(row=rr, column=3, value=f"=IFERROR(B{rr}/$N${camp_table_total}, 0)")
        c_pct.number_format = FMT_PCT_1
        c_pct.font = BODY_FONT
        c_pct.border = CELL_BORDER

    for offset, lvl in enumerate(["Hot", "Warm", "Cold"], start=2):
        rr = sec3_row + offset
        ws.cell(row=rr, column=6, value=lvl).font = BOLD_FONT
        ws.cell(row=rr, column=6).border = CELL_BORDER
        c_cnt = ws.cell(
            row=rr,
            column=7,
            value=(
                f"=COUNTIFS('CRM Leads'!$L$2:$L${crm_end_row}, \"Valid\", "
                f"'CRM Leads'!$M$2:$M${crm_end_row}, F{rr})"
            ),
        )
        c_cnt.number_format = FMT_INT
        c_cnt.font = BODY_FONT
        c_cnt.border = CELL_BORDER
        c_pct = ws.cell(row=rr, column=8, value=f"=IFERROR(G{rr}/$O${camp_table_total}, 0)")
        c_pct.number_format = FMT_PCT_1
        c_pct.font = BODY_FONT
        c_pct.border = CELL_BORDER

    notes_row = sec3_row + 6
    ws.cell(row=notes_row, column=1, value="ATTRIBUTION & DATA INTEGRITY NOTES").font = SECTION_FONT
    notes = [
        "1. Platform Leads (585) come from ad platform reporting; CRM Enquiries (436) and Valid CRM Leads (304) come from college CRM records.",
        "2. Campaign attribution in CRM Leads uses exact matching between CRM 'Source' and Campaign name (no unverified cross-campaign assumptions).",
        "3. On 2026-11-26, all three Google Ads campaigns logged 0 platform leads despite normal clicks/spend and 20 CRM enquiries (platform tracking gap).",
        "4. On 2026-11-23, Google Search – MBA Admissions Target CPA changed from ₹600 to ₹400, reducing spend/impressions/leads sharply.",
    ]
    for i, note in enumerate(notes, start=1):
        ws.merge_cells(start_row=notes_row + i, start_column=1, end_row=notes_row + i, end_column=14)
        c = ws.cell(row=notes_row + i, column=1, value=note)
        c.font = SUBTITLE_FONT

    ws.freeze_panes = "B11"
    _auto_fit_columns(ws, min_width=12, max_width=32)


def _write_generic_table_sheet(
    wb: Workbook,
    title: str,
    banner_title: str,
    df: pd.DataFrame,
    wrap_cols: set[int] | None = None,
) -> Any:
    """Write a styled Phase 2 DataFrame tab with header banner and auto-fit columns."""
    ws = wb.create_sheet(title)
    ws.views.sheetView[0].showGridLines = True
    num_cols = max(len(df.columns), 1)

    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=num_cols)
    ws["A1"] = banner_title
    ws["A1"].fill = NAVY_FILL
    ws["A1"].font = TITLE_FONT
    ws["A1"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 30

    header_row = 3
    for col_idx, col_name in enumerate(df.columns, start=1):
        ws.cell(row=header_row, column=col_idx, value=str(col_name))
    _style_header_row(ws, header_row, num_cols)

    wrap_set = wrap_cols or set()
    for offset, (_, row) in enumerate(df.iterrows(), start=1):
        r = header_row + offset
        for col_idx, col_name in enumerate(df.columns, start=1):
            val = row[col_name]
            cell = ws.cell(
                row=r,
                column=col_idx,
                value="" if pd.isna(val) else str(val),
            )
            cell.font = BODY_FONT
            cell.border = CELL_BORDER
            if r % 2 == 0:
                cell.fill = ZEBRA_FILL
            cell.alignment = Alignment(
                horizontal="left",
                vertical="center",
                wrap_text=(col_idx in wrap_set),
            )

    end_row = header_row + len(df)
    ws.freeze_panes = "A4"
    if len(df) > 0:
        ws.auto_filter.ref = f"A3:{get_column_letter(num_cols)}{end_row}"
    _auto_fit_columns(ws, min_width=14, max_width=48)
    for col_idx in wrap_set:
        ws.column_dimensions[get_column_letter(col_idx)].width = 46
    return ws


def _write_bid_suggestions_sheet(wb: Workbook, df: pd.DataFrame) -> None:
    ws = _write_generic_table_sheet(
        wb,
        title="Bid Suggestions",
        banner_title="UdaanOps AI Agent — Campaign Bid & Strategy Suggestions (Agency Rules Enforced)",
        df=df,
        wrap_cols={3, 4, 5, 6},
    )
    end_row = 3 + len(df)
    if len(df) > 0:
        ws.conditional_formatting.add(
            f"G4:G{end_row}",
            CellIsRule(operator="equal", formula=['"Yes"'], fill=AMBER_FILL, font=AMBER_FONT),
        )
        ws.conditional_formatting.add(
            f"G4:G{end_row}",
            CellIsRule(operator="equal", formula=['"No"'], fill=GREEN_FILL, font=GREEN_FONT),
        )
        ws.conditional_formatting.add(
            f"H4:H{end_row}",
            CellIsRule(operator="equal", formula=['"Auto-Approved"'], fill=GREEN_FILL, font=GREEN_FONT),
        )
        ws.conditional_formatting.add(
            f"H4:H{end_row}",
            CellIsRule(operator="equal", formula=['"Approved"'], fill=GREEN_FILL, font=GREEN_FONT),
        )
        ws.conditional_formatting.add(
            f"H4:H{end_row}",
            CellIsRule(operator="equal", formula=['"Pending"'], fill=AMBER_FILL, font=AMBER_FONT),
        )
        ws.conditional_formatting.add(
            f"H4:H{end_row}",
            CellIsRule(operator="equal", formula=['"Rejected"'], fill=RED_FILL, font=RED_FONT),
        )


def _write_alerts_sheet(wb: Workbook, df: pd.DataFrame) -> None:
    ws = _write_generic_table_sheet(
        wb,
        title="Alerts",
        banner_title="UdaanOps AI Agent — Daily Campaign Alerts (Post-Day, Duplicate-Prevented)",
        df=df,
        wrap_cols={5, 6, 7},
    )
    end_row = 3 + len(df)
    if len(df) > 0:
        ws.conditional_formatting.add(
            f"D4:D{end_row}",
            CellIsRule(operator="equal", formula=['"High"'], fill=RED_FILL, font=RED_FONT),
        )
        ws.conditional_formatting.add(
            f"D4:D{end_row}",
            CellIsRule(operator="equal", formula=['"Medium"'], fill=AMBER_FILL, font=AMBER_FONT),
        )


def _write_change_log_sheet(wb: Workbook, df: pd.DataFrame) -> None:
    ws = _write_generic_table_sheet(
        wb,
        title="Change Log",
        banner_title="UdaanOps AI Agent — Change Log & Human Approval Ledger (Simulated Execution)",
        df=df,
        wrap_cols={4, 5, 6, 10},
    )
    end_row = 3 + len(df)
    if len(df) > 0:
        ws.conditional_formatting.add(
            f"H4:H{end_row}",
            CellIsRule(operator="equal", formula=['"Approved"'], fill=GREEN_FILL, font=GREEN_FONT),
        )
        ws.conditional_formatting.add(
            f"H4:H{end_row}",
            CellIsRule(operator="equal", formula=['"Pending"'], fill=AMBER_FILL, font=AMBER_FONT),
        )
        ws.conditional_formatting.add(
            f"H4:H{end_row}",
            CellIsRule(operator="equal", formula=['"Rejected"'], fill=RED_FILL, font=RED_FONT),
        )


def _write_client_update_and_accuracy_sheet(
    wb: Workbook,
    whatsapp_update: dict[str, Any] | None,
    accuracy_report: dict[str, Any] | None,
    human_accuracy_report: dict[str, Any] | None = None,
) -> None:
    ws = wb.create_sheet("Client Update & Accuracy")
    ws.views.sheetView[0].showGridLines = True

    ws.merge_cells("A1:F1")
    ws["A1"] = "UdaanOps AI Agent — WhatsApp Client Update & Classification Accuracy"
    ws["A1"].fill = NAVY_FILL
    ws["A1"].font = TITLE_FONT
    ws["A1"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 30

    row_cursor = 3
    if whatsapp_update:
        ws.cell(row=row_cursor, column=1, value="WHATSAPP CLIENT UPDATE (<= 6 LINES)").font = SECTION_FONT
        ws.cell(
            row=row_cursor,
            column=4,
            value=f"Mode: {whatsapp_update.get('mode', 'deterministic_fallback')} | Lines: {whatsapp_update.get('line_count', 0)}",
        ).font = SUBTITLE_FONT
        row_cursor += 1
        for line in whatsapp_update.get("message", "").splitlines():
            ws.merge_cells(start_row=row_cursor, start_column=1, end_row=row_cursor, end_column=6)
            c = ws.cell(row=row_cursor, column=1, value=line)
            c.font = BODY_FONT
            c.fill = ZEBRA_FILL
            c.border = CELL_BORDER
            c.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
            ws.row_dimensions[row_cursor].height = 24
            row_cursor += 1
        row_cursor += 1

    for title_prefix, report in [
        ("FIXED BENCHMARK ACCURACY", accuracy_report),
        ("HUMAN-VERIFIED CRM GROUND TRUTH ACCURACY", human_accuracy_report),
    ]:
        if not report:
            continue
        ws.cell(
            row=row_cursor,
            column=1,
            value=f"{title_prefix} ({report.get('agent_version', '')} vs {report.get('eval_dataset', '')})",
        ).font = SECTION_FONT
        row_cursor += 1
        headers = ["Evaluation Scope", "Accuracy", "Macro Precision", "Macro Recall", "Macro F1", "Samples"]
        for col_idx, h in enumerate(headers, start=1):
            ws.cell(row=row_cursor, column=col_idx, value=h)
        _style_header_row(ws, row_cursor, len(headers))
        row_cursor += 1

        for scope_name, key in [
            ("Lead Label (Valid / Junk / Duplicate)", "label_metrics"),
            ("Valid Lead Interest (Hot / Warm / Cold)", "interest_metrics"),
        ]:
            m = report.get(key, {})
            vals = [
                scope_name,
                f"{m.get('accuracy', 0) * 100:.2f}%",
                f"{m.get('macro_precision', 0) * 100:.2f}%",
                f"{m.get('macro_recall', 0) * 100:.2f}%",
                f"{m.get('macro_f1', 0) * 100:.2f}%",
                int(m.get("total_evaluated", 0)),
            ]
            for col_idx, v in enumerate(vals, start=1):
                c = ws.cell(row=row_cursor, column=col_idx, value=v)
                c.font = BODY_FONT
                c.border = CELL_BORDER
                c.alignment = Alignment(
                    horizontal="left" if col_idx == 1 else "center",
                    vertical="center",
                )
            row_cursor += 1
        row_cursor += 1

    _auto_fit_columns(ws, min_width=16, max_width=45)
    ws.column_dimensions["A"].width = 36


def generate_excel_report(
    campaign_df: pd.DataFrame,
    classified_crm_df: pd.DataFrame,
    output_path: str | Path = DEFAULT_OUTPUT_REPORT,
    bid_suggestions_df: pd.DataFrame | None = None,
    alerts_df: pd.DataFrame | None = None,
    change_log_df: pd.DataFrame | None = None,
    whatsapp_update: dict[str, Any] | None = None,
    accuracy_report: dict[str, Any] | None = None,
    human_accuracy_report: dict[str, Any] | None = None,
) -> Path:
    """Build the formula-driven Excel/Google Sheets report (4 Phase 1 tabs + optional Phase 2 tabs)."""
    out_path = Path(output_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    wb = Workbook()
    # Remove default sheet after creating ours
    default_ws = wb.active

    crm_end_row = _write_crm_leads_sheet(wb, classified_crm_df)
    camp_end_row = _write_campaign_data_sheet(wb, campaign_df, crm_end_row)

    dates = sorted(campaign_df["Date"].unique())
    daily_start_row, daily_total_row = _write_daily_performance_sheet(
        wb, dates, camp_end_row, crm_end_row
    )

    campaigns = [
        "Google Search – Brand",
        "Google Search – MBA Admissions",
        "Google Performance Max",
        "Meta Lead Form",
    ]
    # Preserve any unexpected campaigns in data too
    for c in campaign_df["Campaign"].unique():
        if c not in campaigns:
            campaigns.append(c)

    _write_summary_sheet(
        wb, campaigns, camp_end_row, crm_end_row, daily_start_row, daily_total_row
    )

    if bid_suggestions_df is not None:
        _write_bid_suggestions_sheet(wb, bid_suggestions_df)
    if alerts_df is not None:
        _write_alerts_sheet(wb, alerts_df)
    if change_log_df is not None:
        _write_change_log_sheet(wb, change_log_df)
    if whatsapp_update is not None or accuracy_report is not None or human_accuracy_report is not None:
        _write_client_update_and_accuracy_sheet(
            wb, whatsapp_update, accuracy_report, human_accuracy_report
        )

    wb.remove(default_ws)
    wb.save(out_path)
    return out_path
