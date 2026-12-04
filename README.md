# RoleMind

RoleMind is a small AI-assisted job discovery and candidate matching demo. All 60 bundled job listings are **synthetic demonstration data**. They are not live, verified, or endorsed vacancies.

## Features

- First-visit onboarding collects the candidate profile before showing discovery or chat; returning users can edit it in Settings.
- Candidate profile creation and updates stored in SQLite.
- Pydantic-validated, duplicate-safe ingestion of JSON job records.
- Semantic retrieval using Sentence Transformers and FAISS, with location, experience, job type, and active-job filters.
- Deterministic compatibility score with configurable component weights, skill overlap, and missing-skill details.
- One LangGraph tool-calling assistant with search, profile, ranking, job details, and saved-preference tools.
- Lightweight retrieval metrics and deterministic ranking checks without pytest.

## Architecture

```text
Candidate Profile → Job Embeddings → FAISS Retrieval → Deterministic Ranking
→ RAG Context → Groq LLM → LangGraph Agent → Streamlit
```

SQLite stores profiles, preferences, and jobs through SQLAlchemy. The assistant's current conversation is temporary Streamlit session state; explicitly saved preferences persist in SQLite. The retriever fingerprints active job text and the embedding model, then reuses a disk-cached FAISS index while that data is unchanged. It rebuilds the cache after catalog or model changes, preventing stale search results. `scripts/build_index.py` prepares the same reproducible index for inspection or deployment.

## Technology

- Python and Streamlit for the app.
- SQLite and SQLAlchemy for local persistence.
- Sentence Transformers (`all-MiniLM-L6-v2`) for dense embeddings; FAISS inner product over normalized vectors for cosine similarity.
- Pydantic for job-record validation.
- Groq for optional language-model inference and LangGraph for the single tool-using assistant.
- python-dotenv for local configuration.

## Project structure

```text
RoleMind/
├── app.py                     # Onboarding, discovery, assistant, and settings UI
├── config.py                  # Environment and paths
├── database.py                # SQLAlchemy engine/session
├── models.py                  # Jobs and candidate profiles
├── schemas.py                 # Pydantic job-record schema
├── services/
│   ├── ingestion.py           # Validation, normalization, idempotent upsert
│   ├── embeddings.py          # Shared embedding model and job text
│   ├── retrieval.py           # Filtered FAISS search
│   ├── ranking.py             # Deterministic weighted ranking
├── agent/
│   ├── graph.py               # LangGraph assistant
│   ├── state.py               # Typed conversation state
│   └── tools.py               # Five database-backed tools
├── data/
│   ├── sample_jobs.json       # 60 synthetic jobs
│   └── evaluation_data.json   # Small hand-labeled query relevance sets
├── scripts/
│   ├── generate_sample_data.py
│   ├── ingest_jobs.py
│   ├── build_index.py
│   └── evaluate.py
├── requirements.txt
└── .env.example
```

## Install and configure

Use Python 3.11 or 3.12 for the broadest compatibility with the ML wheels.

```bash
python3 -m venv .venv
source .venv/bin/activate       # Windows: .venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
```

Set `GROQ_API_KEY` in `.env` to enable conversational tool calling. Without it, the app still supports local retrieval, ranking, and profile storage. `GROQ_MODEL` defaults to `openai/gpt-oss-120b`. `EMBEDDING_MODEL` defaults to `sentence-transformers/all-MiniLM-L6-v2`. `DATABASE_URL` is optional; default is the project-local `rolemind.db` SQLite file. Never commit `.env`.

For Streamlit Community Cloud, add these values in the app's Secrets settings instead of uploading `.env`:

```toml
GROQ_API_KEY = "your_rotated_groq_api_key"
GROQ_MODEL = "openai/gpt-oss-120b"
```

## Ingest, index, and run

```bash
python scripts/ingest_jobs.py
python scripts/build_index.py
python -m streamlit run app.py
```

Run these commands after activating `.venv`. To avoid accidentally using a globally installed Streamlit from another Python environment, you can invoke the project interpreter directly: `./.venv/bin/python -m streamlit run app.py` (Windows: `.venv\\Scripts\\python.exe -m streamlit run app.py`).

The ingestion command is safe to rerun: record IDs are stable, and existing jobs are updated rather than duplicated. The index is rebuilt automatically when active job content or the embedding model changes. The embedding model is downloaded on first use, and the first search embeds the catalog and caches its FAISS index. Later searches reuse that index and only embed the query.

## Deploy to GitHub and Streamlit Community Cloud

1. Create a GitHub repository and push this project with `app.py`, `requirements.txt`, `.streamlit/config.toml`, and the bundled `data/` directory at the repository root.
2. In Streamlit Community Cloud, create an app from that GitHub repository, select branch `main`, set the app file to `app.py`, and choose Python 3.12 in Advanced settings.
3. Add the `GROQ_API_KEY` and `GROQ_MODEL` values from the example below in the app's Secrets settings. Rotate any key that may have been exposed before adding it.
4. Deploy and wait for the dependency build. The first job search downloads the embedding model and prepares the local FAISS cache.

```toml
GROQ_API_KEY = "your_rotated_groq_api_key"
GROQ_MODEL = "openai/gpt-oss-120b"
```

Community Cloud local files are not guaranteed to persist across app sessions or restarts. This MVP uses SQLite on local disk, so it is suitable as a portfolio demo; it does not provide durable profile storage. Profiles are scoped to a browser session and there are no user accounts.

## Evaluation

```bash
python scripts/evaluate.py
```

The script calculates Precision@5 and reciprocal rank (MRR) over the four query/label sets in `data/evaluation_data.json`. Labels are intentionally simple and describe which synthetic role families should be relevant; they are examples, not a production benchmark. It also checks deterministic score bounds and a skill-match ordering. Results are printed when the script runs; no metric values are claimed here.

## Example searches

- “AI engineering internship building Python RAG assistants”
- “SQL dashboards and product metrics”
- “Accessible frontend role using React”
- “Python backend APIs and database work”

In the assistant, try “Find AI engineering internships for someone with my profile,” “Show me remote opportunities,” or “I prefer jobs in Bangalore. Remember that.” The assistant only confirms preference updates when the SQLite tool reports a successful save.

## App workflow

On first launch, RoleMind opens on a welcome screen and asks for the candidate name, skills, and years of experience. Saving the profile opens the main app. Role description, location, experience level, and job type are entered with each Job Discovery search. Settings lets the candidate update their name, skills, and years of experience.

## Scoring and grounding

The default ranking formula uses skill match 35%, semantic similarity 30%, experience compatibility 15%, preference match 10%, and location compatibility 10%. Components are normalized to 0–100 and weights are defined in `services/ranking.py`. Match scores and matching or missing skills are calculated deterministically in Python; the LLM does not calculate recommendation scores.

## Limitations and next steps

- Listings are fabricated for demonstration; there is no live job feed.
- Profiles are isolated by Streamlit browser session, but there are no user accounts. A new session starts a new profile; do not enter sensitive personal information.
- Community Cloud's local files are not guaranteed to persist across sessions or app restarts, so the SQLite profile store is suitable for this demo only.
- Dense retrieval rebuilds all active job vectors per query to guarantee freshness, which is appropriate for this small catalog but expensive at scale.
- Experience, preference, and location scoring are deliberately simple heuristics.
- Preferences saved through the assistant are stored as notes in SQLite for future conversations. Search filters are entered in Job Discovery and affect that search directly.
- Groq and first-time model downloads require network access. Without Groq, the chat assistant explains that it cannot perform conversational operations; job search and ranking remain available.
- The evaluation labels and checks are small demonstration checks, not a measure of production quality.
