"""Create the initial users, transaction, assessment, and audit tables.

This revision deliberately names its tables explicitly. Newer tables must be
created by later revisions even though the Alembic environment imports the
complete current SQLAlchemy metadata for autogeneration.
"""

from alembic import op
from sentinelgraph.models import records as record_models
from sentinelgraph.models.user import Base

revision = "20270101_001"
down_revision = None
branch_labels = None
depends_on = None

_INITIAL_TABLES = (
    "users",
    "transaction_records",
    "risk_assessments",
    "audit_events",
)


def upgrade() -> None:
    _ = record_models
    bind = op.get_bind()
    for table_name in _INITIAL_TABLES:
        Base.metadata.tables[table_name].create(bind=bind, checkfirst=True)


def downgrade() -> None:
    bind = op.get_bind()
    for table_name in reversed(_INITIAL_TABLES[1:]):
        Base.metadata.tables[table_name].drop(bind=bind, checkfirst=True)
