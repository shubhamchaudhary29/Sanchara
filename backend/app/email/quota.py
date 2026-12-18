"""How many emails went out today, across everyone."""

from datetime import date

from sqlalchemy import text
from sqlalchemy.orm import Session


class EmailQuotaRepository:
    def __init__(self, db: Session) -> None:
        self._db = db

    def reserve(self, day: date, *, cap: int, kind: str = "all") -> bool:
        """Count one more send for `day` if that stays within `cap`.

        One statement, so parallel senders can't both take the last slot.
        """
        row = self._db.execute(
            text(
                "INSERT INTO email_sends (day, kind, sent) VALUES (:day, :kind, 1) "
                "ON CONFLICT (day, kind) DO UPDATE SET sent = email_sends.sent + 1 "
                "WHERE email_sends.sent < :cap "
                "RETURNING sent"
            ),
            {"day": day, "cap": cap, "kind": kind},
        ).first()
        return row is not None and row.sent <= cap
