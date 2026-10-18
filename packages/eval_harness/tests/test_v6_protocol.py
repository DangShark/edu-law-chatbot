import asyncio
import hashlib
import json
from types import SimpleNamespace

import pytest
from edu_law_eval import v6_protocol
from edu_law_eval.diagnostic_budget import DiagnosticBudget
from edu_law_eval.diagnostic_protocol import METHODS, DiagnosticExecution, write_diagnostic_batch
from edu_law_eval.v6_protocol import freeze_v6_protocol, run_v6_smoke, validate_v6_freeze
from edu_law_eval.v6_smoke_gate import review_v6_smoke
from edu_law_rag.providers.chat import ChatMessage
from edu_law_rag.providers.output_schema import output_schema


def test_v6_freeze_refuses_existing_output_before_source_loading(tmp_path):
    output = tmp_path / "tmp/protocol"
    output.mkdir(parents=True)
    with pytest.raises(ValueError, match="new"):
        freeze_v6_protocol(tmp_path, tmp_path, tmp_path / "old", output)


def test_v6_freeze_refuses_output_outside_tmp(tmp_path):
    with pytest.raises(ValueError, match="tmp"):
        freeze_v6_protocol(tmp_path, tmp_path, tmp_path / "old", tmp_path / "elsewhere")


def test_v6_validation_refuses_legacy_protocol_without_loading_environment(tmp_path):
    protocol = tmp_path / "tmp/protocol"
    protocol.mkdir(parents=True)
    (protocol / "v6-runtime-freeze.json").write_text(
        json.dumps({"profile": "diagnostic-v5"}), encoding="utf8",
    )
    with pytest.raises(ValueError, match="v6"):
        validate_v6_freeze(tmp_path, protocol)


def test_v6_smoke_requires_live_opt_in_before_freeze_or_credentials(tmp_path):
    with pytest.raises(ValueError, match="live"):
        asyncio.run(run_v6_smoke(
            repository_root=tmp_path, baseline_root=tmp_path, protocol_dir=tmp_path,
            output_dir=tmp_path, environment={}, confirm_live_api=False,
        ))


@pytest.mark.parametrize("drift", [None, "code", "lock", "caps", "outside"])
def test_runtime_freeze_is_bound_to_code_lock_caps_and_scope(tmp_path, monkeypatch, drift):
    protocol = tmp_path / "tmp/protocol"
    protocol.mkdir(parents=True)
    code = tmp_path / "runtime.py"
    code.write_text("original", encoding="utf8")
    lock = protocol / "protocol-manifest.json"
    lock.write_text('{}', encoding="utf8")
    receipt = {
        "profile": "DIAGNOSTIC_V6_RUNTIME_FREEZE_V1", "approval": v6_protocol.APPROVAL,
        "maxCalls": 320, "maxCallsPerWorkflow": 32, "judgeCalls": 0,
        "gatePolicy": "HANDLED_OUTPUT_OUTCOMES_V1", "baselineRoot": str(tmp_path),
        "protocolLockSha256": hashlib.sha256(lock.read_bytes()).hexdigest(),
        "inputHashes": {str(code): hashlib.sha256(code.read_bytes()).hexdigest()},
    }
    if drift == "code":
        code.write_text("changed", encoding="utf8")
    elif drift == "lock":
        lock.write_text('{"changed":true}', encoding="utf8")
    elif drift == "caps":
        receipt["maxCalls"] = 321
    elif drift == "outside":
        receipt["inputHashes"] = {str(tmp_path.parent / "outside.py"): "bad"}
    (protocol / "v6-runtime-freeze.json").write_text(json.dumps(receipt), encoding="utf8")
    monkeypatch.setattr(v6_protocol, "_approved_files", lambda root: None)
    monkeypatch.setattr(v6_protocol, "load_frozen_common_protocol", lambda root, path: {})
    if drift is None:
        assert validate_v6_freeze(tmp_path, protocol) == receipt
    else:
        with pytest.raises(ValueError):
            validate_v6_freeze(tmp_path, protocol)


def test_versioned_writer_preserves_v5_fail_but_v6_retains_handled_outcomes(tmp_path):
    from edu_law_eval.common_baseline_workflow import COMMON_WORKFLOW_PROFILE

    cases = [{"caseId": case_id, "question": "q", "caseType": case_type} for case_id, case_type in (
        ("pilot-002", "DIRECT"), ("pilot-146", "SYNTHESIS_COMPARISON"),
        ("pilot-019", "CLARIFICATION"),
    )]
    suite = SimpleNamespace(methods=METHODS)
    for version in ("v5", "v6"):
        output = tmp_path / f"tmp/{version}"
        budget = DiagnosticBudget(output, "SMOKE")

        async def fake_run(_suite, *, method, _budget=budget, **kwargs):
            messages = [ChatMessage(role="user", content='{}')]
            with output_schema({"properties": {"sections": {}}}):
                call = _budget.reserve("deep", messages)
            _budget.finish(call, response='{}', wire={"model": "qwen3-5-4b"})
            return {
                "preVerifier": {"draft": {"answer": "draft"}},
                "finalContext": [{"text": "source"}], "metricContext": [{"unitId": "source"}],
                "postVerifier": {"response": {"type": "ABSTENTION", "requestId": "r",
                    "route": "HYBRID_RAG", "reason": "semantic rejected", "trace": {
                        "outputAttempts": [{"stage": "generation", "attempt": 1,
                            "schemaSha256": "a" * 64, "inputSha256": "b" * 64,
                            "errorCode": "INVALID_SCHEMA"}],
                    }}},
            }

        async def fake_web(_suite, case, directory):
            row = await fake_run(_suite, method="ADAPTIVE")
            row["webReceipt"] = {"exitCode": 0, "realApi": True, "postCount": 1,
                                 "done": True, "canonicalSource": {"nodeId": "n"}, "pageErrors": []}
            return row

        manifest = {"inputHashes": {}, "methods": list(METHODS),
                    "commonWorkflowProfile": dict(COMMON_WORKFLOW_PROFILE),
                    "bridgeAudit": {"chunkCount": 512, "mappedChunkCount": 512,
                                    "unmappedChunkIds": []}}
        execution = (
            DiagnosticExecution("v6", "v6-approval", review_v6_smoke) if version == "v6" else None
        )
        report = asyncio.run(write_diagnostic_batch(
            repository_root=tmp_path, output_dir=output, suite=suite, cases=cases,
            manifest=manifest, budget=budget, run_case=fake_run, web_case=fake_web,
            execution=execution,
        ))
        assert report["gate"] == ("FAIL" if version == "v5" else "PASS_DIAGNOSTIC_ONLY")
        assert report["expectedPairs"] == 10 and report["physicalCalls"] == 10
        assert report["issues"]  # Original technical issues are not erased to make v6 pass.
        if version == "v6":
            assert report["strictTechnicalGate"] == "FAIL"
            assert report["qualityAcceptance"] == "NOT_ESTABLISHED"
            stored = json.loads((output / "manifest.json").read_text(encoding="utf8"))
            assert stored["approval"] == "v6-approval" and stored["executionProfile"] == "v6"
