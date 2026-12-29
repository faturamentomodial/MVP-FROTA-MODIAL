"""Nullable vehicle planning data; never backfill unknown capacities."""
from alembic import op
import sqlalchemy as sa

revision = '20261228_0025'
down_revision = '20261228_0024'
branch_labels = None
depends_on = None


def upgrade():
    existing = {c['name'] for c in sa.inspect(op.get_bind()).get_columns('vehicles')}
    for name, kind in [('max_weight_kg', sa.Float()), ('max_volume_m3', sa.Float()),
                       ('average_km_l', sa.Float()), ('operational_restrictions', sa.Text())]:
        if name not in existing:
            op.add_column('vehicles', sa.Column(name, kind, nullable=True))


def downgrade():
    with op.batch_alter_table('vehicles') as batch:
        for name in ('operational_restrictions', 'average_km_l', 'max_volume_m3', 'max_weight_kg'):
            batch.drop_column(name)
