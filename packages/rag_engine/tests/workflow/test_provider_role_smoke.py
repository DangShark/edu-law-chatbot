import asyncio
import json

import pytest
from edu_law_rag.providers.chat import ProviderRequestError
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.provider_smoke import run_role_schema_smoke


class Sources:
    def resolve(self, node_id):
        assert node_id == "node-1"
        return CitationMetadata(
            node_id=node_id,
            document_id="vnu_qd_3079_2010",
            document_number="3079/QĐ-ĐHQGHN",
            document_title="Quy chế đào tạo",
            hierarchy_path=("Điều 42",),
            excerpt="Điểm thi có trọng số không dưới 60%.",
            canonical_path="data/main_data/canonical/3079.pdf",
            canonical_page_start=3,
            canonical_page_end=3,
        )


def evidence():
    source = Sources().resolve("node-1")
    return Evidence(
        node_id=source.node_id,
        document_id=source.document_id,
        text=source.excerpt,
        hierarchy_path=source.hierarchy_path,
        page_start=3,
        page_end=3,
        retrieval_methods=(RetrievalMethod.DENSE,),
        score=1,
    )


def draft_json():
    return json.dumps(
        {
            "sections": [
                {
                    "questionId": "Q1",
                    "status": "ANSWERED",
                    "missingInformation": None,
                    "claims": [
                        {
                            "text": "Điểm thi có trọng số không dưới 60%.",
                            "references": [{"nodeId": "node-1", "evidenceId": "E1"}],
                        }
                    ],
                }
            ]
        }
    )


def providers(*, route=None, generation=None, verification=None):
    decision = FakeJsonChatProvider(
        model="fake",
        responses=(
            '{"required":false,"missingSlots":[],"question":null}',
            route or '{"route":"HYBRID_RAG","confidence":0.9,"reason":"DIRECT_PROVISION"}',
        ),
    )
    planner = FakeJsonChatProvider(
        model="fake",
        responses=('{"category":"SINGLE_HOP","subqueries":["Trọng số điểm thi"],"entities":[]}',),
    )
    deep = FakeJsonChatProvider(
        model="fake",
        responses=(
            generation or draft_json(),
            *(
                verification
                or (
                    '{"claims":[{"supported":true}],"complete":true,'
                    '"applicable":true,"granular":true}',
                )
            ),
            draft_json(),
        ),
    )
    return decision, planner, deep


def run(clients):
    return asyncio.run(
        run_role_schema_smoke(
            decision=clients[0],
            planner=clients[1],
            generation=clients[2],
            sources=Sources(),
            evidence=(evidence(),),
            question="Theo Quy chế 2010, trọng số điểm thi tối thiểu là bao nhiêu?",
        )
    )


def test_smoke_exercises_real_six_roles_and_keeps_only_safe_receipt():
    clients = providers()
    report = run(clients)
    assert report["status"] == "ROLE_SCHEMA_SMOKE_PASS"
    assert [row["role"] for row in report["roles"]] == [
        "clarification",
        "router",
        "planner",
        "generation",
        "verification",
        "repair",
    ]
    assert report["attemptCount"] == 6
    assert report["maxInferenceAttempts"] == 10
    assert report["legalAccuracyMeasured"] is False
    assert report["estimatedCost"] is None
    assert report["roles"][4]["verificationStatus"] == "PASS"
    assert len(report["requests"]) == 6
    assert all(len(row["schemaSha256"]) == 64 for row in report["requests"])
    assert "repairFeedback" in clients[2].calls[-1][1].content
    serialized = json.dumps(report, ensure_ascii=False)
    assert "60%" not in serialized
    assert "Điểm thi" not in serialized
    assert "api_key" not in serialized


def test_router_fallback_is_not_a_successful_schema_smoke():
    clients = providers(route='{"ok":true}')
    report = run(clients)
    assert report["status"] == "ROLE_SCHEMA_SMOKE_FAILED"
    assert report["roles"][-1]["errorCode"] == "ROUTER_FALLBACK"
    assert report["attemptCount"] == 2
    assert clients[1].calls == ()
    assert clients[2].calls == ()


def test_transport_failure_is_sanitized_and_stops_without_retry():
    decision = FakeJsonChatProvider(
        model="fake",
        responses=(
            ProviderRequestError("Bearer sensitive-key https://secret.invalid", status_code=503),
        ),
    )
    clients = (decision, *providers()[1:])
    report = run(clients)
    assert report["attemptCount"] == 1
    assert report["roles"][-1]["errorCode"] == "PROVIDER_REQUEST_ERROR"
    assert report["roles"][-1]["statusCode"] == 503
    assert "sensitive-key" not in json.dumps(report)
    assert "secret.invalid" not in json.dumps(report)


@pytest.mark.parametrize(
    "generation",
    [
        '{"ok":true}',
        '{"sections":[{"questionId":"Q1","status":"INSUFFICIENT_EVIDENCE",'
        '"claims":[],"missingInformation":"Thiếu căn cứ"}]}',
    ],
)
def test_unusable_generation_cannot_skip_verifier_and_claim_pass(generation):
    report = run(providers(generation=generation))
    assert report["status"] == "ROLE_SCHEMA_SMOKE_FAILED"
    assert report["roles"][-1]["role"] == "generation"
    assert report["attemptCount"] == 4


def test_verifier_malformed_output_has_bounded_local_correction_not_whole_run_retry():
    report = run(providers(verification=('{"ok":true}', '{"ok":true}')))
    assert report["status"] == "ROLE_SCHEMA_SMOKE_FAILED"
    assert report["roles"][-1]["role"] == "verification"
    assert report["attemptCount"] == 6
    assert report["roles"][-1]["attemptCount"] == 2


def test_verifier_rejection_is_reported_not_called_legal_accuracy():
    report = run(
        providers(
            verification=(
                '{"claims":[{"supported":false}],"complete":true,'
                '"applicable":true,"granular":true}',
            )
        )
    )
    assert report["status"] == "ROLE_SCHEMA_SMOKE_PASS"
    assert report["roles"][4]["verificationStatus"] == "FAIL"
    assert report["legalAccuracyMeasured"] is False


def test_smoke_rejects_model_mismatch_before_any_call():
    clients = providers()
    mismatched = FakeJsonChatProvider(model="other", responses=())
    with pytest.raises(ValueError, match="same model"):
        run((clients[0], mismatched, clients[2]))
    assert clients[0].calls == ()


def test_smoke_requires_evidence_before_any_call():
    clients = providers()
    with pytest.raises(ValueError, match="evidence"):
        asyncio.run(
            run_role_schema_smoke(
                decision=clients[0],
                planner=clients[1],
                generation=clients[2],
                sources=Sources(),
                evidence=(),
                question="Trọng số điểm thi?",
            )
        )
    assert clients[0].calls == ()


def test_global_attempt_limit_blocks_request_before_transport(monkeypatch):
    from edu_law_rag.workflow import provider_smoke

    monkeypatch.setattr(provider_smoke, "MAX_INFERENCE_ATTEMPTS", 3)
    clients = providers()
    report = run(clients)
    assert report["status"] == "ROLE_SCHEMA_SMOKE_FAILED"
    assert report["attemptCount"] == 3
    assert report["roles"][-1]["errorCode"] == "INFERENCE_ATTEMPT_LIMIT"
    assert clients[2].calls == ()


def test_all_local_schema_corrections_fit_the_ten_call_ceiling():
    decision, _, _ = providers()
    planner = FakeJsonChatProvider(
        model="fake",
        responses=(
            '{"ok":true}',
            '{"category":"SINGLE_HOP","subqueries":["Trọng số điểm thi"],"entities":[]}',
        ),
    )
    two_claims = json.loads(draft_json())
    two_claims["sections"][0]["claims"] *= 2
    deep = FakeJsonChatProvider(
        model="fake",
        responses=(
            json.dumps(two_claims),
            '{"ok":true}',
            '{"claims":[{"supported":true},{"supported":true}],"complete":true,'
            '"applicable":true,"granular":true}',
            '{"ok":true}',
            '{"evidenceAudit":[{"evidenceId":"E1","relevant":true,"covered":true}],'
            '"consistent":true,"applicable":true}',
            draft_json(),
        ),
    )
    report = run((decision, planner, deep))
    assert report["status"] == "ROLE_SCHEMA_SMOKE_PASS"
    assert report["attemptCount"] == 10
    assert report["roles"][4]["attemptCount"] == 4


def test_invalid_repair_stops_without_repeating_generation():
    decision, planner, _ = providers()
    failed_repair = FakeJsonChatProvider(
        model="fake",
        responses=(
            draft_json(),
            '{"claims":[{"supported":true}],"complete":true,"applicable":true,"granular":true}',
            '{"ok":true}',
        ),
    )
    report = run((decision, planner, failed_repair))
    assert report["status"] == "ROLE_SCHEMA_SMOKE_FAILED"
    assert report["roles"][-1]["role"] == "repair"
    assert report["attemptCount"] == 6
