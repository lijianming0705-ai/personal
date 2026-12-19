from __future__ import annotations

import re
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any

ASCII_TOKEN_RE = re.compile(r"[a-z0-9_+-]{2,}")
ASCII_SUBTOKEN_RE = re.compile(r"[a-z0-9]{2,}")
CJK_SEQ_RE = re.compile(r"[\u4e00-\u9fff]+")
HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s+")
CITATION_TAG_RE = re.compile(
    r"\[([a-zA-Z0-9_.-]+):([a-zA-Z0-9_.-]+)(?:#L(\d+)(?:-L(\d+))?)?\]"
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _new_chunk_id() -> str:
    return f"chk_rag_{uuid.uuid4().hex[:12]}"


def tokenize_list(text: str) -> list[str]:
    """Emit deduplicated lowercased ASCII tokens + CJK unigrams, sliding bigrams, and short spans."""
    if not text:
        return []
    lowered = text.lower()
    seen: set[str] = set()
    tokens: list[str] = []

    def _add(tok: str) -> None:
        if tok and tok not in seen:
            seen.add(tok)
            tokens.append(tok)

    for match in ASCII_TOKEN_RE.findall(lowered):
        _add(match)
        if "-" in match:
            for sub in ASCII_SUBTOKEN_RE.findall(match):
                _add(sub)

    for seq in CJK_SEQ_RE.findall(text):
        length = len(seq)
        for ch in seq:
            _add(ch)
        for idx in range(length - 1):
            _add(seq[idx : idx + 2])
        if 2 < length <= 6:
            _add(seq)

    return tokens


def tokenize_for_rag(text: str) -> str:
    """Return whitespace-joined search tokens for FTS5 indexing and overlap scoring."""
    return " ".join(tokenize_list(text))


def chunk_text_with_lines(
    text: str,
    min_chars: int = 250,
    max_chars: int = 450,
) -> list[dict[str, Any]]:
    """Split text into ~250-450 char chunks with 1-line overlap and exact 1-based line spans."""
    normalized = (text or "").replace("\r\n", "\n").replace("\r", "\n")
    if not normalized.strip():
        return []

    raw_lines = normalized.split("\n")
    # Expand overly long single lines into segments bound to the same 1-based line number.
    units: list[tuple[int, str]] = []
    for idx, line in enumerate(raw_lines, start=1):
        if len(line) <= max_chars:
            units.append((idx, line))
        else:
            start = 0
            while start < len(line):
                units.append((idx, line[start : start + max_chars]))
                start += max_chars

    chunks: list[dict[str, Any]] = []
    buf: list[tuple[int, str]] = []
    buf_chars = 0

    def _flush() -> None:
        nonlocal buf, buf_chars
        if not buf:
            return
        # Trim leading/trailing blank lines inside chunk for clean line spans
        trimmed = list(buf)
        while trimmed and not trimmed[0][1].strip():
            trimmed.pop(0)
        while trimmed and not trimmed[-1][1].strip():
            trimmed.pop()
        if not trimmed:
            buf = []
            buf_chars = 0
            return
        content = "\n".join(line_text for _, line_text in trimmed)
        chunks.append(
            {
                "chunk_index": len(chunks),
                "line_start": trimmed[0][0],
                "line_end": trimmed[-1][0],
                "content": content,
            }
        )
        # 1-line overlap if the last non-empty line is reasonably compact
        last_line = trimmed[-1]
        if len(last_line[1]) <= max_chars // 2:
            buf = [last_line]
            buf_chars = len(last_line[1])
        else:
            buf = []
            buf_chars = 0

    for line_no, line_text in units:
        is_heading = bool(HEADING_RE.match(line_text))
        is_blank = not line_text.strip()
        projected = buf_chars + (1 if buf else 0) + len(line_text)

        if buf and is_heading and buf_chars >= min_chars:
            # Flush before heading without carrying previous tail into new section
            _flush()
            buf = []
            buf_chars = 0
        elif buf and is_blank and buf_chars >= min_chars:
            _flush()
            continue
        elif buf and projected > max_chars and buf_chars >= max(1, min_chars // 2):
            _flush()

        # Avoid duplicating the overlapped first line if units repeat
        if buf and len(buf) == 1 and buf[0] == (line_no, line_text):
            continue
        buf.append((line_no, line_text))
        buf_chars += (1 if len(buf) > 1 else 0) + len(line_text)

    if buf:
        # Flush remaining lines; avoid emitting a redundant chunk consisting solely of the 1-line overlap
        non_empty = [item for item in buf if item[1].strip()]
        if non_empty:
            if chunks and len(non_empty) == 1:
                prev = chunks[-1]
                if (
                    non_empty[0][0] == prev["line_end"]
                    and non_empty[0][1] in prev["content"]
                ):
                    return chunks
            _flush()

    if not chunks:
        # Fallback guarantee for non-empty content
        non_empty_lines = [
            (i, l) for i, l in enumerate(raw_lines, start=1) if l.strip()
        ]
        if non_empty_lines:
            chunks.append(
                {
                    "chunk_index": 0,
                    "line_start": non_empty_lines[0][0],
                    "line_end": non_empty_lines[-1][0],
                    "content": "\n".join(l for _, l in non_empty_lines),
                }
            )

    return chunks


def purge_rag_for_source(
    conn: sqlite3.Connection, source_type: str, source_id: str
) -> int:
    """Atomically purge matching rag_chunks_fts and rag_chunks rows in the active transaction."""
    rows = conn.execute(
        "SELECT id FROM rag_chunks WHERE source_type = ? AND source_id = ?",
        (source_type, source_id),
    ).fetchall()
    chunk_ids = [row[0] for row in rows]
    if not chunk_ids:
        return 0
    placeholders = ",".join("?" for _ in chunk_ids)
    conn.execute(
        f"DELETE FROM rag_chunks_fts WHERE chunk_id IN ({placeholders})",
        chunk_ids,
    )
    conn.execute(
        "DELETE FROM rag_chunks WHERE source_type = ? AND source_id = ?",
        (source_type, source_id),
    )
    return len(chunk_ids)


def _insert_chunks(
    conn: sqlite3.Connection,
    *,
    source_type: str,
    source_id: str,
    project_id: str | None,
    stage_num: int,
    title: str,
    chunks: list[dict[str, Any]],
    created_at: str | None = None,
) -> list[str]:
    ts = created_at or _now_iso()
    inserted_ids: list[str] = []
    for chunk in chunks:
        chunk_id = _new_chunk_id()
        content = chunk["content"]
        search_tokens = tokenize_for_rag(f"{title}\n{content}")
        conn.execute(
            """
            INSERT INTO rag_chunks (
                id, source_type, source_id, project_id, stage_num, title,
                chunk_index, line_start, line_end, content, search_tokens, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                chunk_id,
                source_type,
                source_id,
                project_id,
                int(stage_num),
                title,
                int(chunk["chunk_index"]),
                int(chunk["line_start"]),
                int(chunk["line_end"]),
                content,
                search_tokens,
                ts,
            ),
        )
        conn.execute(
            """
            INSERT INTO rag_chunks_fts (chunk_id, title, content, search_tokens)
            VALUES (?, ?, ?, ?)
            """,
            (chunk_id, title, content, search_tokens),
        )
        inserted_ids.append(chunk_id)
    return inserted_ids


def index_document_chunks(
    conn: sqlite3.Connection,
    *,
    doc_id: str,
    title: str,
    content: str,
    project_id: str | None = None,
    stage_num: int = 0,
    created_at: str | None = None,
) -> list[str]:
    purge_rag_for_source(conn, "doc", doc_id)
    chunks = chunk_text_with_lines(content)
    if not chunks and title.strip():
        chunks = [
            {
                "chunk_index": 0,
                "line_start": 1,
                "line_end": 1,
                "content": title.strip(),
            }
        ]
    return _insert_chunks(
        conn,
        source_type="doc",
        source_id=doc_id,
        project_id=project_id,
        stage_num=stage_num,
        title=title,
        chunks=chunks,
        created_at=created_at,
    )


def index_qa_chunks(
    conn: sqlite3.Connection,
    *,
    qa_id: str,
    project_id: str,
    stage_num: int,
    question: str,
    answer: str,
    created_at: str | None = None,
) -> list[str]:
    purge_rag_for_source(conn, "qa", qa_id)
    q_clean = (question or "").strip()
    a_clean = (answer or "").strip()
    title = f"Stage {stage_num} Q&A: {q_clean[:72]}"
    combined = f"Q: {q_clean}\n\nA: {a_clean}".strip()
    chunks = chunk_text_with_lines(combined)
    return _insert_chunks(
        conn,
        source_type="qa",
        source_id=qa_id,
        project_id=project_id,
        stage_num=stage_num,
        title=title,
        chunks=chunks,
        created_at=created_at,
    )


def index_decision_chunks(
    conn: sqlite3.Connection,
    *,
    decision_id: str,
    project_id: str,
    stage_num: int,
    title: str,
    verdict: str,
    recommended_option: str,
    user_prior_hypothesis: str = "",
    pre_mortem_causes: list[Any] | None = None,
    stop_loss_gates: list[Any] | None = None,
    created_at: str | None = None,
) -> list[str]:
    purge_rag_for_source(conn, "decision", decision_id)
    lines = [
        f"# Decision: {title}",
        f"Recommended Option: {recommended_option}",
        f"Verdict: {verdict}",
    ]
    if user_prior_hypothesis:
        lines.append(f"User Prior Hypothesis: {user_prior_hypothesis}")
    if pre_mortem_causes:
        lines.append("Pre-Mortem Causes: " + "; ".join(str(x) for x in pre_mortem_causes))
    if stop_loss_gates:
        lines.append("Stop-Loss Gates: " + "; ".join(str(x) for x in stop_loss_gates))
    combined = "\n".join(lines)
    chunks = chunk_text_with_lines(combined)
    return _insert_chunks(
        conn,
        source_type="decision",
        source_id=decision_id,
        project_id=project_id,
        stage_num=stage_num,
        title=f"Decision: {title}",
        chunks=chunks,
        created_at=created_at,
    )


def _build_safe_fts_query(tokens: list[str]) -> str:
    safe_terms: list[str] = []
    for tok in tokens[:24]:
        cleaned = tok.strip()
        if not cleaned:
            continue
        escaped = cleaned.replace('"', '""')
        safe_terms.append(f'"{escaped}"')
    return " OR ".join(safe_terms)


def _recency_boost(created_at: str) -> float:
    try:
        dt = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        age_days = max(0.0, (datetime.now(timezone.utc) - dt).total_seconds() / 86400.0)
        return max(0.0, 0.08 * (1.0 - min(1.0, age_days / 30.0)))
    except Exception:
        return 0.02


def _make_excerpt(content: str, max_len: int = 240) -> str:
    compact = " ".join((content or "").split())
    if len(compact) <= max_len:
        return compact
    return compact[: max_len - 3].rstrip() + "..."


def search_rag(
    conn: sqlite3.Connection,
    query: str,
    project_id: str | None = None,
    stage_num: int | None = None,
    source_type: str | None = None,
    limit: int = 8,
    *,
    include_global: bool = False,
    prefer_project_id: str | None = None,
    prefer_stage_num: int | None = None,
) -> list[dict[str, Any]]:
    """Hybrid FTS5 + LIKE short-word fallback search with pre-filtering and line-span citations."""
    q_raw = (query or "").strip()
    if not q_raw:
        return []

    limit = max(1, min(int(limit or 8), 50))
    candidate_limit = max(limit * 4, 24)

    where_clauses: list[str] = ["1=1"]
    params: list[Any] = []

    if project_id is not None:
        if include_global:
            where_clauses.append("(c.project_id = ? OR c.project_id IS NULL)")
            params.append(project_id)
        else:
            where_clauses.append("c.project_id = ?")
            params.append(project_id)

    if stage_num is not None:
        s_val = int(stage_num)
        if include_global and s_val > 0:
            where_clauses.append(
                "(c.stage_num = ? OR (c.project_id IS NULL AND c.stage_num = 0))"
            )
            params.append(s_val)
        else:
            where_clauses.append("c.stage_num = ?")
            params.append(s_val)

    if source_type is not None:
        where_clauses.append("c.source_type = ?")
        params.append(source_type)

    scope_sql = " AND ".join(where_clauses)
    q_tokens = tokenize_list(q_raw)
    fts_query = _build_safe_fts_query(q_tokens)

    candidates: dict[str, dict[str, Any]] = {}

    # 1. Pre-filtered FTS5 pass
    if fts_query:
        sql = f"""
            WITH eligible AS (
                SELECT c.id, c.source_type, c.source_id, c.project_id, c.stage_num,
                       c.title, c.chunk_index, c.line_start, c.line_end,
                       c.content, c.search_tokens, c.created_at
                FROM rag_chunks c
                WHERE {scope_sql}
            )
            SELECT e.*, bm25(rag_chunks_fts) AS bm25_raw
            FROM eligible e
            JOIN rag_chunks_fts ON rag_chunks_fts.chunk_id = e.id
            WHERE rag_chunks_fts MATCH ?
            ORDER BY bm25_raw ASC
            LIMIT ?
        """
        try:
            rows = conn.execute(sql, [*params, fts_query, candidate_limit]).fetchall()
            for r in rows:
                cid = r[0]
                candidates[cid] = {
                    "chunk_id": cid,
                    "source_type": r[1],
                    "source_id": r[2],
                    "project_id": r[3],
                    "stage_num": r[4],
                    "title": r[5],
                    "chunk_index": r[6],
                    "line_start": r[7],
                    "line_end": r[8],
                    "content": r[9],
                    "search_tokens": r[10],
                    "created_at": r[11],
                    "bm25_raw": float(r[12]) if r[12] is not None else 0.0,
                    "from_fts": True,
                }
        except sqlite3.OperationalError:
            # Never raise fts5 syntax errors; fall back smoothly to LIKE
            pass

    # 2. LIKE fallback for <3-char words, punctuation/symbol queries, or 0 FTS hits
    if not candidates or len(q_raw) < 3:
        like_terms: list[str] = [q_raw]
        for tok in q_tokens[:6]:
            if tok not in like_terms:
                like_terms.append(tok)

        like_clauses: list[str] = []
        like_params: list[Any] = []
        for term in like_terms:
            escaped_like = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            pat = f"%{escaped_like}%"
            like_clauses.append(
                "(c.content LIKE ? ESCAPE '\\' OR c.title LIKE ? ESCAPE '\\' OR c.search_tokens LIKE ? ESCAPE '\\')"
            )
            like_params.extend([pat, pat, pat])

        if like_clauses:
            like_sql = f"""
                SELECT c.id, c.source_type, c.source_id, c.project_id, c.stage_num,
                       c.title, c.chunk_index, c.line_start, c.line_end,
                       c.content, c.search_tokens, c.created_at
                FROM rag_chunks c
                WHERE {scope_sql} AND ({" OR ".join(like_clauses)})
                ORDER BY c.created_at DESC
                LIMIT ?
            """
            rows = conn.execute(
                like_sql, [*params, *like_params, candidate_limit]
            ).fetchall()
            for r in rows:
                cid = r[0]
                if cid not in candidates:
                    candidates[cid] = {
                        "chunk_id": cid,
                        "source_type": r[1],
                        "source_id": r[2],
                        "project_id": r[3],
                        "stage_num": r[4],
                        "title": r[5],
                        "chunk_index": r[6],
                        "line_start": r[7],
                        "line_end": r[8],
                        "content": r[9],
                        "search_tokens": r[10],
                        "created_at": r[11],
                        "bm25_raw": 0.0,
                        "from_fts": False,
                    }

    if not candidates:
        return []

    # Normalize BM25 values (-bm25_raw is higher for better matches)
    pos_bm25 = [
        max(0.0, -c["bm25_raw"]) for c in candidates.values() if c["from_fts"]
    ]
    max_pos_bm25 = max(pos_bm25) if pos_bm25 else 0.0

    q_set = set(q_tokens)
    q_lower = q_raw.lower()
    eff_proj = prefer_project_id if prefer_project_id is not None else project_id
    eff_stage = prefer_stage_num if prefer_stage_num is not None else stage_num

    scored: list[dict[str, Any]] = []
    for c in candidates.values():
        chunk_tokens = set((c["search_tokens"] or "").split())
        if q_set and chunk_tokens:
            overlap = len(q_set & chunk_tokens)
            recall = overlap / len(q_set)
            jaccard = overlap / len(q_set | chunk_tokens)
            lexical_overlap = 0.75 * recall + 0.25 * jaccard
        else:
            lexical_overlap = 0.0

        # Direct substring match safety boost (important for short symbols / exact phrases)
        if q_lower in (c["content"] or "").lower() or q_lower in (c["title"] or "").lower():
            lexical_overlap = max(lexical_overlap, 0.55)

        if c["from_fts"]:
            neg_bm25 = max(0.0, -c["bm25_raw"])
            if max_pos_bm25 > 0.0:
                fts_norm = max(0.35, min(1.0, neg_bm25 / max_pos_bm25))
            else:
                fts_norm = 0.35
        else:
            fts_norm = 0.25 if lexical_overlap > 0 else 0.0

        scope_boost = 0.0
        if eff_proj is not None and c["project_id"] == eff_proj:
            scope_boost += 0.18
        if eff_stage is not None and int(c["stage_num"]) == int(eff_stage):
            scope_boost += 0.10

        recency = _recency_boost(c["created_at"])
        final_score = round(
            0.50 * lexical_overlap + 0.30 * fts_norm + scope_boost + recency, 4
        )

        citation = (
            f"[{c['source_id']}:{c['chunk_id']}#L{c['line_start']}-L{c['line_end']}]"
        )
        scored.append(
            {
                "chunk_id": c["chunk_id"],
                "source_type": c["source_type"],
                "source_id": c["source_id"],
                "project_id": c["project_id"],
                "stage_num": c["stage_num"],
                "title": c["title"],
                "line_start": c["line_start"],
                "line_end": c["line_end"],
                "citation": citation,
                "excerpt": _make_excerpt(c["content"]),
                "content": c["content"],
                "score": final_score,
                "created_at": c["created_at"],
            }
        )

    scored.sort(key=lambda item: (item["score"], item["created_at"]), reverse=True)
    return scored[:limit]


def verify_citations(
    text: str, retrieved_chunks: list[dict[str, Any]]
) -> dict[str, Any]:
    """Validate [source_id:chunk_id#Lstart-Lend] tags against retrieved whitelist."""
    allowed = {
        (str(c.get("source_id", "")), str(c.get("chunk_id", ""))): c
        for c in (retrieved_chunks or [])
    }
    valid_citations: list[str] = []
    invalid_citations: list[str] = []

    def _repl(match: re.Match[str]) -> str:
        full_tag = match.group(0)
        src_id = match.group(1)
        chk_id = match.group(2)
        if (src_id, chk_id) in allowed:
            if full_tag not in valid_citations:
                valid_citations.append(full_tag)
            return full_tag
        invalid_citations.append(full_tag)
        return "[CITATION_INVALID_REMOVED]"

    cleaned_text = CITATION_TAG_RE.sub(_repl, text or "")
    return {
        "text": cleaned_text,
        "valid_citations": valid_citations,
        "invalid_citations": invalid_citations,
    }
