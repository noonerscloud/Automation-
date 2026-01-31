"""
Configuration management for Redtail CRM to Excel Automation.
Loads settings from environment variables.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


class Config:
    """Application configuration loaded from environment variables."""

    # Redtail CRM API
    REDTAIL_API_KEY: str = os.getenv("REDTAIL_API_KEY", "")
    REDTAIL_USER_KEY: str = os.getenv("REDTAIL_USER_KEY", "")
    REDTAIL_BASE_URL: str = "https://api.redtailtechnology.com/crm/v1"

    # Email Configuration
    SMTP_HOST: str = os.getenv("SMTP_HOST", "smtp.gmail.com")
    SMTP_PORT: int = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USERNAME: str = os.getenv("SMTP_USERNAME", "")
    SMTP_PASSWORD: str = os.getenv("SMTP_PASSWORD", "")
    EMAIL_FROM: str = os.getenv("EMAIL_FROM", "")

    # Output Configuration
    OUTPUT_DIRECTORY: Path = Path(os.getenv("OUTPUT_DIRECTORY", "./output"))
    EXCEL_FILENAME: str = os.getenv("EXCEL_FILENAME", "redtail_open_tasks.xlsx")

    # Schedule Configuration
    WEEKLY_REPORT_DAY: str = os.getenv("WEEKLY_REPORT_DAY", "monday").lower()
    WEEKLY_REPORT_TIME: str = os.getenv("WEEKLY_REPORT_TIME", "08:00")

    @classmethod
    def validate(cls) -> list[str]:
        """Validate required configuration values are set."""
        errors = []

        if not cls.REDTAIL_API_KEY:
            errors.append("REDTAIL_API_KEY is required")
        if not cls.REDTAIL_USER_KEY:
            errors.append("REDTAIL_USER_KEY is required")
        if not cls.SMTP_USERNAME and not cls.EMAIL_FROM:
            errors.append("Email configuration required for sending summaries")

        return errors

    @classmethod
    def get_output_path(cls) -> Path:
        """Get the full path for the Excel output file."""
        cls.OUTPUT_DIRECTORY.mkdir(parents=True, exist_ok=True)
        return cls.OUTPUT_DIRECTORY / cls.EXCEL_FILENAME

    @classmethod
    def is_email_configured(cls) -> bool:
        """Check if email sending is properly configured."""
        return all([
            cls.SMTP_HOST,
            cls.SMTP_PORT,
            cls.SMTP_USERNAME,
            cls.SMTP_PASSWORD,
            cls.EMAIL_FROM
        ])
