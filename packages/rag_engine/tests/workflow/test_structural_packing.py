"""ADR-0125 B4: structural neighbours go after the ranked units, inside the byte budget."""

from __future__ import annotations

import pytest
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.structural_packing import (
    HEAD_KEPT,
    pack_with_neighbours,
    structural_neighbours,
    walked_units,
)

DOC = "vnu_qd_5115_2014"
P = f"node:{DOC}:attached_regulation"
TEXT = {
    f"{P}:article_20": "Điều 20. Đăng ký học phần",
    f"{P}:article_20:clause_1": "1. Số tín chỉ đăng ký (không bao gồm các học phần ngoại ngữ):",
    f"{P}:article_20:clause_1:point_a": "a) Chương trình chuẩn: tối thiểu 14 tín chỉ.",
    f"{P}:article_20:clause_7": "7. Kết quả đăng ký học phần theo quy định tại Điều 25.",
    f"{P}:article_25": "Điều 25. Rút bớt học phần đã đăng ký. Chỉ được rút trong 2 tuần đầu.",
    f"{P}:article_30": "Điều 30. Điều khác không liên quan.",
}
ARTICLES = {f"{P}:article_20": [n for n in TEXT if n.startswith(f"{P}:article_20")],
            f"{P}:article_25": [f"{P}:article_25"], f"{P}:article_30": [f"{P}:article_30"]}


class Sources:
    def _meta(self, node_id: str, text: str, covered: tuple[str, ...] = ()) -> CitationMetadata:
        return CitationMetadata(
            node_id=node_id, document_id=DOC, document_number="5115/2014",
            document_title="Quy chế", hierarchy_path=(node_id.split(":")[-1],), excerpt=text,
            canonical_path="data/main_data/canonical/5115.pdf", canonical_page_start=1,
            canonical_page_end=1, covered_node_ids=covered)

    def resolve(self, node_id: str) -> CitationMetadata:
        if node_id in ARTICLES:
            nodes = tuple(ARTICLES[node_id])
            return self._meta(node_id, "\n".join(TEXT[n] for n in nodes), nodes)
        if node_id not in TEXT:
            raise KeyError(node_id)
        return self._meta(node_id, TEXT[node_id])

    def resolve_own(self, node_id: str) -> CitationMetadata:
        return self._meta(node_id, TEXT[node_id])

    def resolve_group(self, root_node_id: str, node_ids: tuple[str, ...]) -> CitationMetadata:
        return self._meta(root_node_id, "\n".join(TEXT[n] for n in node_ids), node_ids)

    def article_for(self, node_id: str) -> str | None:
        return next((a for a, nodes in ARTICLES.items() if node_id in nodes), None)


def unit(node_id: str, text: str | None = None, size: int = 0) -> Evidence:
    return Evidence(node_id=node_id, document_id=DOC, text=(text or TEXT[node_id]) + " " * size,
                    hierarchy_path=("x",), page_start=1, page_end=1,
                    retrieval_methods=(RetrievalMethod.DENSE,), score=1.0)


def test_the_lead_the_missing_clause_and_the_referenced_article_are_found() -> None:
    """The cap-108 shape: Khoản 7 retrieved; the exclusion sits in the lead of Khoản 1."""
    local, referenced = structural_neighbours((unit(f"{P}:article_20:clause_7"),), Sources())
    found = (*local, *referenced)

    assert [item.node_id for item in local] == [f"{P}:article_20", f"{P}:article_20:clause_1"]
    assert [item.node_id for item in referenced] == [f"{P}:article_25"]
    clause = found[1]
    assert "không bao gồm các học phần ngoại ngữ" in clause.text and "tối thiểu 14" in clause.text
    assert clause.covered_node_ids == (f"{P}:article_20:clause_1",
                                       f"{P}:article_20:clause_1:point_a")
    assert all(item.retrieval_methods == (RetrievalMethod.TREE,) for item in found)


def test_covered_nodes_and_a_whole_article_add_nothing() -> None:
    whole = unit(f"{P}:article_20", "\n".join(TEXT[n] for n in ARTICLES[f"{P}:article_20"]))
    whole = whole.model_copy(update={"covered_node_ids": tuple(ARTICLES[f"{P}:article_20"])})
    local, referenced = structural_neighbours((whole,), Sources())
    assert local == () and [item.node_id for item in referenced] == [f"{P}:article_25"]

    point = unit(f"{P}:article_20:clause_1:point_a")
    local, _ = structural_neighbours((point, unit(f"{P}:article_20:clause_7")), Sources())
    assert f"{P}:article_20:clause_1" not in [item.node_id for item in local]


def test_neighbours_go_last_and_the_ranked_tail_makes_room() -> None:
    ranked = (unit(f"{P}:article_20:clause_7"),
              *(unit(f"{P}:article_30", f"Đơn vị {i}", size=200) for i in range(7)))
    budget = sum(len(item.text.encode()) for item in ranked) + 60
    result = pack_with_neighbours(ranked, Sources(), budget)

    assert result.evidence[:HEAD_KEPT] == ranked[:HEAD_KEPT]  # the head never moves
    assert set(result.added) <= {f"{P}:article_20", f"{P}:article_20:clause_1",
                                 f"{P}:article_25"} and result.added
    assert result.trimmed and all(t == f"{P}:article_30" for t in result.trimmed)
    assert sum(len(item.text.encode()) for item in result.evidence) <= budget
    added = [item for item in result.evidence if item.node_id in result.added]
    assert result.evidence[-len(added):] == tuple(added)


def test_a_referenced_article_never_trims_the_ranked_tail() -> None:
    ranked = (unit(f"{P}:article_20", "\n".join(TEXT[n] for n in ARTICLES[f"{P}:article_20"])),
              *(unit(f"{P}:article_30", f"Đơn vị {i}", size=200) for i in range(7)))
    ranked = (ranked[0].model_copy(update={
        "covered_node_ids": tuple(ARTICLES[f"{P}:article_20"])}), *ranked[1:])
    tight = pack_with_neighbours(ranked, Sources(), sum(len(i.text.encode()) for i in ranked))
    assert tight.evidence == ranked and tight.trimmed == ()
    roomy = pack_with_neighbours(ranked, Sources(), 24000)
    assert roomy.added == (f"{P}:article_25",)


def test_nothing_to_add_returns_the_pack_unchanged() -> None:
    ranked = (unit(f"{P}:article_30"),)
    assert pack_with_neighbours(ranked, Sources(), 24000).evidence == ranked
    with pytest.raises(ValueError):
        pack_with_neighbours(ranked, Sources(), 0)


# F46.3 (18/11): B4 never trims a unit the Graph v3 walk added (dev test-135, test-140).

WALKED = f"{P}:article_42:clause_2:point_e"


def _tail_pack() -> tuple[Evidence, ...]:
    """Khoản 7 first, then 7 ranked units of 200+ bytes; the last one came by a graph edge."""
    filler = tuple(unit(f"{P}:article_4{i}", f"Đơn vị {i}", size=200) for i in range(6))
    return (unit(f"{P}:article_20:clause_7"), *filler, unit(WALKED, "e) Tham số", size=200))


def test_a_walked_unit_is_not_trimmed_and_the_trim_takes_the_last_other_unit() -> None:
    ranked = _tail_pack()
    budget = sum(len(item.text.encode()) for item in ranked) + 60
    plain = pack_with_neighbours(ranked, Sources(), budget)
    assert plain.trimmed[0] == WALKED  # the A5 TARGET is the first unit B4 gives up

    keep = walked_units({WALKED: "GRAPH_V3:REQUIRES:1"})
    result = pack_with_neighbours(ranked, Sources(), budget, kept=keep)
    assert WALKED in [item.node_id for item in result.evidence]
    assert WALKED not in result.trimmed and result.trimmed[0] == f"{P}:article_45"
    assert result.added and sum(len(item.text.encode()) for item in result.evidence) <= budget
    assert result.evidence[:HEAD_KEPT] == ranked[:HEAD_KEPT]


def test_neighbours_fit_only_the_room_the_protected_units_leave() -> None:
    ranked = _tail_pack()
    every = walked_units({item.node_id: "GRAPH_V3:LEADS_TO:1" for item in ranked})
    budget = sum(len(item.text.encode()) for item in ranked) + 60
    result = pack_with_neighbours(ranked, Sources(), budget, kept=every)
    assert result.trimmed == () and result.evidence[:len(ranked)] == ranked
    assert sum(len(item.text.encode()) for item in result.evidence) <= budget


def test_walked_units_reads_graph_labels_and_covered_nodes_only() -> None:
    keep = walked_units({WALKED: "GRAPH_V3:PARAMETER_OF:2",
                         f"{P}:article_30": "SECTION_EXPAND"})
    merged = unit(f"{P}:article_42", "Điều 42").model_copy(
        update={"covered_node_ids": (f"{P}:article_42", WALKED)})
    assert keep(unit(WALKED, "e)")) and keep(merged)
    assert not keep(unit(f"{P}:article_30"))
    assert not walked_units(None)(unit(WALKED, "e)"))
