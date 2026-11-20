"""T164-R B: Qwen chooses the evidence set inside the Hierarchical pack (SetR-style), 0 LLM."""

from __future__ import annotations

import asyncio
import json

from edu_law_rag.providers.chat import ChatMessage
from edu_law_rag.providers.output_schema import current_output_schema
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.retrieval.hierarchical_rag.evidence_set_selection import (
    EvidenceSetSelector,
    chosen_first,
    offer,
)


def unit(node: str, document: str = "vnu_qd_3626_2022") -> Evidence:
    return Evidence(node_id=node, document_id=document, text=f"nội dung {node}",
                    hierarchy_path=("Điều 1", node), page_start=1, page_end=1, score=1.0,
                    retrieval_methods=(RetrievalMethod.DENSE,))


PACK = (unit("a"), unit("b", "vnu_qd_3079_2010"), unit("c"), unit("d"))


class Recording(FakeJsonChatProvider):
    seen: list[tuple[object, list[ChatMessage]]]

    async def complete_json(self, messages):  # type: ignore[no-untyped-def]
        self.seen.append((current_output_schema(), list(messages)))
        return await super().complete_json(messages)


def test_the_offer_codes_every_pack_unit_with_its_regulation_location_and_text() -> None:
    codes, units = offer(PACK)
    assert codes == {"U1": 0, "U2": 1, "U3": 2, "U4": 3}
    assert units[1] == {"id": "U2", "regulation": "2010", "location": "Điều 1 > b",
                        "text": "nội dung b"}


def test_the_chosen_set_moves_first_and_the_pack_is_only_permuted() -> None:
    assert [e.node_id for e in chosen_first(PACK, [2, 0, 2])] == ["c", "a", "b", "d"]
    provider = Recording(model="q", responses=(json.dumps(
        {"requirements": ["điều kiện", "ngoại lệ"], "units": ["U4", "U2"]}),))
    provider.seen = []
    ordered, info = asyncio.run(EvidenceSetSelector(provider).select("Hỏi?", PACK))
    assert [e.node_id for e in ordered] == ["d", "b", "a", "c"]
    assert sorted(e.node_id for e in ordered) == sorted(e.node_id for e in PACK)
    assert info == {"status": "CHOSEN", "requirements": ["điều kiện", "ngoại lệ"],
                    "units": ["d", "b"]}
    schema, messages = provider.seen[0]
    assert schema["properties"]["units"]["items"]["enum"] == ["U1", "U2", "U3", "U4"]  # type: ignore[index]
    assert json.loads(messages[1].content)["question"] == "Hỏi?"


def test_an_invalid_output_keeps_the_pack_and_a_single_unit_makes_no_call() -> None:
    bad = EvidenceSetSelector(FakeJsonChatProvider(model="q", responses=(
        "x", json.dumps({"requirements": [], "units": ["U9"]}))))
    ordered, info = asyncio.run(bad.select("Hỏi?", PACK))
    assert ordered == PACK and info == {"status": "FALLBACK", "units": []}
    none = EvidenceSetSelector(FakeJsonChatProvider(model="q", responses=()))
    assert asyncio.run(none.select("Hỏi?", PACK[:1]))[0] == PACK[:1]


def test_v2_leaves_structure_scans_as_packed_and_still_selects_focused_questions() -> None:
    provider = FakeJsonChatProvider(model="q", responses=(json.dumps(
        {"requirements": ["điều kiện"], "units": ["U3"]}),))
    selector = EvidenceSetSelector(provider, skip_scans=True)
    for plan in ({"intent": "ENUMERATE"}, {"intent": "STRUCTURE"},
                 {"intent": "LOOKUP", "category": "GLOBAL_AGGREGATION"}):
        assert asyncio.run(selector.select("Liệt kê?", PACK, plan)) == (
            PACK, {"status": "SKIPPED_SCAN", "units": []})
    ordered, info = asyncio.run(selector.select("Hỏi?", PACK, {"intent": "APPLY"}))
    assert ordered[0].node_id == "c" and info["status"] == "CHOSEN"
