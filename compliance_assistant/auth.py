"""Local demonstration authentication for the sample organizations.

This module intentionally provides demo identities only. A production deployment
needs a persistent identity provider, account lifecycle, and session controls.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from functools import lru_cache

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, VerifyMismatchError

from compliance_assistant.config import get_settings

MIN_DEMO_PASSWORD_LENGTH = 12


class Role(str, Enum):
    ADMIN = "Admin"
    USER = "User"


@dataclass(frozen=True)
class UserContext:
    """Identity resolved by the authentication layer for this session."""

    user_id: str
    username: str
    organization_id: str
    organization_name: str
    role: Role


@dataclass(frozen=True)
class _DemoAccount:
    user: UserContext
    password_hash: str


class AuthenticationRequiredError(PermissionError):
    """Raised when a service is called without an authenticated user context."""


class AccessDeniedError(PermissionError):
    """Raised when the identity is outside the requested tenant or role."""


def demo_auth_setup_error() -> str | None:
    """Return a setup message when local demo authentication is unavailable."""

    password = get_settings().demo_password
    if not password:
        return "Set `DEMO_PASSWORD` in your local `.env` file to enable demo login."
    if len(password) < MIN_DEMO_PASSWORD_LENGTH:
        return (
            "`DEMO_PASSWORD` must be at least 12 characters. Update your local "
            "`.env` file and restart Streamlit."
        )
    return None


@lru_cache(maxsize=1)
def _demo_accounts(password: str) -> dict[str, _DemoAccount]:
    """Build salted password hashes for the local sample accounts once per run."""

    hasher = PasswordHasher(
        time_cost=2,
        memory_cost=19_456,
        parallelism=1,
        hash_len=32,
        salt_len=16,
    )
    identities = (
        ("org-a-admin", "org-a", "Organization A", Role.ADMIN),
        ("org-a-user", "org-a", "Organization A", Role.USER),
        ("org-b-admin", "org-b", "Organization B", Role.ADMIN),
        ("org-b-user", "org-b", "Organization B", Role.USER),
    )
    accounts = {
        username: _DemoAccount(
            user=UserContext(
                user_id=username,
                username=username,
                organization_id=organization_id,
                organization_name=organization_name,
                role=role,
            ),
            password_hash=hasher.hash(password),
        )
        for username, organization_id, organization_name, role in identities
    }
    accounts["__dummy__"] = _DemoAccount(
        user=UserContext(
            user_id="__dummy__",
            username="__dummy__",
            organization_id="__none__",
            organization_name="",
            role=Role.USER,
        ),
        password_hash=hasher.hash(password),
    )
    return accounts


def authenticate(username: str, password: str) -> UserContext | None:
    """Authenticate a sample user, returning no identity for invalid credentials."""

    setup_error = demo_auth_setup_error()
    if setup_error or not username or not password or len(password) > 1024:
        return None

    configured_password = get_settings().demo_password
    assert configured_password is not None
    accounts = _demo_accounts(configured_password)
    normalized_username = username.strip().lower()
    account = accounts.get(normalized_username)
    is_known_account = account is not None
    if account is None:
        account = accounts["__dummy__"]

    hasher = PasswordHasher(
        time_cost=2,
        memory_cost=19_456,
        parallelism=1,
        hash_len=32,
        salt_len=16,
    )
    try:
        if hasher.verify(account.password_hash, password) and is_known_account:
            return account.user
    except (VerifyMismatchError, VerificationError):
        pass
    return None


def require_authenticated_user(user: UserContext | None) -> UserContext:
    """Require a verified identity before a service reads or changes data."""

    if user is None:
        raise AuthenticationRequiredError("Sign in before accessing this resource.")
    return user


def require_role(user: UserContext | None, *allowed_roles: Role) -> UserContext:
    """Require an authenticated user with one of the specified roles."""

    current_user = require_authenticated_user(user)
    if current_user.role not in allowed_roles:
        raise AccessDeniedError("Your role does not allow this action.")
    return current_user


def require_organization_scope(
    user: UserContext | None, target_organization_id: str
) -> UserContext:
    """Reject access to a tenant that differs from the session identity."""

    current_user = require_authenticated_user(user)
    if target_organization_id != current_user.organization_id:
        raise AccessDeniedError("Access to this organization's data is denied.")
    return current_user


def organization_chroma_filter(user: UserContext | None) -> dict[str, str]:
    """Create a Chroma metadata filter from the authenticated identity."""

    current_user = require_authenticated_user(user)
    return {"organization_id": current_user.organization_id}


def authorize_document_read(
    user: UserContext | None, document_organization_id: str
) -> UserContext:
    """Authorize reading a document using its stored organization metadata."""

    return require_organization_scope(user, document_organization_id)


def authorize_document_write(
    user: UserContext | None, document_organization_id: str
) -> UserContext:
    """Restrict document changes to Admins in the owning organization."""

    current_user = require_organization_scope(user, document_organization_id)
    return require_role(current_user, Role.ADMIN)


def authorize_retrieved_metadata(
    user: UserContext | None, metadata: dict[str, object]
) -> UserContext:
    """Validate ownership on every returned vector result, after filtered search."""

    organization_id = metadata.get("organization_id")
    if not isinstance(organization_id, str):
        raise AccessDeniedError("Retrieved document has no valid organization scope.")
    return require_organization_scope(user, organization_id)
