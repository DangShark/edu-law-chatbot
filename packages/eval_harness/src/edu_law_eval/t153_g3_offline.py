"""T153 G3: Adaptive retrieval V4 vs V5 + STRUCTURED_V1, replayed offline (ADR-0107, 0 LLM).

Router, clarification and planner responses are replayed from the journals of earlier
live runs, keyed by the exact messages and output schema (V5 reuses the V4 prompt, so
its requests match). Every other role refuses calls. A case whose request was never
recorded is reported and excluded from both arms.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from contextlib import ExitStack
from pathlib import Path
from typing import Any, cast

from edu_law_rag.providers.chat import ChatMessage
from edu_law_rag.providers.output_schema import current_output_schema
from edu_law_rag.providers.query_factory import QueryChatClient, QueryProviders
from edu_law_rag.retrieval.bookrag.structure import BookRAGStructureProfile
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.routing import RouterProfile
from edu_law_rag.workflow.runtime import build_workflow_runtime

from edu_law_eval.offline_branch_eval import OfflineChatClient, development_cases, summarize
from edu_law_eval.t143_graph_v2_gate import T141_PROFILE
from edu_law_eval.t145_adaptive_dev import RANKING_ENV, SPLIT
from edu_law_eval.t152_stress_pilot import load_pilot
from edu_law_eval.t153_structured_offline import G2_FCR_TOLERANCE, G2_RANK_TOLERANCE, RULE_GRAPH
from edu_law_eval.t153_structured_offline import _score as score_case

JOURNALS = (Path("tmp/t151/dev-v1/run-budget/attempts.jsonl"),
            Path("tmp/t145/dev-v1/adaptive_v4-budget/attempts.jsonl"),
            Path("tmp/t152/pilot-v1/budget/attempts.jsonl"))
V4, V5 = "ADAPTIVE_V4", "ADAPTIVE_V5_STRUCTURED_V1"


def request_key(messages: Iterable[Mapping[str, Any]], schema: object, *,
                ordered: bool = False) -> str:
    """Same identity as the T145 memo: exact messages plus the active output schema.

    ``ordered`` keeps the schema's key order in the identity. A strict json_schema grammar emits
    keys in schema order, so two schemas that differ only in order are different requests
    (T163D planner fix); the default keeps the identity earlier journals were replayed with."""
    payload = [[m["role"], m["content"]] for m in messages] + [schema]
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=not ordered,
                                     default=str).encode()).hexdigest()


def load_responses(journals: Sequence[Path], *, ordered: bool = False) -> dict[str, str]:
    """First recorded successful response per request across the journals, in order."""
    responses: dict[str, str] = {}
    for journal in journals:
        starts: dict[int, str] = {}
        for line in journal.read_text("utf-8").splitlines():
            event = json.loads(line)
            if event["event"] == "START":
                starts[int(event["call"])] = request_key(event["messages"], event.get("schema"),
                                                         ordered=ordered)
            elif (event["event"] == "FINISH" and event.get("status") == "RESPONSE"
                  and int(event["call"]) in starts and event.get("responseText")):
                responses.setdefault(starts.pop(int(event["call"])), str(event["responseText"]))
    return responses


class ReplayClient:
    """Answers only requests recorded byte for byte; anything else fails loudly."""

    model = "replay-recorded-qwen"

    def __init__(self, responses: Mapping[str, str]) -> None:
        self._responses, self.misses = dict(responses), 0

    def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        key = request_key([m.model_dump() for m in messages], current_output_schema())
        if key not in self._responses:
            self.misses += 1
            raise RuntimeError("Request was not recorded by an earlier live run")
        return self._responses[key]


def replay_providers(responses: Mapping[str, str]) -> QueryProviders:
    refuse = cast(QueryChatClient, OfflineChatClient())
    replay = cast(QueryChatClient, ReplayClient(responses))
    return QueryProviders(decision=replay, fast=refuse, deep=refuse, planner=replay,
                          rerank=refuse, support=refuse, resources=ExitStack())


async def score_arm(root: Path, responses: Mapping[str, str], label: str,
                    cases: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    structured = label == V5
    runtime = build_workflow_runtime(
        root, {**RANKING_ENV, "ADAPTIVE_RULE_GRAPH_BUNDLE": RULE_GRAPH.as_posix()},
        providers=replay_providers(responses),
        router_profile=RouterProfile.V5 if structured else RouterProfile.V4,
        bookrag_structure_profile=(BookRAGStructureProfile.STRUCTURED_V1 if structured
                                   else BookRAGStructureProfile.OFF),
        **{k: v for k, v in T141_PROFILE.items() if k != "router_profile"})
    rows: list[dict[str, Any]] = []
    try:
        for case in cases:
            try:
                result = await runtime.workflow.retrieve(
                    str(case["question"]), QuestionContext(), request_id=f"t153g3-{case['caseId']}")
            except RuntimeError:
                rows.append({"caseId": case["caseId"], "method": label, "replayMissing": True})
                continue
            trace = result.trace
            rows.append({"caseId": case["caseId"], "method": label, "replayMissing": False,
                         "status": result.status,
                         "route": trace.initial_route.value if trace.initial_route else None,
                         "evidenceIds": [e.node_id for e in result.evidence[:5]],
                         **score_case(case, result.evidence, runtime)})
    finally:
        runtime.close()
    return rows


def paired(v4: Sequence[Mapping[str, Any]], v5: Sequence[Mapping[str, Any]]
           ) -> tuple[list[Mapping[str, Any]], list[Mapping[str, Any]], list[str]]:
    ok4 = {r["caseId"]: r for r in v4 if not r["replayMissing"]}
    ok5 = {r["caseId"]: r for r in v5 if not r["replayMissing"]}
    shared = sorted(set(ok4) & set(ok5))
    missing = sorted({str(r["caseId"]) for r in (*v4, *v5)} - set(shared))
    return [ok4[i] for i in shared], [ok5[i] for i in shared], missing


def gate_g3(dev: Mapping[str, Mapping[str, float]], pilot: Mapping[str, Mapping[str, float]]
            ) -> dict[str, Any]:
    base, cand = dev[V4], dev[V5]
    checks = {
        "devRecallAt5": cand["recallAt5"] >= base["recallAt5"] - G2_RANK_TOLERANCE,
        "devMrrAt5": cand["mrrAt5"] >= base["mrrAt5"] - G2_RANK_TOLERANCE,
        "devFinalContextRecall": (cand["finalContextRecall"]
                                  >= base["finalContextRecall"] - G2_FCR_TOLERANCE),
        "pilotNotLower": all(pilot[V5][m] >= pilot[V4][m]
                             for m in ("recallAt5", "finalContextRecall")),
    }
    return {"checks": checks, "pass": all(checks.values())}


async def run(root: Path, output: Path) -> dict[str, Any]:
    if not output.is_relative_to(root / "tmp") or output.exists():
        raise ValueError("Use a new output directory under repository tmp")
    responses = load_responses([root / j for j in JOURNALS if (root / j).exists()])
    pilot, categories = load_pilot(root)
    report: dict[str, Any] = {"schemaVersion": "t153-g3-offline-v1", "llmCalls": 0,
                              "recordedResponses": len(responses)}
    output.mkdir(parents=True)
    metrics: dict[str, dict[str, dict[str, float]]] = {}
    for name, cases in (("dev", development_cases(root, root / SPLIT)), ("pilot", pilot)):
        arms = {label: await score_arm(root, responses, label, cases) for label in (V4, V5)}
        base, cand, missing = paired(arms[V4], arms[V5])
        (output / f"{name}-rows.jsonl").write_text("".join(
            json.dumps(r, ensure_ascii=False) + "\n" for r in (*arms[V4], *arms[V5])),
            encoding="utf-8")
        metrics[name] = {V4: summarize(base), V5: summarize(cand)}
        report[name] = {"cases": len(base), "replayMissing": missing, **metrics[name],
                        "routes": {label: dict(Counter(str(r["route"]) for r in rows))
                                   for label, rows in ((V4, base), (V5, cand))},
                        "top5Changed": sum(a["evidenceIds"] != b["evidenceIds"]
                                           for a, b in zip(base, cand, strict=True))}
        if name == "pilot":
            report["pilotByCategory"] = {
                label: {cat: summarize([r for r in rows if categories[r["caseId"]] == cat])
                        for cat in sorted(set(categories.values()))}
                for label, rows in ((V4, base), (V5, cand))}
    report["g3"] = gate_g3(metrics["dev"], metrics["pilot"])
    (output / "summary.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n",
                                         encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    report = asyncio.run(run(Path.cwd().resolve(), args.output_dir.resolve()))
    print(json.dumps({k: report[k] for k in ("recordedResponses", "g3")}, indent=1))
    for name in ("dev", "pilot"):
        print(name, json.dumps({k: report[name][k] for k in ("cases", "replayMissing", "routes",
                                                             "top5Changed")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
