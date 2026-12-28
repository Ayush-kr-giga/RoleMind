# RoleMind v2

RoleMind is a local, single-user job discovery and application tracking MVP. Upload a resume, review the extracted profile, set preferences, and discover real listings through JSearch. Recommendations use deterministic scoring with explanations. The optional assistant reads the same services.

## Features

- PDF and DOCX text extraction in memory, Groq structured extraction, editable review and manual profile entry.
- Separate persistent job preferences and a local candidate identity.
- Bounded JSearch searches, cursor pagination in the CLI, cached queries, normalized listings and freshness tracking.
- Five home recommendations, searchable and filterable discovery, match explanations, and links to external postings.
- Saved jobs and status tracking for interested, applied, interviewing, rejected and offer received.
- Optional LangGraph assistant using the same recommendation and application services.

## Architecture

Streamlit calls Python services directly. SQLite through SQLAlchemy is the source of truth. Alembic manages schema revisions. Provider adapters return validated job records to ingestion. The recommendation service loads the profile and preferences, retrieves candidates using Sentence Transformers and a fingerprinted FAISS cache, checks eligibility and ranks them in Python. Groq extracts resumes and handles conversation. The agent has read access to the active candidate's relevant information and stored jobs.

```
PDF / DOCX → local text → Groq → Pydantic → review → SQLite profile
JSearch → adapter → validation / deduplication → SQLite jobs
Profile + preferences + jobs → retrieval → eligibility / ranking → UI or assistant
```

## Project structure

- `app.py`, `ui.py`, `ui_profile.py` and `ui_components.py` contain the Streamlit entry point, workspace views, onboarding and shared visual components.
- `schemas.py` and `models.py` define validated data and database records.
- `providers/` contains the provider contract and JSearch adapter.
- `services/` contains parsing, profiles, ingestion, indexing, matching and application tracking.
- `agent/` contains the optional LangGraph interface and candidate-bound tools.
- `migrations/` contains Alembic revisions.
- `scripts/` contains synchronization, index building and fixture evaluation commands.
- `data/` contains synthetic evaluation fixtures only.
- `tests/` contains offline service and Streamlit startup checks.

## Setup

Use Python 3.12 on macOS for a broadly supported set of ML wheels. From the project directory in zsh, create a virtual environment if one does not already exist.

```zsh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
[[ -f .env ]] || cp .env.example .env
```

For an existing environment, activate it and install the updated requirements. Use `requirements.txt` instead of `requirements-dev.txt` if you do not need pytest.

## Configuration

Edit the local `.env` file. Never commit it.

- `GROQ_API_KEY` enables resume extraction and the assistant.
- `GROQ_MODEL` defaults to `openai/gpt-oss-120b`. Choose a model supporting Groq structured outputs.
- `JSEARCH_API_KEY` enables live job search. This adapter uses the OpenWeb Ninja endpoint and its `x-api-key` header. A RapidAPI key requires a different authentication adapter.
- `EMBEDDING_MODEL` defaults to `sentence-transformers/all-MiniLM-L6-v2`.
- `DATABASE_URL` optionally overrides the project SQLite path.
- `JOB_CACHE_HOURS`, `JOB_STALE_DAYS`, `JSEARCH_REQUEST_BUDGET`, `JSEARCH_DAILY_BUDGET` and `HTTP_TIMEOUT_SECONDS` control refresh and request limits. The daily budget counts attempted requests across sessions and resets at UTC midnight.

Get a key from [OpenWeb Ninja](https://www.openwebninja.com/api/jsearch) and consult its [API documentation](https://www.openwebninja.com/api/jsearch/docs) and usage terms. The app searches India by default. The CLI accepts a country code. Search results depend on upstream coverage and can include third-party application links.

## Database and running

Back up an existing database before upgrading. For the default local database, use SQLite's backup command while in the project directory.

```zsh
mkdir -p .cache/backups
sqlite3 rolemind.db ".backup '.cache/backups/rolemind-before-upgrade.db'"
python -m alembic upgrade head
python -m streamlit run app.py
```

Skip the backup command on a fresh installation. If using a different database path, back up that database instead. The app also upgrades to the current revision on startup. Revisions adopt the v1 tables, add v2 tables and columns, migrate available profile and preference data, and mark synthetic jobs inactive. Legacy rows and interaction records are retained. Downgrades require restoring a backup.

The first existing profile by ID becomes the local identity. This is a single-user local demo. Anyone with access to the app or database can access that profile. Do not expose it as a multi-user service without authentication and authorization.

## Resume extraction

Upload a text-based PDF or DOCX of up to 8 MB. With consent, extracted text is sent to Groq. The app validates the response and checks extracted text against the document. Review and correct the fields before saving. Missing information stays empty. Important graduation and experience values require supporting excerpts. The application does not retain uploaded files or raw resume text. Reviewed profile fields and short evidence excerpts are stored locally. Scanned PDFs require a text version because OCR is unavailable.

Manual entry remains available when Groq is unavailable. The first visit guides you through resume upload, profile review and optional job preferences. Returning visits open Home using the saved profile. Edit resume information and job preferences separately under My Profile. Settings controls default search filters and cache duration.

## Using the workspace

Home shows up to five ranked opportunities. Discover Jobs searches when you submit the search form, and lets you filter, sort and page through stored results. Open a job to inspect its requirements and compatibility checks. Save it or open its external application page. Update the tracking status in My Applications after applying. The AI Assistant uses the same stored recommendations and tracking records.

Settings displays configuration status without exposing keys. Clearing a local profile requires confirmation and retains tracked applications. Resume upload supports text-based PDF and DOCX files up to 8 MB.

## Job ingestion

Home refreshes listings once per session when configured, subject to the persistent query cache. Discover Jobs searches on explicit submission. Refresh on Home bypasses the cache. Search requests have timeouts and a bounded attempt budget. A failed search does not close existing jobs. Listings not seen within the configured interval are considered stale. Published dates older than 90 days are also excluded from recommendations. A posting may close before the next refresh.

```zsh
python scripts/sync_jobs.py
python scripts/sync_jobs.py --query "Python engineer in Bengaluru" --country in --pages 2 --freshness week
python scripts/sync_jobs.py --force
python scripts/build_index.py
```

Create a profile first. Query pages are capped by the request budget. Provider IDs are unique within a source. Identical application destinations with the same title, company and location are collapsed conservatively. The app never submits an application. Opening a link does not change its tracking status.

## Eligibility and scoring

Checks cover explicit experience, education, graduation, skills, location and employment preferences. Each check can be eligible, ineligible or unknown. Missing information stays unknown. Explicitly ineligible jobs are excluded from Home, and discovery can show them with their explanation. Fresher acceptance and preferred experience are distinguished from required experience where the source provides evidence.

Initial weights are 40% skills, 20% experience, 20% semantic similarity, 15% preferences and 5% education. Available components are renormalized when information is missing. Scores are compatibility heuristics, not hiring probabilities. Skill aliases are normalized. The embedding model downloads on first use and the FAISS index is rebuilt when job text or the model changes. If semantic retrieval is unavailable, structured ranking continues without that component.

## Tests and evaluation

```zsh
python -m pytest -q
python scripts/evaluate.py
python scripts/evaluate.py --semantic
```

The test suite uses temporary SQLite databases and mocked external APIs. Streamlit workflow checks cover onboarding, navigation, job details and saving, status changes, profile editing and assistant recommendations. Semantic evaluation requires the embedding model. Evaluation reports Precision@5 and mean reciprocal rank on small synthetic fixtures. These results do not establish real-world matching quality.

## Limitations and future improvements

- JSearch requires a key and may return incomplete, duplicate or stale postings. Availability and application links cannot be guaranteed.
- Provider fields and conservative text rules provide incomplete eligibility information. Review original postings for requirements.
- The app has no account system, scheduled background worker or automatic submission.
- Resume parsing excludes OCR and complex document layouts may lose text.
- SQLite and the FAISS cache are local files. Back them up as appropriate.
- Evaluate real India coverage, provider costs and ranking quality with representative labeled data before a wider release.
