"""Chunking helpers for the ingestor.

Pure Python on purpose: no boto3, no pypdf. That keeps the logic unit-testable
offline (see modules/knowledge_base_lambda/tests) and lets the Lambda handler stay
focused on I/O.

Two strategies:
  * chunk_text      - fixed-size sliding window with overlap (used for PDFs, where
                      the extracted text has no reliable structure).
  * chunk_markdown  - one chunk per "##" section, each prefixed with
                      "<document title> > <section heading>". Sections that are too
                      long are split on paragraph boundaries. (used for .md)
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Generator

# ---------------------------------------------------------------------------
# Fixed-size window (PDF)
# ---------------------------------------------------------------------------


def chunk_text(text: str, chunk_size: int = 800, overlap: int = 200) -> Generator[str, None, None]:
    """Yield fixed-size overlapping chunks.

    Slides a window of `chunk_size` characters, advancing by `chunk_size - overlap`.
    Chunks are stripped and empty chunks are skipped.
    """
    if chunk_size <= overlap:
        raise ValueError("chunk_size must be greater than overlap")

    step = chunk_size - overlap
    start = 0
    while start < len(text):
        chunk = text[start:start + chunk_size].strip()
        if chunk:
            yield chunk
        start += step


# ---------------------------------------------------------------------------
# Heading-based (Markdown)
# ---------------------------------------------------------------------------

_FENCE = re.compile(r"^\s*(```|~~~)")
_H1 = re.compile(r"^#\s+(.+?)\s*#*\s*$")
_H2 = re.compile(r"^##\s+(.+?)\s*#*\s*$")
_BLANK_LINE = re.compile(r"\n\s*\n")

# A sub-split window never gets smaller than this, even if the header is long.
_MIN_BODY_BUDGET = 200


@dataclass(frozen=True)
class Chunk:
    """One unit to embed. `heading` is empty for fixed-size (PDF) chunks."""

    text: str
    heading: str = ""


def split_markdown_sections(text: str, fallback_title: str) -> tuple[str, list[tuple[str, str]]]:
    """Return (document title, [(heading, body), ...]).

    * The title is the first "# " heading, or `fallback_title` if there is none.
    * Sections start at "## " headings. Text before the first "## " is returned
      with an empty heading. Deeper headings ("###") stay inside their section.
    * Lines inside fenced code blocks are never treated as headings.
    """
    title = fallback_title
    title_found = False
    in_fence = False
    heading = ""
    buffer: list[str] = []
    sections: list[tuple[str, str]] = []

    def flush() -> None:
        body = "\n".join(buffer).strip()
        if body:
            sections.append((heading, body))

    for line in text.splitlines():
        if _FENCE.match(line):
            in_fence = not in_fence
        elif not in_fence:
            h1 = _H1.match(line)
            if h1 and not title_found:
                title = h1.group(1)
                title_found = True
                continue
            h2 = _H2.match(line)
            if h2:
                flush()
                heading = h2.group(1)
                buffer = []
                continue
        buffer.append(line)
    flush()
    return title, sections


def _pack_paragraphs(body: str, budget: int) -> list[str]:
    """Greedily pack paragraphs into parts of at most `budget` characters.

    A single paragraph longer than the budget (for example a big table) is split
    with the sliding window as a last resort.
    """
    parts: list[str] = []
    current = ""
    for paragraph in (p.strip() for p in _BLANK_LINE.split(body)):
        if not paragraph:
            continue
        if len(paragraph) > budget:
            if current:
                parts.append(current)
                current = ""
            parts.extend(chunk_text(paragraph, budget, min(budget // 5, 100)))
            continue
        candidate = f"{current}\n\n{paragraph}" if current else paragraph
        if len(candidate) <= budget:
            current = candidate
        else:
            parts.append(current)
            current = paragraph
    if current:
        parts.append(current)
    return parts


def chunk_markdown(text: str, fallback_title: str, max_chars: int = 1000) -> list[Chunk]:
    """Split Markdown into heading-based chunks of roughly `max_chars` characters.

    Every chunk starts with a one-line header ("Title > Heading") so the document
    and section names are part of the text that gets embedded. Long sections are
    split on paragraph boundaries and their headers get a "(part i/n)" suffix.
    """
    title, sections = split_markdown_sections(text, fallback_title)
    chunks: list[Chunk] = []
    for heading, body in sections:
        label = f"{title} > {heading}" if heading else title
        budget = max(max_chars - len(label) - len(" (part 10/10)") - 2, _MIN_BODY_BUDGET)
        parts = _pack_paragraphs(body, budget)
        for index, part in enumerate(parts, start=1):
            suffix = f" (part {index}/{len(parts)})" if len(parts) > 1 else ""
            chunks.append(Chunk(text=f"{label}{suffix}\n\n{part}", heading=heading))
    return chunks
