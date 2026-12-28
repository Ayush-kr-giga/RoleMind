"""Profile review, preferences and guided onboarding."""
from uuid import uuid4
import streamlit as st
from pydantic import ValidationError
from config import GROQ_API_KEY, JSEARCH_API_KEY
from schemas import Resume, JobPreferences
from services.profiles import get_profile, save_profile, get_preferences, save_preferences, legacy_education, profile_updated_at
from services.resume_parser import parse_resume, ResumeError
from services.resume_extractor import extract_resume
from ui_components import header, section, steps, journey, empty

SKILL_GROUPS = {
    "Programming languages": {"python","java","javascript","typescript","c","c++","c#","go","rust","r","sql","kotlin","swift"},
    "Frameworks": {"react","angular","vue","fastapi","django","flask","node.js","spring","next.js"},
    "Databases": {"postgresql","postgres","mysql","mongodb","redis","sqlite","mariadb"},
    "AI / ML": {"pytorch","tensorflow","scikit-learn","sklearn","pandas","numpy","machine learning","nlp","llm","transformers"},
    "Tools and technologies": set()
}

def start_draft(resume, source=None):
    st.session_state["profile_draft"] = resume.model_dump()
    st.session_state["draft_original"] = resume.model_dump()
    st.session_state["draft_id"] = uuid4().hex
    st.session_state.pop("draft_source",None)
    if source:
        st.session_state["draft_source"] = source

def discard_draft():
    for k in ("profile_draft","draft_original","draft_id","draft_source"):
        st.session_state.pop(k,None)

def split_list(text):
    return [x.strip() for x in text.split(",") if x.strip()]

def upload_resume(prefix):
    st.caption("PDF or DOCX · Up to 8 MB. Scanned PDFs need a text version.")
    upload = st.file_uploader("Drag and drop your resume or browse files",type=["pdf","docx"],key=prefix+"_upload")
    consent = st.checkbox("I agree to send the extracted text to Groq for processing.",key=prefix+"_consent")
    st.caption("Your document is read in memory. RoleMind stores only the profile you confirm.")
    if not GROQ_API_KEY:
        st.info("Resume analysis requires Groq configuration. You can enter your profile manually.")
    if st.button("Analyze resume",type="primary",disabled=not (upload and consent and GROQ_API_KEY),key=prefix+"_analyze"):
        try:
            with st.status("Reading your resume",expanded=True) as status:
                text = parse_resume(upload.name,upload.getvalue())
                status.write("Extracting experience, education and skills")
                profile = extract_resume(text)
                status.write("Organizing your profile for review")
                start_draft(profile,source=text)
                status.update(label="Profile ready for review",state="complete")
            return True
        except ResumeError as exc:
            st.error(str(exc))
            st.caption("Choose another file or try Analyze resume again.")
    return False

def edit_resume(cid, prefix):
    if "profile_draft" not in st.session_state:
        start_draft(get_profile(cid) or Resume())
    if st.session_state.get("draft_source"):
        with st.expander("Text read from your resume"):
            st.caption("Compare this text with the fields below. It is held for this review and is not saved to your profile.")
            st.text(st.session_state["draft_source"])
    draft = dict(st.session_state["profile_draft"])
    key = st.session_state["draft_id"]
    personal = dict(draft.get("personal") or {})
    with st.expander("Personal information",expanded=True):
        for field,label in [("name","Full name"),("email","Email"),("phone","Phone"),("location","Location"),
                            ("linkedin","LinkedIn"),("github","GitHub"),("portfolio","Portfolio")]:
            personal[field] = st.text_input(label,value=personal.get(field) or "",key=key+field,
                                            placeholder="Optional" if field!="name" else "Your name").strip() or None
    draft["personal"] = personal
    with st.expander("Skills",expanded=True):
        groups = {g:[] for g in SKILL_GROUPS}
        for skill in draft.get("skills") or []:
            group = next((g for g,names in SKILL_GROUPS.items() if skill.casefold() in names),"Tools and technologies")
            groups[group].append(skill)
        skills = []
        for group,values in groups.items():
            skills.extend(split_list(st.text_input(group,value=", ".join(values),key=key+group,
                                                  help="Separate skills with commas.")))
        draft["skills"] = list(dict.fromkeys(skills))
    with st.expander("Professional experience"):
        known = st.checkbox("Total professional experience is known",value=draft.get("years_experience") is not None,key=key+"known")
        draft["years_experience"] = st.number_input("Years of experience",min_value=0.,max_value=80.,
            value=float(draft.get("years_experience") or 0),step=.5,key=key+"years") if known else None
    definitions = {
        "education":[("institution","text"),("degree","text"),("field","text"),("start_year","year"),("graduation_year","year"),("grade","text")],
        "experience":[("company","text"),("role","text"),("employment_type","text"),("start_date","text"),("end_date","text"),("description","long"),("skills","list")],
        "projects":[("name","text"),("description","long"),("technologies","list"),("links","list")]}
    action = None
    for group,fields in definitions.items():
        rows = []
        with st.expander(group.title()):
            for i,old in enumerate(draft.get(group) or []):
                st.markdown(f"**{group.title()} {i+1}**")
                row = {}
                for field,kind in fields:
                    val = old.get(field)
                    label = "CGPA or percentage" if field=="grade" else field.replace("_"," ").title()
                    k = f"{key}_{group}_{i}_{field}"
                    if kind=="list":
                        row[field] = split_list(st.text_input(label+" (comma separated)",value=", ".join(val or []),key=k))
                    elif kind=="long":
                        row[field] = st.text_area(label,value=val or "",key=k) or None
                    else:
                        raw = st.text_input(label,value=str(val or ""),key=k).strip()
                        row[field] = (int(raw) if raw.isdigit() else raw or None) if kind=="year" else raw or None
                rows.append(row)
                if st.button("Remove entry",key=k+"_remove"):
                    action = (group,i)
            if st.button("Add "+group.rstrip("s")+" entry",key=key+group+"_add"):
                action = (group,None)
        draft[group] = rows
    with st.expander("Links and achievements"):
        for field in ("links","certifications","achievements"):
            draft[field] = split_list(st.text_input(field.title()+" (comma separated)",
                value=", ".join(draft.get(field) or []),key=key+field))
    st.session_state["profile_draft"] = draft
    if action:
        group,i = action
        if i is None:
            draft[group].append({})
        else:
            draft[group].pop(i)
        st.session_state["draft_id"] = uuid4().hex
        st.rerun()
    confirmed = st.checkbox("I have reviewed this information.",key=key+"confirm")
    if st.button("Confirm profile" if prefix=="onboard" else "Save profile",type="primary",disabled=not confirmed,key=key+"save"):
        try:
            original = st.session_state["draft_original"]
            evidence = dict(original.get("evidence") or {})
            if draft.get("years_experience") != original.get("years_experience"):
                evidence.pop("years_experience",None)
            if draft.get("education") != original.get("education"):
                evidence = {k:v for k,v in evidence.items() if not k.startswith("education.")}
            draft["evidence"] = evidence
            resume = Resume.model_validate(draft)
            if not resume.personal.name:
                st.error("Please enter your name.")
                return False
            save_profile(cid,resume)
            discard_draft()
            st.session_state.pop("sync_checked",None)
            return True
        except (ValidationError,ValueError):
            st.error("Check the profile fields, including any years, and try again.")
    return False

def preferences_form(cid, onboarding=False):
    p = get_preferences(cid)
    prefix = "onboard_prefs" if onboarding else "settings_prefs"
    role_options = list(dict.fromkeys([*p.roles,"Software Engineer","Backend Engineer","Frontend Engineer","Data Analyst",
                                       "Data Scientist","AI Engineer","Machine Learning Engineer","Product Designer"]))
    location_options = list(dict.fromkeys([*p.locations,"Bengaluru","Mumbai","Hyderabad","Pune","Delhi","Chennai","Remote"]))
    with st.form(prefix):
        roles = st.multiselect("Target roles",role_options,default=p.roles,accept_new_options=True)
        locations = st.multiselect("Preferred locations",location_options,default=p.locations,accept_new_options=True)
        workplaces = st.multiselect("Workplace preferences",["remote","hybrid","onsite"],default=p.workplaces)
        types = st.multiselect("Employment types",["internship","full-time","part-time","contract"],default=p.employment_types)
        industries = st.text_input("Preferred industries",value=", ".join(p.industries),placeholder="Technology, Finance")
        notes = st.text_area("Other preferences",value=p.notes)
        save = st.form_submit_button("Find my opportunities" if onboarding else "Save preferences",type="primary")
    if save:
        data = p.model_dump()
        data.update(roles=roles,locations=locations,workplaces=workplaces,employment_types=types,
                    industries=split_list(industries),notes=notes)
        save_preferences(cid,JobPreferences.model_validate(data))
        st.session_state.pop("sync_checked",None)
        return True
    return False

def onboarding(cid, finish):
    stage = st.session_state.get("onboard_stage","welcome")
    steps({"welcome":0,"upload":1,"review":2,"preferences":3}.get(stage,0))
    if stage=="welcome":
        st.markdown('<div class="rm-hero"><div class="rm-kicker">Your career workspace</div><h1>Welcome to RoleMind</h1></div>',unsafe_allow_html=True)
        st.write("Find opportunities that match your skills, experience and career goals.")
        journey([
            ("Upload your resume","Add a PDF or DOCX to get started."),
            ("Review your profile","Edit the information extracted by AI."),
            ("Set your preferences","Choose roles, locations and work types."),
            ("Discover opportunities","Explore personalized job matches.")
        ])
        st.caption("Your profile remains editable. RoleMind never assumes information that is missing from your resume.")
        if st.button("Get started",type="primary"):
            st.session_state["onboard_stage"] = "upload"
            st.rerun()
    elif stage=="upload":
        header("Let’s understand your profile","Upload your resume and let AI organize your professional information.","Step 2")
        if upload_resume("onboard"):
            st.session_state["onboard_stage"] = "review"
            st.rerun()
        if st.button("Enter profile manually"):
            start_draft(Resume())
            st.session_state["onboard_stage"] = "review"
            st.rerun()
        if st.button("Back",key="upload_back"):
            st.session_state["onboard_stage"] = "welcome"
            st.rerun()
    elif stage=="review":
        header("Your profile is ready for review","Review and edit the information before continuing.","Step 3")
        if st.button("Re-upload resume"):
            discard_draft()
            st.session_state["onboard_stage"] = "upload"
            st.rerun()
        if edit_resume(cid,"onboard"):
            st.session_state["onboard_stage"] = "preferences"
            st.rerun()
    elif stage=="preferences":
        header("What opportunities are you looking for?","Choose preferences to personalize your recommendations.","Step 4")
        if preferences_form(cid,True):
            finish(cid)
        if st.button("Skip for now"):
            finish(cid)

def profile_view(cid):
    header("My profile","Manage the information RoleMind uses to understand your career.","Career workspace")
    updated = profile_updated_at(cid)
    if updated:
        st.caption("Last updated · "+updated.strftime("%d %b %Y"))
    selected = st.radio("Profile sections",["Resume profile","Job preferences"],horizontal=True,key="profile_section")
    if selected=="Resume profile":
        with st.expander("Replace resume"):
            st.caption("Your saved profile stays in place until you confirm the new information.")
            if upload_resume("replace"):
                st.session_state["editing_replacement"] = True
                st.rerun()
        if st.session_state.get("editing_replacement"):
            st.info("Review the replacement profile before saving.")
            if st.button("Cancel replacement"):
                st.session_state.pop("editing_replacement",None)
                discard_draft()
                st.rerun()
        if legacy_education(cid) and not (get_profile(cid) or Resume()).education:
            st.caption("Previous education notes")
            st.text(legacy_education(cid))
        if edit_resume(cid,"profile"):
            st.session_state.pop("editing_replacement",None)
            st.toast("Profile saved.")
            st.rerun()
    else:
        section("Job preferences","These settings are separate from your resume.")
        if preferences_form(cid):
            st.toast("Preferences saved.")
            st.rerun()
