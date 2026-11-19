"""F49.2d: only the evidence-set step replayed on probed packs; probe profile overrides."""

from __future__ import annotations

import asyncio
import json

import pytest
from capability_fixture import N_A, N_C3, load_bank, node_text
from edu_law_eval.capability.adaptive_adapter import CallCounter
from edu_law_eval.capability.retrieval_probe import with_overrides
from edu_law_eval.capability.selection_replay import (
    replay_case,
    replay_selection,
    replayed,
    selector_for,
)
from edu_law_rag.providers.chat import ProviderRateLimitError
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod

D14 = "vnu_qd_5115_2014"
FILLER = f"node:{D14}:attached_regulation:article_1"


def evidence(node: str, text: str | None = None) -> dict[str, object]:
    return Evidence(node_id=node, document_id=D14, text=text or node_text(node),
                    hierarchy_path=("5115/QĐ-ĐHQGHN",), page_start=1, page_end=1,
                    retrieval_methods=(RetrievalMethod.DENSE,), score=1.0,
                    ).model_dump(mode="json", by_alias=True)


class NoNeighbours:
    def article_for(self, node_id: str) -> None:
        return None


# the filler comes first and is too big to leave room for the required target behind it
PACK = {"caseId": "cap-002", "pack": [evidence(FILLER, "x" * 900), evidence(N_A), evidence(N_C3)],
        "origins": {}}
PROBE = {"caseId": "cap-002", "retrievalPlan": {"intent": "APPLY"}}
BUDGET = 900 + len(node_text(N_C3).encode()) // 2


def choose(*codes: str) -> str:
    return json.dumps({"requirements": ["mức"], "units": list(codes)})


def test_the_replayed_choice_decides_what_the_budget_keeps(tmp_path) -> None:
    gold = next(c for c in load_bank(tmp_path).cases if c.case_id == "cap-002")
    keeps_target = selector_for("QWEN_V2", FakeJsonChatProvider(
        model="q", responses=(choose("U3", "U2"),)))
    keeps_filler = selector_for("QWEN_V2", FakeJsonChatProvider(
        model="q", responses=(choose("U1"),)))

    good = asyncio.run(replay_case(keeps_target, gold, PROBE, PACK, BUDGET,
                                   NoNeighbours()))  # type: ignore[arg-type]
    bad = asyncio.run(replay_case(keeps_filler, gold, PROBE, PACK, BUDGET,
                                  NoNeighbours()))  # type: ignore[arg-type]

    assert good["units"][0] == N_C3 and good["evidence"]["FINAL"]["allFound"] is True
    assert good["chosen"] == 2 and good["requirements"] == ["mức"]
    assert bad["units"] == [FILLER] and bad["evidence"]["FINAL"]["allFound"] is False


class RateLimited(FakeJsonChatProvider):
    async def complete_json(self, messages):  # type: ignore[no-untyped-def]
        raise ProviderRateLimitError("429")


def test_a_rate_limit_is_an_error_row_and_runs_again_on_resume(tmp_path) -> None:
    bench = load_bank(tmp_path)
    probe = tmp_path / "probe"
    probe.mkdir()
    (probe / "probe.jsonl").write_text(json.dumps(PROBE) + "\n", encoding="utf-8")
    (probe / "packs.jsonl").write_text(json.dumps(PACK) + "\n", encoding="utf-8")
    out = tmp_path / "replay"
    counter = CallCounter(10, out / "qwen-calls.jsonl")

    limited = selector_for("QWEN_V2", RateLimited(model="q", responses=()))
    first = asyncio.run(replay_selection(bench, probe, out, limited, NoNeighbours(),  # type: ignore[arg-type]
                                         budget=BUDGET, counter=counter))
    assert first["errors"] == 1 and replayed(out)[0]["errorCode"] == "PROVIDER_RATE_LIMIT"

    ok = selector_for("QWEN_V2", FakeJsonChatProvider(
        model="q", responses=(choose("U3"),)))
    again = asyncio.run(replay_selection(bench, probe, out, ok, NoNeighbours(),  # type: ignore[arg-type]
                                         budget=BUDGET, counter=counter))
    assert again["errors"] == 0 and again["allFound"] == 1 and len(replayed(out)) == 1


def test_only_adaptive_keys_can_be_overridden_and_unknown_profiles_are_refused() -> None:
    assert with_overrides({"A": "1"}, {"ADAPTIVE_EVIDENCE_SET": "QWEN_V1"}) == {
        "A": "1", "ADAPTIVE_EVIDENCE_SET": "QWEN_V1"}
    with pytest.raises(ValueError, match="only ADAPTIVE_"):
        with_overrides({}, {"EMPIRIOLABS_MODEL": "x"})
    with pytest.raises(ValueError, match="unknown evidence-set profile"):
        selector_for("QWEN_V9", FakeJsonChatProvider(model="q", responses=()))
