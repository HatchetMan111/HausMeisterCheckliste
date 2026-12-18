"""add task guide (So-geht's-Anleitung)

Revision ID: b7c1d9e4a2f0
Revises: f367890bcc96
Create Date: 2026-12-18 10:00:00.000000

"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = 'b7c1d9e4a2f0'
down_revision = 'f367890bcc96'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('tasks') as batch_op:
        batch_op.add_column(sa.Column('guide', sa.Text(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('tasks') as batch_op:
        batch_op.drop_column('guide')
