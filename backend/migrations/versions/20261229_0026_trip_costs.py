"""Historical route budgets and auditable trip expenses."""
from alembic import op
import sqlalchemy as sa

revision = '20261229_0026'
down_revision = '20261228_0025'
branch_labels = None
depends_on = None


def upgrade():
    # Historical initial migration creates today's metadata on fresh installs.
    existing = sa.inspect(op.get_bind()).get_table_names()
    if 'cost_budgets' not in existing:
        op.create_table('cost_budgets',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('plan_id', sa.Integer(), sa.ForeignKey('route_plans.id'), nullable=False, unique=True),
            sa.Column('revision', sa.Integer(), nullable=False),
            sa.Column('original', sa.JSON(), nullable=False),
            sa.Column('current', sa.JSON(), nullable=False),
            sa.Column('created_by', sa.Integer(), sa.ForeignKey('users.id'), nullable=False),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
            sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False))
    if 'trip_expenses' not in existing:
        op.create_table('trip_expenses',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('trip_id', sa.Integer(), sa.ForeignKey('trips.id'), nullable=False),
            sa.Column('request_key', sa.String(80), nullable=False),
            sa.Column('revision', sa.Integer(), nullable=False),
            sa.Column('category', sa.String(30), nullable=False),
            sa.Column('amount', sa.Numeric(14, 2), nullable=False),
            sa.Column('description', sa.String(1000), nullable=False),
            sa.Column('receipt', sa.String(1000)),
            sa.Column('created_by', sa.Integer(), sa.ForeignKey('users.id'), nullable=False),
            sa.Column('deleted', sa.Boolean(), nullable=False),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
            sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint('trip_id','request_key', name='uq_expense_request'),
            sa.CheckConstraint('amount >= 0', name='ck_expense_amount'))
        op.create_index('ix_trip_expenses_trip_id', 'trip_expenses', ['trip_id'])


def downgrade():
    op.drop_table('trip_expenses')
    op.drop_table('cost_budgets')
