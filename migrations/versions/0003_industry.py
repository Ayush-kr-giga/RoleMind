"""Store optional provider industry."""
from alembic import op
import sqlalchemy as sa
revision = "0003"
down_revision = "0002"
branch_labels = depends_on = None

def upgrade():
    op.add_column("jobs",sa.Column("industry",sa.String,nullable=True))

def downgrade():
    raise RuntimeError("Restore a database backup to reverse this migration.")
