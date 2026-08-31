"""Lightweight text cleaning between extraction and chunking.

Kept deliberately conservative: we normalize artifacts common in
extracted academic PDFs (ligatures, soft hyphens, hyphenated line
breaks, irregular whitespace) without altering the paper's content.
"""
from __future__ import annotations

import re

_LIGATURES = {
    "\ufb01": "fi",
    "\ufb02": "fl",
    "\ufb03": "ffi",
    "\ufb04": "ffl",
    "\ufb00": "ff",
}


def clean_text(text: str) -> str:
    for old, new in _LIGATURES.items():
        text = text.replace(old, new)
    text = text.replace("\u00ad", "")                      # soft hyphen
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)           # de-hyphenate line breaks
    text = text.replace("\u00a0", " ")                     # non-breaking space
    text = text.replace("\u2018", "'").replace("\u2019", "'")
    text = text.replace("\u201c", '"').replace("\u201d", '"')
    text = re.sub(r"[ \t]+\n", "\n", text)                 # trailing whitespace
    text = re.sub(r" +", " ", text)                        # collapse runs of spaces
    text = re.sub(r"\n{3,}", "\n\n", text)                 # collapse blank lines
    return text.strip()
