import asyncio
import json
from types import SimpleNamespace

import pytest
from edu_law_eval import v6_pipeline


def test_pipeline_opt_in_and_dependency_preflight_precede_credentials(tmp_path, monkeypatch):
    monkeypatch.setattr(v6_pipeline, "load_dotenv", lambda *args, **kwargs:
                        pytest.fail("Credentials must not be touched"))
    with pytest.raises(ValueError, match="live"):
        asyncio.run(v6_pipeline.run_milestone(tmp_path, confirm_live_api=False))

    def unready(root):
        raise ValueError("Dependency incomplete")

    monkeypatch.setattr(v6_pipeline, "validate_v6_development", unready)
    with pytest.raises(ValueError, match="Dependency"):
        asyncio.run(v6_pipeline.run_milestone(tmp_path, confirm_live_api=True))


def test_saved_judge_stage_tampering_detected_before_network(tmp_path, monkeypatch):
    sample = tmp_path / v6_pipeline.PROTOCOL_DIR / "sample/sample.json"
    sample.parent.mkdir(parents=True)
    sample.write_text(json.dumps([{"caseId": "x", "caseType": "DIRECT"}]))
    directory = tmp_path / "saved"
    directory.mkdir()
    row = {"caseId": "x", "method": "ADAPTIVE", "status": "COMPLETE"}
    (directory / "cases.jsonl").write_text(json.dumps(row))
    item = SimpleNamespace(stage=SimpleNamespace(value="PRE_VERIFIER"),
                           model_dump=lambda **kwargs: {"answer": "original"})
    monkeypatch.setattr(v6_pipeline, "prepare_common_judge_inputs", lambda *args: [item])
    source = directory / "judge-inputs.jsonl"
    original = {"caseId": "x", "method": "ADAPTIVE", "stage": "PRE_VERIFIER",
                "input": {"answer": "original"}}
    source.write_text(json.dumps(original))
    v6_pipeline.validate_saved_stages(tmp_path, directory)
    original["input"]["answer"] = "changed"
    source.write_text(json.dumps(original))
    with pytest.raises(ValueError, match="binding"):
        v6_pipeline.validate_saved_stages(tmp_path, directory)
