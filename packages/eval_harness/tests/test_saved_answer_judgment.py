"""Offline contracts for rejudging immutable saved answers without the chatbot."""

import hashlib
import importlib
import json
from collections.abc import Sequence
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest
from edu_law_eval import answer_comparison
from edu_law_eval.answer_judge import AnswerStage, JudgeResult, JudgeStatus
from edu_law_eval.retrieval_comparison import _manifest
from edu_law_eval.retrieval_scoring import (
    EvidenceOption,
    EvidenceRequirementGroup,
    FinalContextUnit,
    score_retrieval_case,
)
from edu_law_rag.providers.chat import ChatMessage
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow import runtime as workflow_runtime
from edu_law_rag.workflow.contracts import (
    AbstentionResponse,
    AnswerResponse,
    Citation,
    Route,
)

VARIANTS = ("BOOKRAG_ONLY", "ADAPTIVE", "HYBRID_ONLY")
JUDGE_CONFIG = {
    "provider": "DEEPSEEK_API",
    "model": "synthetic-judge",
    "modelRevision": None,
    "temperature": 0.0,
    "topP": 1.0,
    "maxTokens": 2048,
    "promptSha256": "a" * 64,
}


class ChangingProvider:
    model = "synthetic-judge"

    def __init__(self, *responses: str) -> None:
        self.responses = list(responses)
        self.calls: list[tuple[ChatMessage, ...]] = []
        self.closed = False

    def complete_json(self, messages: Sequence[ChatMessage]) -> str:
        self.calls.append(tuple(messages))
        return self.responses.pop(0)

    def close(self) -> None:
        self.closed = True


class SyntheticSources:
    def resolve(self, node_id: str) -> CitationMetadata:
        if node_id != "synthetic-clause":
            raise KeyError(node_id)
        return CitationMetadata(
            node_id=node_id,
            document_id="synthetic-doc",
            document_number="SYNTHETIC/1",
            document_title="Synthetic test source",
            hierarchy_path=("Synthetic rule", "Clause 1"),
            excerpt="A completed synthetic form is required.",
            canonical_path="synthetic/source.pdf",
            canonical_page_start=1,
            canonical_page_end=1,
        )


def _response(score: int) -> str:
    return json.dumps(
        {
            "citationScore": score,
            "reasoningScore": score,
            "conclusionScore": score,
            "citationReason": f"Synthetic citation {score}.",
            "reasoningReason": f"Synthetic reasoning {score}.",
            "conclusionReason": f"Synthetic conclusion {score}.",
            "errorType": None,
        }
    )


def _case(case_id: str) -> dict[str, Any]:
    return {
        "caseId": case_id,
        "caseType": "SCENARIO_CALCULATION",
        "candidateStatus": "CANDIDATE_UNREVIEWED",
        "question": f"What form is required for synthetic case {case_id}?",
        "referenceAnswer": "A completed synthetic form is required.",
        "userContext": {"providedFacts": ["Synthetic program only."]},
        "requiredClaims": [
            {
                "claimId": "synthetic-claim",
                "supportOptions": [{"allOfEvidenceIds": ["gold-1"]}],
            }
        ],
        "evidence": [
            {
                "evidenceId": "gold-1",
                "nodeId": "synthetic-clause",
                "documentId": "synthetic-doc",
                "quote": "A completed synthetic form is required.",
            }
        ],
    }


def _record(case: dict[str, Any], variant: str, *, answered: bool) -> dict[str, Any]:
    evidence = Evidence(
        node_id="synthetic-clause",
        document_id="synthetic-doc",
        text="A completed synthetic form is required.",
        hierarchy_path=("Synthetic rule", "Clause 1"),
        page_start=1,
        page_end=1,
        retrieval_methods=(RetrievalMethod.DENSE,),
        score=1.0,
    )
    if answered:
        response = AnswerResponse(
            request_id=f"original-{case['caseId']}-{variant}",
            route=Route.HYBRID_RAG if variant == "HYBRID_ONLY" else Route.HIERARCHICAL_RAG,
            answer="A completed synthetic form is required [E1].",
            citations=(
                Citation(
                    evidence_id="E1",
                    node_id=evidence.node_id,
                    document_id=evidence.document_id,
                    document_number="SYNTHETIC/1",
                    hierarchy_path=evidence.hierarchy_path,
                    canonical_page=1,
                ),
            ),
        )
    else:
        response = AbstentionResponse(
            request_id=f"original-{case['caseId']}-{variant}",
            route=Route.HYBRID_RAG,
            reason="Synthetic no-answer fixture.",
        )
    original_judge = JudgeResult(
        case_id=case["caseId"],
        stage=AnswerStage.POST_VERIFIER,
        status=JudgeStatus.SCORED if answered else JudgeStatus.NO_ANSWER,
        citation_score=int(answered),
        reasoning_score=int(answered),
        conclusion_score=int(answered),
    )
    score = score_retrieval_case(
        (EvidenceRequirementGroup(any_of=(EvidenceOption(all_of=(evidence.node_id,)),)),),
        (FinalContextUnit(node_id=evidence.node_id, text=evidence.text),),
    )
    return {
        "caseId": case["caseId"],
        "caseType": case["caseType"],
        "candidateStatus": case["candidateStatus"],
        "question": case["question"],
        "expectedBehavior": "GROUNDED_ANSWER",
        "expectedResponseType": "ANSWER",
        "actualResponseType": response.type,
        "behaviorMatched": answered,
        "latencyMs": 123.0,
        "workflowResponse": response.model_dump(mode="json", by_alias=True),
        "candidateEvidenceIds": [evidence.node_id],
        "finalContext": [evidence.model_dump(mode="json", by_alias=True)],
        "judgeContextPolicy": "FINAL_TOP5_PLUS_ALL_CITED_EVIDENCE",
        "judgeContextEvidenceIds": ["E1"],
        "retrievalScore": score.model_dump(mode="json", by_alias=True),
        "judgeScore": original_judge.model_dump(mode="json", by_alias=True),
        "verificationAudit": None,
        "variant": variant,
    }


def _write_source(
    root: Path, cases: list[dict[str, Any]], *, absent: set[str] | None = None
) -> tuple[Path, list[dict[str, Any]]]:
    paths = {
        "packages/rag_engine/src/synthetic_runtime.py": "FROZEN_RUNTIME = True\n",
        "packages/eval_harness/src/synthetic_evaluator.py": "OLD_EVALUATOR = True\n",
        "configs/retrieval/synthetic.yaml": "budget: 36000\n",
        "apps/modal_qwen/main.py": "FROZEN_HOST = True\n",
        "data/benchmarks/synthetic-candidates.json": json.dumps(cases),
    }
    for relative, text in paths.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    source = root / "tmp/source-v2"
    source.mkdir(parents=True)
    manifest = _manifest(
        root, root / "data/benchmarks/synthetic-candidates.json", cases, include_hybrid=True
    )
    manifest.update({"evaluation": "FULL_ANSWER_COMMON_GUARDS_V1", "judge": JUDGE_CONFIG})
    (source / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    records = [
        _record(case, variant, answered=case["caseId"] not in (absent or set()))
        for case in cases
        for variant in VARIANTS
    ]
    _write_records(source / "cases.jsonl", records)
    return source, records


def _write_records(path: Path, records: list[dict[str, Any]]) -> None:
    path.write_text("".join(json.dumps(record) + "\n" for record in records), encoding="utf-8")


def _dependencies(monkeypatch: pytest.MonkeyPatch, provider: ChangingProvider) -> ModuleType:
    module = importlib.import_module("edu_law_eval.saved_answer_judgment")

    def forbidden_workflow(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("Saved judgment must never build Qwen workflow runtime")

    monkeypatch.setattr(workflow_runtime, "build_workflow_runtime", forbidden_workflow)
    monkeypatch.setattr(answer_comparison, "build_workflow_runtime", forbidden_workflow)
    monkeypatch.setattr(module, "build_workflow_runtime", forbidden_workflow, raising=False)
    monkeypatch.delenv("WORKFLOW_LLM_PROVIDER", raising=False)
    monkeypatch.setattr(module, "bookrag_sources", lambda *args: SyntheticSources())
    monkeypatch.setattr(module, "make_deepseek_judge_settings", lambda *args: object())
    monkeypatch.setattr(
        module,
        "judge_config_manifest",
        lambda *args: SimpleNamespace(model_dump=lambda **kwargs: dict(JUDGE_CONFIG)),
    )
    monkeypatch.setattr(module, "DeepSeekOpenAIChatClient", lambda *args: provider)
    return module


def _run(module: ModuleType, root: Path, source: Path) -> dict[str, Any]:
    return module.run_saved_answer_judgment(
        repository_root=root, source_dir=source, output_dir=root / "tmp/judgment-v3"
    )


def test_saved_judgment_scores_identical_inputs_once_preserves_records_and_resumes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source, originals = _write_source(tmp_path, [_case("synthetic-1")])
    original_bytes = {
        name: (source / name).read_bytes() for name in ("manifest.json", "cases.jsonl")
    }
    provider = ChangingProvider(_response(0), _response(1), _response(1))
    module = _dependencies(monkeypatch, provider)

    report = _run(module, tmp_path, source)

    assert report["uniqueJudgeInputs"] == 1
    assert len(report["groups"]) == 1
    assert report["sourceArtifactHashes"] == {
        name: hashlib.sha256(data).hexdigest() for name, data in original_bytes.items()
    }
    assert len(provider.calls) == 1
    assert provider.closed
    output = tmp_path / "tmp/judgment-v3"
    records = [
        json.loads(line) for line in (output / "cases.jsonl").read_text("utf-8").splitlines()
    ]
    assert {(item["caseId"], item["variant"]) for item in records} == {
        ("synthetic-1", variant) for variant in VARIANTS
    }
    for result, original in zip(records, originals, strict=True):
        for key in original.keys() - {"judgeScore"}:
            assert result[key] == original[key]
        assert result["judgeScore"]["caseId"] == original["caseId"]
        assert result["judgeScore"]["status"] == "SCORED"
        assert result["judgeScore"]["conclusionScore"] == 0
    assert set(report["variants"]) == set(VARIANTS)
    for aggregate in report["variants"].values():
        assert aggregate["runStatus"] == "COMPLETE"
        assert aggregate["expectedCaseCount"] == aggregate["completedCaseCount"] == 1
        assert aggregate["postVerifierAnswer"]["strictAnswerSuccess"] == 0
    assert _run(module, tmp_path, source)["uniqueJudgeInputs"] == 1
    assert len(provider.calls) == 1
    assert {name: (source / name).read_bytes() for name in original_bytes} == original_bytes


def test_deferred_all_type_source_can_use_frozen_tmp_sample_and_keeps_na_denominator(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cases = [_case("grounded"), {**_case("insufficient"), "caseType": "INSUFFICIENT_EVIDENCE"}]
    source, records = _write_source(tmp_path, cases, absent={"insufficient"})
    candidate = tmp_path / "tmp/frozen/sample.json"
    candidate.parent.mkdir(parents=True)
    candidate.write_text(json.dumps(cases), encoding="utf-8")
    manifest = _manifest(tmp_path, candidate, cases, include_hybrid=True,
                         include_non_grounded=True)
    manifest.update({"evaluation": "FULL_ANSWER_COMMON_GUARDS_V1", "judge": JUDGE_CONFIG,
                     "candidatePath": "tmp/frozen/sample.json", "deferJudging": True})
    (source / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    for record in records:
        record["judgeScore"] = JudgeResult(
            case_id=record["caseId"], stage=AnswerStage.POST_VERIFIER,
            status=JudgeStatus.EVALUATION_FAILED, error_type="DEFERRED_JUDGING",
        ).model_dump(mode="json", by_alias=True)
        if record["caseId"] == "insufficient":
            record.update(expectedBehavior="ABSTENTION", expectedResponseType="ABSTENTION",
                          behaviorMatched=True)
            record["retrievalScore"] = score_retrieval_case((), ()).model_dump(
                mode="json", by_alias=True)
    _write_records(source / "cases.jsonl", records)
    provider = ChangingProvider(_response(1))
    module = _dependencies(monkeypatch, provider)
    report = _run(module, tmp_path, source)
    assert len(provider.calls) == 1
    assert report["completedRecords"] == 6
    for aggregate in report["variants"].values():
        assert aggregate["postVerifierAnswer"]["eligibleCount"] == 1
        assert aggregate["postVerifierAnswer"]["strictAnswerSuccess"] == 1
        assert aggregate["judgeStatuses"]["NOT_APPLICABLE"] == 1
        assert aggregate["behaviorDiagnostic"]["accuracy"] == 1
        assert aggregate["runStatus"] == "COMPLETE"


@pytest.mark.parametrize("change", ["source-journal", "evaluator", "judge-config"])
def test_saved_judgment_resume_rejects_changed_lineage_before_provider_calls(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    source, records = _write_source(tmp_path, [_case("synthetic-1")])
    provider = ChangingProvider(_response(1), _response(0))
    module = _dependencies(monkeypatch, provider)
    _run(module, tmp_path, source)
    if change == "source-journal":
        records[0]["latencyMs"] = 456.0
        _write_records(source / "cases.jsonl", records)
    elif change == "evaluator":
        (tmp_path / "packages/eval_harness/src/synthetic_evaluator.py").write_text(
            "CHANGED_EVALUATOR = True\n", encoding="utf-8"
        )
    else:
        monkeypatch.setattr(
            module,
            "judge_config_manifest",
            lambda *args: SimpleNamespace(
                model_dump=lambda **kwargs: {**JUDGE_CONFIG, "maxTokens": 4096}
            ),
        )

    with pytest.raises(ValueError):
        _run(module, tmp_path, source)
    assert len(provider.calls) == 1


@pytest.mark.parametrize("malformed", ["missing", "unknown-case", "unknown-variant", "duplicate"])
def test_saved_judgment_rejects_incomplete_unknown_and_duplicate_source_pairs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, malformed: str
) -> None:
    source, records = _write_source(tmp_path, [_case("synthetic-1")])
    if malformed == "missing":
        records.pop()
    elif malformed == "unknown-case":
        records[0]["caseId"] = "not-in-dataset"
    elif malformed == "unknown-variant":
        records[0]["variant"] = "ORACLE_ROUTE"
    else:
        records.append(dict(records[0]))
    _write_records(source / "cases.jsonl", records)
    provider = ChangingProvider()
    module = _dependencies(monkeypatch, provider)

    with pytest.raises(ValueError):
        _run(module, tmp_path, source)
    assert provider.calls == []


@pytest.mark.parametrize(
    "relative",
    [
        "packages/rag_engine/src/synthetic_runtime.py",
        "configs/retrieval/synthetic.yaml",
        "apps/modal_qwen/main.py",
        "data/benchmarks/synthetic-candidates.json",
    ],
)
def test_saved_judgment_rejects_drift_in_frozen_runtime_and_dataset_inputs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, relative: str
) -> None:
    source, _ = _write_source(tmp_path, [_case("synthetic-1")])
    path = tmp_path / relative
    path.write_text(path.read_text("utf-8") + "\n", encoding="utf-8")
    provider = ChangingProvider()
    module = _dependencies(monkeypatch, provider)

    with pytest.raises(ValueError):
        _run(module, tmp_path, source)
    assert provider.calls == []


def test_saved_judgment_allows_evaluator_update_with_separate_lineage_and_same_judge_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source, _ = _write_source(tmp_path, [_case("synthetic-1")])
    path = tmp_path / "packages/eval_harness/src/synthetic_evaluator.py"
    path.write_text("NEW_EVALUATOR = True\n", encoding="utf-8")
    provider = ChangingProvider(_response(1))
    module = _dependencies(monkeypatch, provider)

    report = _run(module, tmp_path, source)

    assert len(provider.calls) == 1
    manifest = json.loads((tmp_path / "tmp/judgment-v3/manifest.json").read_text("utf-8"))
    assert manifest["candidatePath"] == "data/benchmarks/synthetic-candidates.json"
    assert (
        manifest["evaluatorInputHashes"][str(path.relative_to(tmp_path))]
        == hashlib.sha256(path.read_bytes()).hexdigest()
    )
    assert manifest["judge"] == JUDGE_CONFIG
    assert report["variants"]["ADAPTIVE"]["runStatus"] == "COMPLETE"


def test_saved_judgment_rejects_a_new_runtime_input_outside_the_frozen_set(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source, _ = _write_source(tmp_path, [_case("synthetic-1")])
    (tmp_path / "packages/rag_engine/src/new_runtime.py").write_text(
        "ADDED_AFTER_FREEZE = True\n", encoding="utf-8"
    )
    provider = ChangingProvider()
    module = _dependencies(monkeypatch, provider)

    with pytest.raises(ValueError):
        _run(module, tmp_path, source)
    assert provider.calls == []


def test_saved_judgment_keeps_no_answers_zero_and_failed_groups_incomplete(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source, _ = _write_source(
        tmp_path,
        [_case("synthetic-failed"), _case("synthetic-absent")],
        absent={"synthetic-absent"},
    )
    provider = ChangingProvider("not JSON", "still not JSON", "invalid JSON")
    module = _dependencies(monkeypatch, provider)

    report = _run(module, tmp_path, source)

    records = [
        json.loads(line)
        for line in (tmp_path / "tmp/judgment-v3/cases.jsonl").read_text("utf-8").splitlines()
    ]
    assert len(records) == 6
    failed = [item for item in records if item["caseId"] == "synthetic-failed"]
    absent = [item for item in records if item["caseId"] == "synthetic-absent"]
    assert len(failed) == len(absent) == 3
    for item in failed:
        assert item["judgeScore"]["status"] == "EVALUATION_FAILED"
        assert item["judgeScore"]["conclusionScore"] is None
    for item in absent:
        assert item["judgeScore"]["status"] == "NO_ANSWER"
        assert [
            item["judgeScore"][key]
            for key in ("citationScore", "reasoningScore", "conclusionScore")
        ] == [0, 0, 0]
    assert 1 <= len(provider.calls) <= 3
    assert report["uniqueJudgeInputs"] == 2
    for aggregate in report["variants"].values():
        assert aggregate["runStatus"] == "INCOMPLETE"
        assert aggregate["expectedCaseCount"] == aggregate["completedCaseCount"] == 2
        assert aggregate["postVerifierAnswer"]["status"] == "INCOMPLETE"
        assert aggregate["postVerifierAnswer"]["eligibleCount"] == 2
        assert aggregate["postVerifierAnswer"]["strictAnswerSuccess"] is None
        assert aggregate["diagnostics"]["noAnswerCaseIds"] == ["synthetic-absent"]
