"""Accounts: registration, login sessions, recovery, roles and separation of people's data."""

import re
import runpy
import sqlite3
from pathlib import Path

import pytest

from qavyn.application.services import auth_service
from qavyn.application.services.auth_service import AuthError, AuthService
from qavyn.application.use_cases.manage_users import UserAdministration
from qavyn.domain.policies.account_policy import clean_email, clean_name, password_problem, password_strength
from qavyn.infrastructure.persistence.repositories.memory_store import MemoryStore
from qavyn.infrastructure.persistence.sqlite.database import accounts_path, user_database_path
from qavyn.security.access_control import AccessDenied

PASSWORD = "Correct-horse-9"


class Outbox:
    """A mail server that keeps what it is given."""

    def __init__(self, on: bool = True):
        self.on, self.sent = on, []

    def configured(self) -> bool:
        return self.on

    def send(self, to, subject, body):
        self.sent.append((to, subject, body))

    def code(self) -> str:
        return re.search(r"\b\d{8}\b", self.sent[-1][2]).group()


@pytest.fixture(autouse=True)
def immediate_emails(monkeypatch):
    class Now:
        def __init__(self, target, args, daemon):
            self.start = lambda: target(*args)

    monkeypatch.setattr(auth_service.threading, "Thread", Now)


def service(email: bool = False) -> AuthService:
    return AuthService(mailer=Outbox(email))


def join(auth: AuthService, name: str = "ada", role: str = "user"):
    user = auth.register(name.title(), f"{name}@example.com", PASSWORD, PASSWORD, True)
    auth.store.set_role(user.id, role)
    return user


def refused(call, *args) -> str:
    with pytest.raises(AuthError) as error:
        call(*args)
    return error.value.code


# ── Registration ────────────────────────────────────────────────────────

def test_registration_and_login():
    auth = service()
    user = auth.register("  Ada   Lovelace ", " Ada@Example.com ", PASSWORD, PASSWORD, True)
    assert (user.email, user.name, user.role, user.initials) == ("ada@example.com", "Ada Lovelace", "user", "AL")
    session, _ = auth.login("ADA@example.com", PASSWORD)
    assert auth.user_of(session).id == user.id


@pytest.mark.parametrize("changes, code", [
    ({"name": " "}, "name"), ({"email": "nobody"}, "email"), ({"password": "short"}, "password_short"),
    ({"confirmation": "other"}, "mismatch"), ({"accepted_terms": False}, "terms"),
])
def test_registration_refuses_wrong_input(changes, code):
    form = {"name": "Ada", "email": "ada@example.com", "password": PASSWORD, "confirmation": PASSWORD, "accepted_terms": True}
    auth = service()
    with pytest.raises(AuthError) as error:
        auth.register(**{**form, **changes})
    assert error.value.code == code and auth.store.users() == []


def test_one_account_per_address():
    auth = service()
    join(auth)
    assert refused(auth.register, "Other", "ADA@example.com", PASSWORD, PASSWORD, True) == "duplicate"


def test_no_secret_is_stored_in_clear():
    auth = service(email=True)
    user = join(auth)
    auth.store.set_verified(user.id)
    session, ticket = auth.login(user.email, PASSWORD)
    token, _ = auth.redeem(ticket)
    code = auth.new_code(user, "reset")
    with sqlite3.connect(accounts_path()) as db:
        dump = "\n".join(db.iterdump())
    db.close()
    assert user.email in dump and not any(secret in dump for secret in (PASSWORD, ticket, token, code))


def test_rules_for_names_addresses_and_passwords():
    assert clean_email("a@b") is None and clean_email("a@b.co\nBcc: x@y.z") is None and clean_email("a b@c.de") is None
    assert clean_name("A\x00da") is None and clean_name("Zoë") == "Zoë" and clean_name("علي حسن")
    assert password_problem("1234567890") == "password_common" == password_problem("Password123")
    assert password_problem("adalovelace99", "adalovelace@x.org") == "password_email"
    assert password_problem("x" * 200) == "password_long"
    assert password_strength("short") == 0 < password_strength("plainwordsx") < password_strength("Longer plain words 42")


# ── Login sessions ──────────────────────────────────────────────────────

def test_wrong_login_does_not_say_what_was_wrong():
    auth = service()
    join(auth)
    assert refused(auth.login, "ada@example.com", "wrong") == "credentials" == refused(auth.login, "eve@example.com", PASSWORD)


def test_guessing_is_limited_per_account():
    auth = service()
    join(auth), join(auth, "bob")
    assert [refused(auth.login, "ada@example.com", f"guess{i}") for i in range(6)] == ["credentials"] * 5 + ["too_many"]
    assert refused(auth.login, "ada@example.com", PASSWORD) == "too_many"
    assert auth.login("bob@example.com", PASSWORD)


def test_logout_ends_the_session_and_its_cookie():
    auth = service()
    join(auth)
    session, ticket = auth.login("ada@example.com", PASSWORD, True)
    token, lifetime = auth.redeem(ticket)
    assert auth.restore(token) == session and lifetime > 29 * 86400
    auth.logout(session)
    assert auth.user_of(session) is None and auth.restore(token) is None


def test_ticket_works_once_and_not_for_long(monkeypatch):
    auth = service()
    join(auth)
    _, ticket = auth.login("ada@example.com", PASSWORD)
    assert auth.redeem(ticket)[1] is None and auth.redeem(ticket) is None and auth.redeem("made up") is None
    _, late = auth.login("ada@example.com", PASSWORD)
    now = auth_service.time.time()
    monkeypatch.setattr(auth_service.time, "time", lambda: now + 61)
    assert auth.redeem(late) is None


def test_sessions_expire(monkeypatch):
    auth = service()
    join(auth)
    session, _ = auth.login("ada@example.com", PASSWORD)
    now = auth_service.time.time()
    monkeypatch.setattr(auth_service.time, "time", lambda: now + auth_service.SESSION_SECONDS + 1)
    assert auth.user_of(session) is None


# ── Codes ───────────────────────────────────────────────────────────────

def test_address_is_verified_before_the_first_login():
    auth = service(email=True)
    join(auth)
    assert refused(auth.login, "ada@example.com", PASSWORD) == "unverified"
    auth.send_verification("ada@example.com", "en")
    auth.verify_email("ada@example.com", auth.mailer.code())
    assert auth.login("ada@example.com", PASSWORD)


def test_recovery_changes_the_password_and_closes_open_sessions():
    auth = service()
    join(auth)
    session, _ = auth.login("ada@example.com", PASSWORD)
    auth.mailer.on = True
    auth.send_recovery("ada@example.com", "en")
    code, new = auth.mailer.code(), "Another-secret-7"
    auth.reset_password("ada@example.com", f"{code[:4]} {code[4:]}", new, new)
    assert auth.user_of(session) is None and refused(auth.login, "ada@example.com", PASSWORD) == "credentials"
    assert auth.login("ada@example.com", new)
    assert refused(auth.reset_password, "ada@example.com", code, new, new) == "code"  # used


def test_recovery_reveals_nothing_and_is_limited():
    auth = service(email=True)
    join(auth)
    for address in ("ada@example.com", "eve@example.com"):
        assert [auth.send_recovery(address, "en") for _ in range(3)] == [None] * 3
        assert refused(auth.send_recovery, address, "en") == "too_many"
        assert refused(auth.reset_password, address, "00000000", PASSWORD, PASSWORD) == "code"
    assert {to for to, *_ in auth.mailer.sent} == {"ada@example.com"}
    assert refused(service().send_recovery, "ada@example.com", "en") == "no_email"


def test_a_code_cannot_be_guessed_nor_used_for_something_else():
    auth = service()
    user = join(auth)
    code = auth.new_code(user, "reset")
    assert refused(auth.verify_email, user.email, code) == "code"
    for _ in range(5):
        assert refused(auth.reset_password, user.email, "wrong", PASSWORD, PASSWORD) == "code"
    assert refused(auth.reset_password, user.email, code, PASSWORD, PASSWORD) == "code"


def test_changing_the_password_needs_the_current_one_and_keeps_only_this_session():
    auth, new = service(), "Another-secret-7"
    join(auth)
    here, elsewhere = (auth.login("ada@example.com", PASSWORD)[0] for _ in range(2))
    assert refused(auth.change_password, here, "wrong", new, new) == "current_password"
    auth.change_password(here, PASSWORD, new, new)
    assert auth.user_of(here) and auth.user_of(elsewhere) is None


# ── Roles ───────────────────────────────────────────────────────────────

def test_a_user_can_do_nothing_of_the_administration():
    auth = service()
    ada, bob = join(auth), join(auth, "bob")
    for session in (auth.login(ada.email, PASSWORD)[0], None, "made up"):
        admin = UserAdministration(auth, session)
        for action in (admin.users, admin.statistics, lambda: admin.set_role(ada.id, "admin"),
                       lambda: admin.set_disabled(bob.id, True), lambda: admin.set_registration(False)):
            with pytest.raises(AccessDenied):
                action()
    assert {u.role for u in auth.store.users()} == {"user"} and auth.registration_open


def test_administrator_manages_others_but_not_themselves():
    auth = service()
    boss, bob = join(auth, "boss", "admin"), join(auth, "bob")
    session, bobs = auth.login(boss.email, PASSWORD)[0], auth.login(bob.email, PASSWORD)[0]
    admin = UserAdministration(auth, session)
    assert refused(admin.set_role, boss.id, "user") == "own_account" == refused(admin.set_disabled, boss.id, True)
    admin.set_disabled(bob.id, True)
    assert auth.user_of(bobs) is None and refused(auth.login, bob.email, PASSWORD) == "disabled"
    admin.set_disabled(bob.id, False)
    admin.set_role(bob.id, "admin")
    assert auth.store.user(bob.id).role == "admin"
    admin.set_registration(False)
    assert refused(auth.register, "Eve", "eve@example.com", PASSWORD, PASSWORD, True) == "closed"


def test_losing_the_role_counts_at_once_and_one_administrator_always_remains():
    auth = service()
    boss, other = join(auth, "boss", "admin"), join(auth, "other", "admin")
    admin = UserAdministration(auth, auth.login(boss.email, PASSWORD)[0])
    assert auth.store.set_role(boss.id, "user")
    with pytest.raises(AccessDenied):
        admin.users()
    assert not auth.store.set_role(other.id, "user") and not auth.store.set_disabled(other.id, True)


def test_statistics_are_totals():
    auth = service()
    boss, bob = join(auth, "boss", "admin"), join(auth, "bob")
    MemoryStore(user_database_path(bob.id)).add_search("something private", {})
    admin = UserAdministration(auth, auth.login(boss.email, PASSWORD)[0])
    stats = admin.statistics()
    assert (stats.users, stats.admins, stats.active, stats.searches) == (2, 1, 1, 1)
    assert "private" not in stats.model_dump_json()


# ── Data ────────────────────────────────────────────────────────────────

def test_each_person_has_their_own_database():
    auth = service()
    ada, bob = join(auth), join(auth, "bob")
    a, b = (MemoryStore(user_database_path(u.id)) for u in (ada, bob))
    a.set_preferences({"country": "DE"})
    a.add_comparison([{"offer_id": "x"}, {"offer_id": "y"}])
    assert a.path != b.path and b.preferences() == {} and b.comparisons() == []
    for forged in ("../accounts", "", ada.id.upper() + "x", f"{ada.id}/../{bob.id}"):
        with pytest.raises(ValueError):
            user_database_path(forged)


def test_saved_comparisons_are_replaced_removed_and_erased():
    store = MemoryStore()
    x, y, z = ({"offer_id": i} for i in "xyz")
    store.add_comparison([x, y])
    store.add_comparison([y, x])
    store.add_comparison([y, z])
    assert len(store.comparisons()) == 2 == store.counts()["comparisons"]
    store.remove_comparison(store.comparisons()[0]["id"])
    assert [p["offer_id"] for p in store.comparisons()[0]["products"]] == ["y", "x"]
    store.clear_all()
    assert store.comparisons() == []




def test_older_data_is_copied_once_into_an_account():
    script = runpy.run_path(str(Path(__file__).resolve().parents[2] / "scripts/accounts.py"))
    user = join(service())
    assert "Nothing" in script["import_data"](user.id)
    MemoryStore().add_favorite({"offer_id": "x", "total_price": 10.0})
    MemoryStore(user_database_path(user.id))  # an empty space, as after a first login
    assert "Copied" in script["import_data"](user.id)
    mine = MemoryStore(user_database_path(user.id))
    assert mine.favorite_ids() == {"x"} == MemoryStore().favorite_ids()
    mine.add_favorite({"offer_id": "y", "total_price": 10.0})
    assert "already" in script["import_data"](user.id) and len(mine.favorite_ids()) == 2
