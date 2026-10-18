"""Approval/input/source/profile drift stops calibration before provider calls."""

import importlib
import json

import pytest
from edu_law_eval.answer_judge import JudgeInput
from edu_law_eval.judge_calibration import _input_hash
from edu_law_rag.retrieval.sources import CitationMetadata


def api():
    return importlib.import_module("edu_law_eval.calibration_freeze")


class Sources:
    def resolve(self, node_id):
        return CitationMetadata(
            node_id=node_id, document_id="doc", document_number="1/2022",
            document_title="Regulation", hierarchy_path=("Article",), excerpt="Rule",
            canonical_path="data/main_data/canonical/source.pdf",
            canonical_page_start=1, canonical_page_end=1,
        )


@pytest.fixture
def inputs(tmp_path):
    packet = tmp_path / "tmp/packet"
    packet.mkdir(parents=True)
    pdf = tmp_path / "data/main_data/canonical/source.pdf"
    pdf.parent.mkdir(parents=True)
    pdf.write_bytes(b"canonical unchanged")
    authority = tmp_path / "docs/decisions/delegation.md"
    authority.parent.mkdir(parents=True)
    authority.write_text("Explicit user delegation for AI review and live calibration",
                         encoding="utf8")
    rows, reviews = [], []
    import hashlib

    for index in range(32):
        item = JudgeInput.model_validate({
            "caseId": f"cal-{index+1:03d}", "stage": "PRE_VERIFIER",
            "expectedBehavior": "GROUNDED_ANSWER", "question": f"Question{index}",
            "answer": "Answer[E1]", "referenceAnswer": "Reference",
            "goldEvidence": [{"nodeId": "node", "documentId": "doc", "text": "Rule"}],
            "retrievedEvidence": [{"nodeId": "node", "documentId": "doc", "text": "Rule"}],
            "citations": [{"nodeId": "node", "documentId": "doc", "canonicalPage": 1}],
        })
        rows.append(item.model_dump(mode="json", by_alias=True))
        reviews.append({
            "caseId": item.case_id, "familyId": f"family-{index // 4}", "tags": ["TEST"],
            "inputSha256": _input_hash(item), "status": "AI_REVIEWED", "sourceReviewed": True,
            "reviewer": "AI independent review", "reviewerKind": "USER_DELEGATED_AI",
            "delegationSha256": hashlib.sha256(authority.read_bytes()).hexdigest(),
            "referenceAnswer": "Reference", "citationScore": 1, "reasoningScore": 1,
            "conclusionScore": int(index % 4 < 2),
        })
    (packet / "blind-inputs.json").write_text(json.dumps(rows), encoding="utf8")
    review_file = tmp_path / "tmp/reviewed.json"
    review_file.write_text(json.dumps(reviews), encoding="utf8")
    return tmp_path, packet, review_file, authority, tmp_path / "tmp/frozen"


def freeze(paths):
    root, packet, review, authority, output = paths
    return api().freeze_calibration_review(
        repository_root=root, input_dir=packet, review_path=review,
        authorization_path=authority, output_dir=output, sources=Sources(),
    )


def test_freeze_keeps_ai_provenance_and_does_not_construct_clients(inputs, monkeypatch):
    monkeypatch.setattr("httpx.Client", lambda *a, **k: pytest.fail("Network forbidden"))
    manifest = freeze(inputs)
    assert manifest["humanReviewed"] is False and manifest["caseCount"] == 32
    assert manifest["uniqueInputCount"] == 32 and manifest["readiness"]["humanApprovedCount"] == 0
    assert manifest["judgeProfile"]["temperature"] == 0
    state = api().validate_frozen_calibration(
        repository_root=inputs[0], frozen_dir=inputs[-1], sources=Sources(),
        allow_delegated_ai=True,
    )
    assert len(state.inputs) == 32
    with pytest.raises(ValueError, match="ready|delegat|approval"):
        api().validate_frozen_calibration(
            repository_root=inputs[0], frozen_dir=inputs[-1], sources=Sources(),
        )


@pytest.mark.parametrize("kind", ["input", "review", "authority", "source", "profile",
                                  "fake-human", "missing-source"])
def test_frozen_drift_fails_before_calls(inputs, kind):
    freeze(inputs)
    output = inputs[-1]
    if kind in ("input", "review"):
        path = output / ("blind-inputs.json" if kind == "input" else "reviewed-labels.json")
        path.write_text(path.read_text(encoding="utf8") + " ", encoding="utf8")
    elif kind == "authority":
        inputs[3].write_text("changed delegation", encoding="utf8")
    elif kind == "source":
        (inputs[0] / "data/main_data/canonical/source.pdf").write_bytes(b"changed")
    else:
        path = output / "manifest.json"
        manifest = json.loads(path.read_text(encoding="utf8"))
        if kind == "profile":
            manifest["judgeProfile"]["temperature"] = 0.3
        elif kind == "fake-human":
            manifest["humanReviewed"] = True
        else:
            manifest["sourceHashes"] = {}
            (inputs[0] / "data/main_data/canonical/source.pdf").write_bytes(b"changed")
        path.write_text(json.dumps(manifest), encoding="utf8")
    with pytest.raises(ValueError, match="drift|hash|profile|changed"):
        api().validate_frozen_calibration(
            repository_root=inputs[0], frozen_dir=output, sources=Sources(),
            allow_delegated_ai=True,
        )


def test_review_reference_change_is_not_silently_sent_with_old_input(inputs):
    rows = json.loads(inputs[2].read_text(encoding="utf8"))
    rows[0]["referenceAnswer"] = "Changed reference not in actual judge input"
    inputs[2].write_text(json.dumps(rows), encoding="utf8")
    with pytest.raises(ValueError, match="reference"):
        freeze(inputs)
    assert not inputs[-1].exists()


def test_old_packet_and_corpus_output_are_never_overwritten(inputs):
    freeze(inputs)
    with pytest.raises(ValueError, match="exist|overwrite"):
        freeze(inputs)
    with pytest.raises(ValueError, match="tmp|scope"):
        freeze((*inputs[:-1], inputs[0] / "data/main_data/bad-output"))


@pytest.mark.parametrize("fail_first", [False, True])
@pytest.mark.parametrize("profile", ["LEGACY", "EXPLICIT_FRAMEWORK_V2"])
def test_full_mock_run_preserves_attempts_and_failure_denominators(inputs, fail_first, profile):
    from edu_law_eval.judge_calibration_run import run_frozen_judge_calibration
    from edu_law_rag.providers.chat import ProviderRequestError

    class Fake:
        model = "deepseek-flash"
        temperature = 0
        max_tokens = 2048
        thinking = "disabled"

        def complete_json(self, messages):
            payload = json.loads(messages[1].content)
            index = int(payload["question"].removeprefix("Question"))
            if index == 0 and fail_first:
                raise ProviderRequestError("upstream secret not recorded", status_code=503)
            return json.dumps({"citationScore": 1, "reasoningScore": 1,
                               "conclusionScore": int(index % 4 < 2),
                               "citationReason": "Rule", "reasoningReason": "Reason",
                               "conclusionReason": "Answer", "errorType": None})

    root, packet, review, authority, frozen_output = inputs
    api().freeze_calibration_review(
        repository_root=root, input_dir=packet, review_path=review,
        authorization_path=authority, output_dir=frozen_output, sources=Sources(),
        instruction_profile=profile,
    )
    output = inputs[0] / "tmp/run"
    report = run_frozen_judge_calibration(
        repository_root=inputs[0], frozen_dir=inputs[-1], output_dir=output,
        provider=Fake(), sources=Sources(), confirm_live_api=True, allow_delegated_ai=True,
        instruction_profile=profile,
    )
    assert report["gate"] == ("INCOMPLETE" if fail_first else "PASS")
    assert report["providerCalls"] == (33 if fail_first else 32)
    assert report["humanReviewed"] is False
    assert len((output / "case-results.jsonl").read_text(encoding="utf8").splitlines()) == 32
    journal = (output / "judge-attempts.jsonl").read_text(encoding="utf8")
    assert "upstream secret" not in journal
    assert report["strict"]["positiveCount"] == 16
    with pytest.raises(ValueError, match="exist|overwrite"):
        run_frozen_judge_calibration(
            repository_root=inputs[0], frozen_dir=inputs[-1], output_dir=output,
            provider=Fake(), sources=Sources(), confirm_live_api=True, allow_delegated_ai=True,
            instruction_profile=profile,
        )


def test_non_grounded_packet_cannot_be_frozen(inputs):
    rows = json.loads((inputs[1] / "blind-inputs.json").read_text(encoding="utf8"))
    rows[0]["expectedBehavior"] = "CLARIFICATION"
    item = JudgeInput.model_validate(rows[0])
    (inputs[1] / "blind-inputs.json").write_text(json.dumps(rows), encoding="utf8")
    reviews = json.loads(inputs[2].read_text(encoding="utf8"))
    reviews[0]["inputSha256"] = _input_hash(item)
    inputs[2].write_text(json.dumps(reviews), encoding="utf8")
    with pytest.raises(ValueError, match="grounded|ready"):
        freeze(inputs)


def test_citation_only_source_is_included_in_hash_ledger(inputs):
    second_pdf = inputs[0] / "data/main_data/canonical/citation-only.pdf"
    second_pdf.write_bytes(b"citation canonical")
    rows = json.loads((inputs[1] / "blind-inputs.json").read_text(encoding="utf8"))
    rows[2]["citations"] = [{"nodeId": "citation-only", "documentId": "doc", "canonicalPage": 1}]
    (inputs[1] / "blind-inputs.json").write_text(json.dumps(rows), encoding="utf8")
    reviews = json.loads(inputs[2].read_text(encoding="utf8"))
    reviews[2]["inputSha256"] = _input_hash(JudgeInput.model_validate(rows[2]))
    inputs[2].write_text(json.dumps(reviews), encoding="utf8")

    class MultiSources(Sources):
        def resolve(self, node_id):
            metadata = super().resolve(node_id)
            return metadata.model_copy(update={
                "canonical_path": "data/main_data/canonical/citation-only.pdf",
            }) if node_id == "citation-only" else metadata

    root, packet, review, authority, output = inputs
    manifest = api().freeze_calibration_review(
        repository_root=root, input_dir=packet, review_path=review,
        authorization_path=authority, output_dir=output, sources=MultiSources(),
    )
    assert "data/main_data/canonical/citation-only.pdf" in manifest["sourceHashes"]


def test_v2_profile_freeze_is_explicit_and_cannot_be_replayed_as_legacy(inputs):
    root, packet, review, authority, output = inputs
    manifest = api().freeze_calibration_review(
        repository_root=root, input_dir=packet, review_path=review,
        authorization_path=authority, output_dir=output, sources=Sources(),
        instruction_profile="EXPLICIT_FRAMEWORK_V2",
    )
    assert manifest["judgeProfile"]["instructionProfile"] == "EXPLICIT_FRAMEWORK_V2"
    with pytest.raises(ValueError, match="profile"):
        api().validate_frozen_calibration(
            repository_root=root, frozen_dir=output, sources=Sources(), allow_delegated_ai=True,
        )
    frozen = api().validate_frozen_calibration(
        repository_root=root, frozen_dir=output, sources=Sources(), allow_delegated_ai=True,
        instruction_profile="EXPLICIT_FRAMEWORK_V2",
    )
    assert frozen.manifest["inputIdentities"] == manifest["inputIdentities"]
