from __future__ import annotations

import asyncio
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from edu_law_eval import saved_evidence_reranking as module
from edu_law_eval.retrieval_comparison import visible_context
from edu_law_eval.retrieval_scoring import EvidenceRequirementGroup, score_retrieval_case
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.retrieval.sources import CitationMetadata


class Sources:
    def resolve(self, node: str) -> CitationMetadata:
        return CitationMetadata(
            node_id=node,
            document_id="doc",
            document_number="test",
            document_title="Test",
            hierarchy_path=("doc", node),
            excerpt=f"Rule text for {node}.",
            canonical_path="source.pdf",
            canonical_page_start=1,
            canonical_page_end=1,
        )


@pytest.fixture
def saved(tmp_path: Path, monkeypatch) -> SimpleNamespace:
    source = tmp_path / "tmp/source"
    source.mkdir(parents=True)
    sources = Sources()
    monkeypatch.setattr(module, "bookrag_sources", lambda _: sources)
    units = tuple(
        Evidence(
            node_id=f"n{i}",
            document_id="doc",
            text=f"Rule text for n{i}.",
            hierarchy_path=("doc", f"n{i}"),
            page_start=1,
            page_end=1,
            score=1,
            retrieval_methods=(RetrievalMethod.TREE,),
        )
        for i in range(6)
    )
    group = EvidenceRequirementGroup.model_validate({"anyOf": [{"allOf": ["n5"]}]})
    score = score_retrieval_case(
        (group,), visible_context(units, sources), evaluate_precision=True
    ).model_dump(mode="json", by_alias=True)
    case = {
        "caseId": "test",
        "caseType": "DIRECT",
        "question": "Find the last rule",
        "evidence": [{"evidenceId": "hidden-gold", "nodeId": "n5"}],
        "requiredClaims": [
            {"claimId": "g", "supportOptions": [{"allOfEvidenceIds": ["hidden-gold"]}]}
        ],
    }
    candidate = tmp_path / "tmp/candidates.json"
    candidate.write_text(json.dumps([case]), encoding="utf-8")
    manifest = {
        "inputHashes": {"tmp/candidates.json": hashlib.sha256(candidate.read_bytes()).hexdigest()},
        "caseIds": ["test"],
        "protocol": "test",
    }
    (source / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    records = [
        {
            "caseId": "test",
            "variant": variant,
            "question": case["question"],
            "status": "READY",
            "finalRoute": route,
            "score": score,
            "evidence": [u.model_dump(mode="json", by_alias=True) for u in units],
            "scoringContext": [
                u.model_dump(mode="json", by_alias=True) for u in visible_context(units, sources)
            ],
            "textBytes": sum(len(u.text.encode()) for u in units),
        }
        for variant, route in (
            ("BOOKRAG_ONLY", "HIERARCHICAL_RAG"),
            ("ADAPTIVE", "HIERARCHICAL_RAG"),
            ("HYBRID_ONLY", "HYBRID_RAG"),
        )
    ]
    (source / "cases.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in records), encoding="utf-8"
    )
    return SimpleNamespace(
        root=tmp_path,
        source=source,
        candidate=candidate,
        output=tmp_path / "tmp/reranked",
        records=records,
    )


def run(saved, provider):
    return asyncio.run(
        module.run_saved_evidence_reranking(
            repository_root=saved.root,
            candidate_path=saved.candidate,
            source_dir=saved.source,
            output_dir=saved.output,
            provider=provider,
        )
    )


def test_saved_ablation_dedupes_identical_inputs_and_keeps_all_context(saved) -> None:
    provider = FakeJsonChatProvider(
        model="fake",
        responses=[
            json.dumps(
                {
                    "facets": ["last rule"],
                    "candidates": [
                        {
                            "evidenceId": "E006",
                            "relevance": 3,
                            "facetIndices": [0],
                            "quote": "Rule text for n5.",
                        }
                    ],
                }
            )
        ],
    )
    report = run(saved, provider)
    assert report["uniqueModelInputs"] == 1
    assert report["contextPreservationFailures"] == 0
    assert report["variants"]["RELEVANCE"]["BOOKRAG_ONLY"]["recallAt5"] == 1
    assert report["variants"]["ORIGINAL"]["BOOKRAG_ONLY"]["recallAt5"] == 0
    assert len(provider.calls) == 1
    assert "hidden-gold" not in provider.calls[0][1].content
    assert run(saved, FakeJsonChatProvider(model="fake", responses=[])) == report


def test_resume_refuses_changed_saved_evidence_before_model(saved) -> None:
    provider = FakeJsonChatProvider(model="fake", responses=['{"facets":["rule"],"candidates":[]}'])
    run(saved, provider)
    with (saved.source / "cases.jsonl").open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(saved.records[0]) + "\n")
    with pytest.raises(ValueError, match="inputs"):
        run(saved, FakeJsonChatProvider(model="fake", responses=[]))


def test_scoring_context_tamper_fails_before_network(saved) -> None:
    saved.records[0]["scoringContext"][0]["text"] = "tampered"
    (saved.source / "cases.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in saved.records), encoding="utf-8"
    )
    provider = FakeJsonChatProvider(model="fake", responses=[])
    with pytest.raises(ValueError, match="canonical"):
        run(saved, provider)
    assert provider.calls == ()


def test_output_cannot_overwrite_source(saved) -> None:
    saved.output = saved.source
    with pytest.raises(ValueError, match="overlap"):
        run(saved, FakeJsonChatProvider(model="fake", responses=[]))


def test_bounded_checkpoint_resumes_without_repeating_finished_input(saved) -> None:
    provider = FakeJsonChatProvider(model="fake", responses=[
        '{"facets":["rule"],"candidates":[]}'
    ])
    checkpoint = asyncio.run(module.run_saved_evidence_reranking(
        repository_root=saved.root, candidate_path=saved.candidate,
        source_dir=saved.source, output_dir=saved.output, provider=provider, max_new_inputs=1,
    ))
    assert checkpoint["status"] == "IN_PROGRESS"
    assert not (saved.output / "report.json").exists()
    report = run(saved, FakeJsonChatProvider(model="fake", responses=[]))
    assert report["status"] == "COMPLETE"
    assert report["uniqueModelInputs"] == 1


def test_unfinished_receipt_prevents_silent_retry(saved) -> None:
    run(saved, FakeJsonChatProvider(model="fake", responses=[
        '{"facets":["rule"],"candidates":[]}'
    ]))
    with (saved.output / "provider-receipts.jsonl").open("a", encoding="utf-8") as stream:
        stream.write(json.dumps({"state": "START", "inputKey": "interrupted"}) + "\n")
    provider = FakeJsonChatProvider(model="fake", responses=[])
    with pytest.raises(ValueError, match="Unfinished"):
        run(saved, provider)
    assert provider.calls == ()
