"""Account administration for the owner of the server: no login, but access to its files is needed.

python scripts/accounts.py make-admin EMAIL    the first administrator can only be named here
python scripts/accounts.py reset-code EMAIL    a recovery code, when no email server is configured
python scripts/accounts.py import-data EMAIL   copy the data saved before accounts existed into an account
"""

import argparse
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from qavyn.application.services.auth_service import CODE_MINUTES, AuthService  # noqa: E402
from qavyn.infrastructure.persistence.repositories.memory_store import MemoryStore  # noqa: E402
from qavyn.infrastructure.persistence.repositories.purchase_store import PurchaseStore  # noqa: E402
from qavyn.infrastructure.persistence.sqlite.database import database_path, user_database_path  # noqa: E402


def import_data(user_id: str) -> str:
    source, target = database_path(), user_database_path(user_id)
    if not source.exists():
        return f"Nothing to import: {source} does not exist."
    if target.exists():
        purchases = PurchaseStore(target)
        if any(MemoryStore(target).counts().values()) or purchases.count_orders() or purchases.cart():
            return "This account already has data: nothing was changed."
    target.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(source)) as old, closing(sqlite3.connect(target)) as new:
        old.backup(new)
    return f"Copied. The original file is untouched: {source}"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=("make-admin", "reset-code", "import-data"))
    parser.add_argument("email")
    args = parser.parse_args()
    auth = AuthService()
    user = auth.store.user_by_email(args.email.strip().lower())
    if not user:
        sys.exit("No account has this address. Create it in the application first.")
    if args.action == "make-admin":
        auth.store.set_role(user.id, "admin")
        print(f"{user.name} is now an administrator.")
    elif args.action == "reset-code":
        print(f"Code, valid {CODE_MINUTES} minutes: {auth.new_code(user, 'reset')}")
    else:
        print(import_data(user.id))


if __name__ == "__main__":
    main()
