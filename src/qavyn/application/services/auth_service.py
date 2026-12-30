"""Registration, login, logout and password recovery.

Every refusal is an AuthError whose code the interface translates (auth_error_<code>).
"""

import hashlib
import logging
import secrets
import threading
import time
import uuid

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from qavyn.config.translations import t
from qavyn.domain.entities.user import User
from qavyn.domain.policies.account_policy import MAX_PASSWORD, clean_email, clean_name, password_problem
from qavyn.infrastructure.external.email.mailer import EmailError, Mailer
from qavyn.infrastructure.persistence.repositories.account_store import AccountStore

logger = logging.getLogger("qavyn.accounts")

SESSION_SECONDS, REMEMBERED_SECONDS = 12 * 3600, 30 * 86400
TICKET_SECONDS = 60
CODE_MINUTES, CODE_TRIES = 15, 5
WINDOW, LOGIN_LIMIT, CODE_LIMIT = 15 * 60, 5, 3

_hasher = PasswordHasher()
# Checked when the address is unknown, so that the answer takes the same time.
_NOBODY = _hasher.hash(secrets.token_urlsafe(16))


class AuthError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _matches(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


class AuthService:
    def __init__(self, store: AccountStore | None = None, mailer: Mailer | None = None):
        self.store = store or AccountStore()
        self.mailer = mailer or Mailer()

    @property
    def email_enabled(self) -> bool:
        return self.mailer.configured()

    @property
    def registration_open(self) -> bool:
        return self.store.setting("registration_open", "1") == "1"

    # ── Registration ────────────────────────────────────────────────────

    def register(self, name: str, email: str, password: str, confirmation: str, accepted_terms: bool) -> User:
        """Create an account. Its role is always "user": only an administrator or the server's owner changes it."""
        if not self.registration_open:
            raise AuthError("closed")
        clean = clean_name(name)
        if not clean:
            raise AuthError("name")
        address = self._address(email)
        self._check_new_password(password, confirmation, address)
        if not accepted_terms:
            raise AuthError("terms")
        user = User(id=uuid.uuid4().hex, email=address, name=clean, created_at=time.time())
        if not self.store.add_user(user, _hasher.hash(password)):
            raise AuthError("duplicate")
        logger.info("Account created: %s", user.id[:8])
        return user

    # ── Login sessions ──────────────────────────────────────────────────

    def login(self, email: str, password: str, remember: bool = False) -> tuple[str, str]:
        """Open a session. Returns its identifier, for the server only, and a ticket worth one cookie."""
        address = clean_email(email)
        if not address or not password or len(password) > MAX_PASSWORD:
            raise AuthError("credentials")
        if not self.store.take_attempt("login", address, LOGIN_LIMIT, WINDOW):
            raise AuthError("too_many")
        user = self.store.user_by_email(address)
        known = user and self.store.password_hash(user.id)
        if not _matches(known or _NOBODY, password) or not user or not known:
            raise AuthError("credentials")
        self.store.forget_attempts("login", address)
        if user.disabled:
            raise AuthError("disabled")
        if self.email_enabled and not user.verified:
            raise AuthError("unverified")
        if _hasher.check_needs_rehash(known):
            self.store.set_password_hash(user.id, _hasher.hash(password))
        session, ticket = uuid.uuid4().hex, secrets.token_urlsafe(32)
        now = time.time()
        self.store.add_session(
            session, user.id, remember, now + (REMEMBERED_SECONDS if remember else SESSION_SECONDS),
            _digest(ticket), now + TICKET_SECONDS,
        )
        logger.info("Login: %s", user.id[:8])
        return session, ticket

    def user_of(self, session_id: str | None) -> User | None:
        """The person behind a session, read again each time: a changed role or a closed account counts at once."""
        return self.store.user_of_session(session_id) if session_id else None

    def redeem(self, ticket: str) -> tuple[str, int | None] | None:
        """Exchange a ticket for the cookie token and its lifetime (None: until the browser closes)."""
        token = secrets.token_urlsafe(32)
        used = self.store.use_ticket(_digest(ticket), _digest(token))
        if not used:
            return None
        remember, expires_at = used
        return token, int(expires_at - time.time()) if remember else None

    def restore(self, token: str) -> str | None:
        """Session of a cookie, if it is still open."""
        return self.store.session_of_token(_digest(token))

    def logout(self, session_id: str) -> None:
        self.store.end_session(session_id)

    # ── Codes sent by email ─────────────────────────────────────────────

    def send_verification(self, email: str, lang: str) -> None:
        self._send_code(email, "verify", lang)

    def verify_email(self, email: str, code: str) -> None:
        self.store.set_verified(self._check_code(email, "verify", code).id)

    def send_recovery(self, email: str, lang: str) -> None:
        """Says nothing about whether the account exists, not even through the time it takes."""
        self._send_code(email, "reset", lang)

    def reset_password(self, email: str, code: str, password: str, confirmation: str) -> None:
        self._check_new_password(password, confirmation, self._address(email))
        user = self._check_code(email, "reset", code)
        self._change_password(user, password)
        self.store.set_verified(user.id)  # the code reached this address

    def new_code(self, user: User, purpose: str) -> str:
        code = f"{secrets.randbelow(10**8):08d}"
        self.store.save_code(user.id, purpose, _hasher.hash(code), time.time() + CODE_MINUTES * 60)
        return code

    def _send_code(self, email: str, purpose: str, lang: str) -> None:
        address = self._address(email)
        if not self.email_enabled:
            raise AuthError("no_email")
        if not self.store.take_attempt(f"send_{purpose}", address, CODE_LIMIT, WINDOW):
            raise AuthError("too_many")
        # In the background: the page must not wait longer when the address is known.
        threading.Thread(target=self._deliver, args=(address, purpose, lang), daemon=True).start()

    def _deliver(self, address: str, purpose: str, lang: str) -> None:
        user = self.store.user_by_email(address)
        if not user or user.disabled or (purpose == "verify" and user.verified):
            return
        try:
            self.mailer.send(
                address, t(f"mail_{purpose}_subject", lang),
                t(f"mail_{purpose}_body", lang, name=user.first_name, code=self.new_code(user, purpose), minutes=CODE_MINUTES),
            )
        except EmailError:
            pass  # already logged by the mailer

    def _check_code(self, email: str, purpose: str, code: str) -> User:
        address = self._address(email)
        user = self.store.user_by_email(address)
        expected = user and not user.disabled and self.store.try_code(user.id, purpose, CODE_TRIES)
        typed = "".join(code.split())[:20]
        if not _matches(expected or _NOBODY, typed) or not user or not expected \
                or not self.store.use_code(user.id, purpose, expected):
            raise AuthError("code")
        return user

    # ── Profile ─────────────────────────────────────────────────────────

    def rename(self, session_id: str, name: str) -> None:
        user, clean = self._signed_in(session_id), clean_name(name)
        if not clean:
            raise AuthError("name")
        self.store.set_name(user.id, clean)

    def change_password(self, session_id: str, current: str, password: str, confirmation: str) -> None:
        user = self._signed_in(session_id)
        self._check_new_password(password, confirmation, user.email)
        if not self.store.take_attempt("change", user.id, LOGIN_LIMIT, WINDOW):
            raise AuthError("too_many")
        if not _matches(self.store.password_hash(user.id) or _NOBODY, current[:MAX_PASSWORD]):
            raise AuthError("current_password")
        self.store.forget_attempts("change", user.id)
        self._change_password(user, password, keep=session_id)

    # ── Shared checks ───────────────────────────────────────────────────

    def _signed_in(self, session_id: str) -> User:
        user = self.user_of(session_id)
        if not user:
            raise AuthError("signed_out")
        return user

    def _change_password(self, user: User, password: str, keep: str = "") -> None:
        self.store.set_password_hash(user.id, _hasher.hash(password))
        self.store.end_sessions(user.id, keep)
        self.store.forget_attempts("login", user.email)
        logger.info("Password changed: %s", user.id[:8])

    @staticmethod
    def _address(email: str) -> str:
        address = clean_email(email)
        if not address:
            raise AuthError("email")
        return address

    @staticmethod
    def _check_new_password(password: str, confirmation: str, email: str) -> None:
        problem = password_problem(password, email)
        if problem:
            raise AuthError(problem)
        if password != confirmation:
            raise AuthError("mismatch")
