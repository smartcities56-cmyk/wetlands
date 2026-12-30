"""Resets an administrator's password to INITIAL_ADMIN_PASSWORD.

For a lost admin password. INITIAL_ADMIN_PASSWORD only creates the first
account while there are no users; once an account exists, changing it in the
environment does nothing. Run against the deployment's database:

    python -m app.tools.reset_admin_password            # INITIAL_ADMIN_USERNAME
    python -m app.tools.reset_admin_password --username someone

The account is unlocked, other sessions are signed out, and the password must
be changed at the next sign-in (as for the first one). The account is
created as a super administrator if it does not exist.
"""

from __future__ import annotations

import argparse
import sys

from sqlalchemy import select

from app.core.config import settings
from app.core.security import Role, hash_password
from app.db.session import SessionLocal
from app.models.user import User


def reset_admin_password(username: str, password: str) -> str:
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.username == username))
        if user is None:
            user = User(username=username, role=Role.SUPER_ADMIN, hashed_password="")
            db.add(user)
            action = "created"
        else:
            action = "reset"
        user.hashed_password = hash_password(password)
        user.must_change_password = True
        user.is_active = True
        user.failed_login_attempts = 0
        user.locked_until = None
        user.token_version = (user.token_version or 0) + 1
        db.commit()
    return action


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--username", default=settings.INITIAL_ADMIN_USERNAME)
    args = parser.parse_args(argv)
    if not args.username or not settings.INITIAL_ADMIN_PASSWORD:
        print("Set INITIAL_ADMIN_USERNAME and INITIAL_ADMIN_PASSWORD first.", file=sys.stderr)
        return 1
    action = reset_admin_password(args.username, settings.INITIAL_ADMIN_PASSWORD)
    print(
        f"Administrator {args.username!r} {action}: sign in with INITIAL_ADMIN_PASSWORD, "
        "then choose a new password."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
