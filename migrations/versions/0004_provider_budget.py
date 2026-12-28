"""Track the daily provider request budget."""
from alembic import op
import sqlalchemy as sa
revision = "0004"
down_revision = "0003"
branch_labels = depends_on = None

def upgrade():
    op.create_table("provider_usage",sa.Column("day",sa.String,primary_key=True),
                    sa.Column("requests",sa.Integer,nullable=False))

def downgrade():
    raise RuntimeError("Restore a database backup to reverse this migration.")
