"""foto de referencia do produto (reconhecimento por cor)

Revision ID: c3d4e5f6a7b8
Revises: b7c8d9e0f1a2
Create Date: 2026-09-02 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c3d4e5f6a7b8'
down_revision: Union[str, None] = 'b7c8d9e0f1a2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('produtos', sa.Column('foto_referencia_b64', sa.Text(), nullable=True))
    op.add_column('produtos', sa.Column('histograma_cor', sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column('produtos', 'histograma_cor')
    op.drop_column('produtos', 'foto_referencia_b64')
