"""Document-balanced byte budget without cutting legal provisions mid-text."""

from edu_law_rag.retrieval.contracts import Evidence


def select_hybrid_context(
    evidence: tuple[Evidence, ...], document_ids: tuple[str, ...], budget: int
) -> tuple[Evidence, ...]:
    if budget < 1:
        raise ValueError("Hybrid context budget must be positive")
    docs = document_ids or tuple(dict.fromkeys(item.document_id for item in evidence))
    groups = [[item for item in evidence if item.document_id == doc] for doc in docs]
    selected: list[Evidence] = []
    used = 0
    for index in range(max((len(group) for group in groups), default=0)):
        for group in groups:
            if index >= len(group):
                continue
            item = group[index]
            size = len(item.text.encode("utf-8"))
            if used + size <= budget:
                selected.append(item)
                used += size
    return tuple(selected)
