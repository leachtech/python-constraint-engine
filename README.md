# Python Constraint Extraction Engine

Runs on Render.com, detects `TODO`, `FIXME`, `HACK`, `NOTE`, `XXX` in Python repositories and stores them in PostgreSQL.

## Deployment

1. Fork this repository to GitHub.
2. On Render.com, create a new **Web Service** and connect your repo.
3. Add a **PostgreSQL database** (Render will provide `DATABASE_URL`).
4. Set the environment variable `GITHUB_TOKEN` with your personal access token.
5. Deploy – the health check will automatically run.

## Local Development

1. Copy `.env.example` to `.env` and fill in your credentials.
2. Install dependencies: `pip install -r requirements.txt`
3. Run: `python src/main.py`

The service listens on `http://localhost:10000/health`.
