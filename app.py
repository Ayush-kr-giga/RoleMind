"""RoleMind Streamlit application."""
from uuid import uuid4
import streamlit as st
from sqlalchemy import select,func
from config import DATA_DIR
from database import get_session,init_db
from models import CandidateProfile,Job
from services.ingestion import ingest_jobs
from services.retrieval import search_jobs,SearchResult
from services.ranking import rank_jobs
from agent.graph import build_graph,respond

st.set_page_config(page_title="RoleMind",layout="wide")
if "candidate_id" not in st.session_state:
    st.session_state.candidate_id=f"candidate-{uuid4().hex}"
candidate_id=st.session_state.candidate_id
st.markdown("""
<style>
  :root { --rm-ink: #17233f; --rm-muted: #63718b; --rm-line: #e2e8f0; --rm-accent: #3156a5; }
  .stApp { background: #f7f9fc; color: var(--rm-ink); }
  [data-testid="stHeader"] { background: rgba(247,249,252,.88); }
  [data-testid="stMainBlockContainer"] { max-width: 1180px; padding-top: 2.2rem; }
  h1, h2, h3 { color: var(--rm-ink); letter-spacing: -0.025em; }
  h1 { font-weight: 700; }
  [data-baseweb="tab-list"] { gap: .45rem; border-bottom: 1px solid var(--rm-line); }
  [data-baseweb="tab"] { height: 3rem; padding: 0 1rem; color: var(--rm-muted); }
  [aria-selected="true"][data-baseweb="tab"] { color: var(--rm-accent); border-bottom: 2px solid var(--rm-accent); }
  [data-testid="stForm"] { padding: 1.25rem; border: 1px solid var(--rm-line); border-radius: 14px; background: white; }
  [data-testid="stVerticalBlockBorderWrapper"] { border-color: var(--rm-line); border-radius: 14px; background: white; }
  [data-testid="stWidgetLabel"] p, [data-testid="stWidgetLabel"] label { color: #34415a !important; font-weight: 600; }
  [data-testid="stTextInput"] input, [data-testid="stNumberInput"] input,
  [data-testid="stTextArea"] textarea, [data-baseweb="input"] input {
    color: #17233f !important; background: #fff !important; caret-color: #3156a5;
    border-radius: 9px !important;
  }
  [data-testid="stTextInput"] [data-baseweb="input"] > div,
  [data-testid="stNumberInput"] [data-baseweb="input"] > div,
  [data-testid="stSelectbox"] [data-baseweb="select"] > div {
    background: #fff !important; border: 1px solid #cbd5e1 !important;
    border-radius: 9px !important; color: #17233f !important;
  }
  [data-testid="stSelectbox"] [role="combobox"], [data-testid="stSelectbox"] input { color: #17233f !important; }
  [data-testid="stTextInput"] input::placeholder, [data-testid="stTextArea"] textarea::placeholder { color: #8490a5 !important; }
  [data-testid="stNumberInput"] button { display: none !important; }
  [data-testid="stTextInput"] [data-baseweb="input"]:focus-within,
  [data-testid="stNumberInput"] [data-baseweb="input"]:focus-within,
  [data-testid="stSelectbox"] [data-baseweb="select"]:focus-within {
    border-color: #5274bd !important; box-shadow: 0 0 0 3px rgba(49,86,165,.14) !important;
  }
  .stButton > button[kind="primary"], [data-testid="stFormSubmitButton"] button {
    border-radius: 9px; font-weight: 600; color: #fff !important;
    background: #3156a5 !important; border: 1px solid #3156a5 !important;
    transition: background .15s ease, transform .15s ease;
  }
  .stButton > button[kind="primary"]:hover, [data-testid="stFormSubmitButton"] button:hover {
    background: #244487 !important; border-color: #244487 !important; transform: translateY(-1px);
  }
  [data-testid="stMetric"] { padding: .65rem .85rem; border: 1px solid var(--rm-line); border-radius: 12px; background: #f8faff; }
  [data-testid="stChatMessage"] { padding: .7rem .25rem .9rem; gap: .8rem; background: transparent; border: 0; border-bottom: 1px solid var(--rm-line); border-radius: 0; }
</style>
""",unsafe_allow_html=True)
init_db()
with get_session() as db: count=db.scalar(select(func.count(Job.id))) or 0
if count==0:
    try: ingest_jobs(DATA_DIR/"sample_jobs.json")
    except Exception as exc: st.error(f"Could not load bundled sample listings: {exc}")
st.title("RoleMind")
with get_session() as db: profile=db.get(CandidateProfile,candidate_id)

def render_profile_form(existing, form_key: str, submit_label: str) -> None:
    """Collect all profile fields during onboarding and reuse the form in Settings."""
    with st.form(form_key):
        name=st.text_input("Name *",value=existing.name if existing else "")
        skills=st.text_input("Skills, comma separated *",value=", ".join(existing.skills or []) if existing else "")
        years=st.number_input("Years of experience",0.0,50.0,float(existing.years_experience if existing else 0),step=.5)
        submitted=st.form_submit_button(submit_label,type="primary")
    if submitted:
        parsed_skills=[x.strip() for x in skills.split(",") if x.strip()]
        if not name.strip() or not parsed_skills:
            st.error("Please enter your name and at least one skill to create your profile.")
            return
        with get_session() as db:
            p=db.get(CandidateProfile,candidate_id)
            if p is None: p=CandidateProfile(id=candidate_id); db.add(p)
            p.name=name.strip(); p.skills=parsed_skills
            p.years_experience=years; db.commit()
        st.success("Profile saved."); st.rerun()

def set_discovery_page(page_number: int) -> None:
    st.session_state["discovery_page"] = page_number

if profile is None:
    st.header("Welcome to RoleMind")
    st.write("Add your skills and experience to personalize job recommendations. Choose the role, location, and job type you want when you search. You can update your profile any time in Settings.")
    st.caption("Fields marked * are required. Listings in this demo are synthetic examples, not verified vacancies.")
    render_profile_form(None,"onboarding_profile","Create profile and continue")
    st.stop()

tabs=st.tabs(["Job Discovery","AI Job Assistant","Settings"])
with tabs[0]:
    st.subheader("Semantic job discovery")
    with st.form("search"):
        query=st.text_input("Describe a role",placeholder="AI engineering internship building Python RAG assistants")
        a,b,c=st.columns(3)
        with a: loc=st.text_input("Location filter (optional)")
        with b: exp=st.selectbox("Experience",["Any","Intern","Entry","Junior","Mid","Senior"])
        with c: typ=st.selectbox("Job type",["Any","Internship","Full-time","Contract","Part-time"])
        go=st.form_submit_button("Search and rank")
    if go:
        st.session_state["discovery_results"] = []
        if not query.strip(): st.warning("Enter a search description.")
        elif not profile: st.warning("Save your profile before ranking recommendations.")
        else:
            try:
                filters={"location":loc,"experience":"" if exp=="Any" else exp,"job_type":"" if typ=="Any" else typ}
                with st.spinner("The first search may take a while."):
                    found=search_jobs(query,filters,top_k=10000)
                results=rank_jobs(profile,found,search_filters=filters)
                similarities={result.job.id:result.score for result in found}
                st.session_state["discovery_results"]=[{"job_id":r.job.id,"similarity":similarities[r.job.id]} for r in results]
                st.session_state["discovery_filters"]=filters
                st.session_state["discovery_page"]=1
            except Exception as exc: st.error(f"Search could not run: {exc}")

    saved_results=st.session_state.get("discovery_results")
    if saved_results is not None:
        if not saved_results:
            st.info("No matching jobs found. Try changing your search or filters.")
        else:
            with get_session() as db:
                jobs_by_id={row["job_id"]:db.get(Job,row["job_id"]) for row in saved_results}
            ranked_input=[SearchResult(jobs_by_id[row["job_id"]],row["similarity"]) for row in saved_results if jobs_by_id.get(row["job_id"]) is not None]
            filters=st.session_state.get("discovery_filters",{})
            results=rank_jobs(profile,ranked_input,search_filters=filters)
            page_size=10
            total_pages=max(1,(len(results)+page_size-1)//page_size)
            current_page=min(max(1,st.session_state.get("discovery_page",1)),total_pages)
            st.caption(f"{len(results)} matching jobs · Showing {page_size} per page")
            previous,current,next_page=st.columns([1,2,1])
            previous.button("← Previous",key="discovery_previous",disabled=current_page<=1,on_click=set_discovery_page,args=(current_page-1,))
            current.markdown(f"<div style='text-align:center;padding:.5rem'>Page <b>{current_page}</b> of {total_pages}</div>",unsafe_allow_html=True)
            next_page.button("Next →",key="discovery_next",disabled=current_page>=total_pages,on_click=set_discovery_page,args=(current_page+1,))
            start=(current_page-1)*page_size
            page_results=results[start:start+page_size]
            explanation_cache=st.session_state.setdefault("explanation_cache",{})
            for r in page_results:
                j=r.job
                with st.container(border=True):
                    title_col,score_col=st.columns([5,1])
                    with title_col:
                        st.markdown(f"### {j.title}")
                        st.write(j.company)
                    with score_col: st.metric("Match",f"{r.score:.0f}%")
                    salary=f"₹{j.salary_min:,}–₹{j.salary_max:,}" if j.salary_min and j.salary_max else "Salary not listed"
                    st.caption(f"{j.location}  ·  {j.job_type}  ·  {j.experience_level}  ·  {salary}")
                    st.write(j.description)
                    st.markdown("**Required skills**  " + " · ".join(j.required_skills))
                    st.markdown(f"**Your matching skills**  {', '.join(r.matching_skills) or 'No listed skills matched'}")
                    st.markdown(f"**Skills to build**  {', '.join(r.missing_skills) or 'No missing listed skills'}")

with tabs[1]:
    st.subheader("Ask RoleMind")
    if "chat" not in st.session_state: st.session_state.chat=[]
    if "assistant_busy" not in st.session_state: st.session_state.assistant_busy=False
    with st.container(height=360,border=False):
        for msg in st.session_state.chat:
            avatar=":material/person:" if msg["role"]=="user" else ":material/auto_awesome:"
            with st.chat_message(msg["role"],avatar=avatar): st.markdown(msg["content"])
        pending_reply_slot=st.empty()

    prompt=st.chat_input("Search jobs, explore a role, or remember a preference",disabled=st.session_state.assistant_busy)
    if prompt and not st.session_state.assistant_busy:
        st.session_state.chat.append({"role":"user","content":prompt})
        st.session_state.pending_agent_prompt=prompt
        st.session_state.assistant_busy=True
        st.rerun()

    pending_prompt=st.session_state.get("pending_agent_prompt")
    if pending_prompt:
        try:
            with pending_reply_slot.container():
                with st.chat_message("assistant",avatar=":material/auto_awesome:"):
                    with st.spinner("RoleMind is thinking…"):
                        graph=build_graph(candidate_id); history=st.session_state.get("agent_history",[])
                        if graph is None: answer=respond(graph,history,pending_prompt)
                        else:
                            from langchain_core.messages import HumanMessage
                            result=graph.invoke({"messages":[*history,HumanMessage(content=pending_prompt)]},config={"recursion_limit":12})
                            st.session_state.agent_history=result["messages"]; answer=result["messages"][-1].content
                    st.markdown(answer)
        except Exception as exc: answer=f"I could not complete that request: {exc}"
        st.session_state.chat.append({"role":"assistant","content":answer})
        st.session_state.pop("pending_agent_prompt",None)
        st.session_state.assistant_busy=False
        st.rerun()

with tabs[2]:
    st.subheader("Settings · Candidate profile")
    st.write("Update your profile and preferences here. Changes are saved to SQLite and used by future recommendations.")
    render_profile_form(profile,"settings_profile","Save changes")
    if profile.preferences: st.caption("Remembered preferences: "+"; ".join(profile.preferences.get("notes",[])))

