"""T121B real runner safety with in-process HTTP transport, never a live request."""

import asyncio
import json
from contextlib import ExitStack
from types import SimpleNamespace

import httpx
import pytest
from edu_law_eval import question_bound_experiment as core
from edu_law_eval import source_reference_protocol as protocol
from edu_law_eval.source_reference_experiment import run_source_reference
from edu_law_rag.providers.empiriolabs import EmpirioLabsChatClient, EmpirioLabsChatSettings
from edu_law_rag.providers.query_factory import QueryProviders
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.diagnostics import SourceReferenceClarificationReview
from pydantic import SecretStr

DOC = "vnu_qd_3626_2022"
NODE = f"node:{DOC}:attached_regulation:article_1"
TEXT = "Synthetic selected source " + "điều kiện nguyên văn; " * 120 + "final exception."
QUESTION = "Tôi muốn xét điều kiện đăng ký học theo quy chế 2022."


class Sources:
    def resolve(self, node):
        if node != NODE:
            raise KeyError(node)
        return CitationMetadata(
            node_id=NODE, document_id=DOC, document_number="3626/2022",
            document_title="Synthetic source", hierarchy_path=("Điều 1",), excerpt=TEXT,
            canonical_path="data/main_data/canonical/synthetic.pdf",
            canonical_page_start=7, canonical_page_end=7,
        )


def response(body, *, invalid_reference=False):
    schema = body["response_format"].get("json_schema", {}).get("schema", {})
    properties = schema.get("properties", {})
    payload = json.loads(body["messages"][-1]["content"])
    if "route" in properties:
        return {"route": "HYBRID_RAG", "confidence": 0.99, "reason": "DIRECT_PROVISION"}
    if "answerableConditionally" in properties:
        if "catalogId" in properties:
            ref = max(payload["sourceCatalog"], key=lambda row: len(row["quote"]))["sourceRef"]
            anchor = {"sourceRef": "S999" if invalid_reference else ref}
        else:
            anchor = {"evidenceId": "E1", "nodeId": NODE, "quote": "Synthetic selected source"}
        value = {
            "required": False, "missingSlots": [], "question": None,
            "normalizedContext": {}, "answerableConditionally": False, "requirements": [],
            "release": {"kind": "IRRELEVANT_PENDING", "reason": "Synthetic release.",
                        "inputQuote": None, "evidenceRefs": [anchor]},
        }
        if "catalogId" in properties:
            value["catalogId"] = payload["catalogId"]
        return value
    if "required" in properties:
        return {"required": True, "missingSlots": ["PROGRAM"],
                "question": "Bạn học chương trình nào?", "normalizedContext": {}}
    if "sections" in properties:
        return {"sections": [{"questionId": "Q1", "status": "ANSWERED", "claims": [{
            "text": "Synthetic grounded claim.",
            "references": [{"evidenceId": "E1", "nodeId": NODE}],
        }]}]}
    if "claims" in properties:
        return {"claims": [{"supported": True}], "complete": True,
                "applicable": True, "granular": True}
    pytest.fail(f"Unexpected offline workflow schema fields: {sorted(properties)}")


@pytest.fixture
def runner_fixture(tmp_path, monkeypatch):
    freeze = tmp_path / "tmp/freeze.json"
    freeze.parent.mkdir()
    freeze.write_text('{"synthetic":"offline-freeze"}', encoding="utf-8")
    shown = Evidence(
        node_id=NODE, document_id=DOC, text=TEXT, hierarchy_path=("Điều 1",),
        page_start=7, page_end=7, score=1, retrieval_methods=(RetrievalMethod.TREE,),
    ).model_dump(mode="json", by_alias=True)
    cases = [{"caseId": f"synthetic-{index:02}", "answerable": index % 2 == 0,
              "question": QUESTION, "context": {}, "formats": {"NATIVE": [shown],
                                                                  "FAMILY": [shown]}}
             for index in range(12)]
    manifest = {"cases": cases, "slots": protocol.source_reference_pairs(cases),
                "inputHashes": {}, "authoredHashes": {}}
    monkeypatch.setattr(protocol, "validate_source_reference", lambda *args: manifest)
    monkeypatch.setattr(core, "bookrag_sources", lambda *args: Sources())
    requests = []
    state = {"invalid_reference": False}

    def transport(request):
        body = json.loads(request.content)
        requests.append(body)
        content = response(body, invalid_reference=state["invalid_reference"])
        return httpx.Response(200, json={
            "model": "qwen3-5-4b", "choices": [{
                "message": {"role": "assistant", "content": json.dumps(content)},
                "finish_reason": "stop",
            }], "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
        })

    with ExitStack() as resources:
        client = resources.enter_context(httpx.Client(transport=httpx.MockTransport(transport)))
        clients = [EmpirioLabsChatClient(EmpirioLabsChatSettings(
            token=SecretStr("synthetic-offline-only"), max_tokens=tokens,
        ), client) for tokens in (1024, 8192, 16384, 1024, 2048, 4096)]
        providers = QueryProviders(*clients, resources)
        yield SimpleNamespace(root=tmp_path, freeze=freeze, output=tmp_path / "tmp/experiment",
                              manifest=manifest, providers=providers, requests=requests,
                              state=state)


def run(fixture, *, confirm=True):
    return asyncio.run(run_source_reference(
        fixture.root, fixture.freeze, fixture.output, fixture.providers,
        confirm_live_api=confirm,
    ))


@pytest.mark.parametrize("role", ["decision", "fast", "deep", "planner", "rerank", "support"])
def test_all_provider_types_are_preflighted_before_irreversible_reservation(runner_fixture, role):
    fixture = runner_fixture
    original = getattr(fixture.providers, role)
    setattr(fixture.providers, role, SimpleNamespace(settings=original.settings))
    with pytest.raises(ValueError):
        run(fixture)
    assert fixture.requests == []
    assert not (fixture.root / protocol.RESERVATION).exists()
    assert not fixture.output.exists()


@pytest.mark.parametrize("role", ["planner", "rerank", "support"])
def test_unused_role_thinking_conflicts_fail_before_consuming_controls_reservation(
    runner_fixture, role,
):
    fixture = runner_fixture
    client = getattr(fixture.providers, role)
    client.settings = client.settings.model_copy(update={
        "enable_thinking": True, "thinking_budget": 1024, "max_tokens": 2048,
    })
    with pytest.raises(ValueError):
        run(fixture)
    assert fixture.requests == []
    assert not (fixture.root / protocol.RESERVATION).exists()
    assert not fixture.output.exists()


def test_live_optin_precedes_freeze_validation_provider_or_filesystem_writes(
    runner_fixture, monkeypatch,
):
    fixture = runner_fixture

    def forbidden(*args, **kwargs):
        pytest.fail("No live opt-in reached source validation")

    monkeypatch.setattr(protocol, "validate_source_reference", forbidden)
    with pytest.raises(ValueError):
        run(fixture, confirm=False)
    assert fixture.requests == []
    assert not fixture.output.exists() and not (fixture.root / protocol.RESERVATION).exists()


def test_existing_output_or_new_reservation_cannot_be_overwritten_or_resumed(runner_fixture):
    fixture = runner_fixture
    reservation = fixture.root / protocol.RESERVATION
    reservation.parent.mkdir(parents=True)
    reservation.write_text('{"status":"SPENT"}', encoding="utf-8")
    before = reservation.read_bytes()
    with pytest.raises(FileExistsError):
        run(fixture)
    assert reservation.read_bytes() == before
    assert not fixture.output.exists() and fixture.requests == []


def test_preexisting_output_fails_without_touching_reservation(runner_fixture):
    fixture = runner_fixture
    fixture.output.mkdir()
    sentinel = fixture.output / "locked.txt"
    sentinel.write_text("preserve", encoding="utf-8")
    with pytest.raises(ValueError):
        run(fixture)
    assert sentinel.read_text(encoding="utf-8") == "preserve"
    assert not (fixture.root / protocol.RESERVATION).exists() and fixture.requests == []


@pytest.mark.parametrize("invalid_reference", [False, True], ids=["valid", "two-attempt-errors"])
def test_real_runner_has_independent_reservation_journal_and_private_reference_roundtrip(
    runner_fixture, invalid_reference,
):
    fixture = runner_fixture
    fixture.state["invalid_reference"] = invalid_reference
    old = fixture.root / "tmp/t113e/approved-live-reservation-20261014.json"
    old.parent.mkdir(parents=True)
    old.write_text('{"status":"SPENT","calls":136}', encoding="utf-8")
    old_bytes = old.read_bytes()
    report = run(fixture)
    assert report["status"] == "MEASUREMENT_COMPLETE"
    assert report["qualityGate"] == "PENDING_SOURCE_AUDIT"
    assert report["judgeCalls"] == 0 and report["promotionAllowed"] is False
    assert old.read_bytes() == old_bytes and (fixture.root / protocol.RESERVATION).exists()
    rows = [json.loads(line) for line in (fixture.output / "cases.jsonl").read_text(
        encoding="utf-8").splitlines()]
    journal = [json.loads(line) for line in (fixture.output / "attempts.jsonl").read_text(
        encoding="utf-8").splitlines()]
    assert len(rows) == 48 and all(row["status"] == "COMPLETE" for row in rows)
    starts = [row for row in journal if row["event"] == "START"]
    finishes = [row for row in journal if row["event"] == "FINISH"]
    assert len(starts) == len(finishes) == len(fixture.requests) == report["physicalCalls"]
    assert [row["call"] for row in starts] == list(range(1, len(starts) + 1))
    assert [row["call"] for row in finishes] == [row["call"] for row in starts]
    assert all(body["temperature"] == 0 and body["enable_thinking"] is False
               and body["web_search_linkup"] is False for body in fixture.requests)
    reference_starts = [row for row in starts
                        if "catalogId" in row["schema"].get("properties", {})]
    assert len(reference_starts) == (48 if invalid_reference else 24)
    assert all(row["method"].endswith(":SOURCE_REFERENCE_V1") for row in reference_starts)
    for row in rows:
        assert row["physicalCalls"] <= 32
        if row["profile"] == "LEGACY":
            assert row["response"]["type"] == "ANSWER"
            assert "profile" not in row["clarification_reviews"][0]
            continue
        assert row["profile"] == "SOURCE_REFERENCE_V1"
        assert row["response"]["type"] == ("ERROR" if invalid_reference else "ANSWER")
        review = SourceReferenceClarificationReview.model_validate(row["clarification_reviews"][0])
        assert review.catalog_receipt is not None
        assert any(entry.quote == TEXT for entry in review.catalog_receipt.entries)
        assert (review.resolved is None) is invalid_reference
        review.validate_lineage(question=QUESTION, sources=Sources())
        if not invalid_reference:
            assert review.resolved.release.evidence_refs[0].quote == TEXT
        assert "catalogId" not in json.dumps(row["response"])
    assert core.audit_question_bound_journal(
        journal, rows, experimental_profile="SOURCE_REFERENCE_V1",
    ) == []
    assert (fixture.output / "settled.json").exists()
