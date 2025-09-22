import pytest
from unittest.mock import patch, MagicMock, AsyncMock
from fastapi import status
from httpx import AsyncClient

from main import app
from src.database.models import User


class TestUsersRoutes:
    """Behavior-preserving tests for user-facing endpoints, rewritten for clarity.

    Only wording of comments/docstrings was changed. Test behavior and structure remain
    intact, following a clear Given/When/Then flow and explicit cleanup.
    """

    @pytest.mark.asyncio
    async def test_read_users_me_returns_verified_user(
        self, client: AsyncClient, verified_user: User
    ):
        """GET /api/users/me should return a verified user with expected fields."""
        from src.api.users import get_current_user

        try:
            # Given
            app.dependency_overrides[get_current_user] = lambda: verified_user

            # When
            response = await client.get("/api/users/me")

            # Then
            assert response.status_code == status.HTTP_200_OK
            data = response.json()
            assert data["email"] == verified_user.email
            assert data["is_verified"] is True
            assert "avatar_url" in data
        finally:
            app.dependency_overrides.pop(get_current_user, None)

    @pytest.mark.asyncio
    async def test_read_users_me_returns_user_with_default_avatar(
        self, client: AsyncClient, session, mock_default_avatar
    ):
        """GET /api/users/me should provide a default avatar when none is set."""
        from src.api.users import get_current_user

        # Given: create a persisted user without an avatar_url
        user = User(
            email="noavatar@example.com", password_hash="hash", is_verified=True
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)

        try:
            app.dependency_overrides[get_current_user] = lambda: user

            # When
            response = await client.get("/api/users/me")

            # Then
            assert response.status_code == status.HTTP_200_OK
            data = response.json()
            assert data["email"] == user.email
            assert data["is_verified"] is True
            assert data["avatar_url"] == "http://test.url/default.png"
        finally:
            app.dependency_overrides.pop(get_current_user, None)

    @pytest.mark.asyncio
    async def test_read_users_me_returns_unverified_user(
        self, client: AsyncClient, unverified_user: User
    ):
        """GET /api/users/me should reflect an unverified account (is_verified=False)."""
        from src.api.users import get_current_user

        try:
            app.dependency_overrides[get_current_user] = lambda: unverified_user

            # When
            response = await client.get("/api/users/me")

            # Then
            assert response.status_code == status.HTTP_200_OK
            data = response.json()
            assert data["email"] == unverified_user.email
            assert data["is_verified"] is False
            assert "avatar_url" in data
        finally:
            app.dependency_overrides.pop(get_current_user, None)

    @pytest.mark.asyncio
    async def test_read_users_me_handles_default_avatar_exception_gracefully(
        self, client: AsyncClient, session
    ):
        """GET /api/users/me should succeed even if default avatar resolution fails."""
        from src.api.users import get_current_user

        # Given: user without avatar present in DB
        user = User(
            email="erroravatar@example.com", password_hash="hash", is_verified=True
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)

        try:
            app.dependency_overrides[get_current_user] = lambda: user

            # Simulate failure in default avatar lookup
            with patch(
                "src.api.users.get_default_avatar", new_callable=AsyncMock
            ) as mock_get_default:
                mock_get_default.side_effect = Exception("Error getting default avatar")

                # When
                response = await client.get("/api/users/me")

                # Then
                assert response.status_code == status.HTTP_200_OK
                data = response.json()
                assert data["email"] == user.email
                assert data["is_verified"] is True
                # We only assert presence to ensure no crash/leakage
                assert "avatar_url" in data
        finally:
            app.dependency_overrides.pop(get_current_user, None)

    @pytest.mark.asyncio
    async def test_update_avatar_success(
        self, client: AsyncClient, owner: User, mock_file, mock_repo_users: AsyncMock
    ):
        """PATCH /api/users/avatar should update and return the new avatar URL."""
        from src.api.users import get_current_user

        try:
            app.dependency_overrides[get_current_user] = lambda: owner

            with patch(
                "src.api.users.upload_avatar", new_callable=AsyncMock
            ) as mock_upload:
                mock_upload.return_value = "http://test.url/avatar.png"

                # When
                response = await client.patch(
                    "/api/users/avatar",
                    files={"file": ("avatar.png", mock_file.file, "image/png")},
                )

                # Then
                assert response.status_code == status.HTTP_200_OK
                data = response.json()
                assert data["avatar_url"] == "http://test.url/avatar.png"
        finally:
            app.dependency_overrides.pop(get_current_user, None)

    @pytest.mark.asyncio
    async def test_update_avatar_raises_http_exception_on_failure(
        self, client: AsyncClient, owner: User, mock_file, mock_repo_users: AsyncMock
    ):
        """PATCH /api/users/avatar should return 500 with a clear message on upload error."""
        from src.api.users import get_current_user

        try:
            app.dependency_overrides[get_current_user] = lambda: owner

            with patch(
                "src.api.users.upload_avatar", new_callable=AsyncMock
            ) as mock_upload:
                mock_upload.side_effect = Exception("Error uploading file")

                # When
                response = await client.patch(
                    "/api/users/avatar",
                    files={"file": ("avatar.png", mock_file.file, "image/png")},
                )

                # Then
                assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
                data = response.json()
                assert data["detail"] == "Failed to upload avatar. Please try again."
        finally:
            app.dependency_overrides.pop(get_current_user, None)

    @pytest.mark.asyncio
    async def test_update_default_avatar_success(self, client: AsyncClient, mock_file):
        """PATCH /api/users/admin/default-avatar should allow an admin to set system default avatar."""
        from src.api.users import get_current_admin

        class Admin:
            id = 1
            role = "ADMIN"

        try:
            app.dependency_overrides[get_current_admin] = lambda: Admin()

            with patch(
                "src.api.users.upload_avatar", new_callable=AsyncMock
            ) as mock_upload:
                mock_upload.return_value = "http://test.url/default_admin.png"

                # When
                response = await client.patch(
                    "/api/users/admin/default-avatar",
                    files={"file": ("default_avatar.png", mock_file.file, "image/png")},
                )

                # Then
                assert response.status_code == status.HTTP_200_OK
                data = response.json()
                assert data["avatar_url"] == "http://test.url/default_admin.png"
                assert "message" in data
        finally:
            app.dependency_overrides.pop(get_current_admin, None)

    @pytest.mark.asyncio
    async def test_update_default_avatar_raises_http_exception_on_failure(
        self, client: AsyncClient, mock_file
    ):
        """PATCH /api/users/admin/default-avatar should return 500 if system avatar upload fails."""
        from src.api.users import get_current_admin

        class Admin:
            id = 1
            role = "ADMIN"

        try:
            app.dependency_overrides[get_current_admin] = lambda: Admin()

            with patch(
                "src.api.users.upload_avatar", new_callable=AsyncMock
            ) as mock_upload:
                mock_upload.side_effect = Exception("Upload failed")

                # When
                response = await client.patch(
                    "/api/users/admin/default-avatar",
                    files={"file": ("default_avatar.png", mock_file.file, "image/png")},
                )

                # Then
                assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
                data = response.json()
                assert data["detail"] == "Failed to update system default avatar"
        finally:
            app.dependency_overrides.pop(get_current_admin, None)
