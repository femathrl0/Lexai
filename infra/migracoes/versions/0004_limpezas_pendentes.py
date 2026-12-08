"""Exclusões externas recuperáveis após o commit da sessão ou conta."""
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE limpezas_pendentes (
            id bigserial PRIMARY KEY,
            tarefa_id text,
            dono text NOT NULL,
            entrada_ref text,
            original_chave text,
            limpar_prefixo boolean NOT NULL DEFAULT false
        );
        -- Jobs antigos podem conter a credencial do visitante. Invalide essas sessões na atualização.
        UPDATE tarefas SET expira_em = now() WHERE conta_id IS NULL AND sessao_id IS NOT NULL;
        UPDATE sessoes SET expira_em = now() WHERE conta_id IS NULL;
    """)


def downgrade():
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM limpezas_pendentes) THEN
                RAISE EXCEPTION 'Conclua as limpezas pendentes antes de reverter a migração';
            END IF;
        END $$;
        DROP TABLE limpezas_pendentes;
    """)
