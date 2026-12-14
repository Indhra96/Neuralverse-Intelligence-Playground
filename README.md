# NEURALVERSE — Intelligence Playground

An interactive generative AI playground with a responsive browser interface and a FastAPI backend. Provider credentials stay on the server.

## Live demo

**https://indhra96.github.io/neuralverse-intelligence-playground/**

GitHub Actions publishes the static site from frontend/. Navigation and the drawing canvas work in the browser. AI responses, vision predictions, document retrieval, saved experiments, and agents need a separately hosted FastAPI backend and provider key. Use the **⚙** control in the lower left to enter the backend URL. The backend must allow the Pages origin https://indhra96.github.io in CORS_ORIGINS. Never put a provider key in frontend code. GitHub Pages does not host the Python backend.

## Features

- **Neural Canvas:** local drawing and image input, with optional backend classification.
- **Vision Lab:** image descriptions, scene analysis, visual Q&A, and text extraction.
- **Prompt Studio:** streamed model responses, structured JSON, prompt evolution, and saved experiments.
- **AI Brain:** model responses beside a conceptual visualization; it does not expose hidden reasoning or model activations.
- **Knowledge Lab:** PDF, TXT, and DOCX extraction, embedding retrieval, and cited answers.
- **Agent Playground:** research, analysis, and writing stages with web search.

## Run locally

Requires Python 3.10+ and an OpenAI API key enabled for the selected models and web search.

```bash
cd backend
python -m venv .venv
source .venv/bin/activate       # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env            # Windows PowerShell: Copy-Item .env.example .env
# Set OPENAI_API_KEY in .env, then:
uvicorn main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000. FastAPI serves the frontend and API on the same origin. API docs: http://127.0.0.1:8000/docs.

## Docker

```bash
docker build -t neuralverse .
docker run --rm -p 8000:8000 -e OPENAI_API_KEY="$OPENAI_API_KEY" -v neuralverse-data:/data neuralverse
```

Configure secrets with the host's secret manager. Never commit keys or place them in frontend code.

## Project structure

```text
.
├── .github/workflows/pages.yml
├── backend/ (FastAPI service, requirements, environment example)
├── frontend/ (static site)
├── Dockerfile
└── README.md
```

## Data notes

The starter stores local data in SQLite. Documents are sent to the configured provider for embeddings and retrieved excerpts are sent to the text model for answers. This is a single-user starter without authentication or user data isolation. Add access controls, upload limits, and managed encrypted storage before hosting it for multiple users.
