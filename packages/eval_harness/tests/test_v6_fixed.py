import asyncio
import json
from types import SimpleNamespace

import pytest
from edu_law_eval import v6_fixed


def test_fixed_executes_once_per_case_and_reservation_blocks_rerun(tmp_path, monkeypatch):
    root = tmp_path
    (root / v6_fixed.PROTOCOL_DIR).mkdir(parents=True)
    (root / v6_fixed.SOURCE_FILE).parent.mkdir(parents=True, exist_ok=True)
    cases = [{"caseId": f"c{i}", "question": "question", "evidence": [],
              "questionParts": [], "requiredDocumentIds": []} for i in range(12)]
    (root / v6_fixed.SOURCE_FILE).write_text(json.dumps({"reviewStatus": "SOURCE_REVIEWED",
                                                      "cases": cases}))
    (root / v6_fixed.PROTOCOL_DIR / "sample").mkdir()
    (root / v6_fixed.PROTOCOL_DIR / "sample/sample.json").write_text(json.dumps(cases))
    monkeypatch.setattr(v6_fixed, "validate_v6_development", lambda root: {})
    monkeypatch.setattr(v6_fixed, "bookrag_sources", lambda root: SimpleNamespace())
    monkeypatch.setattr(v6_fixed, "wrap_diagnostic_providers", lambda p, b: p)
    monkeypatch.setattr(v6_fixed, "AsyncChatAdapter", lambda p: p)
    calls = []

    class Generator:
        def __init__(self, *args, **kwargs):
            pass

        async def generate(self, *args, **kwargs):
            calls.append("generate")
            return SimpleNamespace(model_dump=lambda **kw: {"draft": True})

    class Verifier(Generator):
        async def verify(self, *args, **kwargs):
            calls.append("verify")
            return SimpleNamespace(model_dump=lambda **kw: {"passed": False})

    monkeypatch.setattr(v6_fixed, "GroundedGenerator", Generator)
    monkeypatch.setattr(v6_fixed, "CitationVerifier", Verifier)
    monkeypatch.setattr(v6_fixed, "prepare_common_judge_inputs", lambda *args: [SimpleNamespace(
        stage=SimpleNamespace(value="PRE_VERIFIER"), model_dump=lambda **kw: {})])
    providers = SimpleNamespace(deep=None)
    report = asyncio.run(v6_fixed.run_v6_fixed(root, root / "tmp/fixed", providers,
                                              confirm_live_api=True))
    assert report["plannedRows"] == 12 and calls == ["generate", "verify"] * 12
    assert len((root / "tmp/fixed/cases.jsonl").read_text().splitlines()) == 12
    with pytest.raises(FileExistsError):
        asyncio.run(v6_fixed.run_v6_fixed(root, root / "tmp/other", providers,
                                         confirm_live_api=True))


def test_fixed_requires_opt_in_before_any_source_or_credentials(tmp_path):
    with pytest.raises(ValueError, match="live"):
        asyncio.run(v6_fixed.run_v6_fixed(tmp_path, tmp_path / "tmp/run", None,
                                         confirm_live_api=False))
