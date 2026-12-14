"""sensor de peso na prateleira

Revision ID: a1b2c3d4e5f6
Revises: dc423ef58a29
Create Date: 2026-09-02 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a1b2c3d4e5f6'
down_revision: Union[str, None] = 'dc423ef58a29'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('produtos', sa.Column('peso_unitario_g', sa.Float(), nullable=True))

    op.create_table(
        'prateleiras',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('nome', sa.String(length=120), nullable=False),
        sa.Column('produto_id', sa.Integer(), nullable=False),
        sa.Column('peso_atual_g', sa.Float(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['produto_id'], ['produtos.id'], ),
        sa.PrimaryKeyConstraint('id'),
    )

    # Novo valor no enum fonte_deteccao. Em SQLite isso vira um CHECK
    # constraint (recriado via batch); num Postgres real, "ALTER TYPE
    # fontedeteccao ADD VALUE 'SENSOR_PESO'" seria o equivalente.
    with op.batch_alter_table('eventos_deteccao') as batch_op:
        batch_op.alter_column(
            'fonte',
            existing_type=sa.Enum('SIMULADO', 'CAMERA_REAL', name='fontedeteccao'),
            type_=sa.Enum('SIMULADO', 'SENSOR_PESO', 'CAMERA_REAL', name='fontedeteccao'),
        )


def downgrade() -> None:
    with op.batch_alter_table('eventos_deteccao') as batch_op:
        batch_op.alter_column(
            'fonte',
            existing_type=sa.Enum('SIMULADO', 'SENSOR_PESO', 'CAMERA_REAL', name='fontedeteccao'),
            type_=sa.Enum('SIMULADO', 'CAMERA_REAL', name='fontedeteccao'),
        )
    op.drop_table('prateleiras')
    op.drop_column('produtos', 'peso_unitario_g')
