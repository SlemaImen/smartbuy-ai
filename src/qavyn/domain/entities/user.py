"""A person with an account. The password hash never leaves the account store."""

from typing import Literal

from pydantic import BaseModel

Role = Literal["user", "admin"]
ROLES: tuple[Role, ...] = Role.__args__


class User(BaseModel, frozen=True):
    id: str
    email: str
    name: str
    role: Role = "user"
    verified: bool = False
    disabled: bool = False
    created_at: float

    @property
    def first_name(self) -> str:
        return self.name.split()[0]

    @property
    def initials(self) -> str:
        words = self.name.split()
        return (words[0][0] + (words[-1][0] if len(words) > 1 else "")).upper()
