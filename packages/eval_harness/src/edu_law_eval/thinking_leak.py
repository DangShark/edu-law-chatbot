"""Strip a thinking trace that leaked into a free-text answer (T167-B, user 06/11/2026).

With thinking on, Qwen 3.5-4B sometimes writes the tail of its reasoning into the final
content of a free-text answer: indented English working notes ("Wait, ...", "Final check",
"*Draft:*"), then two or more blank lines, then the actual answer unindented. The Adaptive
answer step never shows it (its output is a JSON schema); the text baselines do, so the
user chose to remove it before judging. ``THINKING_TAIL_V1`` cuts only when all three hold:

1. a separator of at least two blank lines;
2. most non-empty lines before the last such separator are indented;
3. that part holds an English reasoning cue.

The answer is then the text after that separator; anything else is returned unchanged.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

RULE = "THINKING_TAIL_V1"
_SEPARATOR = re.compile(r"\n[ \t]*\n[ \t]*\n")
_CUE = re.compile(r"\b(Wait|Okay|Let's|Let me|Final (check|decision|Polish|Output|text|Version)"
                  r"|Draft|Revised Plan|Refining|Self-Correction|I need to|I should|I will)\b")
_INDENTED_SHARE = 0.6


@dataclass(frozen=True)
class StrippedAnswer:
    text: str
    stripped: bool
    removed_characters: int


def strip_leaked_thinking(text: str) -> StrippedAnswer:
    separators = list(_SEPARATOR.finditer(text))
    if not separators:
        return StrippedAnswer(text, False, 0)
    last = separators[-1]
    before, after = text[:last.start()], text[last.end():].strip()
    lines = [line for line in before.splitlines() if line.strip()]
    indented = sum(1 for line in lines if line[:1] in (" ", "\t"))
    if (not after or not lines or indented < _INDENTED_SHARE * len(lines)
            or not _CUE.search(before)):
        return StrippedAnswer(text, False, 0)
    return StrippedAnswer(after, True, len(text) - len(after))


__all__ = ["RULE", "StrippedAnswer", "strip_leaked_thinking"]
