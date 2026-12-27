from alembic import op

revision = "005"
down_revision = "004"


def upgrade() -> None:
    op.execute("""CREATE TABLE eval_runs(
        workspace_id uuid NOT NULL REFERENCES workspaces,
        id uuid NOT NULL,
        creator_id uuid NOT NULL REFERENCES users,
        created_at timestamptz NOT NULL DEFAULT now(),
        finished_at timestamptz,
        config jsonb NOT NULL,
        summary jsonb,
        PRIMARY KEY(workspace_id,id))""")
    op.execute("""CREATE INDEX eval_workspace_recent ON eval_runs(workspace_id,created_at DESC)""")
    op.execute("""CREATE TABLE eval_results(
        workspace_id uuid NOT NULL,
        run_id uuid NOT NULL,
        case_id text NOT NULL,
        strategy text NOT NULL,
        result jsonb NOT NULL,
        PRIMARY KEY(workspace_id,run_id,case_id,strategy),
        FOREIGN KEY(workspace_id,run_id) REFERENCES eval_runs(workspace_id,id))""")


def downgrade() -> None:
    op.drop_table("eval_results")
    op.drop_table("eval_runs")
