import pytest
from unittest.mock import MagicMock, AsyncMock
from fastapi import status
from httpx import AsyncClient


class TestContactsRoutes:
    """Test suite for contact-related API endpoints."""

    @staticmethod
    def _create_mock_contact(**kwargs):
        """Helper method to build a mock contact with default values."""
        defaults = {
            "id": 1,
            "first_name": "John",
            "last_name": "Doe",
            "email": "john@example.com",
            "phone": "+1234567890",
            "birthday": "1990-01-01",
            "owner_id": 1,
            "additional_data": "test",
        }
        defaults.update(kwargs)
        return MagicMock(**defaults)

    @staticmethod
    def _get_json_data(contact):
        """Formats contact details into a JSON-serializable dict."""
        return {
            "first_name": contact.first_name,
            "last_name": contact.last_name,
            "email": contact.email,
            "phone": contact.phone,
            "birthday": contact.birthday,
        }

    @pytest.mark.asyncio
    async def test_create_contact_success(
        self, client: AsyncClient, mock_repo_contacts: AsyncMock
    ):
        """Should create a new contact successfully."""
        # Setup
        contact_mock = self._create_mock_contact()
        mock_repo_contacts.get_contact_by_email.return_value = None
        mock_repo_contacts.create_contact.return_value = contact_mock

        # Action
        response = await client.post(
            "/api/contacts/", json=self._get_json_data(contact_mock)
        )

        # Validation
        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert data["first_name"] == "John"
        assert data["email"] == "john@example.com"

    @pytest.mark.asyncio
    async def test_create_contact_email_exists(
        self, client: AsyncClient, mock_repo_contacts: AsyncMock
    ):
        """Should fail to create a contact if email already exists."""
        # Setup
        existing_contact = self._create_mock_contact()
        mock_repo_contacts.get_contact_by_email.return_value = existing_contact

        # Action
        response = await client.post(
            "/api/contacts/", json=self._get_json_data(existing_contact)
        )

        # Validation
        assert response.status_code == status.HTTP_409_CONFLICT
        assert response.json()["detail"] == "Contact with this email already exists."

    @pytest.mark.asyncio
    async def test_get_contacts_success(
        self, client: AsyncClient, mock_repo_contacts: AsyncMock
    ):
        """Should retrieve a paginated list of contacts."""
        # Setup
        contact1 = self._create_mock_contact()
        contact2 = self._create_mock_contact(
            id=2, first_name="Jane", email="jane@example.com"
        )
        mock_repo_contacts.get_contacts.return_value = [contact1, contact2]

        # Action
        response = await client.get("/api/contacts/?skip=0&limit=10")

        # Validation
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert len(data) == 2
        assert data[0]["first_name"] == "John"
        assert data[1]["first_name"] == "Jane"

    @pytest.mark.asyncio
    async def test_get_contact_by_id_success(
        self, client: AsyncClient, mock_repo_contacts: AsyncMock
    ):
        """Should return a single contact by ID if found."""
        # Setup
        contact_mock = self._create_mock_contact()
        mock_repo_contacts.get_contact_by_id.return_value = contact_mock

        # Action
        response = await client.get("/api/contacts/1")

        # Validation
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["first_name"] == "John"
        assert data["email"] == "john@example.com"

    @pytest.mark.asyncio
    async def test_get_contact_by_id_not_found(
        self, client: AsyncClient, mock_repo_contacts: AsyncMock
    ):
        """Should return 404 if contact with given ID does not exist."""
        # Setup
        mock_repo_contacts.get_contact_by_id.return_value = None

        # Action
        response = await client.get("/api/contacts/999")

        # Validation
        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert response.json()["detail"] == "Contact not found"

    @pytest.mark.asyncio
    async def test_update_contact_full_success(
        self, client: AsyncClient, mock_repo_contacts: AsyncMock
    ):
        """Should update all fields of an existing contact."""
        # Setup
        updated_contact_mock = self._create_mock_contact(
            first_name="Johnny", email="johnny@example.com", phone="+2222222222"
        )
        mock_repo_contacts.update_contact.return_value = updated_contact_mock

        # Action
        response = await client.put(
            "/api/contacts/1", json=self._get_json_data(updated_contact_mock)
        )

        # Validation
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["first_name"] == "Johnny"
        assert data["email"] == "johnny@example.com"

    @pytest.mark.asyncio
    async def test_update_contact_not_found(
        self, client: AsyncClient, mock_repo_contacts: AsyncMock
    ):
        """Should return 404 when trying to update a missing contact."""
        # Setup
        mock_repo_contacts.update_contact.return_value = None

        # Action
        response = await client.put(
            "/api/contacts/999", json=self._get_json_data(self._create_mock_contact())
        )

        # Validation
        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert response.json()["detail"] == "Contact not found"

    @pytest.mark.asyncio
    async def test_partial_update_contact_success(
        self, client: AsyncClient, mock_repo_contacts: AsyncMock
    ):
        """Should allow partial updates to a contact."""
        # Setup
        updated_contact_mock = self._create_mock_contact(first_name="Johnny")
        mock_repo_contacts.update_contact.return_value = updated_contact_mock

        # Action
        response = await client.patch(
            "/api/contacts/1",
            json={
                "first_name": "Johnny",
                "last_name": "Doe",
                "email": "john@example.com",
                "phone": "+1234567890",
                "birthday": "1990-01-01",
            },
        )

        # Validation
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["first_name"] == "Johnny"

    @pytest.mark.asyncio
    async def test_delete_contact_success(
        self, client: AsyncClient, mock_repo_contacts: AsyncMock
    ):
        """Should delete a contact successfully if it exists."""
        # Setup
        contact_mock = self._create_mock_contact()
        mock_repo_contacts.remove_contact.return_value = contact_mock

        # Action
        response = await client.delete("/api/contacts/1")

        # Validation
        assert response.status_code == status.HTTP_204_NO_CONTENT

    @pytest.mark.asyncio
    async def test_delete_contact_not_found(
        self, client: AsyncClient, mock_repo_contacts: AsyncMock
    ):
        """Should return 404 when deleting a non-existent contact."""
        # Setup
        mock_repo_contacts.remove_contact.return_value = None

        # Action
        response = await client.delete("/api/contacts/999")

        # Validation
        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert response.json()["detail"] == "Contact not found"

    @pytest.mark.asyncio
    async def test_search_contacts_success(
        self, client: AsyncClient, mock_repo_contacts: AsyncMock
    ):
        """Should return contacts that match the search query."""
        # Setup
        contact = self._create_mock_contact()
        mock_repo_contacts.search_contacts.return_value = [contact]

        # Action
        response = await client.get("/api/contacts/search/?query=John")

        # Validation
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert len(data) == 1
        assert data[0]["first_name"] == "John"

    @pytest.mark.asyncio
    async def test_search_contacts_no_results(
        self, client: AsyncClient, mock_repo_contacts: AsyncMock
    ):
        """Should return an empty list if no contacts match the query."""
        # Setup
        mock_repo_contacts.search_contacts.return_value = []

        # Action
        response = await client.get("/api/contacts/search/?query=nonexistent")

        # Validation
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert len(data) == 0

    @pytest.mark.asyncio
    async def test_get_upcoming_birthdays_success(
        self, client: AsyncClient, mock_repo_contacts: AsyncMock
    ):
        """Should fetch a list of contacts with upcoming birthdays."""
        # Setup
        contact1 = self._create_mock_contact()
        contact2 = self._create_mock_contact(
            id=2, first_name="Jane", email="jane@example.com"
        )
        mock_repo_contacts.get_upcoming_birthdays.return_value = [contact1, contact2]

        # Action
        response = await client.get("/api/contacts/birthdays/")

        # Validation
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert len(data) == 2
        assert data[0]["first_name"] == "John"
        assert data[1]["first_name"] == "Jane"

    @pytest.mark.asyncio
    async def test_get_upcoming_birthdays_empty(
        self, client: AsyncClient, mock_repo_contacts: AsyncMock
    ):
        """Should return an empty list if no birthdays are found."""
        # Setup
        mock_repo_contacts.get_upcoming_birthdays.return_value = []

        # Action
        response = await client.get("/api/contacts/birthdays/")

        # Validation
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert len(data) == 0
