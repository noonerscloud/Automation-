#!/usr/bin/env python3
"""
Redtail CRM to Excel Automation - Main Entry Point

This script provides CLI commands to:
- Run the automation manually
- Schedule weekly automated runs
- Test API and email connectivity
"""

import argparse
import logging
import sys
import time
from datetime import datetime

import schedule

from src.config import Config
from src.automation import RedtailExcelAutomation, run_automation

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("automation.log")
    ]
)

logger = logging.getLogger(__name__)


def run_once(args):
    """Run the automation once."""
    logger.info("=" * 60)
    logger.info("Running Redtail CRM to Excel Automation")
    logger.info("=" * 60)

    # Validate configuration
    errors = Config.validate()
    if errors:
        logger.error("Configuration errors:")
        for error in errors:
            logger.error(f"  - {error}")
        logger.error("Please check your .env file")
        sys.exit(1)

    # Run automation
    result = run_automation(
        generate_spreadsheet=True,
        send_emails=args.send_emails,
        email_attachment=args.attach_spreadsheet
    )

    # Print results
    print("\n" + "=" * 60)
    print(result)
    print("=" * 60)

    if not result.success:
        sys.exit(1)


def run_scheduled(args):
    """Run the automation on a schedule."""
    logger.info("=" * 60)
    logger.info("Starting Scheduled Automation")
    logger.info(f"Schedule: Every {Config.WEEKLY_REPORT_DAY} at {Config.WEEKLY_REPORT_TIME}")
    logger.info("=" * 60)

    # Validate configuration
    errors = Config.validate()
    if errors:
        logger.error("Configuration errors:")
        for error in errors:
            logger.error(f"  - {error}")
        sys.exit(1)

    def scheduled_job():
        """The job that runs on schedule."""
        logger.info("Running scheduled automation...")
        result = run_automation(
            generate_spreadsheet=True,
            send_emails=args.send_emails,
            email_attachment=args.attach_spreadsheet
        )
        logger.info(f"Scheduled run completed: {result.tasks_fetched} tasks processed")

    # Set up the schedule based on configuration
    day = Config.WEEKLY_REPORT_DAY.lower()
    time_str = Config.WEEKLY_REPORT_TIME

    schedule_map = {
        "monday": schedule.every().monday,
        "tuesday": schedule.every().tuesday,
        "wednesday": schedule.every().wednesday,
        "thursday": schedule.every().thursday,
        "friday": schedule.every().friday,
        "saturday": schedule.every().saturday,
        "sunday": schedule.every().sunday,
    }

    if day in schedule_map:
        schedule_map[day].at(time_str).do(scheduled_job)
    else:
        logger.error(f"Invalid day: {day}")
        sys.exit(1)

    logger.info(f"Scheduler started. Next run: {schedule.next_run()}")

    # Run immediately if requested
    if args.run_now:
        logger.info("Running immediately as requested...")
        scheduled_job()

    # Keep the scheduler running
    try:
        while True:
            schedule.run_pending()
            time.sleep(60)  # Check every minute
    except KeyboardInterrupt:
        logger.info("Scheduler stopped by user")


def test_connection(args):
    """Test the Redtail API connection."""
    logger.info("Testing Redtail API connection...")

    errors = Config.validate()
    if errors:
        logger.error("Configuration errors:")
        for error in errors:
            logger.error(f"  - {error}")
        sys.exit(1)

    automation = RedtailExcelAutomation()

    if automation.test_connection():
        print("\n✓ Successfully connected to Redtail API")
    else:
        print("\n✗ Failed to connect to Redtail API")
        print("  Please check your API credentials in .env")
        sys.exit(1)


def test_email(args):
    """Send a test email."""
    if not args.email:
        print("Error: --email is required for test-email command")
        sys.exit(1)

    if not Config.is_email_configured():
        print("Error: Email is not configured. Please check your .env file")
        sys.exit(1)

    logger.info(f"Sending test email to {args.email}...")

    automation = RedtailExcelAutomation()

    if automation.test_email(args.email):
        print(f"\n✓ Test email sent successfully to {args.email}")
    else:
        print(f"\n✗ Failed to send test email to {args.email}")
        print("  Please check your email configuration in .env")
        sys.exit(1)


def show_config(args):
    """Show current configuration (without secrets)."""
    print("\nCurrent Configuration:")
    print("=" * 40)
    print(f"Redtail API Key: {'*' * 8 + Config.REDTAIL_API_KEY[-4:] if Config.REDTAIL_API_KEY else 'Not set'}")
    print(f"Redtail User Key: {'*' * 8 + Config.REDTAIL_USER_KEY[-4:] if Config.REDTAIL_USER_KEY else 'Not set'}")
    print(f"Redtail Base URL: {Config.REDTAIL_BASE_URL}")
    print()
    print(f"SMTP Host: {Config.SMTP_HOST}")
    print(f"SMTP Port: {Config.SMTP_PORT}")
    print(f"SMTP Username: {Config.SMTP_USERNAME or 'Not set'}")
    print(f"Email From: {Config.EMAIL_FROM or 'Not set'}")
    print()
    print(f"Output Directory: {Config.OUTPUT_DIRECTORY}")
    print(f"Excel Filename: {Config.EXCEL_FILENAME}")
    print()
    print(f"Weekly Report Day: {Config.WEEKLY_REPORT_DAY}")
    print(f"Weekly Report Time: {Config.WEEKLY_REPORT_TIME}")
    print("=" * 40)

    errors = Config.validate()
    if errors:
        print("\n⚠ Configuration Issues:")
        for error in errors:
            print(f"  - {error}")


def main():
    """Main entry point with argument parsing."""
    parser = argparse.ArgumentParser(
        description="Redtail CRM to Excel Automation",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Run once, generate spreadsheet only
  python main.py run

  # Run once with email summaries
  python main.py run --send-emails

  # Run once with emails and attach spreadsheet
  python main.py run --send-emails --attach-spreadsheet

  # Start scheduled weekly runs
  python main.py schedule --send-emails

  # Start scheduler and run immediately
  python main.py schedule --send-emails --run-now

  # Test API connection
  python main.py test-connection

  # Test email configuration
  python main.py test-email --email test@example.com

  # Show current configuration
  python main.py config
        """
    )

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # Run command
    run_parser = subparsers.add_parser("run", help="Run the automation once")
    run_parser.add_argument(
        "--send-emails",
        action="store_true",
        help="Send email summaries to contacts"
    )
    run_parser.add_argument(
        "--attach-spreadsheet",
        action="store_true",
        help="Attach the Excel spreadsheet to emails"
    )
    run_parser.set_defaults(func=run_once)

    # Schedule command
    schedule_parser = subparsers.add_parser("schedule", help="Run on a weekly schedule")
    schedule_parser.add_argument(
        "--send-emails",
        action="store_true",
        help="Send email summaries to contacts"
    )
    schedule_parser.add_argument(
        "--attach-spreadsheet",
        action="store_true",
        help="Attach the Excel spreadsheet to emails"
    )
    schedule_parser.add_argument(
        "--run-now",
        action="store_true",
        help="Run immediately when starting the scheduler"
    )
    schedule_parser.set_defaults(func=run_scheduled)

    # Test connection command
    test_conn_parser = subparsers.add_parser(
        "test-connection",
        help="Test Redtail API connection"
    )
    test_conn_parser.set_defaults(func=test_connection)

    # Test email command
    test_email_parser = subparsers.add_parser(
        "test-email",
        help="Send a test email"
    )
    test_email_parser.add_argument(
        "--email",
        required=True,
        help="Email address to send test to"
    )
    test_email_parser.set_defaults(func=test_email)

    # Config command
    config_parser = subparsers.add_parser("config", help="Show current configuration")
    config_parser.set_defaults(func=show_config)

    # Parse arguments
    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(0)

    # Run the appropriate command
    args.func(args)


if __name__ == "__main__":
    main()
