"""zrodlo odsluchu

Revision ID: a39ff08e96db
Revises: 37045babc694
Create Date: 2026-12-02 21:46:01.450262

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a39ff08e96db"
down_revision: str | Sequence[str] | None = "37045babc694"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    # Stała wartość domyślna: Postgres nie przepisuje istniejących wierszy, więc na dużej
    # tabeli to chwila. Wszystko, co już jest w bazie, przyszło z Last.fm
    op.add_column(
        "scrobble",
        sa.Column("source", sa.String(length=16), server_default="lastfm", nullable=False),
    )
    op.create_check_constraint(
        op.f("ck_scrobble_source"), "scrobble", "source IN ('lastfm', 'spotify')"
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(op.f("ck_scrobble_source"), "scrobble", type_="check")
    op.drop_column("scrobble", "source")
