from __future__ import annotations

import html
import re
from difflib import SequenceMatcher


def build_revision_diff_html(original_content: str, revised_content: str) -> tuple[str, bool]:
    original_tokens = re.findall(r"\s+|\S+", original_content)
    revised_tokens = re.findall(r"\s+|\S+", revised_content)
    matcher = SequenceMatcher(a=original_tokens, b=revised_tokens)
    chunks: list[str] = []
    has_modifications = False

    for opcode, a0, a1, b0, b1 in matcher.get_opcodes():
        original_text = "".join(original_tokens[a0:a1])
        revised_text = "".join(revised_tokens[b0:b1])
        if opcode == "equal":
            chunks.append(html.escape(original_text))
            continue
        has_modifications = True
        if opcode in {"replace", "delete"} and original_text:
            chunks.append(f"<span class='tb-diff-del'>{html.escape(original_text)}</span>")
        if opcode in {"replace", "insert"} and revised_text:
            chunks.append(f"<span class='tb-diff-add'>{html.escape(revised_text)}</span>")

    html_block = f"<div class='tb-document-box'>{''.join(chunks)}</div>"
    return html_block, has_modifications
