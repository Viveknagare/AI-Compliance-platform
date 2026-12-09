# AI Compliance and Document Intelligence Assistant

This project is being built as a compliance assistant for organizations to ingest internal policies and procedures, ask questions grounded in those documents, and assess them against a supplied compliance framework. Development proceeds module by module, with the project plan and architecture in `docs/`.

## Chosen stack

- **Frontend and application:** Streamlit
- **RAG orchestration:** LangChain
- **Vector store:** ChromaDB
- **LLM provider:** OpenAI API by default, with Groq as an optional provider
- **Secrets:** Environment variables, with a local `.env` excluded from version control

The coding challenge lists alternatives; these choices are the project decisions. The initial architecture keeps the application in Python and uses clear service boundaries so ingestion, retrieval, assessment, authentication, and dashboard code can be implemented and explained independently.

## Prototype capabilities

- Upload PDF and DOCX policies and framework documents; extract, chunk, embed, and index their text.
- Track document metadata and processing status.
- Ask questions with answers grounded in retrieved excerpts and references to source documents and sections.
- Compare uploaded policies to requirements in an uploaded or selected framework, producing compliant, partially compliant, non-compliant, or insufficient-evidence findings with evidence, explanation, recommendation, and source references.
- Support two sample organizations, Admin and User roles, and enforce organization-level isolation in every document lookup and retrieval path.
- Show document, assessment, finding-count, and overall-compliance metrics on a dashboard.

These flows are implemented in code, but still need an end-to-end run with the local dependencies, sample documents, and a key for the selected LLM provider. See `docs/requirements.md` and `docs/implementation-plan.md`.

## Development status

**Prototype modules 1 through 6 are in place:** Streamlit login, organization-scoped PDF/DOCX ingestion, grounded Q&A, evidence-linked compliance assessments, and a simple dashboard. The prototype is kept local and intentionally small for a recorded demo. Q&A and assessments need an OpenAI or Groq API key.

## Local setup

Use Python 3.10 or newer. From the project root:

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env       # Windows PowerShell: Copy-Item .env.example .env
```

Set `DEMO_PASSWORD` in `.env` to a password of at least 12 characters. The four sample usernames share it: `org-a-admin`, `org-a-user`, `org-b-admin`, and `org-b-user`. Set `LLM_PROVIDER=openai` and add your key as `OPENAI_API_KEY=...`; the default model is `gpt-6-luna`. To use Groq instead, set `LLM_PROVIDER=groq` and configure `GROQ_API_KEY` and `GROQ_MODEL`. `CHROMA_PERSIST_DIRECTORY` is also configurable. Start the app with:

```bash
streamlit run app.py
```

The app opens only after demo login is configured. On the first upload, Chroma downloads its default local MiniLM embedding model; internet access is needed for that first download. Keep `.env` private and never commit API keys or the demo password. This authentication setup is for the local coding challenge demo; it is not a production identity system. Restart Streamlit after changing `.env` so cached settings reload.

## Demo flow so far

1. Sign in as `org-a-admin` and upload a policy and framework from **Documents**.
2. Ask a policy question in **Ask documents** and expand the source excerpts.
3. Run an assessment from **Assessments**, then review evidence and recommendations.
4. Sign in as `org-b-user` and confirm only Organization B content and history appears.

Assessment history is stored locally in `data/metadata.sqlite3`. Long frameworks such as SEBI CSCRF are processed in roughly 12,000-character extraction batches, with automatic splitting if the model truncates a response. The assessment screen reports extraction, evidence retrieval, and evaluation progress. Large assessments can take several minutes because they need multiple model calls.

## Project documents

- `docs/requirements.md` — requirements translated from the coding challenge and project decisions
- `docs/architecture.md` — architecture diagram, components, data flow, tenant boundaries, and data model
- `docs/architecture-diagram.svg` — standalone architecture diagram for the coding challenge submission
- `docs/implementation-plan.md` — module-by-module delivery sequence and completion criteria
- `docs/ai-development-log.md` — prompts, implementation decisions, reviewed generated code, issues, and validation notes
