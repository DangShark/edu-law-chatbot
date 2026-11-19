"""F49.2c: the Hierarchical answer-context cut replayed on a probed pack, 0 calls."""

from __future__ import annotations

from capability_fixture import N_A, N_C3, load_bank, node_text
from edu_law_eval.capability.pack_replay import answer_context, matches_probe, replay_row
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod

D14 = "vnu_qd_5115_2014"


def evidence(node: str, text: str | None = None) -> Evidence:
    return Evidence(node_id=node, document_id=D14, text=text or node_text(node),
                    hierarchy_path=("5115/QĐ-ĐHQGHN",), page_start=1, page_end=1,
                    retrieval_methods=(RetrievalMethod.DENSE,), score=1.0)


class NoNeighbours:
    """B4 finds nothing to add, so the answer context is the cut itself."""

    def article_for(self, node_id: str) -> None:
        return None


FILLER = evidence(f"node:{D14}:attached_regulation:article_1", "x" * 900)
WALKED = {N_C3: "GRAPH_V3:REQUIRES:1"}


def pack_row(*items: Evidence) -> dict[str, object]:
    return {"caseId": "cap-002", "pack": [e.model_dump(mode="json", by_alias=True) for e in items],
            "origins": WALKED}


def test_the_served_cut_keeps_pack_order_and_drops_what_falls_past_the_budget(tmp_path) -> None:
    bench = load_bank(tmp_path)
    gold = next(c for c in bench.cases if c.case_id == "cap-002")  # the target N_C3 is required
    budget = len(node_text(N_A).encode()) + 900 + 10

    late = replay_row(gold, pack_row(evidence(N_A), FILLER, evidence(N_C3)), budget,
                      NoNeighbours())  # type: ignore[arg-type]
    early = replay_row(gold, pack_row(evidence(N_C3), evidence(N_A), FILLER), budget,
                       NoNeighbours())  # type: ignore[arg-type]

    assert N_C3 not in late["units"] and late["evidence"]["FINAL"]["allFound"] is False
    assert late["walkedBytes"] == 0
    assert early["units"][0] == N_C3 and early["evidence"]["FINAL"]["allFound"] is True
    assert early["walkedBytes"] == len(node_text(N_C3).encode())


def test_without_neighbours_the_context_is_the_cut() -> None:
    pack = (evidence(N_A), FILLER)
    assert answer_context(pack, {}, 10_000, NoNeighbours()) == pack  # type: ignore[arg-type]


def test_a_replay_that_differs_from_the_probe_is_named() -> None:
    probed = [{"caseId": "a", "units": [{"nodeId": "n1"}, {"nodeId": "n2"}]},
              {"caseId": "b", "units": [{"nodeId": "n1"}]}]
    replayed = [{"caseId": "a", "units": ["n1", "n2"]}, {"caseId": "b", "units": ["n2"]}]
    assert matches_probe(replayed, probed) == ["b"]
