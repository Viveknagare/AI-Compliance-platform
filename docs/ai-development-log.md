# AI Development Log

Maintain this file during implementation so the development process can be explained during the technical evaluation. Record only prompts actually used, code that was actually reviewed or changed, and checks that were actually performed.

## Initial project decisions

- The user selected Streamlit for the frontend, ChromaDB for vector storage, LangChain for RAG, and Groq's OpenAI-compatible API for model access.
- The attached challenge brief supplies the functional and submission requirements. Its suggested stack is optional and does not override the user's choices.
- The initial work created planning Markdown before application code, as requested.

## Prompts and AI-assisted work

| Date | Tool | Prompt or task | Code/doc generated | Review or modifications |
| --- | --- | --- | --- | --- |
| 2026-12-09 | Codex | Read the attached challenge and create Markdown planning documents first, honoring the requested stack | Project README and four planning documents | Requirements were extracted from the brief and separated from user-selected technology decisions; review further entries as modules are implemented |
| 2026-12-09 | Codex | Start the first application module | Streamlit entry point, configuration module, dependency list, ignore rules, and setup docs | Kept service pages explicit placeholders; credentials are environment-only and the chat client is created lazily |
| 2026-12-09 | Codex | Add local demonstration login and tenant/role guards | Argon2id-hashed sample accounts, Streamlit login/logout, immutable user context, and authorization helpers | Four sample identities share an environment-configured local password; the password is not embedded in source |
| 2026-12-09 | Codex | Add a simple PDF/DOCX ingestion flow | Admin upload page, text extraction, chunking, Chroma's local default embeddings, persistence, and organization-scoped document listing | Chroma's default model avoids a separate embedding API key; first model download requires internet |
| 2026-12-09 | Codex | Add grounded document Q&A | LangChain retrieval with tenant filter, Groq answer generation, source labels/excerpts, and session-scoped chat history | Empty workspaces return an upload instruction without calling Groq; no unsupported-answer guarantee is claimed without runtime evaluation |
| 2026-12-09 | Codex | Add framework-to-policy assessment | Framework requirement extraction, per-requirement evidence retrieval, finding validation, SQLite history, and assessment review UI | Findings cite only retrieved evidence IDs; missing/invalid evidence references become Insufficient Evidence |
| 2026-12-09 | Codex | Finish the prototype dashboard and improve assessment speed | Organization-scoped dashboard totals and batched Chroma requirement retrieval; cached Chroma and Groq clients | No extra services or dependencies; batch Chroma query accepts multiple query texts with shared metadata filters |
| 2026-12-09 | Codex | Expand assessment for the full SEBI CSCRF framework after the prior 50,000-character limit blocked it | Framework extraction in approximately 12,000-character batches; Chroma retrieval and finding generation in groups of ten requirements | Removed the artificial whole-framework/25-requirement caps; larger frameworks still require multiple Groq calls and may take longer |
| 2026-12-09 | Codex | Fix malformed assessment JSON responses | Reduced extraction batch size and requested JSON-object output, with app-side validation of generated fields and references | Parse errors now identify whether Groq truncated requirement extraction or finding generation |
| 2026-12-09 | Codex | Fix assessment TypeError reporting an unhashable `SystemMessage` | Flattened the framework extraction prompt to the message list format expected by LangChain | Python compilation and diff whitespace check passed; no live assessment was run |
| 2026-12-09 | Codex | Resolve Groq 400 errors from schema-validation failures | Replaced JSON Schema response mode with JSON-object mode while retaining application validation | Python compilation and diff whitespace check passed; no live Groq call was run |
| 2026-12-09 | Codex | Handle Groq truncation while extracting CSCRF requirements | Added adaptive splitting of only the truncated framework batch, retaining source labels and deduplicating extracted requirements | Python compilation and diff whitespace check passed; full-framework assessment remains unverified |
| 2026-12-09 | Codex | Raise the Groq output budget after GPT-OSS stopped at 2,048 completion tokens | Set an 8,192-token completion budget and low reasoning effort for GPT-OSS; convert LangChain length-limit parse errors into batch retries | Python compilation and diff whitespace check passed; live assessment remains unverified |
| 2026-12-09 | Codex | Improve long CSCRF assessment feedback and reduce avoidable calls | Added visible stage and batch progress, increased extraction batches to 12,000 characters with adaptive retry, and increased Chroma query groups to 25 | Python compilation and diff whitespace check passed; full assessment timing remains unverified |
| 2026-12-09 | Codex | Switch LLM provider to OpenAI after Groq quota/output limits blocked the demo | Added provider selection and OpenAI API key/model configuration; defaulted the local demo to `gpt-6-luna` with low reasoning effort | The API key remains only in the ignored local `.env`; no live API call was made |
| 2026-12-09 | Codex | Create the architecture diagram requested by the challenge requirements | Added a standalone SVG showing UI, tenant-scoped services, local Chroma/SQLite, embeddings, and OpenAI/Groq paths; embedded it in the architecture document and linked it from README | Parsed the SVG as XML; no layout render check was performed |

## Architecture and implementation decisions

- **UI:** Streamlit.
- **Vector database:** ChromaDB.
- **RAG framework:** LangChain.
- **LLM API:** OpenAI is the active provider for the demo; Groq remains an optional provider. Credentials belong in environment configuration.
- **Chat client:** LangChain `ChatOpenAI` uses `OPENAI_API_KEY` and configurable `OPENAI_MODEL` for OpenAI, or Groq's OpenAI-compatible endpoint with `GROQ_API_KEY` and `GROQ_MODEL` when selected.
- **App shell:** top-level Streamlit entry point with Dashboard, Documents, Ask documents, and Assessments navigation.
- **Demo identity:** four in-memory accounts map to two organizations and two roles. `DEMO_PASSWORD` is required and at least 12 characters; each account gets a separately salted Argon2id hash when the process starts. This supports a coding challenge demo, not production user lifecycle or identity management.
- **Authorization:** services receive a `UserContext`, use organization-scope checks and Admin-only write checks, generate Chroma filters from that identity, and verify returned vector metadata. Ingestion, Q&A, and assessment code apply these helpers.
- **Password hashing choice:** used Argon2id following OWASP's password storage guidance: [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html).
- **Ingestion:** PDF pages and DOCX headings/paragraphs/tables retain source metadata; 900-character chunks with 120-character overlap are embedded locally and stored in a persistent Chroma collection. Upload is Admin-only, capped at 20 MB, and metadata/results are scoped and checked against the session organization.
- **Embeddings:** use Chroma's default local MiniLM embedding function through LangChain's Chroma integration. Model files download on first use and are cached locally; no extra model package or API credential is required. Chroma's default embedding behavior is documented in its [embedding guide](https://docs.trychroma.com/docs/embeddings/embedding-functions#default-all-minilm-l6-v2).
- **Q&A:** retrieve up to five chunks using the authenticated user's organization filter, verify each chunk's organization metadata again, and instruct the selected model to answer only from supplied excerpts with `[S#]` citations. The UI displays the returned excerpts and source locations. No conversation history is sent to the model provider.
- **Assessment:** an Admin selects one policy and one framework. The selected model extracts requirements from framework content; Chroma returns up to two tenant- and policy-scoped passages per requirement; the selected model generates allowed status, explanation, recommendation, and evidence IDs. The app validates status and evidence references, then persists findings in SQLite.
- **Assessment history:** local SQLite at `data/metadata.sqlite3`, with reads and writes scoped by authenticated organization. Dashboard formula: `(compliant + 0.5 × partially compliant) / (compliant + partially compliant + non-compliant)`; insufficient evidence is excluded.
- **Prototype scope:** keep the local demo to upload, Q&A, assessment review, and dashboard. Chroma and chat clients are cached within the app process, and assessment requirement searches are sent in batches to reduce repeated local embedding work. See the [Chroma batch query guide](https://docs.trychroma.com/docs/querying-collections/query-and-get).
- **Metadata database:** SQLite stores completed assessment history; Chroma metadata stores document records and chunks.
- **Tenant authorization:** enforce organization scope in service operations and retrieval, with metadata filters as an additional control.

## Issues and resolutions

| Date | Issue | Resolution |
| --- | --- | --- |
| 2026-12-09 | Assessment rejected the large CSCRF framework under a 50,000-character demo cap | Replaced the single prompt path with document and requirement batches; runtime assessment with the complete CSCRF remains unverified |

## Validation record

| Date | Area | Check performed | Result |
| --- | --- | --- | --- |
| 2026-12-09 | Challenge brief | Read text and tables from the supplied DOCX | Requirements and technology options captured in `docs/requirements.md` |
| 2026-12-09 | Application | At the time of the initial planning documents, no application behavior had been implemented or validated | Superseded by the Module 1 entry below |
| 2026-12-09 | Module 1 | No Streamlit startup or live Groq call performed | Implemented files are ready for local setup; runtime verification remains pending |
| 2026-12-09 | Module 2 | No interactive login or cross-tenant document request performed | Login and authorization helpers are implemented; end-to-end document enforcement now exists in Module 3 but remains unverified |
| 2026-12-09 | Module 3 | No live PDF/DOCX upload or Chroma read performed | Ingestion and tenant-scoped listing are implemented; model download and end-to-end behavior remain to be verified |
| 2026-12-09 | Module 4 | No live retrieval or Groq call performed | Q&A implementation is in place; relevance, citation accuracy, and the model's insufficient-evidence behavior remain to be verified |
| 2026-12-09 | Module 5 | No live assessment, SQLite persistence, or history read performed | Assessment implementation is in place; model quality and tenant-scoped persistence remain to be verified |
| 2026-12-09 | Module 6 | No live dashboard session performed | Dashboard aggregates the organization-scoped stores in code; runtime values remain unverified |
| 2026-12-09 | Prototype code | Compiled Python modules and ran `git diff --check` | Both checks passed; no app session or live model request was run |
