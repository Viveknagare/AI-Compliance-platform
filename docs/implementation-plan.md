# Module by Module Implementation Plan

Build one usable, reviewable module at a time. Update this plan and the relevant documentation as decisions become concrete. The challenge's six-to-eight-hour estimate is a time allocation, not permission to omit core behavior; prioritize a demonstrable end-to-end path.

## 0. Planning documents

- [x] Record user-selected stack and challenge requirements.
- [x] Draft proposed architecture, tenant boundaries, and initial data model.
- [x] Establish module sequence and AI development log.

**Complete when:** project scope and key design choices are visible in Markdown before implementation begins.

## 1. Application skeleton and configuration

- [x] Create the Streamlit entry point and Python package layout.
- [x] Add dependency and environment configuration for ChromaDB, LangChain, document parsing, and OpenAI/Groq chat APIs.
- [x] Add safe configuration loading and a `.env.example`; exclude real secrets and local stores from Git.
- [x] Add an initial navigation shell and readable setup instructions.

**Complete when:** the application starts locally with clear missing-configuration feedback and no embedded credentials. The app shell and configuration are implemented; manual startup was not performed in this step.

## 2. Authentication and organization scoping

- [x] Add sample Organization A and B identities with Admin and User roles.
- [x] Implement password hashing for local demo login.
- [x] Add authorization helpers for authentication, roles, document reads/writes, and Chroma tenant filters.
- [x] Make cross-organization access fail at the service authorization layer.

**Complete when:** each sample user can log in and document access is scoped by server-resolved organization identity. The login and service guards are implemented; persisted document and retrieval flows apply tenant filters and verify result ownership, but have not been live-tested.

## 3. Document ingestion

- [x] Accept PDF and DOCX up to 20 MB.
- [x] Extract text with page/section source locations; include DOCX table text.
- [x] Chunk content, generate Chroma's default local MiniLM embeddings, and index in ChromaDB with tenant and source metadata.
- [x] Persist document metadata and completed processing status; surface errors in Streamlit.

**Complete when:** an uploaded document reaches a visible completed state and its chunks can be found only within its organization. The upload flow and scoped document listing are implemented; live embedding download, ingestion, and cross-organization checks have not been run.

## 4. Grounded document Q&A

- [x] Retrieve relevant chunks with organization-scoped filters and verify each result's tenant metadata.
- [x] Call the configured provider through LangChain's OpenAI-compatible client.
- [x] Return concise grounded answers, source excerpts and references, and an insufficient-evidence response.

**Complete when:** a user can ask about uploaded material and inspect the source passages used. The Q&A page and service are implemented; live retrieval and provider response behavior remain unverified.

## 5. Framework and compliance assessment

- [x] Select a reference framework and policy from the organization's document library.
- [x] Extract requirements from actual framework chunks.
- [x] Retrieve policy evidence per requirement and generate structured findings.
- [x] Validate the four allowed statuses and evidence references; persist findings with recommendations.

**Complete when:** an assessment reflects the selected policy and framework content, and every finding can be traced to its requirement and evidence sources. The assessment flow and SQLite history are implemented; live model output and persisted behavior remain unverified.

## 6. Dashboard and review experience

- [x] Display document and assessment totals and all four finding counts.
- [x] Define and show the compliance percentage calculation, excluding insufficient evidence.
- [x] Provide an assessment view with evidence and source references.

**Complete when:** dashboard values are derived from persisted organization-scoped records. The dashboard is implemented; runtime values remain unverified.

## 7. Security, validation, and handoff

- Exercise both organization accounts, role restrictions, direct service calls, and source lookups.
- Record validation steps and outcomes in the AI development log; do not claim checks that were not performed.
- Finish README setup, architecture, data model, interface/API documentation, and demo script.
- Prepare sample documents and a recorded demonstration if feasible within the project scope.

**Complete when:** the required demonstration scenarios are reproducible and submission documentation describes the actual implementation.

## Working cadence

For each module, document its interfaces and decisions, implement it, inspect behavior manually or with focused checks, record issues and resolutions, and only then proceed. Keep generated or assisted code understandable enough to explain during the technical walkthrough.
