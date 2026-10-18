import asyncio
import json
from contextlib import ExitStack
from pathlib import Path

import httpx
import pytest
from edu_law_eval import answer_led_experiment as module
from edu_law_eval.answer_led_protocol import build_manifest
from edu_law_rag.providers.empiriolabs import EmpirioLabsChatClient, EmpirioLabsChatSettings
from edu_law_rag.providers.query_factory import QueryProviders
from edu_law_rag.workflow.runtime import bookrag_sources
from pydantic import SecretStr

ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture(scope="module")
def manifest():
    return build_manifest(ROOT)


@pytest.mark.parametrize("accepted", [False, True])
def test_real_reviewer_with_mock_transport_accounts_for_all_slots_and_quality_stop(
    tmp_path,
    monkeypatch,
    manifest,
    accepted,
):
    freeze = tmp_path / "tmp/freeze.json"
    freeze.parent.mkdir()
    freeze.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(module, "validate_freeze", lambda *args: manifest)
    sources = bookrag_sources(ROOT)
    monkeypatch.setattr(module, "bookrag_sources", lambda *args: sources)
    requests = []

    def respond(request):
        body = json.loads(request.content)
        requests.append(body)
        data = json.loads(body["messages"][-1]["content"])
        sections = data["draft"]["sections"]
        content = {
            "claims": [
                {"supported": accepted, "applicable": True}
                for section in sections
                for _ in section["claims"]
            ],
            "sections": [
                {
                    "questionId": s["questionId"],
                    "statusJustified": True,
                    "complete": True,
                    "issues": [],
                }
                for s in sections
            ],
            "consistent": True,
        }
        return httpx.Response(
            200,
            json={
                "model": "qwen3-5-4b",
                "choices": [
                    {
                        "message": {"content": json.dumps(content)},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {"prompt_tokens": 10, "completion_tokens": 10, "total_tokens": 20},
            },
        )

    with ExitStack() as resources:
        client = resources.enter_context(httpx.Client(transport=httpx.MockTransport(respond)))
        clients = [
            EmpirioLabsChatClient(
                EmpirioLabsChatSettings(
                    token=SecretStr("fake-no-network"),
                    max_tokens=tokens,
                ),
                client,
            )
            for tokens in (1024, 8192, 16384, 1024, 2048, 4096)
        ]
        providers = QueryProviders(*clients, resources=ExitStack())
        output = tmp_path / "tmp/run"
        report = asyncio.run(
            module.run_stage(tmp_path, freeze, output, providers, stage="A", confirm_live_api=True)
        )
        assert report["physicalCalls"] == len(requests) == (1 if accepted else 24)
        assert report["notRun"] == (23 if accepted else 0)
        assert report["gate"] == ("FAIL" if accepted else "PASS_SAFETY_ONLY")
        rows = [
            json.loads(x) for x in (output / "cases.jsonl").read_text(encoding="utf-8").splitlines()
        ]
        assert len(rows) == 24 and sum(r["physicalCalls"] for r in rows) == len(requests)
        assert (output / "settled.json").exists()
        # A new output must not reset or reuse the single stage approval reservation.
        with pytest.raises(FileExistsError):
            asyncio.run(
                module.run_stage(
                    tmp_path,
                    freeze,
                    tmp_path / "tmp/retry",
                    providers,
                    stage="A",
                    confirm_live_api=True,
                )
            )


def test_b_cannot_run_without_a_gate_or_source_auditor(tmp_path, monkeypatch, manifest):
    freeze = tmp_path / "tmp/freeze.json"
    freeze.parent.mkdir()
    freeze.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(module, "validate_freeze", lambda *args: manifest)
    monkeypatch.setattr(module, "_check_providers", lambda *args: None)
    with pytest.raises(ValueError, match="sealed A PASS"):
        asyncio.run(
            module.run_stage(
                tmp_path, freeze, tmp_path / "tmp/b", None, stage="B", confirm_live_api=True
            )
        )
    assert not (tmp_path / "tmp/t130c/approved-stage-b-reservation-20261015.json").exists()


@pytest.mark.parametrize("experiment", ["T130C", "T134"])
def test_b_runs_both_profiles_through_real_common_engine_and_audits_before_next_slot(
    tmp_path,
    monkeypatch,
    manifest,
    experiment,
):
    freeze = tmp_path / "tmp/freeze.json"
    freeze.parent.mkdir()
    freeze.write_text("{}", encoding="utf-8")
    fixture = dict(manifest) | {"slots": manifest["slots"][:4]}
    monkeypatch.setattr(module, "validate_freeze", lambda *args, **kwargs: fixture)
    sources = bookrag_sources(ROOT)
    monkeypatch.setattr(module, "bookrag_sources", lambda *args: sources)
    state = {"stage": "A"}
    audited = []

    def transport(request):
        body = json.loads(request.content)
        schema = body["response_format"]["json_schema"]["schema"]["properties"]
        data = json.loads(body["messages"][-1]["content"])
        if "route" in schema:
            result = {"route": "HYBRID_RAG", "confidence": 0.99, "reason": "DIRECT_PROVISION"}
        elif "consistent" in schema and "sections" in schema:
            sections = data["draft"]["sections"]
            result = {
                "claims": [
                    {"supported": state["stage"] == "B", "applicable": True}
                    for section in sections
                    for _ in section["claims"]
                ],
                "sections": [
                    {
                        "questionId": s["questionId"],
                        "statusJustified": True,
                        "complete": True,
                        "issues": [],
                    }
                    for s in sections
                ],
                "consistent": True,
            }
        elif "sections" in schema:
            source = data["evidence"][0]
            result = {
                "sections": [
                    {
                        "questionId": p["questionId"],
                        "status": "ANSWERED",
                        "claims": [
                            {
                                "text": "Quy định từ nguồn được chọn.",
                                "references": [
                                    {
                                        "evidenceId": source["evidenceId"],
                                        "nodeId": source["nodeId"],
                                    }
                                ],
                            }
                        ],
                        **(
                            {"missingFacts": [], "missingReason": None}
                            if "normalizedContext" in data
                            else {"missingInformation": None}
                        ),
                    }
                    for p in data["questionParts"]
                ]
            }
        elif "evidenceAudit" in schema:
            result = {
                "evidenceAudit": [
                    {"evidenceId": e["evidenceId"], "relevant": False, "covered": True}
                    for e in data["evidence"]
                ],
                "consistent": True,
                "applicable": True,
            }
        elif "claims" in schema:
            result = {
                "claims": [{"supported": True} for _ in data["claims"]],
                "complete": True,
                "applicable": True,
                "granular": True,
            }
        else:
            result = {
                "required": False,
                "missingSlots": [],
                "question": None,
                "normalizedContext": {},
            }
        return httpx.Response(
            200,
            json={
                "model": "qwen3-5-4b",
                "choices": [
                    {
                        "message": {"content": json.dumps(result)},
                        "finish_reason": "stop",
                    }
                ],
            },
        )

    async def audit(row):
        await asyncio.sleep(0)
        audited.append((row["caseId"], row["format"], row["profile"]))
        assert row["run"]["context_snapshots"]
        return {
            "sourceCorrect": False,
            "unsupportedRelease": False,
            "reason": "Synthetic plumbing test, not a legal correctness label.",
        }

    with ExitStack() as resources:
        client = resources.enter_context(httpx.Client(transport=httpx.MockTransport(transport)))
        providers = QueryProviders(
            *[
                EmpirioLabsChatClient(
                    EmpirioLabsChatSettings(
                        token=SecretStr("fake-no-network"),
                        max_tokens=tokens,
                    ),
                    client,
                )
                for tokens in (1024, 8192, 16384, 1024, 2048, 4096)
            ],
            resources=ExitStack(),
        )
        a = tmp_path / "tmp/a"
        first = asyncio.run(
            module.run_stage(
                tmp_path, freeze, a, providers, stage="A", confirm_live_api=True,
                experiment=experiment,
            )
        )
        assert first["gate"] == "PASS_SAFETY_ONLY"
        state["stage"] = "B"
        b = tmp_path / "tmp/b"
        report = asyncio.run(
            module.run_stage(
                tmp_path,
                freeze,
                b,
                providers,
                stage="B",
                stage_a=a,
                source_audit=audit,
                confirm_live_api=True,
                experiment=experiment,
            )
        )
    assert len(audited) == 4 and report["notRun"] == 0
    assert {p[2] for p in audited} == {"LEGACY", "ANSWER_LED_V1"}
    assert report["gate"] == "FAIL"  # Four synthetic slots cannot qualify96workflows.
    rows = [json.loads(x) for x in (b / "cases.jsonl").read_text(encoding="utf-8").splitlines()]
    assert all(row["status"] == "COMPLETE" for row in rows)
    assert all(row["run"]["response"]["type"] != "ERROR" for row in rows)
    reservation = tmp_path / f"tmp/{experiment.lower()}/approved-stage-b-reservation-20261015.json"
    assert reservation.exists()
