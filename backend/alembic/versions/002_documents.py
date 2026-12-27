from alembic import op

revision = "002"
down_revision = "001"


def upgrade() -> None:
    op.execute("""CREATE TABLE documents(
        workspace_id uuid NOT NULL, base_id uuid NOT NULL, id uuid NOT NULL,
        filename text NOT NULL, sha256 text NOT NULL, source bytea NOT NULL,
        pages integer NOT NULL, status text NOT NULL
            CHECK (status IN ('processing','ready','failed')),
        created_at timestamptz NOT NULL DEFAULT now(),
        PRIMARY KEY(workspace_id,id), UNIQUE(workspace_id,base_id,sha256),
        FOREIGN KEY(workspace_id,base_id) REFERENCES knowledge_bases(workspace_id,id))""")
    op.execute("""CREATE TABLE chunks(
        workspace_id uuid NOT NULL, document_id uuid NOT NULL, id uuid NOT NULL,
        ordinal integer NOT NULL, page integer NOT NULL, content text NOT NULL,
        PRIMARY KEY(workspace_id,id), UNIQUE(workspace_id,document_id,ordinal),
        FOREIGN KEY(workspace_id,document_id) REFERENCES documents(workspace_id,id)
        ON DELETE CASCADE)""")


def downgrade() -> None:
    op.drop_table("chunks")
    op.drop_table("documents")
