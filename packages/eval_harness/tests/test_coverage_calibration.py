import asyncio
import json
from pathlib import Path

import pytest
from edu_law_eval.coverage_calibration import (
    calibration_gate,
    load_coverage_dataset,
    run_coverage_calibration,
)
from edu_law_rag.providers.chat import ProviderResponseError
from edu_law_rag.providers.workflow import FakeJsonChatProvider

ROOT = Path(__file__).resolve().parents[3]
DATASET = ROOT / "docs/evaluation/coverage-calibration-v1.json"


def records():
    return [
        {
            "caseId": str(i),
            "expectedSupported": i < 24,
            "status": "READY",
            "predictedSupported": i < 24,
            "proofComplete": i < 24,
        }
        for i in range(48)
    ]


def test_gate_requires_zero_false_support_and_22_true_support():
    values = records()
    values[0]["predictedSupported"] = False
    values[1]["proofComplete"] = False
    assert calibration_gate(values)["passed"]
    values[2]["predictedSupported"] = False
    assert not calibration_gate(values)["passed"]


def test_unsafe_support_incomplete_provider_or_missing_rows_fail_gate():
    for field, value in [("predictedSupported", True), ("status", "PROVIDER_ERROR")]:
        values = records()
        values[24][field] = value
        assert not calibration_gate(values)["passed"]
    assert not calibration_gate(records()[:-1])["passed"]
    with pytest.raises(ValueError):
        calibration_gate(records() + [records()[0]])


def test_source_checked_dataset_has_intact48_controls():
    dataset = load_coverage_dataset(ROOT, DATASET)
    assert len(dataset.cases) == 48
    assert len(dataset.sources) == 3
    assert sum(c.expected_supported for c in dataset.cases) == 24
    assert dataset.review_status == "SOURCE_CHECKED_BY_AGENT_NOT_HUMAN_REVIEWED"


def test_changed_source_text_or_labels_rejected_before_network(tmp_path):
    value = json.loads(DATASET.read_text(encoding="utf-8"))
    next(iter(value["units"].values()))["text"] += "invented"
    altered = ROOT / "tmp/t103/altered-test.json"
    altered.parent.mkdir(parents=True, exist_ok=True)
    altered.write_text(json.dumps(value), encoding="utf-8")
    with pytest.raises(ValueError):
        load_coverage_dataset(ROOT, altered)
    value = json.loads(DATASET.read_text(encoding="utf-8"))
    value["cases"][0]["expected_supported"] = False
    altered.write_text(json.dumps(value), encoding="utf-8")
    with pytest.raises(ValueError):
        load_coverage_dataset(ROOT, altered)


def test_output_must_be_under_tmp_before_model_calls():
    provider = FakeJsonChatProvider(model="fake", responses=[])
    with pytest.raises(ValueError):
        asyncio.run(
            run_coverage_calibration(
                repository_root=ROOT,
                dataset_path=DATASET,
                output_dir=ROOT / "data/main_data/forbidden",
                provider=provider,
                provider_settings={},
            )
        )
    assert not provider.calls


def fake_responses(data):
    responses = []
    for case in data.cases:
        refs = [
            f"E{case.source_ids.index(i) + 1:03d}"
            for i in case.required_source_ids
            if i in case.source_ids
        ]
        responses.append(
            json.dumps(
                {
                    "status": "SUPPORTED" if case.expected_supported else "PARTIAL",
                    "answerableAspects": ["One supported aspect"],
                    "missingAspects": []
                    if case.expected_supported
                    else ["Another required aspect"],
                    "qualifications": "Source conditions checked in this fixture.",
                    "proofs": [{"evidenceId": i, "spanIds": [i + ":S001"]} for i in refs],
                }
            )
        )
    return responses


def test_full_run_receipts_resume_and_label_isolation(tmp_path):
    data = load_coverage_dataset(ROOT, DATASET)
    provider = FakeJsonChatProvider(model="fake", responses=fake_responses(data))
    output = tmp_path / "calibration"
    kwargs = dict(
        repository_root=ROOT,
        dataset_path=DATASET,
        output_dir=output,
        provider_settings={"testOnly": True},
    )
    report = asyncio.run(run_coverage_calibration(provider=provider, **kwargs))
    assert report["gate"]["passed"]
    assert report["modelCalls"] == len(provider.calls) == 48
    receipts = [
        json.loads(s)
        for s in (output / "provider-receipts.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert len(receipts) == 96
    assert all("expected_supported" not in json.dumps(r.get("identity", {})) for r in receipts)
    replay = FakeJsonChatProvider(model="fake", responses=[])
    assert asyncio.run(run_coverage_calibration(provider=replay, **kwargs)) == report
    assert not replay.calls
    with pytest.raises(ValueError):
        asyncio.run(
            run_coverage_calibration(
                provider=replay, **{**kwargs, "provider_settings": {"changed": True}}
            )
        )


def test_recorded_failure_is_not_retried_and_does_not_poison_next_case(tmp_path):
    data = load_coverage_dataset(ROOT, DATASET)
    responses = fake_responses(data)
    responses[0] = ProviderResponseError("Synthetic unavailable response")
    provider = FakeJsonChatProvider(model="fake", responses=responses)
    output = tmp_path / "failed-calibration"
    kwargs = dict(
        repository_root=ROOT, dataset_path=DATASET, output_dir=output, provider_settings={}
    )
    report = asyncio.run(run_coverage_calibration(provider=provider, **kwargs))
    assert not report["gate"]["passed"] and report["gate"]["errorCount"] == 1
    rows = [
        json.loads(s) for s in (output / "cases.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert rows[0]["status"] == "PROVIDER_ERROR"
    assert rows[1]["status"] == "READY"
    replay = FakeJsonChatProvider(model="fake", responses=[])
    asyncio.run(run_coverage_calibration(provider=replay, **kwargs))
    assert not replay.calls


def test_unfinished_receipt_blocks_resume_before_calls(tmp_path):
    output = tmp_path / "unfinished"
    data = load_coverage_dataset(ROOT, DATASET)
    kwargs = dict(
        repository_root=ROOT, dataset_path=DATASET, output_dir=output, provider_settings={}
    )
    provider = FakeJsonChatProvider(model="fake", responses=fake_responses(data))
    asyncio.run(run_coverage_calibration(provider=provider, **kwargs))
    with (output / "provider-receipts.jsonl").open("a") as stream:
        stream.write(json.dumps({"state": "START", "inputKey": "unfinished"}) + "\n")
    replay = FakeJsonChatProvider(model="fake", responses=[])
    with pytest.raises(ValueError, match="Unfinished"):
        asyncio.run(run_coverage_calibration(provider=replay, **kwargs))
    assert not replay.calls
