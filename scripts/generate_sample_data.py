"""Create a synthetic demonstration catalog and evaluation labels."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
tracks=[("AI Engineer","Python, PyTorch, NLP, machine learning","Build retrieval-augmented assistants, evaluate model responses, and ship reliable Python services."),("Data Scientist","Python, SQL, statistics, pandas, machine learning","Analyze product data, design experiments, train predictive models, and communicate findings."),("Backend Engineer","Python, FastAPI, SQL, REST APIs, Git","Build maintainable backend services, integrate APIs, and improve database performance."),("Frontend Engineer","JavaScript, React, HTML, CSS, accessibility","Create accessible web interfaces and collaborate with design and backend teams."),("Machine Learning Engineer","Python, PyTorch, scikit-learn, MLOps, Docker","Develop machine learning pipelines, deploy models, and monitor their quality in production."),("Data Analyst","SQL, Python, Tableau, Excel, statistics","Build dashboards, investigate business questions, and share clear data insights."),("Cloud Engineer","AWS, Python, Linux, Terraform, networking","Automate cloud infrastructure, improve reliability, and support secure deployments."),("Product Analyst","SQL, experimentation, analytics, communication","Measure product outcomes, evaluate experiments, and partner with product managers."),("Cybersecurity Analyst","Linux, networking, Python, security, incident response","Investigate security signals, document risks, and strengthen application defenses."),("QA Automation Engineer","Python, Selenium, API testing, Git, CI/CD","Write automated tests, find regressions, and improve release confidence.")]
companies=["Northstar Labs","Juniper Systems","Aster Digital","Bluebird AI","Cedar Analytics","Orbit Works"]
locations=["Bangalore, India","Remote","Hyderabad, India","Mumbai, India","Pune, India","Delhi, India"]
rows=[]
for i in range(60):
    title,skills,desc=tracks[i%len(tracks)]; level=["Intern","Entry","Junior","Mid"][i%4]; loc=locations[(i//10+i%6)%len(locations)]; typ="Internship" if i%4==0 else ("Full-time" if i%3 else "Contract")
    rows.append({"id":f"SYN-{i+1:03d}","title":f"{level} {title}","company":companies[(i//2)%len(companies)],"description":desc+" Work with a supportive team. Synthetic demonstration listing for learning only.","required_skills":[s.strip() for s in skills.split(",")],"experience_level":level,"location":loc,"job_type":typ,"salary_min":500000+i%5*100000,"salary_max":800000+i%5*150000,"active":True,"synthetic":True})
(ROOT/"data/sample_jobs.json").write_text(json.dumps(rows,indent=2),encoding="utf-8")
groups={"ai":[0],"data":[1,5,7],"frontend":[3],"backend":[2]}
queries=[("Python NLP retrieval augmented generation AI assistant",groups["ai"]),("SQL dashboards product metrics data analysis",groups["data"]),("accessible web interface React frontend",groups["frontend"]),("Python API backend services database",groups["backend"])]
labels=[{"query":q,"relevant_job_ids":[f"SYN-{i+1:03d}" for i in range(60) if i%10 in group]} for q,group in queries]
(ROOT/"data/evaluation_data.json").write_text(json.dumps(labels,indent=2),encoding="utf-8")
print(f"Wrote {len(rows)} synthetic jobs and {len(labels)} labelled queries")
