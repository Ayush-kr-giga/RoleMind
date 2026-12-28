"""Evaluate deterministic ranking on small synthetic, labeled fixtures."""
import argparse
import json
import sys
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from config import DATA_DIR
from schemas import Resume, JobPreferences, Requirements
from services.ranking import rank_job

def precision_at_k(ids, relevant, k=5):
    return sum(i in relevant for i in ids[:k]) / k

def reciprocal_rank(ids, relevant):
    return next((1/(i+1) for i,x in enumerate(ids) if x in relevant),0)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--semantic",action="store_true",help="Include local embedding similarity")
    args = parser.parse_args()
    records = json.loads((DATA_DIR/"sample_jobs.json").read_text())
    labels = json.loads((DATA_DIR/"evaluation_data.json").read_text())
    profiles = [
        Resume(skills=["Python","PyTorch","NLP","machine learning"],years_experience=0),
        Resume(skills=["SQL","Python","pandas","statistics"],years_experience=1),
        Resume(skills=["React","JavaScript","HTML","CSS"],years_experience=1),
        Resume(skills=["Python","FastAPI","SQL","Git"],years_experience=1)]
    all_p, all_rr = [], []
    for case,profile in zip(labels,profiles):
        jobs = [SimpleNamespace(**r, preferred_skills=[], workplace_type=None,
                 requirements=Requirements(experience_kind="fresher" if r["experience_level"]=="Intern"
                 else "unspecified").model_dump()) for r in records]
        similarities = [None]*len(jobs)
        if args.semantic:
            from services.embeddings import encode, job_text
            vectors = encode([" ".join(profile.skills),*[job_text(j) for j in jobs]])
            similarities = [float(v) for v in vectors[1:] @ vectors[0]]
        ranked = [rank_job(profile,JobPreferences(),j,s) for j,s in zip(jobs,similarities)]
        ranked.sort(key=lambda r:(-r.score,r.job.id))
        ids = [r.job.id for r in ranked if r.eligibility != "ineligible"]
        relevant = set(case["relevant_job_ids"])
        p, rr = precision_at_k(ids,relevant), reciprocal_rank(ids,relevant)
        all_p.append(p); all_rr.append(rr)
        print(f"{case['query']} P@5={p:.3f} RR={rr:.3f}")
    print(f"Mean P@5={sum(all_p)/len(all_p):.3f} MRR={sum(all_rr)/len(all_rr):.3f}")
    print("Synthetic fixture results are not a production quality benchmark.")

if __name__ == "__main__":
    main()
