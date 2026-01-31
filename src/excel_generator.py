"""
Excel generator for creating spreadsheets with workflow tasks organized by category.
"""

import logging
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Optional

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from .config import Config
from .redtail_client import WorkflowTask, Contact

logger = logging.getLogger(__name__)


# Style constants
HEADER_FONT = Font(bold=True, color="FFFFFF", size=11)
HEADER_FILL = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
HEADER_ALIGNMENT = Alignment(horizontal="center", vertical="center", wrap_text=True)

ALTERNATE_ROW_FILL = PatternFill(start_color="D9E2F3", end_color="D9E2F3", fill_type="solid")

THIN_BORDER = Border(
    left=Side(style="thin"),
    right=Side(style="thin"),
    top=Side(style="thin"),
    bottom=Side(style="thin")
)

# Priority color coding
PRIORITY_FILLS = {
    "high": PatternFill(start_color="FFB3B3", end_color="FFB3B3", fill_type="solid"),
    "medium": PatternFill(start_color="FFFFB3", end_color="FFFFB3", fill_type="solid"),
    "low": PatternFill(start_color="B3FFB3", end_color="B3FFB3", fill_type="solid"),
}

# Column configuration
TASK_COLUMNS = [
    ("ID", 10),
    ("Subject", 40),
    ("Contact", 25),
    ("Due Date", 15),
    ("Priority", 12),
    ("Assigned To", 20),
    ("Workflow", 25),
    ("Description", 50),
    ("Created", 15),
]


class ExcelGenerator:
    """Generates Excel spreadsheets with workflow tasks organized by category."""

    def __init__(self, output_path: Optional[Path] = None):
        self.output_path = output_path or Config.get_output_path()
        self.workbook: Optional[Workbook] = None

    def generate_spreadsheet(self, tasks: list[WorkflowTask]) -> Path:
        """
        Generate an Excel spreadsheet with tasks organized by category.
        Each category gets its own tab, plus a Summary tab.
        """
        logger.info(f"Generating spreadsheet with {len(tasks)} tasks...")

        self.workbook = Workbook()

        # Remove default sheet
        if "Sheet" in self.workbook.sheetnames:
            del self.workbook["Sheet"]

        # Group tasks by category
        tasks_by_category = self._group_by_category(tasks)

        # Create Summary sheet first
        self._create_summary_sheet(tasks, tasks_by_category)

        # Create a sheet for each category
        for category, category_tasks in sorted(tasks_by_category.items()):
            self._create_category_sheet(category, category_tasks)

        # Create Contact Summary sheet
        self._create_contact_summary_sheet(tasks)

        # Save the workbook
        self.output_path.parent.mkdir(parents=True, exist_ok=True)
        self.workbook.save(self.output_path)

        logger.info(f"Spreadsheet saved to: {self.output_path}")
        return self.output_path

    def _group_by_category(self, tasks: list[WorkflowTask]) -> dict[str, list[WorkflowTask]]:
        """Group tasks by their category."""
        grouped = defaultdict(list)
        for task in tasks:
            category = task.category or "Uncategorized"
            # Clean category name for Excel sheet naming
            category = self._sanitize_sheet_name(category)
            grouped[category].append(task)
        return dict(grouped)

    def _sanitize_sheet_name(self, name: str) -> str:
        """Sanitize a string to be a valid Excel sheet name."""
        # Excel sheet names have restrictions
        invalid_chars = ["\\", "/", "*", "?", ":", "[", "]"]
        for char in invalid_chars:
            name = name.replace(char, "-")
        # Max 31 characters
        return name[:31].strip()

    def _create_summary_sheet(
        self,
        all_tasks: list[WorkflowTask],
        tasks_by_category: dict[str, list[WorkflowTask]]
    ):
        """Create the summary sheet with overview statistics."""
        ws = self.workbook.create_sheet("Summary", 0)

        # Title
        ws["A1"] = "Redtail CRM - Open Workflow Tasks Summary"
        ws["A1"].font = Font(bold=True, size=16)
        ws.merge_cells("A1:D1")

        # Generation date
        ws["A2"] = f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        ws["A2"].font = Font(italic=True)

        # Overview statistics
        ws["A4"] = "Overview"
        ws["A4"].font = Font(bold=True, size=14)

        ws["A5"] = "Total Open Tasks:"
        ws["B5"] = len(all_tasks)
        ws["B5"].font = Font(bold=True)

        ws["A6"] = "Categories:"
        ws["B6"] = len(tasks_by_category)

        # Count unique contacts
        unique_contacts = len(set(t.contact_id for t in all_tasks if t.contact_id))
        ws["A7"] = "Unique Contacts:"
        ws["B7"] = unique_contacts

        # Tasks by Category table
        ws["A9"] = "Tasks by Category"
        ws["A9"].font = Font(bold=True, size=14)

        headers = ["Category", "Task Count", "High Priority", "Overdue"]
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=10, column=col, value=header)
            cell.font = HEADER_FONT
            cell.fill = HEADER_FILL
            cell.border = THIN_BORDER
            cell.alignment = HEADER_ALIGNMENT

        row = 11
        now = datetime.now()
        for category, category_tasks in sorted(tasks_by_category.items()):
            ws.cell(row=row, column=1, value=category).border = THIN_BORDER
            ws.cell(row=row, column=2, value=len(category_tasks)).border = THIN_BORDER

            # Count high priority
            high_priority = sum(
                1 for t in category_tasks
                if t.priority and t.priority.lower() == "high"
            )
            ws.cell(row=row, column=3, value=high_priority).border = THIN_BORDER

            # Count overdue
            overdue = sum(
                1 for t in category_tasks
                if t.due_date and t.due_date.replace(tzinfo=None) < now
            )
            ws.cell(row=row, column=4, value=overdue).border = THIN_BORDER

            row += 1

        # Adjust column widths
        ws.column_dimensions["A"].width = 30
        ws.column_dimensions["B"].width = 15
        ws.column_dimensions["C"].width = 15
        ws.column_dimensions["D"].width = 15

    def _create_category_sheet(self, category: str, tasks: list[WorkflowTask]):
        """Create a sheet for a specific category with all its tasks."""
        ws = self.workbook.create_sheet(category)

        # Sort tasks by due date, then by contact name
        tasks = sorted(
            tasks,
            key=lambda t: (
                t.due_date or datetime.max,
                t.contact.full_name if t.contact else "zzz"
            )
        )

        # Create header row
        for col, (header, width) in enumerate(TASK_COLUMNS, 1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.font = HEADER_FONT
            cell.fill = HEADER_FILL
            cell.border = THIN_BORDER
            cell.alignment = HEADER_ALIGNMENT
            ws.column_dimensions[get_column_letter(col)].width = width

        # Add task data
        for row_idx, task in enumerate(tasks, 2):
            self._write_task_row(ws, row_idx, task)

        # Freeze header row
        ws.freeze_panes = "A2"

        # Add filters
        ws.auto_filter.ref = f"A1:{get_column_letter(len(TASK_COLUMNS))}1"

    def _write_task_row(self, ws: Worksheet, row: int, task: WorkflowTask):
        """Write a single task row to the worksheet."""
        now = datetime.now()

        values = [
            task.id,
            task.subject,
            task.contact.full_name if task.contact else "",
            task.due_date.strftime("%Y-%m-%d") if task.due_date else "",
            task.priority or "",
            task.assigned_to or "",
            task.workflow_name or "",
            task.description or "",
            task.created_at.strftime("%Y-%m-%d") if task.created_at else "",
        ]

        for col, value in enumerate(values, 1):
            cell = ws.cell(row=row, column=col, value=value)
            cell.border = THIN_BORDER
            cell.alignment = Alignment(vertical="top", wrap_text=True)

            # Alternate row coloring
            if row % 2 == 0:
                cell.fill = ALTERNATE_ROW_FILL

        # Highlight overdue tasks
        if task.due_date and task.due_date.replace(tzinfo=None) < now:
            for col in range(1, len(TASK_COLUMNS) + 1):
                ws.cell(row=row, column=col).fill = PatternFill(
                    start_color="FFCCCC", end_color="FFCCCC", fill_type="solid"
                )

        # Priority coloring in priority column
        if task.priority:
            priority_cell = ws.cell(row=row, column=5)
            priority_fill = PRIORITY_FILLS.get(task.priority.lower())
            if priority_fill:
                priority_cell.fill = priority_fill

    def _create_contact_summary_sheet(self, tasks: list[WorkflowTask]):
        """Create a sheet summarizing tasks by contact."""
        ws = self.workbook.create_sheet("By Contact")

        # Group tasks by contact
        tasks_by_contact = defaultdict(list)
        for task in tasks:
            if task.contact:
                contact_key = (task.contact.id, task.contact.full_name, task.contact.email)
            else:
                contact_key = (0, "No Contact", None)
            tasks_by_contact[contact_key].append(task)

        # Headers
        headers = ["Contact Name", "Email", "Total Tasks", "High Priority", "Overdue", "Categories"]
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.font = HEADER_FONT
            cell.fill = HEADER_FILL
            cell.border = THIN_BORDER
            cell.alignment = HEADER_ALIGNMENT

        # Data rows
        row = 2
        now = datetime.now()
        for (contact_id, contact_name, contact_email), contact_tasks in sorted(
            tasks_by_contact.items(), key=lambda x: x[0][1]
        ):
            ws.cell(row=row, column=1, value=contact_name).border = THIN_BORDER
            ws.cell(row=row, column=2, value=contact_email or "").border = THIN_BORDER
            ws.cell(row=row, column=3, value=len(contact_tasks)).border = THIN_BORDER

            high_priority = sum(
                1 for t in contact_tasks
                if t.priority and t.priority.lower() == "high"
            )
            ws.cell(row=row, column=4, value=high_priority).border = THIN_BORDER

            overdue = sum(
                1 for t in contact_tasks
                if t.due_date and t.due_date.replace(tzinfo=None) < now
            )
            ws.cell(row=row, column=5, value=overdue).border = THIN_BORDER

            categories = ", ".join(sorted(set(t.category for t in contact_tasks if t.category)))
            ws.cell(row=row, column=6, value=categories).border = THIN_BORDER

            # Alternate row coloring
            if row % 2 == 0:
                for col in range(1, 7):
                    ws.cell(row=row, column=col).fill = ALTERNATE_ROW_FILL

            row += 1

        # Adjust column widths
        widths = [30, 35, 12, 15, 12, 40]
        for col, width in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(col)].width = width

        # Freeze header row
        ws.freeze_panes = "A2"

        # Add filters
        ws.auto_filter.ref = f"A1:F1"


def group_tasks_by_contact(tasks: list[WorkflowTask]) -> dict[Contact, list[WorkflowTask]]:
    """
    Group tasks by contact for sending individual summaries.
    Returns a dictionary mapping contacts to their tasks.
    """
    grouped = defaultdict(list)
    for task in tasks:
        if task.contact and task.contact.email:
            grouped[task.contact].append(task)
    return dict(grouped)
