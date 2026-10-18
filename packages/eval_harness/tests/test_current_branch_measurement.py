"""New measurements must not reopen historical freezes or reservations."""

import asyncio
import json
from dataclasses import replace
from types import SimpleNamespace

import pytest
from edu_law_eval import branch_ablation_pipeline as pipeline
from edu_law_eval import branch_ablation_protocol as protocol
from edu_law_eval import branch_ablation_report as reporting
from edu_law_eval import branch_ablation_runner as runner


def test_current_measurement_layout_is_explicit_and_disjoint_from_historical_run():
    old = protocol.branch_layout(None)
    new = protocol.branch_layout("T132C")
    assert old.protocol_dir == protocol.PROTOCOL_DIR
    assert old.batch_dirs == runner.BATCH_DIRS
    assert new.protocol_dir == "tmp/t132c/protocol-20261015"
    assert new.batch_dirs == {"SMOKE": "tmp/t132c/smoke-20261015",
                              "DEVELOPMENT": "tmp/t132c/development-20261015"}
    assert not set(old.batch_dirs.values()) & set(new.batch_dirs.values())
    assert new.approval != old.approval and new.protocol_doc != old.protocol_doc
    assert new.summary_path == "tmp/t132c/summary-20261015.json"
    assert protocol.branch_layout(None) == old
    assert replace(new, experiment="copied") != new


@pytest.mark.parametrize("experiment", ["T130C", "copied", "../t121a", ""])
def test_unknown_measurement_identity_is_not_a_way_to_reset_budget(experiment):
    with pytest.raises(ValueError, match="experiment"):
        protocol.branch_layout(experiment)


def test_current_live_optin_is_required_before_protocol_or_credentials(tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Live guard was crossed")

    monkeypatch.setattr(runner, "validate_branch_protocol", forbidden)
    monkeypatch.setattr(runner, "run_native_baseline_comparison", forbidden)
    with pytest.raises(ValueError):
        asyncio.run(runner.run_branch_measurement(
            tmp_path, {}, batch="SMOKE", confirm_live_api=False, experiment="T132C",
        ))


@pytest.mark.parametrize("batch", ["SMOKE", "DEVELOPMENT"])
@pytest.mark.parametrize("occupied", ["output", "reservation"])
def test_current_measurement_cannot_resume_its_own_consumed_slot(
    tmp_path, monkeypatch, batch, occupied,
):
    calls = []

    def validate(root, *, experiment=None):
        calls.append(experiment)
        return {}

    def forbidden(*args, **kwargs):
        pytest.fail("Consumed reservation reached client construction")

    monkeypatch.setattr(runner, "validate_branch_protocol", validate)
    monkeypatch.setattr(runner, "run_native_baseline_comparison", forbidden)
    layout = protocol.branch_layout("T132C")
    path = (tmp_path / layout.batch_dirs[batch] if occupied == "output" else
            tmp_path / layout.protocol_dir / f"{batch.lower()}-reservation.json")
    if occupied == "output":
        path.mkdir(parents=True)
    else:
        path.parent.mkdir(parents=True)
        path.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="reserved"):
        asyncio.run(runner.run_branch_measurement(
            tmp_path, {}, batch=batch, confirm_live_api=True, experiment="T132C",
        ))
    assert calls == ["T132C"]
    assert not (tmp_path / protocol.PROTOCOL_DIR).exists()


def test_source_audit_selection_is_metadata_only_balanced_and_stable():
    cases = [{"caseId": f"case-{i:03}", "question": "not used"} for i in range(50)]
    first = protocol.branch_review_pairs(cases)
    assert len(first) == len({(r["caseId"], r["method"]) for r in first}) == 24
    assert all(sum(r["method"] == method for r in first) == 6 for method in protocol.VARIANTS)
    assert protocol.branch_review_pairs(list(reversed(cases))) == first
    assert protocol.branch_review_pairs([{**c, "question": "changed"} for c in cases]) == first


def test_raw_retrieval_is_scored_separately_from_empty_gated_context():
    cases = [{"caseId": "one", "caseType": "DIRECT", "questionFamilyId": "family",
              "evidence": [{"evidenceId": "E1", "nodeId": "needed"}],
              "requiredClaims": [{"supportOptions": [{"allOfEvidenceIds": ["E1"]}]}]}]
    records = [{"caseId": "one", "method": method, "status": "COMPLETE",
                "rawMetricContext": [{"nodeId": "needed", "text": "Source"}],
                "retrievalScore": {"recallAt5": 0, "mrrAt5": 0, "finalContextRecall": 0},
                "postVerifier": {"response": {"type": "ERROR"}}}
               for method in protocol.VARIANTS]
    raw = reporting.summarize_raw_branch_retrieval(cases, records)
    assert all(r["recallAt5"] == 1 for r in raw["methods"].values())
    assert all(r["strictPost"] == 0 for r in raw["methods"].values())
    assert all(r["retrievalScore"]["recallAt5"] == 0 for r in records)


def test_missing_raw_snapshot_is_unknown_not_zero_or_excluded():
    cases = [{"caseId": "one", "caseType": "DIRECT", "questionFamilyId": "family"}]
    records = [{"caseId": "one", "method": method, "status": "NOT_RUN"}
               for method in protocol.VARIANTS]
    raw = reporting.summarize_raw_branch_retrieval(cases, records)
    assert all(r["recallAt5"] is None for r in raw["methods"].values())
    assert all(r["groundedDenominator"] == 1 for r in raw["methods"].values())
    assert raw["paired"]["Recall@5"]["N_NATIVE_HYBRID"]["status"] == "INCOMPLETE"


@pytest.mark.parametrize("smoke_gate,expected", [
    ("FAIL", ["validate", "private-stub", "profile", "SMOKE", "report"]),
    ("PASS_DIAGNOSTIC_ONLY",
     ["validate", "private-stub", "profile", "SMOKE", "DEVELOPMENT", "judge", "report"]),
])
def test_new_identity_reaches_all_stages_without_changing_old_default(
    tmp_path, monkeypatch, smoke_gate, expected,
):
    calls = []

    def validated(root, *, experiment):
        assert root == tmp_path and experiment == "T132C"
        calls.append("validate")

    async def run(root, environment, *, batch, confirm_live_api, experiment):
        assert experiment == "T132C" and confirm_live_api
        calls.append(batch)
        return {"gate": smoke_gate if batch == "SMOKE" else "PASS_DIAGNOSTIC_ONLY"}

    def judge(root, environment, *, confirm_live_api, experiment):
        assert experiment == "T132C" and confirm_live_api
        calls.append("judge")

    def report(root, *, experiment):
        assert experiment == "T132C"
        calls.append("report")
        return {"measurementStatus": "STUB"}

    monkeypatch.setattr(pipeline, "os", SimpleNamespace(environ={}))
    monkeypatch.setattr(pipeline, "load_dotenv", lambda *a, **k: calls.append("private-stub"))
    monkeypatch.setattr(pipeline, "validate_common_profile", lambda env: calls.append("profile"))
    monkeypatch.setattr(pipeline, "validate_branch_protocol", validated)
    monkeypatch.setattr(pipeline, "run_branch_measurement", run)
    monkeypatch.setattr(pipeline, "judge_branch_answers", judge)
    monkeypatch.setattr(pipeline, "write_branch_report", report)
    assert asyncio.run(pipeline.run_milestone(
        tmp_path, confirm_live_api=True, experiment="T132C")) == {"measurementStatus": "STUB"}
    assert calls == expected


def test_blinded_audit_packet_retains_content_without_method_route_or_judge_score():
    record = {"method": "A_ADAPTIVE", "caseId": "known",
              "rawMetricContext": [{"nodeId": "source", "text": "Rule"}],
              "preVerifier": {"draft": {"sections": [{"text": "Initial"}]}},
              "postVerifier": {"response": {"type": "ANSWER", "answer": "Final",
                  "route": "HYBRID_RAG", "trace": {"requestId": "known"},
                  "citations": [{"nodeId": "source"}]}}, "strictSuccess": 1}
    case = {"question": "Question", "referenceAnswer": "Reference", "requiredClaims": []}
    packet = reporting.branch_review_packet(record, case, "blind-001")
    encoded = json.dumps(packet)
    assert packet["post"]["answer"] == "Final"
    assert packet["pre"]["sections"][0]["text"] == "Initial"
    assert packet["sources"] == record["rawMetricContext"]
    assert all(word not in encoded for word in ("A_ADAPTIVE", "HYBRID_RAG", "strictSuccess",
                                                "known", "route", "trace"))
