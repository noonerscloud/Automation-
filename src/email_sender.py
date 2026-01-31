"""
Email sender for weekly task summary notifications.
Sends personalized emails to contacts with their open tasks.
"""

import logging
import smtplib
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
from pathlib import Path
from typing import Optional

from .config import Config
from .redtail_client import Contact, WorkflowTask

logger = logging.getLogger(__name__)


class EmailSender:
    """Handles sending weekly task summary emails to contacts."""

    def __init__(
        self,
        smtp_host: Optional[str] = None,
        smtp_port: Optional[int] = None,
        username: Optional[str] = None,
        password: Optional[str] = None,
        from_email: Optional[str] = None
    ):
        self.smtp_host = smtp_host or Config.SMTP_HOST
        self.smtp_port = smtp_port or Config.SMTP_PORT
        self.username = username or Config.SMTP_USERNAME
        self.password = password or Config.SMTP_PASSWORD
        self.from_email = from_email or Config.EMAIL_FROM

    def _connect(self) -> smtplib.SMTP:
        """Establish SMTP connection."""
        server = smtplib.SMTP(self.smtp_host, self.smtp_port)
        server.starttls()
        server.login(self.username, self.password)
        return server

    def send_contact_summary(
        self,
        contact: Contact,
        tasks: list[WorkflowTask],
        attachment_path: Optional[Path] = None
    ) -> bool:
        """
        Send a weekly summary email to a specific contact.

        Args:
            contact: The contact to send the email to
            tasks: List of open tasks for this contact
            attachment_path: Optional path to Excel file to attach

        Returns:
            True if email sent successfully, False otherwise
        """
        if not contact.email:
            logger.warning(f"Contact {contact.full_name} has no email address")
            return False

        try:
            msg = MIMEMultipart("alternative")
            msg["Subject"] = f"Weekly Task Summary - {len(tasks)} Open Task(s)"
            msg["From"] = self.from_email
            msg["To"] = contact.email

            # Create email body
            text_body = self._generate_text_body(contact, tasks)
            html_body = self._generate_html_body(contact, tasks)

            msg.attach(MIMEText(text_body, "plain"))
            msg.attach(MIMEText(html_body, "html"))

            # Attach Excel file if provided
            if attachment_path and attachment_path.exists():
                self._attach_file(msg, attachment_path)

            # Send email
            with self._connect() as server:
                server.sendmail(self.from_email, contact.email, msg.as_string())

            logger.info(f"Sent summary email to {contact.full_name} <{contact.email}>")
            return True

        except Exception as e:
            logger.error(f"Failed to send email to {contact.email}: {e}")
            return False

    def send_bulk_summaries(
        self,
        tasks_by_contact: dict[Contact, list[WorkflowTask]],
        attachment_path: Optional[Path] = None
    ) -> dict[str, int]:
        """
        Send summary emails to all contacts with tasks.

        Args:
            tasks_by_contact: Dictionary mapping contacts to their tasks
            attachment_path: Optional Excel file to attach

        Returns:
            Dictionary with counts of sent and failed emails
        """
        results = {"sent": 0, "failed": 0, "skipped": 0}

        for contact, tasks in tasks_by_contact.items():
            if not contact.email:
                results["skipped"] += 1
                continue

            if self.send_contact_summary(contact, tasks, attachment_path):
                results["sent"] += 1
            else:
                results["failed"] += 1

        logger.info(
            f"Email summary: {results['sent']} sent, "
            f"{results['failed']} failed, {results['skipped']} skipped"
        )
        return results

    def _generate_text_body(self, contact: Contact, tasks: list[WorkflowTask]) -> str:
        """Generate plain text email body."""
        now = datetime.now()

        lines = [
            f"Hello {contact.first_name},",
            "",
            f"Here is your weekly summary of open tasks as of {now.strftime('%B %d, %Y')}.",
            "",
            f"You have {len(tasks)} open task(s):",
            "",
        ]

        # Group by category
        tasks_by_category: dict[str, list[WorkflowTask]] = {}
        for task in tasks:
            category = task.category or "Uncategorized"
            if category not in tasks_by_category:
                tasks_by_category[category] = []
            tasks_by_category[category].append(task)

        for category, category_tasks in sorted(tasks_by_category.items()):
            lines.append(f"== {category} ({len(category_tasks)} task(s)) ==")
            lines.append("")

            for task in sorted(category_tasks, key=lambda t: t.due_date or datetime.max):
                due_str = task.due_date.strftime("%Y-%m-%d") if task.due_date else "No due date"
                overdue = ""
                if task.due_date and task.due_date.replace(tzinfo=None) < now:
                    overdue = " [OVERDUE]"

                lines.append(f"  - {task.subject}")
                lines.append(f"    Due: {due_str}{overdue}")
                if task.priority:
                    lines.append(f"    Priority: {task.priority}")
                if task.description:
                    desc = task.description[:100] + "..." if len(task.description) > 100 else task.description
                    lines.append(f"    Notes: {desc}")
                lines.append("")

        lines.extend([
            "",
            "Please contact us if you have any questions about these tasks.",
            "",
            "Best regards,",
            "Your Financial Advisory Team"
        ])

        return "\n".join(lines)

    def _generate_html_body(self, contact: Contact, tasks: list[WorkflowTask]) -> str:
        """Generate HTML email body."""
        now = datetime.now()

        # Count stats
        high_priority = sum(1 for t in tasks if t.priority and t.priority.lower() == "high")
        overdue = sum(1 for t in tasks if t.due_date and t.due_date.replace(tzinfo=None) < now)

        # Group by category
        tasks_by_category: dict[str, list[WorkflowTask]] = {}
        for task in tasks:
            category = task.category or "Uncategorized"
            if category not in tasks_by_category:
                tasks_by_category[category] = []
            tasks_by_category[category].append(task)

        # Build category sections
        category_html = ""
        for category, category_tasks in sorted(tasks_by_category.items()):
            rows = ""
            for task in sorted(category_tasks, key=lambda t: t.due_date or datetime.max):
                due_str = task.due_date.strftime("%Y-%m-%d") if task.due_date else "No due date"
                is_overdue = task.due_date and task.due_date.replace(tzinfo=None) < now

                row_style = 'background-color: #ffcccc;' if is_overdue else ''
                priority_badge = ""
                if task.priority:
                    priority_colors = {
                        "high": "#dc3545",
                        "medium": "#ffc107",
                        "low": "#28a745"
                    }
                    color = priority_colors.get(task.priority.lower(), "#6c757d")
                    priority_badge = f'<span style="background-color: {color}; color: white; padding: 2px 8px; border-radius: 4px; font-size: 12px;">{task.priority}</span>'

                rows += f"""
                <tr style="{row_style}">
                    <td style="padding: 10px; border-bottom: 1px solid #ddd;">{task.subject}</td>
                    <td style="padding: 10px; border-bottom: 1px solid #ddd;">{due_str}{'<br><span style="color: red; font-weight: bold;">OVERDUE</span>' if is_overdue else ''}</td>
                    <td style="padding: 10px; border-bottom: 1px solid #ddd;">{priority_badge}</td>
                </tr>
                """

            category_html += f"""
            <div style="margin-bottom: 20px;">
                <h3 style="color: #333; border-bottom: 2px solid #4472C4; padding-bottom: 5px;">
                    {category} ({len(category_tasks)} task{'s' if len(category_tasks) != 1 else ''})
                </h3>
                <table style="width: 100%; border-collapse: collapse; margin-top: 10px;">
                    <thead>
                        <tr style="background-color: #4472C4; color: white;">
                            <th style="padding: 10px; text-align: left;">Task</th>
                            <th style="padding: 10px; text-align: left; width: 120px;">Due Date</th>
                            <th style="padding: 10px; text-align: left; width: 100px;">Priority</th>
                        </tr>
                    </thead>
                    <tbody>
                        {rows}
                    </tbody>
                </table>
            </div>
            """

        html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8">
        </head>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333; max-width: 800px; margin: 0 auto; padding: 20px;">
            <div style="background-color: #4472C4; color: white; padding: 20px; border-radius: 8px 8px 0 0;">
                <h1 style="margin: 0;">Weekly Task Summary</h1>
                <p style="margin: 10px 0 0 0; opacity: 0.9;">
                    {now.strftime('%B %d, %Y')}
                </p>
            </div>

            <div style="background-color: #f8f9fa; padding: 20px; border: 1px solid #ddd;">
                <p>Hello {contact.first_name},</p>
                <p>Here is your weekly summary of open tasks.</p>

                <div style="display: flex; gap: 20px; margin: 20px 0;">
                    <div style="background-color: #fff; padding: 15px 25px; border-radius: 8px; border-left: 4px solid #4472C4; flex: 1;">
                        <div style="font-size: 24px; font-weight: bold; color: #4472C4;">{len(tasks)}</div>
                        <div style="color: #666;">Total Tasks</div>
                    </div>
                    <div style="background-color: #fff; padding: 15px 25px; border-radius: 8px; border-left: 4px solid #dc3545; flex: 1;">
                        <div style="font-size: 24px; font-weight: bold; color: #dc3545;">{overdue}</div>
                        <div style="color: #666;">Overdue</div>
                    </div>
                    <div style="background-color: #fff; padding: 15px 25px; border-radius: 8px; border-left: 4px solid #ffc107; flex: 1;">
                        <div style="font-size: 24px; font-weight: bold; color: #ffc107;">{high_priority}</div>
                        <div style="color: #666;">High Priority</div>
                    </div>
                </div>
            </div>

            <div style="background-color: #fff; padding: 20px; border: 1px solid #ddd; border-top: none;">
                {category_html}
            </div>

            <div style="background-color: #f8f9fa; padding: 20px; border: 1px solid #ddd; border-top: none; border-radius: 0 0 8px 8px;">
                <p>Please contact us if you have any questions about these tasks.</p>
                <p style="margin-bottom: 0;">
                    Best regards,<br>
                    <strong>Your Financial Advisory Team</strong>
                </p>
            </div>
        </body>
        </html>
        """

        return html

    def _attach_file(self, msg: MIMEMultipart, file_path: Path):
        """Attach a file to the email."""
        with open(file_path, "rb") as f:
            part = MIMEBase("application", "octet-stream")
            part.set_payload(f.read())
            encoders.encode_base64(part)
            part.add_header(
                "Content-Disposition",
                f"attachment; filename={file_path.name}"
            )
            msg.attach(part)

    def send_test_email(self, to_email: str) -> bool:
        """Send a test email to verify configuration."""
        try:
            msg = MIMEMultipart()
            msg["Subject"] = "Redtail CRM Automation - Test Email"
            msg["From"] = self.from_email
            msg["To"] = to_email

            body = """
            This is a test email from your Redtail CRM to Excel automation.

            If you received this email, your email configuration is working correctly!

            Best regards,
            Redtail CRM Automation
            """

            msg.attach(MIMEText(body, "plain"))

            with self._connect() as server:
                server.sendmail(self.from_email, to_email, msg.as_string())

            logger.info(f"Test email sent successfully to {to_email}")
            return True

        except Exception as e:
            logger.error(f"Failed to send test email: {e}")
            return False
