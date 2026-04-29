"""Excel export — formats master contact + outreach data into a styled .xlsx"""
import io
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment


def build_excel(master_rows, agent_name="Wildnet Edge"):
    wb = Workbook()
    ws = wb.active
    ws.title = "Master Export"

    hdr_fill = PatternFill("solid", fgColor="0d1117")
    hdr_font = Font(color="3fb950", bold=True, size=10)
    tier_colors = {"Hot": "f85149", "Warm": "d29922", "Cold": "58a6ff"}

    COLS = [
        "Name","Email","All Emails","Phone","Title","Company","Tier","Score",
        "LinkedIn","City","State","Industry Segment","Tech Stack","Buying Triggers",
        "Recent News","Pain Point 1","Offering 1","Pain Point 2","Offering 2",
        "Suggested Hook","Score Reasoning","Email 1 Subject","Email 1 Body",
        "Follow-Up 1 Subject","Follow-Up 1 Body","Follow-Up 2 Subject","Follow-Up 2 Body",
        "LinkedIn Connect","LinkedIn Msg 1","LinkedIn Follow-Up",
    ]

    for ci, col in enumerate(COLS, 1):
        cell = ws.cell(row=1, column=ci, value=col)
        cell.font = hdr_font
        cell.fill = hdr_fill
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for ri, row in enumerate(master_rows, 2):
        vals = [
            row.get("Name",""), row.get("Email",""), row.get("All Emails",""),
            row.get("Phone",""), row.get("Title",""), row.get("Company",""),
            row.get("Tier",""), row.get("Score",0), row.get("LinkedIn",""),
            row.get("City",""), row.get("State",""), row.get("IndustrySegment",""),
            row.get("TechStack",""), row.get("BuyingTriggers",""),
            row.get("RecentNews",""), row.get("Pain Point 1",""), row.get("Offering 1",""),
            row.get("Pain Point 2",""), row.get("Offering 2",""),
            row.get("Suggested Hook",""), row.get("Score Reasoning",""),
            row.get("email1Subject",""), row.get("email1Body",""),
            row.get("followUp1Subject",""), row.get("followUp1Body",""),
            row.get("followUp2Subject",""), row.get("followUp2Body",""),
            row.get("linkedinConnect",""), row.get("linkedinMsg1",""),
            row.get("linkedinFollowUp",""),
        ]
        tier = row.get("Tier","Cold")
        tc = tier_colors.get(tier, "ffffff")
        for ci, val in enumerate(vals, 1):
            cell = ws.cell(row=ri, column=ci, value=val)
            if ci == 7:  # Tier column
                cell.font = Font(color=tc, bold=True, size=9)
            cell.alignment = Alignment(wrap_text=True, vertical="top")

    col_widths = [22,28,28,16,28,24,8,7,30,14,12,20,24,32,32,32,32,32,32,32,32,28,50,28,50,28,50,32,50,50]
    for i, w in enumerate(col_widths, 1):
        ws.column_dimensions[ws.cell(1, i).column_letter].width = min(w, 60)

    ws.row_dimensions[1].height = 22
    ws.freeze_panes = "A2"

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf
