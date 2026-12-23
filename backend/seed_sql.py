"""Generate a SQL file that adds an admin user, for import via phpMyAdmin.

Usage:
    python seed_sql.py [output_file]     (default: admin_seed.sql)

Prompts for a username and password, hashes the password with bcrypt, and
writes an INSERT statement for the `admins` table. If the username already
exists, the statement updates that admin's password instead.

The output file contains a password hash, so don't commit it. Delete it
after importing.
"""

import sys
from getpass import getpass

import bcrypt


def sql_quote(value: str) -> str:
    """Return value as a MariaDB single-quoted string literal."""
    escaped = value.replace("\\", "\\\\").replace("'", "''")
    return f"'{escaped}'"


def prompt_credentials() -> tuple[str, str]:
    username = input("Admin username: ").strip()
    if not username:
        sys.exit("Username cannot be empty.")
    if len(username) > 255:
        sys.exit("Username must be 255 characters or fewer.")

    password = getpass("Admin password: ")
    if not password:
        sys.exit("Password cannot be empty.")
    if len(password.encode("utf-8")) > 72:
        sys.exit("Password must be 72 bytes or fewer (bcrypt limit).")
    if getpass("Confirm password: ") != password:
        sys.exit("Passwords do not match.")

    return username, password


def build_sql(username: str, password: str) -> str:
    password_hash = bcrypt.hashpw(
        password.encode("utf-8"), bcrypt.gensalt()
    ).decode("utf-8")
    return (
        "INSERT INTO admins (username, password_hash)\n"
        f"VALUES ({sql_quote(username)}, {sql_quote(password_hash)})\n"
        "ON DUPLICATE KEY UPDATE password_hash = VALUES(password_hash);\n"
    )


def main() -> None:
    output_path = sys.argv[1] if len(sys.argv) > 1 else "admin_seed.sql"
    username, password = prompt_credentials()

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(build_sql(username, password))

    print(f"Wrote SQL for admin '{username}' to {output_path}.")
    print("Import it in phpMyAdmin (SQL tab or Import), then delete the file.")


if __name__ == "__main__":
    main()
