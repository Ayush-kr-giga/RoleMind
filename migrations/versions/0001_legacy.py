"""Establish the legacy schema, adopting existing v1 tables when present."""
from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None
branch_labels = depends_on = None

def upgrade():
    tables = sa.inspect(op.get_bind()).get_table_names()
    if "jobs" not in tables:
        op.create_table("jobs",
            sa.Column("id", sa.String, primary_key=True),
            sa.Column("title", sa.String, nullable=False),
            sa.Column("company", sa.String, nullable=False),
            sa.Column("description", sa.Text, nullable=False),
            sa.Column("required_skills", sa.JSON, nullable=False),
            sa.Column("experience_level", sa.String, nullable=False),
            sa.Column("location", sa.String, nullable=False),
            sa.Column("job_type", sa.String, nullable=False),
            sa.Column("salary_min", sa.Integer), sa.Column("salary_max", sa.Integer),
            sa.Column("active", sa.Boolean, nullable=False),
            sa.Column("synthetic", sa.Boolean, nullable=False),
            sa.Column("updated_at", sa.DateTime, nullable=False))
    if "candidate_profiles" not in tables:
        op.create_table("candidate_profiles",
            sa.Column("id", sa.String, primary_key=True),
            sa.Column("name", sa.String, nullable=False),
            sa.Column("education", sa.Text, nullable=False),
            sa.Column("skills", sa.JSON, nullable=False),
            sa.Column("experience_level", sa.String, nullable=False),
            sa.Column("years_experience", sa.Float, nullable=False),
            sa.Column("interested_roles", sa.JSON, nullable=False),
            sa.Column("preferred_location", sa.String, nullable=False),
            sa.Column("preferred_job_type", sa.String, nullable=False),
            sa.Column("preferences", sa.JSON, nullable=False))

def downgrade():
    raise RuntimeError("Restore a database backup to reverse this migration.")
