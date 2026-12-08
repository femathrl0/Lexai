"""Aceite versionado, visitantes isolados e retenção por sessão.

Revision ID: 0003
Revises: 0002
"""
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        ALTER TABLE contas ADD COLUMN termos_versao text, ADD COLUMN termos_aceitos_em timestamptz;
        ALTER TABLE sessoes ALTER COLUMN conta_id DROP NOT NULL;
        ALTER TABLE sessoes ADD COLUMN aviso_versao text, ADD COLUMN iniciada_em timestamptz NOT NULL DEFAULT now();
        ALTER TABLE tarefas ADD COLUMN sessao_id uuid REFERENCES sessoes(id) ON DELETE SET NULL,
            ADD COLUMN expira_em timestamptz, ADD COLUMN entrada_ref text;
        -- Tarefas antigas sem opt-in também não podem ficar indefinidamente.
        UPDATE tarefas SET expira_em = now() WHERE original_chave IS NULL;
        UPDATE tarefas t SET expira_em = c.prazo_exclusao FROM consentimentos c
            WHERE c.tarefa_id = t.id AND c.guardar AND t.original_chave IS NOT NULL;
        CREATE INDEX tarefas_expira ON tarefas(expira_em) WHERE expira_em IS NOT NULL;
    """)


def downgrade():
    op.execute("""
        ALTER TABLE tarefas DROP COLUMN entrada_ref, DROP COLUMN expira_em, DROP COLUMN sessao_id;
        DELETE FROM sessoes WHERE conta_id IS NULL;
        ALTER TABLE sessoes ALTER COLUMN conta_id SET NOT NULL;
        ALTER TABLE sessoes DROP COLUMN aviso_versao, DROP COLUMN iniciada_em;
        ALTER TABLE contas DROP COLUMN termos_versao, DROP COLUMN termos_aceitos_em;
    """)
