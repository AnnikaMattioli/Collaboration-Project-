"""Idempotent outlet metadata seed. This command never fetches news or seeds ratings."""

import json
from datetime import datetime
from pathlib import Path

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.db import get_engine
from app.models import Outlet

DATA_FILE = Path(__file__).resolve().parents[1] / "data" / "outlets.json"


def seed_outlets(session: Session) -> int:
    records = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    for record in records:
        values = {**record, "verified_at": datetime.fromisoformat(record["verified_at"])}
        statement = insert(Outlet).values(**values)
        # Metadata refreshes must never silently change an operator's activation or clearance.
        refreshed = {
            key: getattr(statement.excluded, key)
            for key in values
            if key not in {"slug", "is_active", "access_status"}
        }
        session.execute(
            statement.on_conflict_do_update(index_elements=[Outlet.slug], set_=refreshed)
        )
    return len(records)


def main() -> None:
    with Session(get_engine()) as session, session.begin():
        count = seed_outlets(session)
    print(f"Seeded/refreshed {count} outlet metadata records; no articles or ratings created.")


if __name__ == "__main__":
    main()
