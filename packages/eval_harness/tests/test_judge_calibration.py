"""Offline preparation never certifies unreviewed calibration labels."""

import importlib
import json

import pytest
from edu_law_eval.answer_judge import JudgeInput
from edu_law_eval.contracts import Behavior


def api():
    return importlib.import_module("edu_law_eval.judge_calibration")


def data():
    return [{
        "familyId": "permission-family", "tags": ["PERMISSION", "EXCEPTION"],
        "judgeInput": {
            "caseId": "negative-original-method-name", "stage": "PRE_VERIFIER",
            "expectedBehavior": "GROUNDED_ANSWER", "question": "May A request review?",
            "answer": "A is automatically approved [E1].", "referenceAnswer": None,
            "goldEvidence": [{"nodeId": "node1", "documentId": "doc1",
                              "text": "A signature permits requesting review, not approval."}],
            "retrievedEvidence": [], "citations": [],
        },
    }]


@pytest.fixture
def inputs(tmp_path):
    source = tmp_path / "tmp/seeds.json"
    source.parent.mkdir()
    source.write_text(json.dumps(data()), encoding="utf-8")
    protocol = tmp_path / "docs/evaluation/calibration.md"
    protocol.parent.mkdir(parents=True)
    protocol.write_text("Offline human review first", encoding="utf-8")
    return tmp_path, source, protocol, tmp_path / "tmp/packet"


def prepare(inputs):
    root, source, protocol, output = inputs
    return api().prepare_judge_calibration(
        repository_root=root, input_path=source, protocol_path=protocol, output_dir=output,
    )


def test_preparation_blinds_ids_preserves_answer_and_keeps_scores_pending(inputs, monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("Preparation must not construct network clients or read credentials")
    monkeypatch.setattr("httpx.Client", unexpected)
    monkeypatch.setattr("dotenv.load_dotenv", unexpected)
    manifest = prepare(inputs)
    output = inputs[-1]
    blind = json.loads((output / "blind-inputs.json").read_text(encoding="utf-8"))
    sheet = json.loads((output / "review-sheet.json").read_text(encoding="utf-8"))
    assert manifest["status"] == "PENDING_HUMAN_REVIEW"
    assert manifest["judgeProfile"]["model"] == "deepseek-flash"
    assert manifest["judgeProfile"]["temperature"] == 0
    assert manifest["providerCalls"] == 0 and manifest["heldOut"] is False
    item = JudgeInput.model_validate(blind[0])
    assert item.case_id == "cal-001"
    assert item.answer == data()[0]["judgeInput"]["answer"]
    assert item.expected_behavior is Behavior.GROUNDED_ANSWER
    assert "negative-original-method-name" not in json.dumps(blind)
    assert not {"tags", "expectedScores", "sourceCaseId", "reviewer"}.intersection(blind[0])
    assert sheet[0]["citationScore"] is None and sheet[0]["sourceReviewed"] is False
    assert "May A request review?" in (output / "review-packet.md").read_text(encoding="utf-8")


def test_existing_packet_and_source_drift_are_not_overwritten(inputs):
    prepare(inputs)
    before = (inputs[-1] / "manifest.json").read_bytes()
    inputs[1].write_text(json.dumps(data()) + " ", encoding="utf-8")
    with pytest.raises(ValueError, match="exist|directory|overwrite"):
        prepare(inputs)
    assert (inputs[-1] / "manifest.json").read_bytes() == before


@pytest.mark.parametrize("mutation", ["duplicate", "bad-tag", "unknown-field", "non-grounded"])
def test_invalid_seed_input_is_rejected_before_output(inputs, mutation):
    records = data()
    if mutation == "duplicate":
        records *= 2
    elif mutation == "bad-tag":
        records[0]["tags"] = []
    elif mutation == "unknown-field":
        records[0]["answerScore"] = 1
    else:
        records[0]["judgeInput"]["expectedBehavior"] = "CLARIFICATION"
    inputs[1].write_text(json.dumps(records), encoding="utf-8")
    with pytest.raises(ValueError):
        prepare(inputs)
    assert not inputs[-1].exists()


def test_paths_are_scoped_and_protocol_immutable(inputs):
    root, source, protocol, _ = inputs
    with pytest.raises(ValueError, match="tmp|scope"):
        api().prepare_judge_calibration(
            repository_root=root, input_path=source, protocol_path=protocol,
            output_dir=root / "data/main_data/packet",
        )
    assert protocol.read_text(encoding="utf-8") == "Offline human review first"


def test_cli_preparation_does_not_load_env_or_call_provider(inputs, monkeypatch, capsys):
    from edu_law_eval.cli import main
    def unexpected(*args, **kwargs):
        pytest.fail("Offline CLI must not read credentials or call providers")
    monkeypatch.setattr("httpx.Client", unexpected)
    monkeypatch.setattr("dotenv.load_dotenv", unexpected)
    root, source, protocol, output = inputs
    monkeypatch.chdir(root)
    monkeypatch.setattr("sys.argv", [
        "edu-law-eval", "judge-calibration-prepare", "--inputs", str(source),
        "--protocol", str(protocol), "--output-dir", str(output),
    ])
    main()
    assert "PENDING_HUMAN_REVIEW" in capsys.readouterr().out
    assert (output / "review-packet.md").exists()


def test_readiness_is_blocked_until_all_human_labels_sources_and_reference_are_ready(inputs):
    prepare(inputs)
    output = inputs[-1]
    blind = [JudgeInput.model_validate(i) for i in json.loads(
        (output / "blind-inputs.json").read_text(encoding="utf-8"))]
    sheet = json.loads((output / "review-sheet.json").read_text(encoding="utf-8"))
    assert api().calibration_readiness(blind, sheet, tolerances_approved=False)["ready"] is False
    sheet[0].update(status="HUMAN_REVIEWED", reviewer="human-reviewer", sourceReviewed=True,
                    citationScore=0, reasoningScore=0, conclusionScore=0,
                    referenceAnswer="A may request review; approval is not automatic.")
    assert api().calibration_readiness(blind, sheet, tolerances_approved=False)["ready"] is False
    result = api().calibration_readiness(blind, sheet, tolerances_approved=True)
    assert result["ready"] is True and result["approvedCount"] == 1
    assert "scores" not in result  # Readiness is not a judge measurement.


@pytest.mark.parametrize("mutation", ["missing", "duplicate", "bad-score", "changed-input"])
def test_review_sheet_cannot_drop_duplicate_or_relabel_inputs(inputs, mutation):
    prepare(inputs)
    output = inputs[-1]
    blind = [JudgeInput.model_validate(i) for i in json.loads(
        (output / "blind-inputs.json").read_text(encoding="utf-8"))]
    sheet = json.loads((output / "review-sheet.json").read_text(encoding="utf-8"))
    if mutation == "missing":
        sheet = []
    elif mutation == "duplicate":
        sheet *= 2
    elif mutation == "bad-score":
        sheet[0]["citationScore"] = True
    else:
        sheet[0]["inputSha256"] = "0" * 64
    with pytest.raises(ValueError):
        api().calibration_readiness(blind, sheet, tolerances_approved=True)
