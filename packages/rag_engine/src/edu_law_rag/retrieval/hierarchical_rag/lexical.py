from __future__ import annotations

import math
import re
from collections import Counter, defaultdict

COMMON_TERMS = {
    "và",
    "hoặc",
    "là",
    "có",
    "của",
    "cho",
    "với",
    "như",
    "theo",
    "được",
    "không",
    "lại",
    "một",
    "những",
    "các",
    "trong",
    "toàn",
    "thể",
    "này",
    "đó",
    "khi",
    "nếu",
    "sau",
    "trước",
    "từ",
    "đến",
    "quy",
    "định",
    "quy định",
    "sinh",
    "viên",
    "sinh viên",
}


def tokens(text: str) -> list[str]:
    words = re.findall("\\w+", text.casefold())
    return words + [a + " " + b for a, b in zip(words, words[1:], strict=False)]


class BM25:
    def __init__(self, texts: dict[str, str]) -> None:
        self.docs = {k: Counter(tokens(v)) for k, v in texts.items()}
        self.df = Counter(t for d in self.docs.values() for t in d)
        self.lengths = {k: sum(v.values()) for k, v in self.docs.items()}
        self.avg = sum(self.lengths.values()) / max(1, len(self.docs))

    def rank(self, query: str) -> tuple[list[str], dict[str, float]]:
        scores: dict[str, float] = defaultdict(float)
        for term in sorted(set(tokens(query))):
            df = self.df[term]
            idf = math.log(1 + (len(self.docs) - df + 0.5) / (df + 0.5))
            for key, doc in self.docs.items():
                tf = doc[term]
                if tf:
                    scores[key] += (
                        idf
                        * tf
                        * 2.2
                        / (tf + 1.2 * (0.25 + 0.75 * self.lengths[key] / max(self.avg, 1)))
                    )
        return (sorted(scores, key=lambda k: (-scores[k], k)), scores)
