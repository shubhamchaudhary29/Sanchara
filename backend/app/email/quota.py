"""How many emails went out today, across everyone."""

from datetime import date

from sqlalchemy import text
from sqlalchemy.orm import Session


class EmailQuotaRepository:
    def __init__(self, db: Session) -> None:
        self._db = db

    def reserve(self, day: date, *, cap: int) -> bool:
        """Count one more send for `day` if that stays within `cap`.

        One statement, so parallel senders can't both take the last slot.
        """
        row = self._db.execute(
            text(
                "INSERT INTO email_sends (day, sent) VALUES (:day, 1) "
                "ON CONFLICT (day) DO UPDATE SET sent = email_sends.sent + 1 "
                "WHERE email_sends.sent < :cap "
                "RETURNING sent"
            ),
            {"day": day, "cap": cap},
        ).first()
        return row is not None and row.sent <= cap
