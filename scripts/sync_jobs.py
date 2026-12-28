"""Synchronize a bounded set of jobs using the saved local profile."""
import argparse
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from database import init_db
from config import REQUEST_BUDGET
from services.profiles import local_candidate_id, get_profile, get_preferences
from services.ingestion import sync_jobs, sync_query, deactivate_stale
if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="Ignore the query cache")
    parser.add_argument("--query", help="Search a specific role instead of profile preferences")
    parser.add_argument("--pages", type=int, default=1, help="Pages for --query, bounded by request budget")
    parser.add_argument("--country", default="in", help="Two letter country code")
    parser.add_argument("--freshness", choices=["all","today","3days","week","month"],default="all")
    args = parser.parse_args()
    if not (len(args.country)==2 and args.country.isalpha()) or not 1 <= args.pages <= REQUEST_BUDGET:
        parser.error("Use a two letter country and pages within the request budget.")
    init_db()
    cid = local_candidate_id()
    profile = get_profile(cid)
    if not profile:
        raise SystemExit("Create a profile in the app first.")
    if args.query:
        count, errors = sync_query(args.query,force=args.force, country=args.country,
                                  freshness=args.freshness,pages=args.pages)
    else:
        count, errors = sync_jobs(profile,get_preferences(cid),force=args.force,
                                  country=args.country,freshness=args.freshness)
    if not errors:
        deactivate_stale()
    print(f"Received {count} listings.")
    for error in errors:
        print(error)
