"""Who may do what. The role always comes from the account store, never from the interface."""

from enum import StrEnum

from qavyn.domain.entities.user import User


class Permission(StrEnum):
    SHOP = "shop"  # personal pages: assistant, wishlist, history, purchases, profile
    MANAGE_USERS = "manage_users"
    VIEW_STATISTICS = "view_statistics"
    CHANGE_SETTINGS = "change_settings"


ROLE_PERMISSIONS: dict[str, frozenset[Permission]] = {
    "user": frozenset({Permission.SHOP}),
    "admin": frozenset(Permission),
}


class AccessDenied(Exception):
    """The person is not signed in, or their role does not allow this."""


def allowed(user: User | None, permission: Permission) -> bool:
    return user is not None and not user.disabled and permission in ROLE_PERMISSIONS.get(user.role, frozenset())


def require(user: User | None, permission: Permission) -> User:
    if user is None or not allowed(user, permission):
        raise AccessDenied(permission)
    return user
