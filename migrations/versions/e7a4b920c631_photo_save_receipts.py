"""Add transactional idempotency receipts; personal catalogue tables are unchanged."""
from alembic import op
import sqlalchemy as sa

revision = 'e7a4b920c631'
down_revision = 'd8f1c3a6e902'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('photo_save_receipts',
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('operation_key', sa.String(40), primary_key=True),
        sa.Column('created_at', sa.DateTime(), nullable=False))


def downgrade():
    op.drop_table('photo_save_receipts')
