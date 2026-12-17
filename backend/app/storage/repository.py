import json
from datetime import datetime, timezone
from typing import Any, Optional

from app.storage.database import db_cursor


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def generate_lecture_id() -> str:
    date_prefix = datetime.now(timezone.utc).strftime("lec_%Y%m%d_")
    with db_cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM lectures WHERE id LIKE ?", (f"{date_prefix}%",))
        count = cur.fetchone()[0]
    for offset in range(count + 1, count + 1000):
        candidate = f"{date_prefix}{offset:03d}"
        with db_cursor() as cur:
            cur.execute("SELECT 1 FROM lectures WHERE id = ?", (candidate,))
            if cur.fetchone() is None:
                return candidate
    raise RuntimeError("Could not allocate a lecture id.")


def create_lecture(lecture_id: str, source_language: str, target_language: str, subject: Optional[str] = None) -> None:
    now = utc_now_iso()
    with db_cursor() as cur:
        cur.execute(
            "INSERT INTO lectures (id, created_at, updated_at, subject, source_language, target_language, status) VALUES (?, ?, ?, ?, ?, ?, 'active')",
            (lecture_id, now, now, subject, source_language, target_language),
        )


def get_lecture(lecture_id: str) -> Optional[dict[str, Any]]:
    with db_cursor() as cur:
        cur.execute("SELECT * FROM lectures WHERE id = ?", (lecture_id,))
        row = cur.fetchone()
        return dict(row) if row else None


def list_lectures(limit: int = 50) -> list[dict[str, Any]]:
    with db_cursor() as cur:
        cur.execute(
            """
            SELECT l.*, (SELECT COUNT(*) FROM transcript_segments s WHERE s.lecture_id = l.id) AS segment_count
            FROM lectures l
            ORDER BY l.updated_at DESC
            LIMIT ?
            """,
            (limit,),
        )
        return [dict(row) for row in cur.fetchall()]


def update_lecture(lecture_id: str, subject: Optional[str] = None, status: Optional[str] = None, summary: Optional[str] = None, touch: bool = True) -> None:
    fields = []
    values: list[Any] = []
    if subject is not None:
        fields.append("subject = ?")
        values.append(subject)
    if status is not None:
        fields.append("status = ?")
        values.append(status)
    if summary is not None:
        fields.append("summary = ?")
        values.append(summary)
    if touch:
        fields.append("updated_at = ?")
        values.append(utc_now_iso())
    if not fields:
        return
    values.append(lecture_id)
    with db_cursor() as cur:
        cur.execute(f"UPDATE lectures SET {', '.join(fields)} WHERE id = ?", values)


def delete_lecture(lecture_id: str) -> bool:
    with db_cursor() as cur:
        cur.execute("DELETE FROM lectures WHERE id = ?", (lecture_id,))
        return cur.rowcount > 0


def insert_segment(
    segment_id: str,
    lecture_id: str,
    start: float,
    end: float,
    text: str,
    source_language: str,
    target_language: Optional[str] = None,
    translated_text: Optional[str] = None,
    translation_status: str = "pending",
    refined_text: Optional[str] = None,
) -> None:
    with db_cursor() as cur:
        cur.execute(
            """
            INSERT INTO transcript_segments (id, lecture_id, start, end, text, refined_text, translated_text, source_language, target_language, translation_status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (segment_id, lecture_id, start, end, text, refined_text, translated_text, source_language, target_language, translation_status, utc_now_iso()),
        )


def update_segment_translation(segment_id: str, translated_text: str, target_language: str) -> None:
    with db_cursor() as cur:
        cur.execute(
            "UPDATE transcript_segments SET translated_text = ?, target_language = ?, translation_status = 'complete' WHERE id = ?",
            (translated_text, target_language, segment_id),
        )


def mark_segment_translation_failed(segment_id: str) -> None:
    with db_cursor() as cur:
        cur.execute("UPDATE transcript_segments SET translation_status = 'failed' WHERE id = ?", (segment_id,))


def get_segments(lecture_id: str, limit: Optional[int] = None) -> list[dict[str, Any]]:
    with db_cursor() as cur:
        query = "SELECT * FROM transcript_segments WHERE lecture_id = ? ORDER BY created_at ASC, rowid ASC"
        if limit:
            query += " LIMIT ?"
            cur.execute(query, (lecture_id, limit))
        else:
            cur.execute(query, (lecture_id,))
        return [dict(row) for row in cur.fetchall()]


def insert_concept(lecture_id: str, concept_id: str, confidence: float, evidence: list[str]) -> None:
    with db_cursor() as cur:
        cur.execute(
            "INSERT INTO concepts (lecture_id, concept_id, confidence, evidence, created_at) VALUES (?, ?, ?, ?, ?)",
            (lecture_id, concept_id, confidence, json.dumps(evidence), utc_now_iso()),
        )


def get_concepts(lecture_id: str, limit: int = 20) -> list[dict[str, Any]]:
    with db_cursor() as cur:
        cur.execute(
            "SELECT concept_id, confidence, evidence, created_at FROM concepts WHERE lecture_id = ? ORDER BY created_at DESC LIMIT ?",
            (lecture_id, limit),
        )
        rows = []
        for row in cur.fetchall():
            item = dict(row)
            item["evidence"] = json.loads(item["evidence"])
            rows.append(item)
        return rows


def insert_question(
    question_id: str,
    lecture_id: Optional[str],
    text: str,
    language: str,
    source: str,
    visualization_id: Optional[str] = None,
    element_id: Optional[str] = None,
    intent: Optional[str] = None,
    approved: bool = True,
) -> None:
    with db_cursor() as cur:
        cur.execute(
            """
            INSERT INTO questions (id, lecture_id, text, language, source, visualization_id, element_id, intent, approved, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (question_id, lecture_id, text, language, source, visualization_id, element_id, intent, int(approved), utc_now_iso()),
        )


def get_questions(lecture_id: str, limit: int = 50) -> list[dict[str, Any]]:
    with db_cursor() as cur:
        cur.execute(
            "SELECT * FROM questions WHERE lecture_id = ? ORDER BY created_at DESC LIMIT ?",
            (lecture_id, limit),
        )
        return [dict(row) for row in cur.fetchall()]


def insert_visualization(visualization_row_id: str, lecture_id: Optional[str], visualization_id: str, config: dict[str, Any]) -> None:
    with db_cursor() as cur:
        cur.execute(
            "INSERT INTO visualizations (id, lecture_id, visualization_id, config, created_at) VALUES (?, ?, ?, ?, ?)",
            (visualization_row_id, lecture_id, visualization_id, json.dumps(config), utc_now_iso()),
        )


def get_visualizations(lecture_id: str, limit: int = 50) -> list[dict[str, Any]]:
    with db_cursor() as cur:
        cur.execute(
            "SELECT * FROM visualizations WHERE lecture_id = ? ORDER BY created_at DESC LIMIT ?",
            (lecture_id, limit),
        )
        rows = []
        for row in cur.fetchall():
            item = dict(row)
            item["config"] = json.loads(item["config"])
            rows.append(item)
        return rows


def list_transcripts(limit: int = 50, cursor: Optional[int] = None, lecture_id: Optional[str] = None) -> tuple[list[dict[str, Any]], Optional[int]]:
    with db_cursor() as cur:
        conditions = []
        values: list[Any] = []
        if lecture_id:
            conditions.append("lecture_id = ?")
            values.append(lecture_id)
        if cursor:
            conditions.append("rowid < ?")
            values.append(cursor)
        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        values.append(limit)
        cur.execute(f"SELECT rowid, * FROM transcript_segments {where} ORDER BY rowid DESC LIMIT ?", values)
        rows = [dict(row) for row in cur.fetchall()]
    next_cursor = rows[-1]["rowid"] if len(rows) == limit else None
    return rows, next_cursor
