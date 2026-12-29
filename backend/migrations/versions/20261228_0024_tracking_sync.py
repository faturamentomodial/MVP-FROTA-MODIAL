"""Shared tracking synchronization diagnostics and request budget."""
from alembic import op
import sqlalchemy as sa

revision = '20261228_0024'
down_revision = '20261112_0023'
branch_labels = None
depends_on = None


def upgrade():
    # Initial historical migration creates current metadata on an empty install.
    if not sa.inspect(op.get_bind()).has_table('tracking_sync_state'):
        op.create_table('tracking_sync_state',
            sa.Column('provider', sa.String(40), primary_key=True),
            sa.Column('last_attempt_at', sa.DateTime(timezone=True)),
            sa.Column('last_success_at', sa.DateTime(timezone=True)),
            sa.Column('next_attempt_at', sa.DateTime(timezone=True)),
            sa.Column('next_request_at', sa.DateTime(timezone=True)),
            sa.Column('failures', sa.Integer(), nullable=False),
            sa.Column('error', sa.String(500)),
            sa.Column('history_cursor', sa.Integer(), nullable=False))


def downgrade():
    op.drop_table('tracking_sync_state')
