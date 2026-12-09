"""Streamlit entry point for the AI Compliance and Document Intelligence Assistant."""

import streamlit as st

from compliance_assistant.auth import (
    Role,
    UserContext,
    authenticate,
    demo_auth_setup_error,
)
from compliance_assistant.config import get_settings
from compliance_assistant.assessment import AssessmentError, run_assessment
from compliance_assistant.assessment_store import list_assessments
from compliance_assistant.documents import (
    DocumentProcessingError,
    ingest_document,
    list_documents,
)
from compliance_assistant.qa import answer_question


def render_assessment(assessment):
    """Show a compact summary and traceable evidence for one assessment."""

    counts = assessment["counts"]
    columns = st.columns(5)
    metric_values = [
        ("Compliant", counts["Compliant"]),
        ("Partially compliant", counts["Partially Compliant"]),
        ("Non-compliant", counts["Non-Compliant"]),
        ("Insufficient evidence", counts["Insufficient Evidence"]),
        ("Compliance", f"{assessment['compliance_percentage']:.1f}%"),
    ]
    for column, (label, value) in zip(columns, metric_values):
        column.metric(label, value)
    st.caption(
        "Compliance score = (compliant + 0.5 × partially compliant) ÷ "
        "findings with evidence. Insufficient-evidence findings are excluded."
    )

    for finding in assessment["findings"]:
        title = f"{finding['status']} · {finding['requirement_id']}"
        with st.expander(title):
            st.markdown(f"**Requirement**\n\n{finding['requirement']}")
            for source in finding.get("framework_sources", []):
                st.caption(
                    f"Framework source [{source['reference']}]: "
                    f"{source['filename']} — {source['location']}"
                )
            st.markdown(f"**Finding**\n\n{finding['explanation']}")
            st.markdown(f"**Recommended action**\n\n{finding['recommendation']}")
            for evidence in finding["evidence"]:
                st.markdown(
                    f"**[{evidence['reference']}] {evidence['filename']}** "
                    f"— {evidence['location']}"
                )
                st.write(evidence["text"])

st.set_page_config(
    page_title="Compliance Assistant",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

settings = get_settings()
login_error = False
setup_error = demo_auth_setup_error()
current_user = st.session_state.get("current_user")
if not isinstance(current_user, UserContext):
    current_user = None

with st.sidebar:
    st.title("🛡️ Compliance Assistant")
    st.caption("Policy intelligence and compliance review")

    if current_user is None:
        st.subheader("Sign in")
        if setup_error:
            st.warning(setup_error)
        else:
            with st.form("login_form"):
                username = st.text_input("Username", autocomplete="username")
                password = st.text_input(
                    "Demo password",
                    type="password",
                    autocomplete="current-password",
                    max_chars=1024,
                )
                login_submitted = st.form_submit_button("Sign in", use_container_width=True)

            if login_submitted:
                signed_in_user = authenticate(username, password)
                if signed_in_user is not None:
                    st.session_state["current_user"] = signed_in_user
                    st.rerun()
                login_error = True

            if login_error:
                st.error("Sign-in failed. Check the username and password.")
            st.caption(
                "Sample users: `org-a-admin`, `org-a-user`, `org-b-admin`, "
                "`org-b-user`. They share the local `DEMO_PASSWORD`."
            )
    else:
        st.caption(f"Signed in as **{current_user.username}**")
        st.caption(
            f"{current_user.organization_name} · {current_user.role.value}"
        )
        if st.button("Sign out", use_container_width=True):
            st.session_state.pop("current_user", None)
            st.rerun()
        st.divider()
        page = st.radio(
            "Workspace",
            ["Dashboard", "Documents", "Ask documents", "Assessments"],
            label_visibility="collapsed",
        )
        st.caption("Module 2 · Authentication and tenant scope")

if current_user is None:
    st.title("Sign in to your organization")
    st.write(
        "Use one of the sample accounts to enter its organization-scoped workspace. "
        "The demo password is configured locally and is not included in the repository."
    )
    st.stop()

if page == "Dashboard":
    st.title("Compliance dashboard")
    st.caption(
        f"Summary for {current_user.organization_name} · {current_user.role.value}"
    )
    try:
        dashboard_documents = list_documents(current_user)
        dashboard_assessments = list_assessments(current_user)
        all_findings = [
            finding
            for assessment in dashboard_assessments
            for finding in assessment["findings"]
        ]
        counts = {
            status: sum(1 for finding in all_findings if finding["status"] == status)
            for status in (
                "Compliant",
                "Partially Compliant",
                "Non-Compliant",
                "Insufficient Evidence",
            )
        }
        evidence_count = (
            counts["Compliant"]
            + counts["Partially Compliant"]
            + counts["Non-Compliant"]
        )
        compliance = (
            (counts["Compliant"] + 0.5 * counts["Partially Compliant"])
            / evidence_count
            * 100
            if evidence_count
            else None
        )

        summary_cols = st.columns(3)
        summary_cols[0].metric("Documents", len(dashboard_documents))
        summary_cols[1].metric("Assessments", len(dashboard_assessments))
        summary_cols[2].metric(
            "Compliance",
            f"{compliance:.1f}%" if compliance is not None else "—",
        )
        finding_cols = st.columns(4)
        finding_labels = [
            ("Compliant", counts["Compliant"]),
            ("Partially compliant", counts["Partially Compliant"]),
            ("Non-compliant", counts["Non-Compliant"]),
            ("Insufficient evidence", counts["Insufficient Evidence"]),
        ]
        for column, (label, value) in zip(finding_cols, finding_labels):
            column.metric(label, value)

        st.caption(
            "Score = (compliant + 0.5 × partially compliant) ÷ findings with evidence. "
            "Insufficient-evidence findings are excluded."
        )
        if not dashboard_assessments:
            st.info(
                "Upload a policy and framework, then run an assessment to populate "
                "this dashboard."
            )
    except Exception as exc:
        st.error(f"Could not load this organization's dashboard: {exc}")

elif page == "Documents":
    st.title("Documents")
    st.caption(
        f"Files and search results in this workspace are scoped to "
        f"{current_user.organization_name}."
    )

    if current_user.role.value == "Admin":
        with st.container(border=True):
            st.subheader("Upload a document")
            uploaded_file = st.file_uploader(
                "Choose a PDF or DOCX file",
                type=["pdf", "docx"],
                help="Maximum file size: 20 MB. Scanned PDFs need OCR before upload.",
            )
            document_kind = st.selectbox(
                "Document type", ["Policy", "Reference framework"]
            )
            if st.button(
                "Process and store document",
                type="primary",
                disabled=uploaded_file is None,
            ):
                try:
                    with st.status(
                        "Extracting, chunking, embedding, and indexing...",
                        expanded=True,
                    ) as status:
                        try:
                            record = ingest_document(
                                user=current_user,
                                filename=uploaded_file.name,
                                file_bytes=uploaded_file.getvalue(),
                                document_kind=document_kind,
                            )
                            status.update(
                                label="Document indexed successfully",
                                state="complete",
                                expanded=False,
                            )
                        except Exception:
                            status.update(
                                label="Document processing failed",
                                state="error",
                                expanded=True,
                            )
                            raise
                    st.success(
                        f"Stored **{record.filename}** as {record.document_kind} "
                        f"({record.chunk_count} chunks)."
                    )
                except (DocumentProcessingError, PermissionError, RuntimeError) as exc:
                    st.error(f"Upload failed: {exc}")
                except Exception as exc:
                    st.error(f"Upload failed while preparing local AI services: {exc}")
    else:
        st.info("Ask an organization Admin to upload policy or framework documents.")

    st.subheader("Organization documents")
    try:
        records = list_documents(current_user)
        if records:
            st.table(
                [
                    {
                        "File": record.filename,
                        "Type": record.document_kind,
                        "Status": record.status,
                        "Chunks": record.chunk_count,
                    }
                    for record in records
                ]
            )
        else:
            st.info("No documents have been uploaded to this organization yet.")
    except Exception as exc:
        st.error(f"Could not load the organization document list: {exc}")

elif page == "Ask documents":
    st.title("Ask documents")
    st.caption(
        f"Answers use retrieved passages from {current_user.organization_name} only."
    )
    if not settings.has_llm_credentials:
        st.warning(
            f"Add `{settings.llm_api_key_env_name}` to your local `.env` file "
            "to ask questions."
        )
    else:
        history_key = f"document_chat_{current_user.user_id}"
        history = st.session_state.setdefault(history_key, [])
        for item in history:
            with st.chat_message(item["role"]):
                st.markdown(item["content"])
                if item.get("sources"):
                    with st.expander("Retrieved source excerpts"):
                        for source in item["sources"]:
                            st.markdown(
                                f"**[{source['reference']}] {source['filename']}** "
                                f"— {source['location']}"
                            )
                            st.write(source["text"])

        question = st.chat_input(
            "Ask a question about your organization's documents",
            max_chars=1000,
        )
        if question:
            history.append({"role": "user", "content": question})
            with st.chat_message("user"):
                st.markdown(question)

            with st.chat_message("assistant"):
                try:
                    with st.spinner("Searching your documents..."):
                        result = answer_question(current_user, question)
                    st.markdown(result.answer)
                    source_items = [
                        {
                            "reference": source.reference,
                            "filename": source.filename,
                            "location": source.location,
                            "text": source.text,
                        }
                        for source in result.sources
                    ]
                    if source_items:
                        with st.expander("Retrieved source excerpts"):
                            for source in source_items:
                                st.markdown(
                                    f"**[{source['reference']}] {source['filename']}** "
                                    f"— {source['location']}"
                                )
                                st.write(source["text"])
                except Exception as exc:
                    answer = f"I couldn't complete that question: {exc}"
                    source_items = []
                    st.error(answer)
                else:
                    answer = result.answer

            history.append(
                {"role": "assistant", "content": answer, "sources": source_items}
            )

elif page == "Assessments":
    st.title("Compliance assessments")
    st.caption(
        f"Assessments and history are scoped to {current_user.organization_name}."
    )

    if current_user.role == Role.ADMIN:
        if not settings.has_llm_credentials:
            st.warning(
                f"Add `{settings.llm_api_key_env_name}` to your local `.env` file "
                "to run an assessment."
            )
        try:
            documents = list_documents(current_user)
        except Exception as exc:
            documents = []
            st.error(f"Could not load this organization's documents: {exc}")
        policy_documents = {
            record.document_id: record
            for record in documents
            if record.document_kind == "Policy"
        }
        framework_documents = {
            record.document_id: record
            for record in documents
            if record.document_kind == "Reference framework"
        }

        if not policy_documents or not framework_documents:
            st.info(
                "Upload one policy and one reference framework in **Documents** "
                "before running an assessment."
            )
        else:
            with st.form("assessment_form"):
                policy_id = st.selectbox(
                    "Policy to assess",
                    options=list(policy_documents),
                    format_func=lambda value: (
                        f"{policy_documents[value].filename} · {value[:8]}"
                    ),
                )
                framework_id = st.selectbox(
                    "Reference framework",
                    options=list(framework_documents),
                    format_func=lambda value: (
                        f"{framework_documents[value].filename} · {value[:8]}"
                    ),
                )
                submit_assessment = st.form_submit_button(
                    "Run assessment",
                    type="primary",
                    disabled=not settings.has_llm_credentials,
                )

            if submit_assessment:
                try:
                    with st.status(
                        "Processing framework and checking policy evidence in batches...",
                        expanded=True,
                    ) as status:
                        try:
                            result = run_assessment(
                                current_user,
                                policy_document_id=policy_id,
                                framework_document_id=framework_id,
                                progress_callback=lambda label: status.update(
                                    label=label, state="running", expanded=True
                                ),
                            )
                            status.update(
                                label="Assessment completed",
                                state="complete",
                                expanded=False,
                            )
                        except Exception:
                            status.update(
                                label="Assessment failed",
                                state="error",
                                expanded=True,
                            )
                            raise
                    st.success("Assessment results are saved for this organization.")
                except (AssessmentError, PermissionError, RuntimeError) as exc:
                    st.error(f"Could not complete the assessment: {exc}")
                except Exception as exc:
                    st.error(f"Could not complete the assessment: {exc}")
    else:
        st.info("Ask an organization Admin to run an assessment.")

    st.subheader("Assessment history")
    try:
        assessments = list_assessments(current_user)
        if not assessments:
            st.info("No assessments have been saved for this organization yet.")
        for assessment in assessments:
            label = (
                f"{assessment['policy_filename']} against "
                f"{assessment['framework_filename']} · "
                f"{assessment['created_at'][:16].replace('T', ' ')} UTC"
            )
            with st.expander(label, expanded=False):
                render_assessment(assessment)
    except Exception as exc:
        st.error(f"Could not load assessment history: {exc}")
