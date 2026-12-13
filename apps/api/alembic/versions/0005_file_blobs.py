"""file blobs in the database (D76: hosts with throwaway disks)

Revision ID: 0005
Revises: 0004
"""
import sqlalchemy as sa

from alembic import op

revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('file_blobs',
                    sa.Column('sha256', sa.String(length=64), nullable=False),
                    sa.Column('data', sa.LargeBinary(), nullable=False),
                    sa.PrimaryKeyConstraint('sha256'))


def downgrade() -> None:
    op.drop_table('file_blobs')
