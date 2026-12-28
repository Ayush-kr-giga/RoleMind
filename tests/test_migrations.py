import json
from sqlalchemy import create_engine, text
from alembic.config import Config
from alembic import command

def test_legacy_upgrade_preserves_records(tmp_path):
    engine = create_engine("sqlite:///" + str(tmp_path/"legacy.db"))
    cfg = Config("alembic.ini")
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        command.upgrade(cfg,"0001")
        conn.execute(text("INSERT INTO candidate_profiles (id,name,education,skills,experience_level,years_experience,interested_roles,preferred_location,preferred_job_type,preferences) VALUES ('old','Ada','BTech',:s,'Entry',1,:r,'Pune','Full-time',:p)"),
                     {"s":json.dumps(["Python"]),"r":json.dumps(["Engineer"]),"p":json.dumps({"notes":["remote"]})})
        conn.execute(text("INSERT INTO jobs (id,title,company,description,required_skills,experience_level,location,job_type,active,synthetic,updated_at) VALUES ('s','Role','Co','Text','[]','Entry','Pune','Full-time',1,1,CURRENT_TIMESTAMP)"))
        command.upgrade(cfg,"head")
        assert conn.scalar(text("SELECT count(*) FROM jobs")) == 1
        assert conn.scalar(text("SELECT active FROM jobs WHERE id='s'")) == 0
        assert conn.scalar(text("SELECT candidate_id FROM local_identity")) == "old"
        data = json.loads(conn.scalar(text("SELECT resume_data FROM candidate_profiles WHERE id='old'")))
        assert data["skills"] == ["Python"]
        assert conn.scalar(text("SELECT count(*) FROM candidate_preferences")) == 1
    engine.dispose()
