"""Offline tests for the ingestor's chunking helpers (no AWS, no pypdf)."""
import importlib.util
import sys
import unittest
from pathlib import Path

_path = Path(__file__).parents[1] / "function" / "chunking.py"
_spec = importlib.util.spec_from_file_location("chunking", _path)
c = importlib.util.module_from_spec(_spec)
# dataclasses with deferred annotations need the module to be registered first.
sys.modules["chunking"] = c
_spec.loader.exec_module(c)

DOC = """# Error Codes

Intro paragraph before any section.

## 502 Bad Gateway

**Symptom:** Bad gateway.
**Solution:** Retry after 1 minute.

## 503 Service Unavailable

**Symptom:** Service unavailable.
**Solution:** Check the status page.

### Notes

This stays inside the 503 section.
"""


class MarkdownChunkingTests(unittest.TestCase):
    def test_one_chunk_per_h2_section_with_header(self):
        chunks = c.chunk_markdown(DOC, "fallback")
        self.assertEqual([x.heading for x in chunks], ["", "502 Bad Gateway", "503 Service Unavailable"])
        self.assertTrue(chunks[0].text.startswith("Error Codes\n\nIntro paragraph"))
        self.assertTrue(chunks[1].text.startswith("Error Codes > 502 Bad Gateway\n\n"))
        self.assertIn("Retry after 1 minute.", chunks[1].text)
        self.assertNotIn("503", chunks[1].text.split("\n\n", 1)[1])

    def test_code_chunks_do_not_leak_into_each_other(self):
        by_heading = {x.heading: x.text for x in c.chunk_markdown(DOC, "fallback")}
        self.assertNotIn("Service unavailable", by_heading["502 Bad Gateway"])
        self.assertNotIn("Bad gateway", by_heading["503 Service Unavailable"])

    def test_h3_stays_inside_its_section(self):
        chunks = c.chunk_markdown(DOC, "fallback")
        self.assertIn("### Notes", chunks[2].text)
        self.assertIn("This stays inside the 503 section.", chunks[2].text)

    def test_fallback_title_when_there_is_no_h1(self):
        chunks = c.chunk_markdown("## Only Section\n\nBody text.", "my-file")
        self.assertEqual(chunks[0].text, "my-file > Only Section\n\nBody text.")

    def test_headings_inside_code_fences_are_ignored(self):
        text = "# T\n\n## Real\n\n```\n## not a heading\n```\n\nafter"
        chunks = c.chunk_markdown(text, "x")
        self.assertEqual([x.heading for x in chunks], ["Real"])
        self.assertIn("## not a heading", chunks[0].text)

    def test_crlf_line_endings(self):
        chunks = c.chunk_markdown(DOC.replace("\n", "\r\n"), "x")
        self.assertEqual([x.heading for x in chunks], ["", "502 Bad Gateway", "503 Service Unavailable"])

    def test_empty_or_whitespace_input_gives_no_chunks(self):
        self.assertEqual(c.chunk_markdown("", "x"), [])
        self.assertEqual(c.chunk_markdown("  \n\n  ", "x"), [])
        self.assertEqual(c.chunk_markdown("# Only a title\n", "x"), [])

    def test_long_section_splits_on_paragraphs_without_losing_content(self):
        paragraphs = [f"Paragraph {i}: " + "word " * 40 for i in range(12)]
        text = "# Big\n\n## Long section\n\n" + "\n\n".join(paragraphs)
        chunks = c.chunk_markdown(text, "x", max_chars=600)
        self.assertGreater(len(chunks), 1)
        for index, chunk in enumerate(chunks, start=1):
            self.assertLessEqual(len(chunk.text), 600)
            self.assertTrue(chunk.text.startswith(f"Big > Long section (part {index}/{len(chunks)})\n\n"))
            self.assertEqual(chunk.heading, "Long section")
        joined = "\n".join(chunk.text for chunk in chunks)
        for paragraph in paragraphs:
            self.assertIn(paragraph.strip(), joined)

    def test_oversize_single_paragraph_falls_back_to_the_window(self):
        text = "# Big\n\n## Table\n\n" + "x" * 3000
        chunks = c.chunk_markdown(text, "x", max_chars=500)
        self.assertGreater(len(chunks), 1)
        for chunk in chunks:
            self.assertLessEqual(len(chunk.text), 500)

    def test_every_default_chunk_stays_well_under_the_metadata_limit(self):
        paragraphs = ["y" * 400 for _ in range(30)]
        text = "# Doc\n\n## S\n\n" + "\n\n".join(paragraphs)
        for chunk in c.chunk_markdown(text, "x"):
            self.assertLessEqual(len(chunk.text), 1000)


class WindowChunkingTests(unittest.TestCase):
    def test_window_overlaps_and_strips(self):
        chunks = list(c.chunk_text("a" * 1000, chunk_size=400, overlap=100))
        self.assertEqual([len(x) for x in chunks], [400, 400, 400, 100])

    def test_window_rejects_overlap_not_smaller_than_size(self):
        with self.assertRaises(ValueError):
            list(c.chunk_text("abc", chunk_size=100, overlap=100))

    def test_window_skips_blank_chunks(self):
        self.assertEqual(list(c.chunk_text("   ", chunk_size=10, overlap=2)), [])


if __name__ == "__main__":
    unittest.main()
