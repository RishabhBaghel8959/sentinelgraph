"""Add fraud investigation cases and append-only case notes."""

from alembic import op
from sentinelgraph.models import cases as case_models
from sentinelgraph.models import records as record_models
from sentinelgraph.models.user import Base

revision = "20270102_001"
down_revision = "20270101_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Keep legacy user/transaction tables intact and create only missing case tables.
    _ = (record_models, case_models)
    Base.metadata.create_all(bind=op.get_bind(), checkfirst=True)


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.tables["case_notes"].drop(bind=bind, checkfirst=True)
    Base.metadata.tables["investigation_cases"].drop(bind=bind, checkfirst=True)
