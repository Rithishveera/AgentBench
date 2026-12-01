"""Mark seeded demo rows without mixing them with production data."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_demo_data"
down_revision: str | None = "0003_fault_injection"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    for table in ("agent", "benchmark", "run", "step", "fault_event"):
        op.add_column(
            table,
            sa.Column(
                "is_demo",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("false"),
            ),
        )


def downgrade() -> None:
    for table in ("fault_event", "step", "run", "benchmark", "agent"):
        op.drop_column(table, "is_demo")
