"""Offline three-variant rescoring preserves inputs and verifies frozen hashes."""

import hashlib
import importlib
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.retrieval.sources import CitationMetadata

TEXT = "Complete source provision."
VARIANTS = {"HYBRID_ONLY", "BOOKRAG_ONLY", "ADAPTIVE"}


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


class Sources:
    def resolve(self, node_id: str) -> CitationMetadata:
        return CitationMetadata(
            node_id=node_id,
            document_id="vnu_qd_3626_2022",
            document_number="3626/2022",
            document_title="Test source",
            hierarchy_path=("Article",),
            excerpt=TEXT,
            canonical_path="source.pdf",
            canonical_page_start=1,
            canonical_page_end=1,
        )


@pytest.fixture
def scenario(tmp_path: Path) -> SimpleNamespace:
    real_path = (
        Path(__file__).resolve().parents[3]
        / "output/archives/benchmark-history-20261006/gold-pilot-200-candidates.json"
    )
    cases = json.loads(real_path.read_text(encoding="utf-8"))[:2]
    for index, case in enumerate(cases):
        case.update(
            {
                "caseId": f"pilot-saved-{index}",
                "caseType": "DIRECT",
                "requiredClaims": [
                    {"claimId": "claim", "supportOptions": [{"allOfEvidenceIds": ["gold-1"]}]}
                ],
                "evidence": [{"evidenceId": "gold-1", "nodeId": f"required-{index}"}],
            }
        )
    candidate = tmp_path / "candidates.json"
    (tmp_path / "data").mkdir()
    source = tmp_path / "data/frozen-source.json"
    _write(candidate, cases)
    _write(source, {"sourceVersion": 1})
    hashes = {
        str(candidate.relative_to(tmp_path)): _sha(candidate),
        str(source.relative_to(tmp_path)): _sha(source),
    }
    hybrid = tmp_path / "hybrid.json"
    _write(
        hybrid,
        {
            "benchmarkSha256": _sha(candidate),
            "inputHashes": hashes,
            "cases": [
                {
                    "caseId": case["caseId"],
                    "after": {"nodeIds": [f"required-{index}"], "textBytes": len(TEXT.encode())},
                }
                for index, case in enumerate(cases)
            ],
        },
    )
    comparison = tmp_path / "comparison"
    comparison.mkdir()
    _write(
        comparison / "manifest.json",
        {
            "inputHashes": hashes,
            "caseIds": [case["caseId"] for case in cases],
            "variants": ["BOOKRAG_ONLY", "ADAPTIVE"],
        },
    )
    records = []
    for index, case in enumerate(cases):
        item = Evidence(
            node_id=f"required-{index}",
            document_id="vnu_qd_3626_2022",
            text=TEXT,
            hierarchy_path=("Article",),
            page_start=1,
            page_end=1,
            score=1,
            retrieval_methods=(RetrievalMethod.DENSE,),
        ).model_dump(mode="json", by_alias=True)
        for variant in ("BOOKRAG_ONLY", "ADAPTIVE"):
            hit = index == 0 or variant == "ADAPTIVE"
            records.append(
                {
                    "caseId": case["caseId"],
                    "variant": variant,
                    "attempt": 1,
                    "status": "READY" if hit else "ABSTENTION",
                    "evidence": [item] if hit else [],
                    "initialRoute": None,
                    "finalRoute": None,
                    "escalationReason": None,
                    "textBytes": len(TEXT.encode()) if hit else 0,
                    "trace": {"providerCallCount": 0},
                    "score": None,
                }
            )
    journal = comparison / "cases.jsonl"
    journal.write_text("\n".join(json.dumps(record) for record in records) + "\n", "utf-8")
    return SimpleNamespace(
        root=tmp_path,
        candidate=candidate,
        source=source,
        hybrid=hybrid,
        comparison=comparison,
        inputs=(candidate, source, hybrid, comparison / "manifest.json", journal),
    )


def _rescore(
    scenario: SimpleNamespace, monkeypatch: pytest.MonkeyPatch, *, output: Path | None = None
) -> dict[str, Any]:
    module = importlib.import_module("edu_law_eval.saved_retrieval")
    monkeypatch.setattr(module, "bookrag_sources", lambda *args, **kwargs: Sources())
    return module.rescore_saved_retrieval(
        repository_root=scenario.root,
        candidate_path=scenario.candidate,
        hybrid_artifact=scenario.hybrid,
        comparison_dir=scenario.comparison,
        output_dir=output or scenario.root / "tmp/rescored",
    )


def test_saved_rescore_uses_one_visible_policy_for_three_variants_without_mutation(
    scenario: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    before = {path: path.read_bytes() for path in scenario.inputs}

    report = _rescore(scenario, monkeypatch)

    assert set(report["variants"]) == VARIANTS
    for variant in VARIANTS:
        assert (
            report["variants"][variant]["metricProtocolVersion"] == "2.2-fragment-visible-context"
        )
        assert report["variants"][variant]["evaluatedCaseCount"] == 2
    assert report["variants"]["HYBRID_ONLY"]["finalContextRecall"] == 1
    assert report["variants"]["ADAPTIVE"]["finalContextRecall"] == 1
    assert report["variants"]["BOOKRAG_ONLY"]["finalContextRecall"] == 0.5
    assert all(path.read_bytes() == contents for path, contents in before.items())
    assert (scenario.root / "tmp/rescored/report.json").is_file()


@pytest.mark.parametrize("corruption", ("text_bytes", "candidate_hash", "source_hash"))
def test_saved_rescore_rejects_integrity_drift(
    scenario: SimpleNamespace, monkeypatch: pytest.MonkeyPatch, corruption: str
) -> None:
    if corruption == "text_bytes":
        saved = json.loads(scenario.hybrid.read_text("utf-8"))
        saved["cases"][0]["after"]["textBytes"] += 1
        _write(scenario.hybrid, saved)
    elif corruption == "candidate_hash":
        cases = json.loads(scenario.candidate.read_text("utf-8"))
        cases[0]["question"] = "Changed after retrieval was frozen?"
        _write(scenario.candidate, cases)
    else:
        _write(scenario.source, {"sourceVersion": 2})

    with pytest.raises(ValueError):
        _rescore(scenario, monkeypatch)


def test_saved_rescore_rejects_output_outside_repository_tmp(
    scenario: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.raises(ValueError):
        _rescore(scenario, monkeypatch, output=scenario.root / "reports")
