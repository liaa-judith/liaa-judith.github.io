"""revisao de deteccao por camera (confianca baixa)

Revision ID: e5f6a7b8c9d0
Revises: d4e5f6a7b8c9
Create Date: 2026-09-03 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'e5f6a7b8c9d0'
down_revision: Union[str, None] = 'd4e5f6a7b8c9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == 'postgresql':
        # O tipo tipoeventodeteccao ja existe (criado por eventos_deteccao) -
        # create_type=False evita o Postgres reclamar de tipo duplicado.
        # A versao generica sa.Enum nao respeita esse flag de forma
        # confiavel apos a adaptacao pro dialeto do Postgres.
        coluna_tipo = postgresql.ENUM('RETIRADA', 'DEVOLUCAO', name='tipoeventodeteccao', create_type=False)
    else:
        coluna_tipo = sa.Enum('RETIRADA', 'DEVOLUCAO', name='tipoeventodeteccao')

    op.create_table(
        'revisoes_deteccao',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('empresa_id', sa.Integer(), nullable=False),
        sa.Column('sessao_id', sa.Integer(), nullable=False),
        sa.Column('prateleira_id', sa.Integer(), nullable=False),
        sa.Column('produto_id', sa.Integer(), nullable=False),
        sa.Column('tipo', coluna_tipo, nullable=False),
        sa.Column('quantidade', sa.Integer(), nullable=False),
        sa.Column('confianca', sa.Float(), nullable=False),
        sa.Column('status', sa.Enum('PENDENTE', 'CONFIRMADA', 'REJEITADA', name='statusrevisao'), nullable=False),
        sa.Column('criado_em', sa.DateTime(timezone=True), nullable=False),
        sa.Column('resolvido_em', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['empresa_id'], ['empresas.id']),
        sa.ForeignKeyConstraint(['sessao_id'], ['sessoes_compra.id']),
        sa.ForeignKeyConstraint(['prateleira_id'], ['prateleiras.id']),
        sa.ForeignKeyConstraint(['produto_id'], ['produtos.id']),
        sa.PrimaryKeyConstraint('id'),
    )


def downgrade() -> None:
    op.drop_table('revisoes_deteccao')
    if op.get_bind().dialect.name == 'postgresql':
        op.execute('DROP TYPE IF EXISTS statusrevisao')
