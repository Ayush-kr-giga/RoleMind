"""RoleMind application shell and connected workspace views."""
import json
from datetime import datetime
import streamlit as st
from config import GROQ_API_KEY, JSEARCH_API_KEY
from database import init_db
from services.profiles import local_candidate_id, get_profile, get_preferences, clear_profile, save_preferences
from services.applications import set_status, list_applications
from services.ingestion import sync_jobs, sync_query, deactivate_stale
from services.recommendations import recommend, recommendation_for_job
from providers.jsearch import safe_url
from schemas import Status
from typing import get_args
from agent.graph import build_graph, respond
from ui_components import brand, header, section, stats, chips, empty, title_score
from ui_profile import onboarding, profile_view, preferences_form, discard_draft

NAV = [("Home","home"),("Discover Jobs","travel_explore"),("My Applications","work_outline"),
       ("My Profile","person_outline"),("AI Assistant","auto_awesome")]
STATUSES = list(get_args(Status))
STATUS_LABELS = {"saved":"Saved","interested":"Interested","applied":"Applied",
                 "interviewing":"Interviewing","rejected":"Rejected","offer_received":"Offer received"}
STATUS_TONES = {"saved":"","interested":"accent","applied":"accent","interviewing":"warn",
                "rejected":"bad","offer_received":"good"}
EXPERIENCE = {"Any":None,"Accepts freshers":"fresher","Experience preferred":"preferred",
              "Experience required":"required","Not specified":"unspecified"}
EXPERIENCE_LABELS = {v:k for k,v in EXPERIENCE.items() if v}
AGE = {"Any time":None,"7 days":7,"14 days":14,"30 days":30}
PROMPTS = ["Find remote AI internships for me.","Show jobs suitable for freshers.",
           "What skills am I missing?","Explain my best job matches.",
           "Show my saved jobs.","Summarize my application progress."]

def go(page):
    st.session_state["page"] = page
    st.session_state.pop("detail_job",None)
    if page!="My Profile":
        discard_draft()
        st.session_state.pop("editing_replacement",None)
    st.rerun()

def open_job(job_id):
    st.session_state["detail_job"] = job_id
    st.rerun()

def notice(message):
    st.session_state["notice"] = message
    st.rerun()

def completeness(profile):
    fields = {"Name":bool(profile.personal.name),"Email":bool(profile.personal.email),
              "Location":bool(profile.personal.location),"Skills":bool(profile.skills),
              "Education":bool(profile.education),"Experience":bool(profile.experience) or profile.years_experience is not None,
              "Projects":bool(profile.projects),"Links":bool(profile.links or profile.personal.linkedin or
                  profile.personal.github or profile.personal.portfolio)}
    return round(100*sum(fields.values())/len(fields)),fields

def refresh_jobs(cid,force=False):
    if not JSEARCH_API_KEY:
        return ["Job discovery requires a JSearch API key in the environment."]
    profile = get_profile(cid)
    if not profile:
        return ["Complete your profile first."]
    count, errors = sync_jobs(profile,get_preferences(cid),force=force)
    if not errors:
        deactivate_stale()
    return errors

def finish_onboarding(cid):
    st.write("Your career profile is ready. We’re finding opportunities that align with your experience and preferences.")
    with st.spinner("Finding your opportunities…"):
        errors = refresh_jobs(cid)
    st.session_state.pop("onboard_stage",None)
    st.session_state["sync_checked"] = True
    st.session_state["page"] = "Home"
    st.session_state["home_notice"] = errors
    st.rerun()

def sidebar(cid,profile):
    with st.sidebar:
        brand()
        page = st.session_state.get("page","Home")
        st.caption("WORKSPACE")
        for label,icon in NAV:
            if st.button(label,icon=f":material/{icon}:",key="nav_"+label,
                         type="primary" if page==label else "secondary",width="stretch"):
                go(label)
        st.divider()
        if st.button("Settings",icon=":material/settings:",key="nav_settings",
                     type="primary" if page=="Settings" else "secondary",width="stretch"):
            go("Settings")
        st.divider()
        pct,_ = completeness(profile)
        st.markdown("**"+(profile.personal.name or "Candidate").replace("*","") +"**")
        st.progress(pct/100,text=f"Profile completeness · {pct}%")
        st.caption("Local career workspace")

def salary_text(job):
    if job.salary_min is None and job.salary_max is None:
        return None
    values = [f"{v:,.0f}" for v in (job.salary_min,job.salary_max) if v is not None]
    return " ".join(x for x in [job.currency or "Salary", "–".join(values), job.salary_period or ""] if x)

def metadata(job):
    values = [job.location, job.workplace_type, job.job_type,
              job.published_at.strftime("%d %b %Y") if job.published_at else None, salary_text(job)]
    return "  ·  ".join(str(v) for v in values if v)

def save_job(cid,jid):
    if jid in {a.job_id for a,_ in list_applications(cid)}:
        st.toast("This job is already tracked.")
    else:
        set_status(cid,jid)
        st.toast("Job saved.")
    st.rerun()

def job_card(row,cid,scope):
    j = row.job
    with st.container(border=True):
        title_score(j.title,row.score)
        st.write(j.company)
        st.caption(metadata(j) or "Location and work details not specified")
        chips(["Eligibility · "+row.eligibility.title()],{"eligible":"good","unknown":"warn","ineligible":"bad"}[row.eligibility])
        kind = (j.requirements or {}).get("experience_kind","unspecified")
        st.caption(EXPERIENCE_LABELS.get(kind,"Not specified")+" · Source: "+(j.publisher or j.source or "Unknown"))
        st.write(row.explanation)
        if row.matching_skills:
            st.caption("Matching skills")
            chips(row.matching_skills,"accent")
        if row.missing_skills:
            st.caption("Missing required skills")
            chips(row.missing_skills,"warn")
        a,b,c = st.columns(3)
        if a.button("View details",key=scope+"_details_"+j.id,width="stretch"):
            open_job(j.id)
        if b.button("Save job",key=scope+"_save_"+j.id,width="stretch"):
            save_job(cid,j.id)
        url = safe_url(j.application_url) or safe_url(j.original_url)
        if url:
            c.link_button("Apply externally",url,width="stretch")

def home(cid,profile):
    hour = datetime.now().hour
    greeting = "Good morning" if hour<12 else "Good afternoon" if hour<17 else "Good evening"
    header(f"{greeting}, {profile.personal.name or 'there'}",
           "Here are the opportunities that best match your profile.","Home")
    if "sync_checked" not in st.session_state:
        with st.spinner("Updating available opportunities…"):
            errors = refresh_jobs(cid)
        st.session_state["sync_checked"] = True
        st.session_state["home_notice"] = errors
    for msg in st.session_state.pop("home_notice",[]):
        st.info(msg)
    if st.button("Refresh recommendations",icon=":material/refresh:",type="primary",disabled=not bool(JSEARCH_API_KEY)):
        with st.spinner("Refreshing recommendations…"):
            errors = refresh_jobs(cid,force=True)
        st.session_state["home_notice"] = errors or ["Recommendations refreshed."]
        st.rerun()
    all_matches = recommend(cid,limit=None)
    apps = list_applications(cid)
    pct,_ = completeness(profile)
    stats([("Profile completeness",f"{pct}%"),("Matching active jobs",len(all_matches)),
           ("Saved jobs",sum(a.status=="saved" for a,_ in apps)),
           ("Applications in progress",sum(a.status in ("applied","interviewing","offer_received") for a,_ in apps))])
    section("Recommended for you","Opportunities ranked using your skills, experience and preferences.")
    if not all_matches:
        empty("No matching opportunities found yet.","Refresh jobs or update your preferences and profile.")
        a,b,c = st.columns(3)
        if a.button("Refresh jobs",disabled=not bool(JSEARCH_API_KEY)):
            with st.spinner("Refreshing jobs…"):
                errors = refresh_jobs(cid,True)
            st.session_state["home_notice"] = errors or ["Job search completed."]
            st.rerun()
        if b.button("Edit preferences"):
            st.session_state["profile_section"] = "Job preferences"
            go("My Profile")
        if c.button("Update profile"):
            go("My Profile")
    for row in all_matches[:5]:
        job_card(row,cid,"home")

def reset_discovery():
    st.session_state.pop("discovery_filters",None)
    st.session_state["discovery_version"] = st.session_state.get("discovery_version",0)+1
    st.session_state["discovery_offset"] = 0

def discover(cid):
    header("Discover opportunities","Explore jobs and find roles aligned with your career goals.","Job search")
    prefs = get_preferences(cid)
    if st.button("Reset filters",icon=":material/filter_alt_off:"):
        reset_discovery()
        st.session_state["discovery_filters"] = ("","","Any","Any","Any time","Any","Best match")
        st.rerun()
    defaults = ("",prefs.default_location,prefs.default_workplace,prefs.default_employment,prefs.default_age,"Any","Best match")
    filters = st.session_state.get("discovery_filters",defaults)
    version = str(st.session_state.get("discovery_version",0))
    with st.form("discovery_"+version):
        q = st.text_input("Job title or keyword",value=filters[0],max_chars=200)
        loc = st.text_input("Location",value=filters[1],max_chars=100)
        a,b,c = st.columns(3)
        work_opts = ["Any","remote","hybrid","onsite"]
        emp_opts = ["Any","full-time","internship","part-time","contract"]
        work = a.selectbox("Workplace",work_opts,index=work_opts.index(filters[2]))
        emp = b.selectbox("Employment type",emp_opts,index=emp_opts.index(filters[3]))
        age = c.selectbox("Freshness",list(AGE),index=list(AGE).index(filters[4]))
        a,b = st.columns(2)
        exp = a.selectbox("Experience",list(EXPERIENCE),index=list(EXPERIENCE).index(filters[5]))
        sort = b.selectbox("Sort by",["Best match","Most recent"],index=["Best match","Most recent"].index(filters[6]))
        submit = st.form_submit_button("Search",type="primary")
    if submit:
        filters = (q,loc,work,emp,age,exp,sort)
        st.session_state["discovery_filters"] = filters
        st.session_state["discovery_offset"] = 0
        if JSEARCH_API_KEY:
            with st.spinner("Searching job listings…"):
                query = q.strip() or (prefs.roles[0] if prefs.roles else "jobs")
                if loc.strip():
                    query += " in "+loc.strip()
                _,errors = sync_query(query,freshness="week" if age=="7 days" else "month" if AGE[age] else "all",
                    workplace=None if work=="Any" else work,employment=None if emp=="Any" else emp,
                    cache_hours=prefs.refresh_hours)
            for error in errors:
                st.warning(error)
    q,loc,work,emp,age,exp,sort = filters
    offset = st.session_state.get("discovery_offset",0)
    with st.spinner("Loading matches…"):
        rows = recommend(cid,query=q or None,location=loc or None,workplace=None if work=="Any" else work,
            employment=None if emp=="Any" else emp,max_age_days=AGE[age],experience=EXPERIENCE[exp],
            sort_by="recent" if sort=="Most recent" else "match",offset=offset,limit=11,include_ineligible=True)
    section("Search results","Showing available listings from your stored job catalog.")
    if not JSEARCH_API_KEY:
        st.info("Configure JSearch to fetch new listings. Previously stored jobs remain available.")
    if not rows:
        empty("No opportunities found","Try a different keyword or broaden your filters.")
    for row in rows[:10]:
        job_card(row,cid,"discover")
    a,b,c = st.columns([1,1,2])
    if a.button("Previous",disabled=offset==0):
        st.session_state["discovery_offset"] = max(0,offset-10)
        st.rerun()
    if b.button("Next",disabled=len(rows)<=10):
        st.session_state["discovery_offset"] = offset+10
        st.rerun()
    c.caption(f"Page {offset//10+1}")

def details(cid,jid):
    if st.button("Back to workspace",icon=":material/arrow_back:"):
        st.session_state.pop("detail_job",None)
        st.rerun()
    row = recommendation_for_job(cid,jid)
    if not row:
        empty("Job unavailable","This listing could not be found.")
        return
    j = row.job
    header(j.title,j.company,"Job details")
    st.caption(metadata(j))
    chips(["Eligibility · "+row.eligibility.title(),EXPERIENCE_LABELS.get((j.requirements or {}).get("experience_kind"),"Not specified")],"accent")
    a,b = st.columns(2)
    if a.button("Save job",type="primary"):
        save_job(cid,jid)
    url = safe_url(j.application_url) or safe_url(j.original_url)
    if url:
        b.link_button("Apply externally",url,width="stretch")
    if not j.active:
        st.warning("This listing is inactive. Your tracking record remains available.")
    if safe_url(j.original_url) and j.original_url != url:
        st.link_button("View original source",j.original_url)
    st.caption("Applying opens the external site. Update your status here after applying.")
    section("Overview")
    st.text(j.description or "No description supplied.")
    section("Requirements")
    st.caption("Required skills")
    chips(j.required_skills or [])
    if not j.required_skills:
        st.write("Required skills not specified.")
    st.caption("Preferred skills")
    chips(j.preferred_skills or [])
    if not j.preferred_skills:
        st.write("Preferred skills not specified.")
    req = j.requirements or {}
    low, high = req.get("min_years"), req.get("max_years")
    if low is not None and high is not None:
        experience = f"{low:g}–{high:g} years"
    elif low is not None:
        experience = f"At least {low:g} years"
    elif high is not None:
        experience = f"Up to {high:g} years"
    else:
        experience = "Not specified"
    st.write("Experience",experience)
    st.write("Education",", ".join(req.get("degrees") or []) or "Not specified")
    st.write("Graduation years",", ".join(map(str,req.get("graduation_years") or [])) or "Not specified")
    section("Your compatibility",row.explanation)
    stats([(k.title(),f"{v:.0f}%" if v is not None else "Unknown") for k,v in row.breakdown.items()])
    st.caption("Scores are compatibility estimates, not hiring probabilities.")
    st.write("Matching skills")
    chips(row.matching_skills,"good")
    st.write("Missing required skills")
    chips(row.missing_skills,"warn")
    for key,check in row.checks.items():
        st.write(f"**{key.title()}** · {check['status'].title()} · {check['reason']}")
    existing = next((a.status for a,_ in list_applications(cid) if a.job_id==jid),"saved")
    with st.form("detail_status_"+jid):
        status = st.selectbox("Application status",STATUSES,index=STATUSES.index(existing),format_func=STATUS_LABELS.get)
        update = st.form_submit_button("Update tracking status")
    if update:
        set_status(cid,jid,status)
        notice("Application status updated.")

def applications(cid):
    header("My applications","Keep track of every opportunity in your job search.","Application workspace")
    rows = list_applications(cid)
    stats([(STATUS_LABELS[s],sum(a.status==s for a,_ in rows)) for s in STATUSES])
    if not rows:
        empty("No applications yet.","Saved jobs and applications will appear here.")
        if st.button("Discover jobs",type="primary"):
            go("Discover Jobs")
        return
    selected = st.selectbox("Filter by status",["All statuses",*STATUSES],
                            format_func=lambda s:STATUS_LABELS.get(s,s))
    filtered = [(a,j) for a,j in rows if selected=="All statuses" or a.status==selected]
    if not filtered:
        empty("No applications with this status","Choose another status to view your records.")
    for a,j in filtered:
        with st.container(border=True):
            title_score(j.title)
            st.caption(j.company+" · "+(j.location or "Location unknown"))
            chips([STATUS_LABELS[a.status]],STATUS_TONES[a.status])
            st.caption(f"Saved {a.created_at:%d %b %Y} · Updated {a.updated_at:%d %b %Y}")
            if not j.active:
                st.caption("Listing inactive")
            with st.form("status_form_"+str(a.id)):
                value = st.selectbox("Status",STATUSES,index=STATUSES.index(a.status),
                                     format_func=STATUS_LABELS.get,key="status_"+str(a.id))
                update = st.form_submit_button("Update status")
            if update:
                set_status(cid,j.id,value)
                notice("Application status updated.")
            x,y = st.columns(2)
            if x.button("View details",key="app_detail_"+str(a.id),width="stretch"):
                open_job(j.id)
            url = safe_url(j.application_url) or safe_url(j.original_url)
            if url:
                y.link_button("Open application page",url,width="stretch")

def assistant(cid):
    header("RoleMind AI","Your personal career and job discovery assistant.","Assistant")
    if not GROQ_API_KEY:
        empty("Assistant unavailable","Configure Groq in your environment to start a conversation.")
        return
    history = st.session_state.setdefault("chat_display",[])
    if st.button("New chat",icon=":material/add_comment:",disabled=not history):
        st.session_state.pop("chat_display",None)
        st.session_state.pop("agent_history",None)
        st.rerun()
    if not history:
        section("How can I help?","Ask about your matches, skills or application progress.")
        for i,prompt in enumerate(PROMPTS):
            if st.button(prompt,key="suggest_"+str(i),width="stretch"):
                st.session_state["pending_prompt"] = prompt
                st.rerun()
    for i,msg in enumerate(history):
        with st.chat_message(msg["role"]):
            st.write(msg["content"])
            for job in msg.get("jobs",[]):
                with st.container(border=True):
                    title_score(job.get("title","Job"),job.get("score"))
                    st.caption(job.get("company","")+" · "+job.get("location",""))
                    chips(["Eligibility · "+job.get("eligibility","unknown").title()],"accent")
                    st.write(job.get("explanation",""))
                    if st.button("View details",key=f"chat_{i}_{job['id']}"):
                        open_job(job["id"])
    typed = st.chat_input("Ask about your career or jobs")
    prompt = st.session_state.pop("pending_prompt",None) or typed
    if prompt:
        history.append({"role":"user","content":prompt})
        try:
            with st.spinner("RoleMind is thinking…"):
                answer,agent_history = respond(build_graph(cid),st.session_state.get("agent_history",[]),prompt)
            st.session_state["agent_history"] = agent_history
            jobs = {}
            for msg in reversed(agent_history):
                if getattr(msg,"type","")=="human":
                    break
                if getattr(msg,"name","")=="recommend_jobs":
                    try:
                        data = json.loads(msg.content)
                        if isinstance(data,list):
                            jobs.update({r["id"]:r for r in data if isinstance(r,dict) and "id" in r})
                    except (ValueError,TypeError):
                        pass
        except Exception:
            answer,jobs = "The assistant is unavailable right now. Please try again.",{}
        history.append({"role":"assistant","content":answer,"jobs":list(jobs.values())})
        st.rerun()

def settings(cid,profile):
    header("Settings","Manage your local workspace and discovery preferences.","Workspace")
    section("Local profile",profile.personal.name or "Candidate")
    st.caption("Local profile ID · "+cid)
    if st.button("Edit profile and preferences"):
        go("My Profile")
    prefs = get_preferences(cid)
    section("Job discovery","Choose default search filters and how long to reuse search results.")
    with st.form("discovery_settings"):
        hours = st.number_input("Cache refresh interval in hours",min_value=1,max_value=168,value=prefs.refresh_hours)
        loc = st.text_input("Default location",value=prefs.default_location)
        works = ["Any","remote","hybrid","onsite"]
        emps = ["Any","full-time","internship","part-time","contract"]
        work = st.selectbox("Default workplace",works,index=works.index(prefs.default_workplace))
        emp = st.selectbox("Default employment type",emps,index=emps.index(prefs.default_employment))
        age = st.selectbox("Default freshness",list(AGE),index=list(AGE).index(prefs.default_age))
        save = st.form_submit_button("Save search settings",type="primary")
    if save:
        data = prefs.model_dump()
        data.update(refresh_hours=hours,default_location=loc,default_workplace=work,default_employment=emp,default_age=age)
        from schemas import JobPreferences
        save_preferences(cid,JobPreferences.model_validate(data))
        reset_discovery()
        st.toast("Search settings saved.")
        st.rerun()
    section("AI configuration")
    chips(["Groq · "+("Configured" if GROQ_API_KEY else "Not configured")],"accent")
    chips(["JSearch · "+("Configured" if JSEARCH_API_KEY else "Not configured")],"accent")
    section("Privacy","Resume text is sent to Groq only when you consent to analysis. Confirmed profile information and tracked jobs are stored in your local database. Uploaded files are processed in memory.")
    with st.expander("Clear local profile"):
        st.warning("This clears your profile and preferences. Your tracked applications remain in the local database.")
        confirm = st.checkbox("I understand and want to clear this profile.")
        if st.button("Clear profile",disabled=not confirm):
            clear_profile(cid)
            for key in ("chat_display","agent_history","sync_checked","onboard_stage","profile_draft","draft_original","draft_id"):
                st.session_state.pop(key,None)
            st.session_state["page"] = "Home"
            st.rerun()

def main():
    init_db()
    cid = local_candidate_id()
    profile = get_profile(cid)
    if profile is None or "onboard_stage" in st.session_state:
        brand()
        onboarding(cid,finish_onboarding)
        return
    sidebar(cid,profile)
    if "notice" in st.session_state:
        st.toast(st.session_state.pop("notice"))
    if "detail_job" in st.session_state:
        details(cid,st.session_state["detail_job"])
        return
    page = st.session_state.get("page","Home")
    if page=="Home": home(cid,profile)
    elif page=="Discover Jobs": discover(cid)
    elif page=="My Applications": applications(cid)
    elif page=="My Profile": profile_view(cid)
    elif page=="AI Assistant": assistant(cid)
    elif page=="Settings": settings(cid,profile)
