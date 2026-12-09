"""Small SQLite store for organization-scoped compliance assessment history."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from compliance_assistant.auth import Role, UserContext, require_authenticated_user, require_role
from compliance_assistant.config import get_settings


def _database_path() -> Path:
    chroma_path = Path(get_settings().chroma_persist_directory).expanduser()
    return chroma_path.parent / "metadata.sqlite3"


def _connect() -> sqlite3.Connection:
    path = _database_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS assessments (
            assessment_id TEXT PRIMARY KEY,
            organization_id TEXT NOT NULL,
            created_at TEXT NOT NULL,
            policy_document_id TEXT NOT NULL,
            policy_filename TEXT NOT NULL,
            framework_document_id TEXT NOT NULL,
            framework_filename TEXT NOT NULL,
            findings_json TEXT NOT NULL,
            compliant_count INTEGER NOT NULL,
            partial_count INTEGER NOT NULL,
            non_compliant_count INTEGER NOT NULL,
            insufficient_count INTEGER NOT NULL,
            compliance_percentage REAL NOT NULL
        )
        """
    )
    connection.commit()
    return connection


def save_assessment(
    user: UserContext | None,
    policy_document_id: str,
    policy_filename: str,
    framework_document_id: str,
    framework_filename: str,
    findings: list[dict[str, Any]],
) -> dict[str, Any]:
    """Persist a completed assessment under the authenticated organization."""

    current_user = require_role(user, Role.ADMIN)
    counts = {
        "Compliant": 0,
        "Partially Compliant": 0,
        "Non-Compliant": 0,
        "Insufficient Evidence": 0,
    }
    for finding in findings:
        counts[finding["status"]] += 1
    evidence_count = (
        counts["Compliant"]
        + counts["Partially Compliant"]
        + counts["Non-Compliant"]
    )
    percentage = (
        (counts["Compliant"] + 0.5 * counts["Partially Compliant"])
        / evidence_count
        * 100
        if evidence_count
        else 0.0
    )
    assessment = {
        "assessment_id": str(uuid4()),
        "organization_id": current_user.organization_id,
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "policy_document_id": policy_document_id,
        "policy_filename": policy_filename,
        "framework_document_id": framework_document_id,
        "framework_filename": framework_filename,
        "findings": findings,
        "counts": counts,
        "compliance_percentage": round(percentage, 1),
    }

    with closing(_connect()) as connection:
        connection.execute(
            """INSERT INTO assessments (
                assessment_id, organization_id, created_at,
                policy_document_id, policy_filename,
                framework_document_id, framework_filename, findings_json,
                compliant_count, partial_count, non_compliant_count,
                insufficient_count, compliance_percentage
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                assessment["assessment_id"],
                assessment["organization_id"],
                assessment["created_at"],
                policy_document_id,
                policy_filename,
                framework_document_id,
                framework_filename,
                json.dumps(findings, ensure_ascii=False),
                counts["Compliant"],
                counts["Partially Compliant"],
                counts["Non-Compliant"],
                counts["Insufficient Evidence"],
                assessment["compliance_percentage"],
            ),
        )
        connection.commit()
    return assessment


def list_assessments(user: UserContext | None) -> list[dict[str, Any]]:
    """Read assessment history only for the authenticated organization."""

    current_user = require_authenticated_user(user)
    with closing(_connect()) as connection:
        rows = connection.execute(
            """SELECT * FROM assessments
               WHERE organization_id = ? ORDER BY created_at DESC""",
            (current_user.organization_id,),
        ).fetchall()

    assessments = []
    for row in rows:
        assessments.append(
            {
                "assessment_id": row["assessment_id"],
                "organization_id": row["organization_id"],
                "created_at": row["created_at"],
                "policy_document_id": row["policy_document_id"],
                "policy_filename": row["policy_filename"],
                "framework_document_id": row["framework_document_id"],
                "framework_filename": row["framework_filename"],
                "findings": json.loads(row["findings_json"]),
                "counts": {
                    "Compliant": row["compliant_count"],
                    "Partially Compliant": row["partial_count"],
                    "Non-Compliant": row["non_compliant_count"],
                    "Insufficient Evidence": row["insufficient_count"],
                },
                "compliance_percentage": row["compliance_percentage"],
            }
        )
    return assessments
