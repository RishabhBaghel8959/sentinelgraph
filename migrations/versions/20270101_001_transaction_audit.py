"""Create persistent transaction and audit tables.

The users table predates Alembic in SentinelGraph. Calling metadata.create_all
with checkfirst preserves existing user records and creates only missing tables
on both upgraded local installations and fresh databases.
"""

from alembic import op

from sentinelgraph.models import records as record_models
from sentinelgraph.models.user import Base

revision = "20270101_001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    _ = record_models
    Base.metadata.create_all(bind=op.get_bind(), checkfirst=True)


def downgrade() -> None:
    bind = op.get_bind()
    # Preserve users: that table was created by the earlier authentication release.
    Base.metadata.tables["audit_events"].drop(bind=bind, checkfirst=True)
    Base.metadata.tables["risk_assessments"].drop(bind=bind, checkfirst=True)
    Base.metadata.tables["transaction_records"].drop(bind=bind, checkfirst=True)
