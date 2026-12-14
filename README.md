# NEURALVERSE — Intelligence Playground

A generative AI research playground with a dark, responsive interface and a FastAPI backend. The app keeps provider credentials on the server and connects the labs to real model, embedding, vision, and web-search APIs.

## Features

- **Neural Canvas:** drawing tools, image upload, and vision-model classification. Alternative confidence values are estimates, not calibrated classifier probabilities.
- **Vision Lab:** image descriptions, object and scene analysis, visual Q&A, and visible text extraction.
- **Prompt Studio:** streamed model responses, JSON output, prompt evolution, and saved experiments.
- **AI Brain:** streamed responses with usage and latency metrics beside a conceptual visualization. The animation does not expose private model activations or hidden reasoning.
- **Knowledge Lab:** PDF, TXT, and DOCX extraction; chunking; embeddings; similarity retrieval; and cited answers.
- **Agent Playground:** separate research, analysis, and writing stages. The research stage requires and invokes the provider's web-search tool; the result includes returned sources and tool status.

## Run locally

Requirements: Python 3.10 or newer and an OpenAI API key enabled for the selected models and web search.

```bash
cd backend
python -m venv .venv
source .venv/bin/activate       # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env            # Windows PowerShell: Copy-Item .env.example .env
```

Set `OPENAI_API_KEY` in `backend/.env`, then start the server:

```bash
uvicorn main:app --host 127.0.0.1 --port 8000
```

Visit **http://127.0.0.1:8000**. The same-origin FastAPI app serves both the frontend and `/api` routes. API documentation is available at **http://127.0.0.1:8000/docs**.

Optional environment variables:

| Variable | Default | Purpose |
|---|---|---|
| `OPENAI_MODEL` | `gpt-4.1-mini` | Text generation and agent stages |
| `OPENAI_VISION_MODEL` | `OPENAI_MODEL` | Image understanding and canvas classification |
| `OPENAI_EMBEDDING_MODEL` | `text-embedding-3-small` | Knowledge Lab embeddings |
| `DATABASE_PATH` | `backend/neuralverse.sqlite3` | SQLite data location |
| `CORS_ORIGINS` | localhost:8000 | Allowed browser origins |

## Docker

```bash
docker build -t neuralverse .
docker run --rm -p 8000:8000 \
  -e OPENAI_API_KEY="$OPENAI_API_KEY" \
  -v neuralverse-data:/data \
  neuralverse
```

Then visit **http://localhost:8000**. Configure provider secrets through the hosting platform's secret manager in hosted environments; never commit them or place them in frontend code.

## Project structure

```text
.
├── backend/
│   ├── main.py
│   ├── requirements.txt
│   ├── .env.example
│   └── .gitignore
├── frontend/
│   ├── index.html
│   ├── app.js
│   └── styles.css
├── Dockerfile
├── .gitignore
└── README.md
```

## Data and deployment notes

Local data is stored in SQLite. Uploaded documents are sent to the configured provider for embeddings; retrieved excerpts are sent to the text model when answering questions. This is a local, single-user starter and has no user authentication or per-user data isolation. Add those controls, upload limits, and managed encrypted storage before hosting it for multiple users. GitHub Pages alone cannot run this backend; deploy the Docker app to a server that supports Python containers and configure `OPENAI_API_KEY` there.
