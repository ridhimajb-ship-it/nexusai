from alembic import op

revision = "003"
down_revision = "002"


def upgrade() -> None:
    op.execute("""CREATE TABLE conversations(
        workspace_id uuid NOT NULL, base_id uuid NOT NULL, user_id uuid NOT NULL REFERENCES users,
        id uuid NOT NULL, PRIMARY KEY(workspace_id,id),
        FOREIGN KEY(workspace_id,base_id) REFERENCES knowledge_bases(workspace_id,id))""")
    op.execute("""CREATE TABLE turns(
        workspace_id uuid NOT NULL, conversation_id uuid NOT NULL,
        seq bigint GENERATED ALWAYS AS IDENTITY, question text NOT NULL,
        standalone text NOT NULL, response jsonb NOT NULL,
        PRIMARY KEY(workspace_id,conversation_id,seq),
        FOREIGN KEY(workspace_id,conversation_id) REFERENCES conversations(workspace_id,id))""")


def downgrade() -> None:
    op.drop_table("turns")
    op.drop_table("conversations")
