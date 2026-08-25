from __future__ import annotations

import re
import unicodedata

_LEGAL_BOUNDARY_RE = re.compile(
    r"^(?:Chương\s+(?:[IVXLCDM]+|\d+)|Mục\s+\d+|Điều\s+\d+[A-Za-zĐđ]?\s*[.:]|"
    r"\d+[.)]\s+|[a-zđ][.)]\s+)",
    re.IGNORECASE,
)
_MARKDOWN_BOUNDARY_RE = re.compile(
    r"^(?:#{1,6}\s+|[-+*]\s+|\d+[.)]\s+|>|\|)",
)
_MARKDOWN_PRESERVED_LINE_RE = re.compile(r"^(?:#{1,6}\s+|>|\|)")
_TERMINAL_PUNCTUATION = (".", "?", "!", ";", ":")


def _clean_line(line: str) -> str:
    return re.sub(r"[ \t]+", " ", line).strip()


def _starts_new_block(line: str) -> bool:
    return bool(_LEGAL_BOUNDARY_RE.match(line) or _MARKDOWN_BOUNDARY_RE.match(line))


def _must_preserve_line(line: str) -> bool:
    return bool(
        _MARKDOWN_PRESERVED_LINE_RE.match(line)
        or line.startswith(("```", "~~~", "$$"))
    )


def normalize_legal_node_text(text: str) -> str:
    """Normalize OCR/PDF wrapping without rewriting legal tokens or Markdown blocks."""
    source = unicodedata.normalize("NFC", text).replace("\u00a0", " ")
    output: list[str] = []
    in_fenced_block = False
    fence_marker: str | None = None

    for raw_line in source.splitlines():
        line = _clean_line(raw_line)
        if line.startswith(("```", "~~~", "$$")):
            marker = line[:3] if line.startswith(("```", "~~~")) else "$$"
            output.append(line)
            if marker == "$$" and line != "$$" and line.endswith("$$"):
                continue
            if not in_fenced_block:
                in_fenced_block = True
                fence_marker = marker
            elif fence_marker == marker:
                in_fenced_block = False
                fence_marker = None
            continue

        if in_fenced_block:
            output.append(line)
            continue

        if not line:
            if output and output[-1] != "":
                output.append("")
            continue

        if not output or output[-1] == "":
            output.append(line)
            continue

        previous = output[-1]
        if (
            _must_preserve_line(previous)
            or _starts_new_block(line)
            or previous.endswith(_TERMINAL_PUNCTUATION)
        ):
            output.append(line)
        else:
            output[-1] = f"{previous} {line}"

    while output and output[-1] == "":
        output.pop()
    return "\n".join(output)


__all__ = ["normalize_legal_node_text"]
