import asyncio
import json

import pytest
from edu_law_eval.baseline_comparison import validate_common_profile, write_common_comparison
from test_common_baseline_workflow import QUESTION, suite


def test_common_profile_rejects_provider_budget_or_experiment_drift():
    env = {"WORKFLOW_LLM_PROVIDER": "EMPIRIOLABS", "EMPIRIOLABS_API_KEY": "test-key"}
    profile = validate_common_profile(env)
    assert profile["model"] == "qwen3-5-4b" and profile["temperature"] == 0
    assert profile["thinking"] is False and profile["webSearch"] is False
    assert "test-key" not in json.dumps(profile)
    for change in (
        {"WORKFLOW_LLM_PROVIDER": "QWEN_REMOTE"},
        {"EMPIRIOLABS_FAST_MAX_TOKENS": "999"},
        {"HIERARCHICAL_RAG_SUPPORT_MODE": "SPAN_SUPPORT"},
    ):
        with pytest.raises(ValueError):
            validate_common_profile(env | change)


def test_serial_runner_keeps_all_pairs_stage_identity_and_no_overwrite(tmp_path):
    runtime, _, _, _ = suite()
    cases = [{"caseId": "test-1", "question": QUESTION, "caseType": "INSUFFICIENT_EVIDENCE"}]
    output = tmp_path / "tmp/run"
    report = asyncio.run(
        write_common_comparison(
            repository_root=tmp_path,
            output_dir=output,
            suite=runtime,
            cases=cases,
            manifest={"caseIds": ["test-1"], "methods": list(runtime.methods)},
        )
    )
    assert report["completedPairs"] == report["expectedPairs"] == 4
    assert report["judgeStatus"] == "NOT_SCORED"
    records = [
        json.loads(line)
        for line in (output / "cases.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert len(records) == 4 and {item["method"] for item in records} == set(runtime.methods)
    assert all(item["caseId"] == "test-1" for item in records)
    assert all(item["retrievalScore"]["recallAt5"] is None for item in records)
    assert all(item["preVerifier"]["stage"] != item["postVerifier"]["stage"] for item in records)
    before = (output / "cases.jsonl").read_bytes()
    with pytest.raises(ValueError, match="new"):
        asyncio.run(
            write_common_comparison(
                repository_root=tmp_path,
                output_dir=output,
                suite=runtime,
                cases=cases,
                manifest={"caseIds": ["test-1"], "methods": list(runtime.methods)},
            )
        )
    assert (output / "cases.jsonl").read_bytes() == before


def test_runner_rejects_missing_pairs_or_external_output_before_calls(tmp_path):
    runtime, decision, _, _ = suite()
    cases = [{"caseId": "one", "question": QUESTION, "caseType": "DIRECT"}]
    for output, manifest in (
        (tmp_path / "outside", {"caseIds": ["one"], "methods": list(runtime.methods)}),
        (tmp_path / "tmp/run", {"caseIds": ["two"], "methods": list(runtime.methods)}),
    ):
        with pytest.raises(ValueError):
            asyncio.run(
                write_common_comparison(
                    repository_root=tmp_path,
                    output_dir=output,
                    suite=runtime,
                    cases=cases,
                    manifest=manifest,
                )
            )
    assert not decision.calls


def test_runner_keeps_provider_errors_in_all_method_denominators(tmp_path):
    from edu_law_rag.providers.chat import ProviderRequestError

    runtime, _, _, _ = suite([ProviderRequestError("private error")] * 4)
    cases = [{"caseId": "failure", "question": QUESTION, "caseType": "INSUFFICIENT_EVIDENCE"}]
    report = asyncio.run(
        write_common_comparison(
            repository_root=tmp_path,
            output_dir=tmp_path / "tmp/errors",
            suite=runtime,
            cases=cases,
            manifest={"caseIds": ["failure"], "methods": list(runtime.methods)},
        )
    )
    assert report["status"] == "MEASUREMENT_COMPLETE_WITH_WORKFLOW_ERRORS"
    assert report["completedPairs"] == 4
    assert all(
        value["caseCount"] == 1 and value["workflowErrorCaseIds"] == ["failure"]
        for value in report["methods"].values()
    )


def test_protocol_scorer_drift_fails_before_any_model_or_dataset_loading(tmp_path):
    import hashlib

    from edu_law_eval.baseline_comparison import load_frozen_common_protocol

    protocol = tmp_path / "tmp/protocol"
    (protocol / "sample").mkdir(parents=True)
    (protocol / "sample/sample.json").write_text("[]", encoding="utf-8")
    (protocol / "protocol.md").write_text("Frozen", encoding="utf-8")
    source = tmp_path / "data/source.json"
    source.parent.mkdir()
    source.write_text("[]", encoding="utf-8")

    def digest(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()

    lock = {
        "schemaVersion": "development-protocol-lock-v1",
        "sourcePath": "data/source.json",
        "sourceSha256": digest(source),
        "sampleSha256": digest(protocol / "sample/sample.json"),
        "protocolSha256": digest(protocol / "protocol.md"),
        "scorerSha256": "stale",
    }
    (protocol / "protocol-manifest.json").write_text(json.dumps(lock), encoding="utf-8")
    with pytest.raises(ValueError, match="scorer"):
        load_frozen_common_protocol(tmp_path, protocol)


def test_cli_requires_live_opt_in_and_review_before_reading_inputs(monkeypatch):
    from edu_law_eval.cli import main

    monkeypatch.setattr(
        "sys.argv",
        [
            "edu-law-eval",
            "baseline-comparison",
            "--baseline-root",
            "does-not-exist",
            "--protocol-dir",
            "does-not-exist",
            "--output-dir",
            "tmp/new",
        ],
    )
    with pytest.raises(SystemExit, match="confirm-live-api"):
        main()


def test_old_protocol_without_t115_common_condition_cannot_open_live_gate(tmp_path):
    import hashlib
    from pathlib import Path

    from edu_law_eval import retrieval_scoring
    from edu_law_eval.answer_judge import JUDGE_PROMPT_SHA256
    from edu_law_eval.baseline_comparison import load_frozen_common_protocol

    protocol = tmp_path / "tmp/protocol"
    (protocol / "sample").mkdir(parents=True)
    source = tmp_path / "source.json"
    source.write_text("[]", encoding="utf-8")
    (protocol / "sample/sample.json").write_text("[]", encoding="utf-8")
    (protocol / "protocol.md").write_text("Older condition", encoding="utf-8")

    def digest(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()

    lock = {
        "schemaVersion": "development-protocol-lock-v1",
        "sourcePath": "source.json",
        "sourceSha256": digest(source),
        "sampleSha256": digest(protocol / "sample/sample.json"),
        "protocolSha256": digest(protocol / "protocol.md"),
        "scorerSha256": digest(Path(retrieval_scoring.__file__)),
        "judgePromptSha256": JUDGE_PROMPT_SHA256,
        "answerStage": "POST_VERIFIER",
        "secondaryAnswerStage": "PRE_VERIFIER",
    }
    (protocol / "protocol-manifest.json").write_text(json.dumps(lock), encoding="utf-8")
    with pytest.raises(ValueError, match="common condition"):
        load_frozen_common_protocol(tmp_path, protocol)
