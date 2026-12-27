from alembic import op

revision = "001"
down_revision = None


def upgrade() -> None:
    op.execute("""CREATE TABLE users(
        id uuid PRIMARY KEY, email text UNIQUE NOT NULL, digest text NOT NULL)""")
    op.execute("CREATE TABLE workspaces(id uuid PRIMARY KEY)")
    op.execute("""CREATE TABLE memberships(
        user_id uuid PRIMARY KEY REFERENCES users,
        workspace_id uuid NOT NULL REFERENCES workspaces,
        role text NOT NULL CHECK(role IN ('owner','viewer')))""")
    op.execute("""CREATE TABLE knowledge_bases(
        workspace_id uuid NOT NULL REFERENCES workspaces, id uuid NOT NULL,
        name varchar(120) NOT NULL, PRIMARY KEY(workspace_id,id))""")


def downgrade() -> None:
    for table in ("knowledge_bases", "memberships", "workspaces", "users"):
        op.drop_table(table)
