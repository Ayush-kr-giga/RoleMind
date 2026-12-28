from pathlib import Path
from types import SimpleNamespace

from streamlit.testing.v1 import AppTest

from providers.jsearch import normalize
from schemas import Resume
from services.applications import list_applications
from services.ingestion import active_jobs, upsert_jobs
from services.profiles import get_profile, get_preferences, local_candidate_id, save_profile


def button(app, label):
    return next(item for item in app.button if item.label == label)


def markdown_contains(app, text):
    return any(text in item.value for item in app.markdown)


def start_app():
    return AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=20).run()


def check(app):
    assert not app.exception
    assert not app.error, [item.value for item in app.error]


def test_guided_onboarding(db, monkeypatch):
    import ui
    import ui_profile
    monkeypatch.setattr(ui, "JSEARCH_API_KEY", "")
    monkeypatch.setattr(ui_profile, "GROQ_API_KEY", "")
    app = start_app()
    check(app)
    assert markdown_contains(app, "Welcome to RoleMind")
    button(app, "Get started").click().run()
    button(app, "Enter profile manually").click().run()
    next(x for x in app.text_input if x.label == "Full name").set_value("Ada")
    next(x for x in app.text_input if x.label == "Programming languages").set_value("Python")
    next(x for x in app.checkbox if x.label == "I have reviewed this information.").check().run()
    button(app, "Confirm profile").click().run()
    check(app)
    assert markdown_contains(app, "What opportunities are you looking for?")
    button(app, "Skip for now").click().run()
    check(app)
    assert markdown_contains(app, "Ada")
    assert get_profile(local_candidate_id()).skills == ["Python"]


def test_workspace_workflows(db, monkeypatch):
    import ui
    import services.recommendations as recommendations
    from services.retrieval import Retrieval
    monkeypatch.setattr(ui, "JSEARCH_API_KEY", "")
    monkeypatch.setattr(ui, "GROQ_API_KEY", "test")
    monkeypatch.setattr(recommendations, "retrieve", lambda *args, **kwargs: Retrieval(
        active_jobs(), {}, False))
    cid = local_candidate_id()
    save_profile(cid, Resume(personal={"name": "Ada"}, skills=["Python"]))
    job = normalize({"job_id": "abc", "job_title": "Python Intern", "employer_name": "Acme",
                     "job_description": "Required skills\nPython", "job_apply_link": "https://example.com/job",
                     "job_location": "Pune", "job_employment_type": "Intern"})
    upsert_jobs([job])
    app = start_app()
    check(app)
    assert markdown_contains(app, "Python Intern")
    button(app, "Discover Jobs").click().run()
    check(app)
    button(app, "Search").click().run()
    button(app, "View details").click().run()
    check(app)
    assert markdown_contains(app, "Your compatibility")
    button(app, "Save job").click().run()
    button(app, "My Applications").click().run()
    check(app)
    next(x for x in app.selectbox if x.label == "Status").select("applied")
    button(app, "Update status").click().run()
    assert list_applications(cid)[0][0].status == "applied"
    button(app, "My Profile").click().run()
    check(app)
    next(x for x in app.text_input if x.label == "Full name").set_value("Ada Lovelace")
    next(x for x in app.checkbox if x.label == "I have reviewed this information.").check().run()
    button(app, "Save profile").click().run()
    check(app)
    assert get_profile(cid).personal.name == "Ada Lovelace"
    tool_msg = SimpleNamespace(type="tool", name="recommend_jobs", content='[{"id":"job1","title":"Python Intern","score":90}]')
    monkeypatch.setattr(ui, "build_graph", lambda cid: None)
    monkeypatch.setattr(ui, "respond", lambda *args: ("Here are your matches.", [tool_msg]))
    button(app, "AI Assistant").click().run()
    button(app, "Find remote AI internships for me.").click().run()
    check(app)
    assert markdown_contains(app, "Python Intern")
    button(app, "Settings").click().run()
    check(app)
    assert button(app, "Clear profile").disabled
    next(x for x in app.text_input if x.label == "Default location").set_value("Pune")
    button(app, "Save search settings").click().run()
    check(app)
    assert get_preferences(cid).default_location == "Pune"
    next(x for x in app.checkbox if x.label == "I understand and want to clear this profile.").check().run()
    button(app, "Clear profile").click().run()
    check(app)
    assert get_profile(cid) is None
    assert list_applications(cid)[0][0].status == "applied"
    assert markdown_contains(app, "Welcome to RoleMind")
