"""Run small retrieval and deterministic ranking checks."""
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from types import SimpleNamespace
from config import DATA_DIR
from services.ingestion import ingest_jobs
from services.retrieval import search_jobs
from services.ranking import rank_job

def precision_at_k(ids, relevant, k): return sum(x in relevant for x in ids[:k])/max(k,1)
def reciprocal_rank(ids, relevant):
    return next((1/(i+1) for i,x in enumerate(ids) if x in relevant),0.0)

def main():
    ingest_jobs(DATA_DIR/"sample_jobs.json")
    labels=json.loads((DATA_DIR/"evaluation_data.json").read_text())
    profile=SimpleNamespace(name="Evaluation candidate",skills=["Python","NLP","machine learning","PyTorch"],years_experience=0)
    p_at=[]; mrr=[]
    for case in labels:
        results=search_jobs(case["query"],top_k=10); ids=[x.job.id for x in results]; relevant=set(case["relevant_job_ids"])
        p_at.append(precision_at_k(ids,relevant,5)); mrr.append(reciprocal_rank(ids,relevant))
        print(f"{case['query']}: P@5={p_at[-1]:.3f} MRR={mrr[-1]:.3f} Top={[x.job.id for x in results[:3]]}")
    print(f"Mean P@5: {sum(p_at)/len(p_at):.3f}; Mean Reciprocal Rank: {sum(mrr)/len(mrr):.3f}")
    jobs={j.id:j for j in __import__("services.ingestion",fromlist=["get_active_jobs"]).get_active_jobs()}
    sample=rank_job(profile,jobs["SYN-001"],.9)
    print("Ranking bounds/ordering: ",end="")
    assert 0 <= sample.score <= 100
    better=rank_job(profile,jobs["SYN-001"],.9); worse=rank_job(SimpleNamespace(**{**profile.__dict__,"skills":[]}),jobs["SYN-001"],.9)
    assert better.score>worse.score
    print("passed")

if __name__=="__main__": main()
