"""Synthetic capability-v1 cases for scorer tests (no content from the locked bank).

Quotes are the real text of real nodes of the repo's clean Tree, so the same text serves the
evidence check and the citation-presence check the answer judge makes.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from collections.abc import Sequence
from functools import cache
from pathlib import Path
from typing import Any

from edu_law_eval.capability.dataset import Benchmark, load_committed_benchmark
from edu_law_rag.providers.chat import ChatMessage

REPO = Path(__file__).resolve().parents[3]
TREE = REPO / "data/processed/clean-tree-v1-2.json"
R14 = "node:vnu_qd_5115_2014:attached_regulation"
R22 = "node:vnu_qd_3626_2022:attached_regulation"
R10 = "node:vnu_qd_3079_2010:attached_regulation"
N_A = f"{R14}:article_20:clause_1:point_a"
N_C3 = f"{R14}:article_20:clause_3"
N_L1 = f"{R14}:article_30:clause_1"
N_L2 = f"{R14}:article_31:clause_2"
N_SUP = f"{R14}:article_31:clause_4"
N_2010 = f"{R10}:article_29:clause_2"
N_2022 = f"{R22}:article_23:clause_2"


@cache
def node_text(node_id: str) -> str:
    tree = json.loads(TREE.read_text(encoding="utf-8"))
    nodes = {n["nodeId"]: n for d in tree["documents"] for n in d["nodes"]}
    return str(nodes[node_id]["normalizedText"])


def evidence(eid: str, role: str, node: str) -> dict[str, Any]:
    return {"evidenceId": eid, "role": role, "nodeId": node, "legalLocation": node,
            "quote": node_text(node)}


def claim(cid: str, text: str, tier: str, *evidence_ids: str) -> dict[str, Any]:
    options = [{"allOfEvidenceIds": list(evidence_ids)}] if evidence_ids else []
    return {"claimId": cid, "text": text, "tier": tier, "supportOptions": options}


def case(case_id: str, capability: str, exposure: str, ev: list[dict[str, Any]],
         claims: list[dict[str, Any]], *, route: str | None,
         nearest: Sequence[Any] = ()) -> dict[str, Any]:
    return {
        "caseId": case_id, "capability": capability, "exposureVariant": exposure,
        "questionFamilyId": f"family-{case_id}", "question": f"Câu hỏi {case_id}?",
        "caseType": "DIRECT", "evidence": ev, "referenceAnswer": f"Đáp án mẫu {case_id}.",
        "requiredClaims": claims, "prohibitedClaims": ["ý-cấm"],
        "nearestProvisions": list(nearest), "reasoning": {"expectedRoute": route},
        "authoringNotes": {"ignored": True},
    }


def cases() -> list[dict[str, Any]]:
    t4_evidence = [evidence("ev-1", "ANCHOR", N_A), evidence("ev-2", "TARGET", N_C3)]
    t4_claims = [claim("claim-1", "ý-neo", "REQUIRED", "ev-1"),
                 claim("claim-2", "ý-đích", "REQUIRED", "ev-2")]
    return [
        case("cap-001", "T1", "NA", [evidence("ev-1", "ANCHOR", N_A)],
             [claim("claim-1", "ý-chính", "REQUIRED", "ev-1"),
              claim("claim-2", "ý-phụ", "OPTIONAL", "ev-1")], route="HYBRID_RAG"),
        case("cap-002", "T4", "HIDDEN", t4_evidence, t4_claims, route="HIERARCHICAL_RAG"),
        case("cap-003", "T4", "EXPOSED", t4_evidence, t4_claims, route="HIERARCHICAL_RAG"),
        case("cap-004", "T7", "EXPOSED",
             [evidence("ev-1", "TARGET", N_L1), evidence("ev-2", "TARGET", N_L2),
              evidence("ev-3", "SUPPORT", N_SUP)],
             [claim("claim-1", "mục-một", "REQUIRED", "ev-1"),
              claim("claim-2", "mục-hai", "REQUIRED", "ev-2"),
              claim("claim-3", "ý-thủ-tục", "OPTIONAL", "ev-3")],
             route="HIERARCHICAL_RAG",
             nearest=[{"nodeId": f"{R14}:article_18", "reason": "gây nhiễu"}]),
        case("cap-005", "T9", "NA", [],
             [claim("claim-insufficient", "chưa-đủ-căn-cứ", "REQUIRED"),
              claim("claim-boundary", "ý-gần", "OPTIONAL")],
             route=None, nearest=[f"{R14}:article_18"]),
        case("cap-006", "T6A", "NA",
             [evidence("ev-1", "ANCHOR", N_2010), evidence("ev-2", "ANCHOR", N_2022)],
             [claim("claim-1", "ý-2010", "REQUIRED", "ev-1"),
              claim("claim-2", "ý-2022", "REQUIRED", "ev-2")],
             route=None),
    ]


def write_bank(directory: Path, items: list[dict[str, Any]] | None = None) -> tuple[Path, Path]:
    items = cases() if items is None else items
    directory.mkdir(parents=True, exist_ok=True)
    dataset = directory / "bank.json"
    dataset.write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
    commitment = directory / "commitment.json"
    commitment.write_text(json.dumps({
        "schemaVersion": "capability-benchmark-commitment-v1", "status": "LOCKED",
        "datasetSha256": hashlib.sha256(dataset.read_bytes()).hexdigest(),
        "rows": len(items),
        "countsByCapability": dict(Counter(c["capability"] for c in items)),
        "countsByExposure": dict(Counter(c["exposureVariant"] for c in items)),
    }), encoding="utf-8")
    return dataset, commitment


def load_bank(directory: Path) -> Benchmark:
    return load_committed_benchmark(*write_bank(directory))


def source(node_or_text: str, *documents: str) -> dict[str, Any]:
    text = node_text(node_or_text) if node_or_text.startswith("node:") else node_or_text
    if not documents:
        documents = (node_or_text.split(":")[1],) if node_or_text.startswith("node:") \
            else ("vnu_qd_5115_2014",)
    return {"text": text, "kind": "SOURCE", "documentIds": list(documents)}


def write_run(directory: Path, bench: Benchmark, system: str,
              records: dict[str, dict[str, Any]]) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "run-manifest.json").write_text(json.dumps({
        "schemaVersion": "capability-run-v1", "system": system, "runId": f"test-{system}",
        "datasetSha256": bench.sha256, "createdAt": "2026-11-13T00:00:00Z",
        "codeRevision": "test", "configSha256": "0" * 64, "answerModel": "fake",
        "contextBudgetBytes": 24000}), encoding="utf-8")
    lines = []
    for gold in bench.cases:
        record = records.get(gold.case_id) or {"responseType": "ERROR", "errorCode": "SKIPPED"}
        lines.append(json.dumps({"caseId": gold.case_id, **record}, ensure_ascii=False))
    (directory / "records.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return directory


class FakeJudge:
    """Deterministic stand-in for both judges.

    Answer judge: conclusion 1 when every requiredClaim text is in the answer, reasoning 0 when
    the answer says "sai-lập-luận", citation 1 (the real judge forces 0 on invalid citations).
    Meaning judge: 1 when the response says "chưa-đủ-căn-cứ".
    """

    model = "fake-judge"

    def __init__(self) -> None:
        self.calls = 0
        self.bodies: list[dict[str, Any]] = []

    def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        self.calls += 1
        body = json.loads(messages[1].content)
        self.bodies.append(body)
        if "response" in body:
            return json.dumps({"conveysInsufficient": int("chưa-đủ-căn-cứ" in body["response"]),
                               "reason": "giả lập"})
        answer = body["answer"]
        conclusion = int(all(c["text"] in answer for c in body["requiredClaims"]))
        return json.dumps({
            "citationScore": 1, "reasoningScore": int("sai-lập-luận" not in answer),
            "conclusionScore": conclusion, "citationReason": "giả lập",
            "reasoningReason": "giả lập", "conclusionReason": "giả lập", "errorType": None,
        })
