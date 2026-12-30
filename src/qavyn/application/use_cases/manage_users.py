"""What an administrator may do. Each action checks again, in the account store, who is asking."""

import logging
import time

from pydantic import BaseModel

from qavyn.application.services.auth_service import AuthError, AuthService
from qavyn.domain.entities.user import ROLES, Role, User
from qavyn.infrastructure.persistence.repositories.memory_store import MemoryStore
from qavyn.infrastructure.persistence.repositories.purchase_store import PurchaseStore
from qavyn.infrastructure.persistence.sqlite.database import user_database_path
from qavyn.security.access_control import Permission, require

logger = logging.getLogger("qavyn.accounts")


class Statistics(BaseModel):
    """Totals only: an administrator never sees what someone searched for or bought."""
    users: int
    new_users: int
    active: int
    disabled: int
    admins: int
    searches: int = 0
    favorites: int = 0
    comparisons: int = 0
    orders: int = 0


class UserAdministration:
    def __init__(self, auth: AuthService, session_id: str | None):
        self.auth, self.store, self.session_id = auth, auth.store, session_id

    def _actor(self, permission: Permission) -> User:
        return require(self.auth.user_of(self.session_id), permission)

    def users(self, search: str = "") -> list[User]:
        self._actor(Permission.MANAGE_USERS)
        return self.store.users(search)

    def set_role(self, user_id: str, role: Role) -> None:
        actor = self._actor(Permission.MANAGE_USERS)
        if user_id == actor.id:
            raise AuthError("own_account")
        if role not in ROLES:
            raise ValueError(role)
        if not self.store.set_role(user_id, role):
            raise AuthError("last_admin")
        logger.info("Role of %s set to %s by %s", user_id[:8], role, actor.id[:8])

    def set_disabled(self, user_id: str, disabled: bool) -> None:
        actor = self._actor(Permission.MANAGE_USERS)
        if user_id == actor.id:
            raise AuthError("own_account")
        if not self.store.set_disabled(user_id, disabled):
            raise AuthError("last_admin")
        if disabled:
            self.store.end_sessions(user_id)
        logger.info("Account %s %s by %s", user_id[:8], "closed" if disabled else "reopened", actor.id[:8])

    def set_registration(self, is_open: bool) -> None:
        self._actor(Permission.CHANGE_SETTINGS)
        self.store.set_setting("registration_open", "1" if is_open else "0")

    def statistics(self) -> Statistics:
        self._actor(Permission.VIEW_STATISTICS)
        users, month_ago = self.store.users(), time.time() - 30 * 86400
        totals = dict.fromkeys(("searches", "favorites", "comparisons", "orders"), 0)
        for user in users:
            path = user_database_path(user.id)
            if path.exists():
                counts = MemoryStore(path).counts()
                totals["searches"] += counts["history"]
                totals["favorites"] += counts["favorites"]
                totals["comparisons"] += counts["comparisons"]
                totals["orders"] += PurchaseStore(path).count_orders()
        return Statistics(
            users=len(users), new_users=sum(u.created_at > month_ago for u in users), active=self.store.active_users(),
            disabled=sum(u.disabled for u in users), admins=sum(u.role == "admin" for u in users), **totals,
        )
