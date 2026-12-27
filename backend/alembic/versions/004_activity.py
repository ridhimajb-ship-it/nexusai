from alembic import op

revision = "004"
down_revision = "003"


def upgrade() -> None:
    # Existing turns have no reliable timestamp.
    op.execute("ALTER TABLE turns ADD COLUMN created_at timestamptz")
    op.execute("ALTER TABLE turns ALTER COLUMN created_at SET DEFAULT now()")


def downgrade() -> None:
    op.execute("ALTER TABLE turns DROP COLUMN created_at")
