"""Load evaluation results from either file layout and normalise them.

Layout A (rows)      : {"rows": [{"id", "rep", "body": {"request_id", "answer", "results": [...]}}]}
Layout B (run_eval)  : {"responses": [{"id", "rep", "request_id", "answer", "retrieved": [...], "error"}]}
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Chunk:
    key: str
    document: str
    chunk_index: int | None
    distance: float | None
    text: str


@dataclass
class Response:
    qid: str
    rep: int
    request_id: str | None
    answer: str
    chunks: list[Chunk] = field(default_factory=list)
    error: str | None = None


def _chunk(raw: dict) -> Chunk:
    meta = raw.get("metadata", {}) or {}
    return Chunk(
        key=raw.get("key", ""),
        document=meta.get("document_name", ""),
        chunk_index=meta.get("chunk_index"),
        distance=raw.get("distance"),
        text=meta.get("chunk_text", ""),
    )


def load_responses(path: str | Path) -> list[Response]:
    data = json.loads(Path(path).read_text())
    out: list[Response] = []
    if isinstance(data, dict) and "rows" in data:
        for row in data["rows"]:
            if "error" in row:
                out.append(Response(row["id"], row["rep"], None, "", error=row["error"]))
                continue
            body = row["body"]
            out.append(Response(row["id"], row["rep"], body.get("request_id"), body.get("answer", ""),
                                [_chunk(c) for c in body.get("results", [])]))
    elif isinstance(data, dict) and "responses" in data:
        for row in data["responses"]:
            out.append(Response(row["id"], row["rep"], row.get("request_id"), row.get("answer") or "",
                                [_chunk(c) for c in row.get("retrieved", [])], row.get("error")))
    else:
        raise ValueError(f"unknown results layout in {path}")
    return out


def load_eval_set(path: str | Path) -> dict[str, dict]:
    data = json.loads(Path(path).read_text())
    questions = data["questions"] if isinstance(data, dict) else data
    return {q["id"]: q for q in questions}
