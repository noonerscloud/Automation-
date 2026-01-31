"""
Redtail CRM API Client for fetching workflow tasks and contact information.
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional
import requests
from requests.auth import HTTPBasicAuth

from .config import Config

logger = logging.getLogger(__name__)


@dataclass
class Contact:
    """Represents a Redtail contact."""
    id: int
    first_name: str
    last_name: str
    email: Optional[str] = None
    company: Optional[str] = None

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "first_name": self.first_name,
            "last_name": self.last_name,
            "full_name": self.full_name,
            "email": self.email,
            "company": self.company
        }


@dataclass
class WorkflowTask:
    """Represents a Redtail workflow task."""
    id: int
    subject: str
    category: str
    status: str
    due_date: Optional[datetime] = None
    priority: Optional[str] = None
    description: Optional[str] = None
    contact_id: Optional[int] = None
    contact: Optional[Contact] = None
    assigned_to: Optional[str] = None
    workflow_name: Optional[str] = None
    created_at: Optional[datetime] = None

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "subject": self.subject,
            "category": self.category,
            "status": self.status,
            "due_date": self.due_date.isoformat() if self.due_date else None,
            "priority": self.priority,
            "description": self.description,
            "contact_id": self.contact_id,
            "contact_name": self.contact.full_name if self.contact else None,
            "contact_email": self.contact.email if self.contact else None,
            "assigned_to": self.assigned_to,
            "workflow_name": self.workflow_name,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }


class RedtailAPIError(Exception):
    """Custom exception for Redtail API errors."""
    def __init__(self, message: str, status_code: Optional[int] = None):
        self.message = message
        self.status_code = status_code
        super().__init__(self.message)


class RedtailClient:
    """Client for interacting with the Redtail CRM API."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        user_key: Optional[str] = None,
        base_url: Optional[str] = None
    ):
        self.api_key = api_key or Config.REDTAIL_API_KEY
        self.user_key = user_key or Config.REDTAIL_USER_KEY
        self.base_url = base_url or Config.REDTAIL_BASE_URL

        if not self.api_key or not self.user_key:
            raise RedtailAPIError("API Key and User Key are required")

        self.session = requests.Session()
        self.session.auth = HTTPBasicAuth(self.api_key, self.user_key)
        self.session.headers.update({
            "Content-Type": "application/json",
            "Accept": "application/json"
        })

        # Cache for contacts to reduce API calls
        self._contact_cache: dict[int, Contact] = {}

    def _make_request(
        self,
        method: str,
        endpoint: str,
        params: Optional[dict] = None,
        data: Optional[dict] = None
    ) -> dict:
        """Make an authenticated request to the Redtail API."""
        url = f"{self.base_url}/{endpoint.lstrip('/')}"

        try:
            response = self.session.request(
                method=method,
                url=url,
                params=params,
                json=data
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.HTTPError as e:
            logger.error(f"HTTP error from Redtail API: {e}")
            raise RedtailAPIError(
                f"API request failed: {e}",
                status_code=e.response.status_code if e.response else None
            )
        except requests.exceptions.RequestException as e:
            logger.error(f"Request error: {e}")
            raise RedtailAPIError(f"Request failed: {e}")

    def _paginate(
        self,
        endpoint: str,
        params: Optional[dict] = None,
        data_key: str = "records"
    ) -> list[dict]:
        """Handle paginated API responses."""
        all_records = []
        page = 1
        per_page = 100

        params = params or {}

        while True:
            params.update({"page": page, "per_page": per_page})
            response = self._make_request("GET", endpoint, params=params)

            records = response.get(data_key, [])
            if not records:
                break

            all_records.extend(records)

            # Check if there are more pages
            total = response.get("total_records", 0)
            if len(all_records) >= total:
                break

            page += 1

        return all_records

    def get_contact(self, contact_id: int) -> Optional[Contact]:
        """Fetch a single contact by ID."""
        if contact_id in self._contact_cache:
            return self._contact_cache[contact_id]

        try:
            response = self._make_request("GET", f"/contacts/{contact_id}")
            contact_data = response.get("contact", response)

            contact = Contact(
                id=contact_data.get("id", contact_id),
                first_name=contact_data.get("first_name", ""),
                last_name=contact_data.get("last_name", ""),
                email=self._extract_primary_email(contact_data),
                company=contact_data.get("company_name")
            )

            self._contact_cache[contact_id] = contact
            return contact
        except RedtailAPIError as e:
            logger.warning(f"Could not fetch contact {contact_id}: {e}")
            return None

    def _extract_primary_email(self, contact_data: dict) -> Optional[str]:
        """Extract the primary email from contact data."""
        emails = contact_data.get("emails", [])
        if emails:
            # Try to find primary email, otherwise use first
            for email in emails:
                if email.get("is_primary"):
                    return email.get("address")
            return emails[0].get("address") if emails else None
        return contact_data.get("email")

    def get_open_workflow_tasks(self) -> list[WorkflowTask]:
        """Fetch all open workflow tasks from Redtail."""
        logger.info("Fetching open workflow tasks from Redtail...")

        # Fetch activities/tasks with status "open" or "pending"
        params = {
            "status": "open",
            "activity_type": "task"
        }

        task_records = self._paginate("/activities", params=params, data_key="activities")

        tasks = []
        for record in task_records:
            task = self._parse_task(record)
            if task:
                tasks.append(task)

        logger.info(f"Found {len(tasks)} open workflow tasks")
        return tasks

    def get_workflow_tasks_by_status(self, status: str = "open") -> list[WorkflowTask]:
        """Fetch workflow tasks filtered by status."""
        params = {"status": status}
        task_records = self._paginate("/activities", params=params, data_key="activities")

        tasks = []
        for record in task_records:
            task = self._parse_task(record)
            if task:
                tasks.append(task)

        return tasks

    def _parse_task(self, record: dict) -> Optional[WorkflowTask]:
        """Parse a task record from the API response."""
        try:
            # Parse dates
            due_date = None
            if record.get("due_date"):
                try:
                    due_date = datetime.fromisoformat(
                        record["due_date"].replace("Z", "+00:00")
                    )
                except (ValueError, TypeError):
                    pass

            created_at = None
            if record.get("created_at"):
                try:
                    created_at = datetime.fromisoformat(
                        record["created_at"].replace("Z", "+00:00")
                    )
                except (ValueError, TypeError):
                    pass

            # Get contact info if available
            contact_id = record.get("contact_id") or record.get("rec_id")
            contact = None
            if contact_id:
                contact = self.get_contact(contact_id)

            task = WorkflowTask(
                id=record.get("id", 0),
                subject=record.get("subject", record.get("description", "No Subject")),
                category=record.get("category", record.get("activity_type", "Uncategorized")),
                status=record.get("status", "open"),
                due_date=due_date,
                priority=record.get("priority"),
                description=record.get("description", record.get("notes", "")),
                contact_id=contact_id,
                contact=contact,
                assigned_to=record.get("assigned_to", record.get("user_name")),
                workflow_name=record.get("workflow_name", record.get("template_name")),
                created_at=created_at
            )

            return task
        except Exception as e:
            logger.warning(f"Error parsing task record: {e}")
            return None

    def test_connection(self) -> bool:
        """Test the API connection and credentials."""
        try:
            self._make_request("GET", "/settings/users/me")
            logger.info("Successfully connected to Redtail API")
            return True
        except RedtailAPIError as e:
            logger.error(f"Connection test failed: {e}")
            return False
