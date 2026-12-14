"""multi-empresa (isolamento por cliente)

Revision ID: b7c8d9e0f1a2
Revises: a1b2c3d4e5f6
Create Date: 2026-09-02 00:00:00.000000

"""
from datetime import datetime, timezone
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b7c8d9e0f1a2'
down_revision: Union[str, None] = 'a1b2c3d4e5f6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABELAS_COM_EMPRESA = ('usuarios', 'produtos', 'prateleiras', 'sessoes_compra')


def upgrade() -> None:
    op.create_table(
        'empresas',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('nome', sa.String(length=160), nullable=False),
        sa.Column('ativo', sa.Boolean(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )

    conn = op.get_bind()
    empresas_tabela = sa.table(
        'empresas',
        sa.column('id', sa.Integer),
        sa.column('nome', sa.String),
        sa.column('ativo', sa.Boolean),
        sa.column('created_at', sa.DateTime),
    )
    # Qualquer usuario/produto/prateleira/sessao que ja existia antes do
    # multi-empresa (o seed sempre roda num banco vazio, entao isso so
    # importa se alguem aplicar essa migracao num banco com dados antigos).
    conn.execute(
        empresas_tabela.insert().values(
            nome='Empresa existente (migrada)', ativo=True, created_at=datetime.now(timezone.utc)
        )
    )
    empresa_id_existente = conn.execute(
        sa.select(empresas_tabela.c.id).where(empresas_tabela.c.nome == 'Empresa existente (migrada)')
    ).scalar()

    for tabela in TABELAS_COM_EMPRESA:
        op.add_column(tabela, sa.Column('empresa_id', sa.Integer(), nullable=True))
        conn.execute(sa.text(f"UPDATE {tabela} SET empresa_id = :eid"), {"eid": empresa_id_existente})
        with op.batch_alter_table(tabela) as batch_op:
            batch_op.alter_column('empresa_id', existing_type=sa.Integer(), nullable=False)
            batch_op.create_foreign_key(f'fk_{tabela}_empresa_id', 'empresas', ['empresa_id'], ['id'])


def downgrade() -> None:
    for tabela in TABELAS_COM_EMPRESA:
        with op.batch_alter_table(tabela) as batch_op:
            batch_op.drop_constraint(f'fk_{tabela}_empresa_id', type_='foreignkey')
            batch_op.drop_column('empresa_id')
    op.drop_table('empresas')
