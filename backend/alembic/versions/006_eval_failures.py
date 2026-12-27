from alembic import op

revision = "006"
down_revision = "005"


def upgrade() -> None:
    op.execute("""CREATE TABLE eval_failures(
        workspace_id uuid NOT NULL, run_id uuid NOT NULL,
        attempt bigint GENERATED ALWAYS AS IDENTITY,
        case_id text, strategy text, error_type text NOT NULL,
        failed_at timestamptz NOT NULL DEFAULT now(),
        PRIMARY KEY(workspace_id,run_id,attempt),
        FOREIGN KEY(workspace_id,run_id) REFERENCES eval_runs(workspace_id,id))""")


def downgrade() -> None:
    op.drop_table("eval_failures")
