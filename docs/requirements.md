# Requirements and Project Decisions

## Purpose

Build a functional AI-powered compliance and document intelligence assistant. Organizations upload policies and procedures, ask questions grounded in those materials, and compare them with a reference compliance framework. Findings must come from the supplied documents rather than hardcoded outcomes.

## Source brief

The attached Technical Coding Challenge is the source for the requirements below. Its suggested technologies are options, not mandatory instructions. The project-specific choices in the next section come from the user's request.

## Project decisions

| Area | Decision |
| --- | --- |
| UI | Streamlit |
| Application language | Python |
| RAG framework | LangChain |
| Vector database | ChromaDB |
| Model provider | OpenAI API by default; Groq remains configurable |
| Delivery approach | Create Markdown planning documents first, then implement module by module |

## Prototype scope

Keep the app straightforward to set up and easy to show in a recorded demo. Prefer a small number of complete flows over production infrastructure or optional features. Current prototype persistence is local Chroma plus SQLite, with sample accounts and one policy/framework assessment flow.

Use the selected provider's API key from environment configuration. LangChain's ChatOpenAI client connects directly to OpenAI or to Groq's OpenAI-compatible API, with model settings configurable. Do not commit credentials. The embedding model is local Chroma MiniLM and does not use either chat API key.

## Functional requirements

### Document management

- Accept PDF and DOCX uploads.
- Extract and preprocess text, preserving useful page or section information for citations.
- Split text into retrievable chunks and create embeddings.
- Persist document metadata, organization ownership, processing status, and chunk/source metadata.
- Report processing success or failure to the user.
- Preserve source page references for PDFs and section or paragraph references for DOCX files.

### Question answering

- Embed user queries and retrieve relevant chunks from authorized documents.
- Generate answers using retrieved context through LangChain and the configured OpenAI or Groq model.
- Return source document and section/page references alongside the answer.
- Clearly say when retrieved evidence is insufficient; do not present unsupported assertions as fact.
- Keep question-answer history within the signed-in user's workspace.

### Compliance assessment

- Compare an organization's policy documents to requirements from a selected or uploaded reference framework.
- Generate one of four statuses for each assessed requirement: Compliant, Partially Compliant, Non-Compliant, or Insufficient Evidence.
- Include the requirement, supporting policy evidence, explanation of any gap, recommended corrective action, and source references.
- Generate results from the actual framework and policy text. Do not hardcode compliance findings.
- Store completed findings and summaries for organization-scoped review.
- Calculate compliance as `(compliant + 0.5 × partially compliant) / findings with evidence`; exclude insufficient-evidence findings.

### Authentication and tenant security

- Provide login for two sample organizations, Organization A and Organization B.
- Support Admin and User roles.
- Scope document listing, retrieval, questions, and assessments to the authenticated user's organization.
- Reject attempts to read or retrieve another organization's documents, including requests that bypass the UI.
- Treat tenant scoping as a backend/service invariant, not merely a Streamlit filtering rule.

### Dashboard

Display total uploaded documents, total assessments, counts for all four finding statuses, and an overall compliance percentage. Define the percentage formula and treatment of insufficient evidence in the implementation before presenting it as a metric.

## Acceptance scenarios from the challenge

1. Log in and upload a PDF or DOCX policy.
2. Upload or select a compliance framework.
3. Observe extraction, chunking, and embedding processing status.
4. Ask a question and receive a grounded answer with source references.
5. Run a compliance assessment and inspect status, evidence, gap, recommendation, and source for findings.
6. Log in to the other organization and verify its documents are isolated.
7. Review dashboard totals and compliance metrics.

## Non-functional and submission requirements

- Deliver a usable application rather than a UI-only prototype.
- Explain architecture and technology choices, document the data model, and describe the application interfaces.
- Keep AI development prompts, important design choices, code review/modification examples, issues and fixes, and validation records in `docs/ai-development-log.md`.
- Provide setup and demo instructions as implementation becomes available.
- Be prepared to explain ingestion, retrieval, embeddings, tenant security, and code validation.
