"""Add v2 data while retaining legacy records."""
from alembic import op
import sqlalchemy as sa
import json

revision = "0002"
down_revision = "0001"
branch_labels = depends_on = None

def upgrade():
    for col in [
        sa.Column("source", sa.String), sa.Column("source_job_id", sa.String),
        sa.Column("workplace_type", sa.String), sa.Column("preferred_skills", sa.JSON),
        sa.Column("requirements", sa.JSON), sa.Column("currency", sa.String),
        sa.Column("salary_period", sa.String), sa.Column("original_url", sa.Text),
        sa.Column("application_url", sa.Text), sa.Column("publisher", sa.String),
        sa.Column("published_at", sa.DateTime), sa.Column("first_seen_at", sa.DateTime),
        sa.Column("last_seen_at", sa.DateTime), sa.Column("source_updated_at", sa.DateTime)]:
        op.add_column("jobs", col)
    op.create_index("uq_job_source", "jobs", ["source", "source_job_id"], unique=True)
    op.create_index("ix_jobs_last_seen_at", "jobs", ["last_seen_at"])
    op.add_column("candidate_profiles", sa.Column("resume_data", sa.JSON))
    op.add_column("candidate_profiles", sa.Column("updated_at", sa.DateTime))
    op.create_table("candidate_preferences",
        sa.Column("candidate_id", sa.String, sa.ForeignKey("candidate_profiles.id"), primary_key=True),
        sa.Column("data", sa.JSON, nullable=False),
        sa.Column("updated_at", sa.DateTime, nullable=False))
    op.create_table("applications",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("candidate_id", sa.String, sa.ForeignKey("candidate_profiles.id"), nullable=False),
        sa.Column("job_id", sa.String, sa.ForeignKey("jobs.id"), nullable=False),
        sa.Column("status", sa.String, nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.Column("updated_at", sa.DateTime, nullable=False),
        sa.UniqueConstraint("candidate_id", "job_id", name="uq_application"))
    op.create_index("ix_applications_candidate_id", "applications", ["candidate_id"])
    op.create_index("ix_applications_job_id", "applications", ["job_id"])
    op.create_table("local_identity", sa.Column("id", sa.Integer, primary_key=True),
                    sa.Column("candidate_id", sa.String, nullable=False))
    op.create_table("query_cache", sa.Column("key", sa.String, primary_key=True),
                    sa.Column("fetched_at", sa.DateTime, nullable=False))
    conn = op.get_bind()
    # Synthetic rows and legacy interactions remain intact for reference.
    conn.execute(sa.text("UPDATE jobs SET active=0 WHERE synthetic=1"))
    profiles = conn.execute(sa.text("SELECT id,name,skills,years_experience,interested_roles,preferred_location,preferred_job_type,preferences FROM candidate_profiles ORDER BY id")).mappings().all()
    def decode(value, default):
        if isinstance(value, str):
            try: return json.loads(value)
            except ValueError: return default
        return value if value is not None else default
    for p in profiles:
        resume = {"personal":{"name":p["name"]}, "skills":decode(p["skills"], []),
                  "years_experience":p["years_experience"]}
        prefs = {"roles":decode(p["interested_roles"], []),
                 "locations":[p["preferred_location"]] if p["preferred_location"] else [],
                 "employment_types":[]}
        old_type = (p["preferred_job_type"] or "").lower()
        if old_type in ("full-time","internship","part-time","contract"):
            prefs["employment_types"] = [old_type]
        notes = decode(p["preferences"], {}).get("notes", [])
        prefs["notes"] = "\n".join(str(n) for n in notes)
        conn.execute(sa.text("UPDATE candidate_profiles SET resume_data=:r, updated_at=CURRENT_TIMESTAMP WHERE id=:id"),
                     {"r":json.dumps(resume), "id":p["id"]})
        conn.execute(sa.text("INSERT INTO candidate_preferences(candidate_id,data,updated_at) VALUES (:id,:d,CURRENT_TIMESTAMP)"),
                     {"id":p["id"], "d":json.dumps(prefs)})
    if profiles:
        conn.execute(sa.text("INSERT INTO local_identity(id,candidate_id) VALUES (1,:id)"), {"id":profiles[0]["id"]})

def downgrade():
    raise RuntimeError("Restore a database backup to reverse this migration.")
