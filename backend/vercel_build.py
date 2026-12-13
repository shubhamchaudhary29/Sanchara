"""Vercel build step: bring the database schema up to date and fill an empty database with demo data.

Runs once per deploy (see [tool.vercel.scripts] in pyproject.toml), never on a request.
"""

import os
import subprocess
import sys


def main() -> None:
    if not (os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL")):
        print("No DATABASE_URL set: skipping migrations and demo data.")
        return
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True)
    # Does nothing once events exist, so it's safe on every deploy.
    subprocess.run([sys.executable, "-m", "app.seed_demo"], check=True)


if __name__ == "__main__":
    main()
