"""F49.2a: the Hierarchical pack before the answer-budget cut, unit by unit."""

from __future__ import annotations

from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.workflow.hierarchical_pack import PACKING, WINDOW, pack_trace, unit_origin

DOC = "vnu_qd_3626_2022"
P = f"node:{DOC}:attached_regulation"


def unit(node_id: str, text: str = "Văn bản.", covered: tuple[str, ...] = ()) -> Evidence:
    return Evidence(node_id=node_id, document_id=DOC, text=text, hierarchy_path=("x",),
                    page_start=1, page_end=1, retrieval_methods=(RetrievalMethod.DENSE,),
                    score=1.0, covered_node_ids=covered)


SEED = unit(f"{P}:article_5:clause_2", "2. Quy định chính.")
WALKED = unit(f"{P}:article_9", "Điều 9.", covered=(f"{P}:article_9", f"{P}:article_9:clause_1"))
WINDOWED = unit(f"{P}:article_7:clause_1", "1. Khoản do khái niệm chọn.")
LEAD = unit(f"{P}:article_5", "Điều 5.")
DIAGNOSTICS = {
    "bookIndexRelations": {f"{P}:article_9:clause_1": "GRAPH_V3:REQUIRES:1"},
    "validatedPlan": {"text_seeds": [SEED.node_id]},
    "evidenceSetSelection": {"status": "CHOSEN", "units": [WINDOWED.node_id, SEED.node_id]},
}


def test_the_origin_is_the_relation_label_of_the_unit_or_a_node_it_covers() -> None:
    origins = DIAGNOSTICS["bookIndexRelations"]
    assert unit_origin(WALKED, origins) == "GRAPH_V3:REQUIRES:1"  # type: ignore[arg-type]
    assert unit_origin(SEED, origins) == WINDOW  # type: ignore[arg-type]


def test_every_pack_unit_says_where_it_came_from_and_whether_it_was_kept() -> None:
    pack = (WINDOWED, SEED, WALKED)
    final = (WINDOWED, SEED, LEAD)  # the walked unit fell to the budget, B4 added the lead

    trace = pack_trace(pack, final, DIAGNOSTICS)

    assert trace["evidenceSetStatus"] == "CHOSEN"
    assert trace["packBytes"] == sum(len(item.text.encode()) for item in pack)
    assert [(u["nodeId"], u["origin"], u["seed"], u["chosenRank"], u["kept"])
            for u in trace["units"]] == [
        (WINDOWED.node_id, WINDOW, False, 1, True),
        (SEED.node_id, WINDOW, True, 2, True),
        (WALKED.node_id, "GRAPH_V3:REQUIRES:1", False, None, False),
        (LEAD.node_id, PACKING, False, None, True),
    ]


def test_missing_diagnostics_still_list_the_units() -> None:
    trace = pack_trace((SEED,), (SEED,), None)
    assert trace["evidenceSetStatus"] is None
    assert trace["units"] == [{"nodeId": SEED.node_id, "bytes": len(SEED.text.encode()),
                               "origin": WINDOW, "seed": False, "chosenRank": None, "kept": True}]
