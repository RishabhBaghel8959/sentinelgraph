"""\${message}

Revision ID: \${up_revision}
Revises: \${down_revision | comma,n}
Create Date: \${create_date}

\${imports}

def upgrade() -> None:
    \${upgrades or "pass"}


def downgrade() -> None:
    \${downgrades or "pass"}
