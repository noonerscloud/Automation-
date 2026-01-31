"""
Main automation orchestrator for Redtail CRM to Excel workflow.
Coordinates fetching tasks, generating spreadsheets, and sending emails.
"""

import logging
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Optional

from .config import Config
from .redtail_client import RedtailClient, WorkflowTask, Contact, RedtailAPIError
from .excel_generator import ExcelGenerator, group_tasks_by_contact
from .email_sender import EmailSender

logger = logging.getLogger(__name__)


class AutomationResult:
    """Result of running the automation."""

    def __init__(self):
        self.tasks_fetched: int = 0
        self.categories_found: int = 0
        self.contacts_found: int = 0
        self.spreadsheet_path: Optional[Path] = None
        self.emails_sent: int = 0
        self.emails_failed: int = 0
        self.errors: list[str] = []
        self.started_at: datetime = datetime.now()
        self.completed_at: Optional[datetime] = None

    def mark_complete(self):
        self.completed_at = datetime.now()

    @property
    def duration_seconds(self) -> float:
        end = self.completed_at or datetime.now()
        return (end - self.started_at).total_seconds()

    @property
    def success(self) -> bool:
        return len(self.errors) == 0

    def __str__(self) -> str:
        status = "SUCCESS" if self.success else "FAILED"
        return (
            f"Automation Result: {status}\n"
            f"  Tasks fetched: {self.tasks_fetched}\n"
            f"  Categories: {self.categories_found}\n"
            f"  Contacts: {self.contacts_found}\n"
            f"  Spreadsheet: {self.spreadsheet_path}\n"
            f"  Emails sent: {self.emails_sent}\n"
            f"  Emails failed: {self.emails_failed}\n"
            f"  Duration: {self.duration_seconds:.2f}s\n"
            f"  Errors: {self.errors if self.errors else 'None'}"
        )


class RedtailExcelAutomation:
    """
    Main automation class that orchestrates:
    1. Fetching open workflow tasks from Redtail CRM
    2. Generating an Excel spreadsheet with category tabs
    3. Sending weekly email summaries to contacts
    """

    def __init__(
        self,
        redtail_client: Optional[RedtailClient] = None,
        excel_generator: Optional[ExcelGenerator] = None,
        email_sender: Optional[EmailSender] = None
    ):
        self.redtail_client = redtail_client
        self.excel_generator = excel_generator or ExcelGenerator()
        self.email_sender = email_sender

    def _ensure_redtail_client(self):
        """Initialize Redtail client if not already set."""
        if not self.redtail_client:
            self.redtail_client = RedtailClient()

    def _ensure_email_sender(self):
        """Initialize email sender if not already set."""
        if not self.email_sender and Config.is_email_configured():
            self.email_sender = EmailSender()

    def run(
        self,
        generate_spreadsheet: bool = True,
        send_emails: bool = False,
        email_attachment: bool = False
    ) -> AutomationResult:
        """
        Run the full automation workflow.

        Args:
            generate_spreadsheet: Whether to generate the Excel spreadsheet
            send_emails: Whether to send summary emails to contacts
            email_attachment: Whether to attach Excel file to emails

        Returns:
            AutomationResult with details of the run
        """
        result = AutomationResult()
        logger.info("Starting Redtail CRM to Excel automation...")

        try:
            # Step 1: Fetch open workflow tasks
            tasks = self._fetch_tasks(result)
            if not tasks:
                logger.warning("No open tasks found")
                result.mark_complete()
                return result

            # Step 2: Generate spreadsheet
            if generate_spreadsheet:
                self._generate_spreadsheet(tasks, result)

            # Step 3: Send email summaries
            if send_emails:
                attachment = result.spreadsheet_path if email_attachment else None
                self._send_email_summaries(tasks, result, attachment)

        except Exception as e:
            logger.error(f"Automation failed: {e}")
            result.errors.append(str(e))

        result.mark_complete()
        logger.info(f"Automation completed in {result.duration_seconds:.2f}s")
        return result

    def _fetch_tasks(self, result: AutomationResult) -> list[WorkflowTask]:
        """Fetch open workflow tasks from Redtail."""
        logger.info("Fetching open workflow tasks from Redtail CRM...")

        self._ensure_redtail_client()

        try:
            tasks = self.redtail_client.get_open_workflow_tasks()
            result.tasks_fetched = len(tasks)

            # Count unique categories and contacts
            categories = set(t.category for t in tasks if t.category)
            contacts = set(t.contact_id for t in tasks if t.contact_id)

            result.categories_found = len(categories)
            result.contacts_found = len(contacts)

            logger.info(
                f"Fetched {len(tasks)} tasks across {len(categories)} categories "
                f"for {len(contacts)} contacts"
            )

            return tasks

        except RedtailAPIError as e:
            logger.error(f"Failed to fetch tasks: {e}")
            result.errors.append(f"Failed to fetch tasks: {e}")
            return []

    def _generate_spreadsheet(
        self,
        tasks: list[WorkflowTask],
        result: AutomationResult
    ):
        """Generate Excel spreadsheet with category tabs."""
        logger.info("Generating Excel spreadsheet...")

        try:
            spreadsheet_path = self.excel_generator.generate_spreadsheet(tasks)
            result.spreadsheet_path = spreadsheet_path
            logger.info(f"Spreadsheet saved to: {spreadsheet_path}")

        except Exception as e:
            logger.error(f"Failed to generate spreadsheet: {e}")
            result.errors.append(f"Failed to generate spreadsheet: {e}")

    def _send_email_summaries(
        self,
        tasks: list[WorkflowTask],
        result: AutomationResult,
        attachment_path: Optional[Path] = None
    ):
        """Send email summaries to contacts."""
        logger.info("Sending email summaries to contacts...")

        self._ensure_email_sender()

        if not self.email_sender:
            logger.warning("Email not configured, skipping email summaries")
            result.errors.append("Email not configured")
            return

        # Group tasks by contact
        tasks_by_contact = group_tasks_by_contact(tasks)

        if not tasks_by_contact:
            logger.warning("No contacts with email addresses found")
            return

        # Send emails
        email_results = self.email_sender.send_bulk_summaries(
            tasks_by_contact,
            attachment_path
        )

        result.emails_sent = email_results["sent"]
        result.emails_failed = email_results["failed"]

    def run_spreadsheet_only(self) -> AutomationResult:
        """Run automation to generate spreadsheet only (no emails)."""
        return self.run(generate_spreadsheet=True, send_emails=False)

    def run_with_emails(self, attach_spreadsheet: bool = False) -> AutomationResult:
        """Run automation with email summaries."""
        return self.run(
            generate_spreadsheet=True,
            send_emails=True,
            email_attachment=attach_spreadsheet
        )

    def test_connection(self) -> bool:
        """Test the Redtail API connection."""
        self._ensure_redtail_client()
        return self.redtail_client.test_connection()

    def test_email(self, to_email: str) -> bool:
        """Send a test email to verify email configuration."""
        self._ensure_email_sender()
        if not self.email_sender:
            logger.error("Email not configured")
            return False
        return self.email_sender.send_test_email(to_email)


def run_automation(
    generate_spreadsheet: bool = True,
    send_emails: bool = False,
    email_attachment: bool = False
) -> AutomationResult:
    """
    Convenience function to run the automation with default settings.

    Args:
        generate_spreadsheet: Whether to generate Excel spreadsheet
        send_emails: Whether to send email summaries
        email_attachment: Whether to attach spreadsheet to emails

    Returns:
        AutomationResult with run details
    """
    automation = RedtailExcelAutomation()
    return automation.run(
        generate_spreadsheet=generate_spreadsheet,
        send_emails=send_emails,
        email_attachment=email_attachment
    )
