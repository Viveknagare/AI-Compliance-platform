# Prototype Architecture

## Overview

The application will use Streamlit as its UI over Python application services. LangChain will connect document processing and retrieval to ChromaDB and the configured OpenAI or Groq chat API. Services should own security and validation rules so they apply regardless of which Streamlit page invokes them.

## Architecture diagram

![AI Compliance Assistant architecture diagram](architecture-diagram.svg)

The SVG is a standalone diagram for the coding challenge submission. The Mermaid flow below remains the editable high-level source.

```mermaid
flowchart TD
    U[User] --> UI[Streamlit UI]
    UI --> AUTH[Authentication and role service]
    UI --> DOC[Document ingestion service]
    UI --> QA[Question answering service]
    UI --> ASSESS[Compliance assessment service]
    UI --> DASH[Dashboard queries]
    DOC --> EXTRACT[PDF and DOCX extraction]
    EXTRACT --> CHUNK[Chunk with page and section metadata]
    CHUNK --> EMBED[Local MiniLM embeddings]
    EMBED --> VDB[(ChromaDB local vector store)]
    QA --> RETRIEVE[Tenant-filtered retrieval]
    ASSESS --> RETRIEVE
    RETRIEVE --> VDB
    QA --> LLM[LangChain ChatOpenAI]
    ASSESS --> LLM
    LLM --> PROVIDER[OpenAI active; Groq optional]
    DOC --> VDB
    ASSESS --> SQL[(SQLite assessment history)]
    DASH --> VDB
    DASH --> SQL
    AUTH -. organization and role scope .-> DOC
    AUTH -. organization and role scope .-> QA
    AUTH -. organization and role scope .-> ASSESS
    AUTH -. organization and role scope .-> DASH
```

The prototype runs its Streamlit app, Chroma store, and SQLite history locally. Only prompt context needed for model responses is sent to the selected LLM API.

## Main components

- **Streamlit UI:** login, upload and status views, document Q&A, assessment review, and dashboard.
- **Authentication and authorization:** resolve a user identity, organization, and role; expose authorization checks to every service operation.
- **Ingestion:** validate PDF/DOCX files, extract text and source locations, split into chunks, use Chroma's built-in local MiniLM embeddings through the LangChain Chroma integration, and index content plus document metadata in ChromaDB.
- **Retrieval and Q&A:** require organization scope, retrieve relevant chunks, call the configured chat model with grounded context, and return source references.
- **Assessment:** extract requirements from a selected framework, retrieve evidence only from a selected policy, and produce structured findings with source references.
- **Metadata store:** ChromaDB holds document chunks and source/tenant metadata. SQLite stores completed assessment history; users and organizations remain local demo identities.
- **Dashboard:** derive counts and the compliance percentage from persisted assessment data.

## Data flow

### Ingestion

1. Authenticate the user and obtain their organization and role.
2. Validate file type and size, then create a document record scoped to the organization.
3. Extract text and source locations from PDF or DOCX. Scanned PDFs require OCR and are reported as unreadable in this simple demo.
4. Split text while retaining document ID, organization ID, page/section, and chunk identifiers.
5. Generate local default MiniLM embeddings and write vectors with the same ownership metadata.
6. Show processing progress in the UI and store a completed status with each indexed chunk; display a clear error if extraction or indexing fails.

### RAG question answering

1. Authenticate and resolve organization scope.
2. If the organization has no documents, return a clear upload instruction without calling the model.
3. Search only that organization's chunks using a Chroma metadata filter and validate the organization metadata on every returned result.
4. Provide up to five retrieved passages to the configured model with instructions to ground the answer, cite source labels, and report insufficient evidence.
5. Return the answer, plus source excerpts with document and page/section references from retrieved chunk metadata.

### Compliance assessment

1. An Admin chooses one policy and one reference framework from their organization's document list.
2. Group framework chunks into approximately 12,000-character batches and ask the model to extract explicit requirements from each batch, preserving page references; if the model truncates extraction, split that batch further and retry.
3. Submit requirement groups of 25 to Chroma, filtered to the selected policy and organization, returning up to two evidence chunks per requirement; then recheck organization and document ownership.
4. Ask the model to assess groups of ten requirements and return one allowed status, explanation, recommendation, and evidence IDs for each.
5. Validate every status and evidence ID, make missing or invalid evidence insufficient, then save findings in SQLite under the organization ID.

There is no whole-framework character or 25-requirement cap in the assessment flow. Processing time grows with the number of framework batches and requirements. Compliance is `(compliant + 0.5 × partially compliant) / findings with evidence`; insufficient-evidence findings are excluded.

### Dashboard

The Streamlit dashboard reads the signed-in organization's Chroma document list and SQLite assessment history. It shows document/assessment totals, counts for the four finding statuses, and the same evidence-weighted compliance percentage used on assessment results.

## Tenant isolation and roles

The local demo has four usernames: `org-a-admin`, `org-a-user`, `org-b-admin`, and `org-b-user`. They map to the two sample organizations and Admin/User roles. For the demo, all four accounts share a `DEMO_PASSWORD` configured outside source control. The password must be at least 12 characters and is never stored in plaintext; an Argon2id hash with a unique generated salt is built for each account at process startup. This local identity list is not persistent and is not a production authentication system.

Every document and vector chunk carries an organization identifier. All listing, search, assessment, and source-resolution operations must receive the authenticated `UserContext` from the server-side session. Do not trust an organization ID supplied by a form or query as authorization. Admins may upload, modify, or remove documents and run assessments for their organization. Users may read their organization's documents, ask questions, and review assessments. Cross-tenant access must be rejected even when a caller supplies another tenant's document or chunk identifier.

The authorization helpers require an authenticated context, check organization ownership, enforce Admin-only document writes, create a Chroma metadata filter from the authenticated organization, and validate ownership on returned vector metadata. ChromaDB metadata filters are one part of isolation, not the only check. Document, Q&A, and assessment services use these helpers before source access and after search. This local demo stores vectors in persistent Chroma and completed assessment history in SQLite; both are local files and are not a production multi-user deployment design.

## Initial data model

| Entity | Important fields |
| --- | --- |
| Organization | `id`, `name` |
| User | `id`, `username`, password hash, `organization_id`, role, active state |
| Document | `id`, `organization_id`, filename, type, kind (policy or framework), status, timestamps, error summary |
| Chunk | vector ID, `document_id`, `organization_id`, text, page/section metadata |
| Framework requirement | framework document/version, requirement ID, text, source location |
| Assessment | `id`, `organization_id`, framework reference, policy selection, status, timestamps, finding counts, compliance percentage |
| Finding | assessment ID, requirement text and framework source, status, evidence excerpts, gap explanation, recommendation, source chunk/document references |

## Configuration and secrets

Store the selected provider's API key, configurable model name, and local demo password in environment variables or a local ignored `.env` file. Chroma's default local MiniLM embedding model is downloaded on first upload and cached locally. Never store secrets in Markdown, source control, ChromaDB metadata, or uploaded-document records. `.env.example` contains variable names and non-secret defaults only.
