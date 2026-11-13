"""T164-R (c): the shuffled-tail presentation keeps the set and the head, reproducibly."""

from __future__ import annotations

from edu_law_eval.presentation_noise import KEEP, ShuffledTail, tail_shuffled
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod


def unit(n: int) -> Evidence:
    return Evidence(node_id=f"n{n}", document_id="d", text=f"t{n}", hierarchy_path=("Điều 1",),
                    page_start=1, page_end=1, retrieval_methods=(RetrievalMethod.DENSE,),
                    score=0.1)


def test_the_head_and_the_set_stay_and_the_order_is_reproducible() -> None:
    pack = tuple(unit(n) for n in range(12))

    shown = tail_shuffled(pack, "bench-201")
    assert shown[:KEEP] == pack[:KEEP]
    assert sorted(item.node_id for item in shown) == sorted(item.node_id for item in pack)
    assert shown != pack and shown == tail_shuffled(pack, "bench-201")
    assert tail_shuffled(pack[:KEEP], "bench-201") == pack[:KEEP]


def test_the_hook_reports_what_it_moved() -> None:
    hook = ShuffledTail("bench-201")
    pack = tuple(unit(n) for n in range(12))

    assert hook(pack) == tail_shuffled(pack, "bench-201")
    receipt = hook.receipt()
    assert receipt["policy"] == "SHUFFLED_TAIL" and receipt["units"] == 12
    assert 0 < receipt["moved"] <= 12 - KEEP
