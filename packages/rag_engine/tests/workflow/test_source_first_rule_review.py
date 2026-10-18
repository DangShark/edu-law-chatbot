"""Source-first local review is an opt-in, bounded, source-isolated contract."""

import asyncio
import copy
import json
from itertools import product

import pytest
from edu_law_rag.providers.chat import ProviderResponseError
from edu_law_rag.providers.output_schema import current_output_schema
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.workflow.contracts import QuestionContext, VerificationStatus
from edu_law_rag.workflow.verification import CitationVerifier
from jsonschema import Draft202012Validator, ValidationError
from test_server_owned_rule_verification import Sources, materials, review


class SchemaProvider(FakeJsonChatProvider):
    def __init__(self, responses):
        super().__init__(model="synthetic", responses=responses)
        self.schemas = []

    async def complete_json(self, messages):
        self.schemas.append(copy.deepcopy(current_output_schema()))
        return await super().complete_json(messages)


def reasoned_review(**updates):
    payload = review()
    payload["checkReasons"] = {"complete": None, "applicable": None, "granular": None}
    payload.update(updates)
    return payload


def audit(two_claims=False):
    return json.dumps({
        "evidenceAudit": [
            {"evidenceId": f"E{index}", "relevant": True, "covered": True}
            for index in range(1, 3 if two_claims else 2)
        ],
        "consistent": True,
        "applicable": True,
    })


def run(provider, *, prepared=None, enabled=True):
    evidence, draft = prepared or materials()
    settings = {
        "rule_bound_review": True,
        "server_owned_rule_witnesses": True,
        "isolated_rule_review": True,
    }
    if enabled:
        settings["source_first_rule_review"] = True
    return asyncio.run(CitationVerifier(provider, Sources(), **settings).verify(
        "A signed request was submitted. What follows?", QuestionContext(), evidence, draft,
    ))


def resolve_schema(schema, shape):
    return schema["$defs"][shape["$ref"].rsplit("/", 1)[1]]


@pytest.mark.parametrize("settings", [
    {},
    {"rule_bound_review": True},
    {"rule_bound_review": True, "server_owned_rule_witnesses": True},
    {"rule_bound_review": True, "isolated_rule_review": True},
])
def test_source_first_requires_existing_isolated_server_owned_rule_contract(settings):
    provider = SchemaProvider(())
    with pytest.raises(ValueError):
        CitationVerifier(provider, Sources(), source_first_rule_review=True, **settings)
    assert provider.calls == ()


def test_input_and_schema_read_source_premise_before_claim_and_verdict():
    provider = SchemaProvider((json.dumps(reasoned_review()), audit()))
    result = run(provider)
    assert result.status is VerificationStatus.PASS
    payload = json.loads(provider.calls[0][1].content)
    assert list(payload).index("citedSources") < list(payload).index("claims")
    schema = provider.schemas[0]
    assert schema["properties"]["claims"]["minItems"] == 1
    assert schema["properties"]["claims"]["maxItems"] == 1
    item = resolve_schema(schema, schema["properties"]["claims"]["items"])
    assert list(item["properties"]) == [
        "sourceIndices", "sourceRequirement", "claimRequirement", "application",
        "ruleMatches", "supported",
    ]
    assert item["properties"]["application"]["maxLength"] == 300
    reasons = resolve_schema(schema, schema["properties"]["checkReasons"])
    assert set(reasons["required"]) == {"complete", "applicable", "granular"}
    assert "checkReasons" in schema["required"]
    for shape in reasons["properties"].values():
        assert {choice["type"] for choice in shape["anyOf"]} == {"string", "null"}
        text = next(choice for choice in shape["anyOf"] if choice["type"] == "string")
        assert text["minLength"] == 1
        assert text["maxLength"] == 80
    assert len(provider.calls) == 2


@pytest.mark.parametrize("mutation", [
    "missing-object", "missing-key", "true-with-reason", "false-with-null",
    "false-with-empty", "false-with-whitespace", "too-long-reason", "extra-key",
    "application-too-long",
])
def test_invalid_reason_contract_has_two_attempts_and_no_semantic_or_holistic_result(mutation):
    payload = reasoned_review()
    if mutation == "missing-object":
        del payload["checkReasons"]
    elif mutation == "missing-key":
        del payload["checkReasons"]["granular"]
    elif mutation == "true-with-reason":
        payload["checkReasons"]["complete"] = "This flag was not negative."
    elif mutation.startswith("false-with-"):
        payload["complete"] = False
        payload["checkReasons"]["complete"] = {
            "false-with-null": None, "false-with-empty": "", "false-with-whitespace": "   ",
        }[mutation]
    elif mutation == "too-long-reason":
        payload["complete"] = False
        payload["checkReasons"]["complete"] = "x" * 81
    elif mutation == "extra-key":
        payload["checkReasons"]["supported"] = None
    else:
        payload["claims"][0]["application"] = "x" * 301
    provider = SchemaProvider((json.dumps(payload), json.dumps(payload)))
    with pytest.raises(ProviderResponseError):
        run(provider)
    assert len(provider.calls) == 2
    assert provider.calls[0][1:] == provider.calls[1][1:]


@pytest.mark.parametrize("flag,issue", [
    ("complete", "INCOMPLETE_EVIDENCE"),
    ("applicable", "APPLICABILITY"),
    ("granular", "GRANULARITY"),
])
def test_false_local_flag_reason_reaches_private_feedback_and_cannot_be_cured_by_audit(flag, issue):
    payload = reasoned_review()
    payload[flag] = False
    reason = f"Synthetic {flag} check failed for the cited premise."
    payload["checkReasons"][flag] = reason
    application = payload["claims"][0]["application"]
    provider = SchemaProvider((json.dumps(payload), audit()))
    result = run(provider)
    assert result.status is VerificationStatus.FAIL
    assert result.deterministic_pass is True
    assert result.semantic_pass is False
    assert issue in result.issues
    assert any(
        reason in feedback and application in feedback for feedback in result.review_feedback
    )
    assert len(provider.calls) == 2


def test_correction_preserves_negative_verdict_then_runs_full_context_audit():
    invalid = reasoned_review()
    del invalid["checkReasons"]["applicable"]
    negative = reasoned_review()
    negative["claims"][0]["ruleMatches"] = False
    negative["claims"][0]["application"] = "The cited premise does not support the claimed right."
    provider = SchemaProvider((json.dumps(invalid), json.dumps(negative), audit()))
    result = run(provider)
    assert result.issues == ("UNSUPPORTED_CLAIM_1",)
    assert result.status is VerificationStatus.FAIL
    assert provider.calls[0][1:] == provider.calls[1][1:]
    assert len(provider.calls) == 3
    assert negative["claims"][0]["application"] in result.review_feedback[0]


def test_each_local_input_keeps_own_scope_and_full_audit_keeps_original_order():
    evidence, draft = materials(two_claims=True)
    evidence_before = tuple(item.model_dump_json() for item in evidence)
    draft_before = draft.model_dump_json()
    provider = SchemaProvider((
        json.dumps(reasoned_review()), json.dumps(reasoned_review()), audit(True),
    ))
    result = run(provider, prepared=(evidence, draft))
    assert result.status is VerificationStatus.PASS
    for index in range(2):
        payload = json.loads(provider.calls[index][1].content)
        assert payload["claims"] == [draft.claims[index].model_dump(mode="json", by_alias=True)]
        assert len(payload["citedSources"]) == len(payload["citedSources"][0]) == 1
        assert payload["citedSources"][0][0]["sourceIndex"] == 0
        assert payload["citedSources"][0][0]["excerpt"] == evidence[index].text
        assert evidence[1 - index].text not in provider.calls[index][1].content
        assert draft.claims[1 - index].text not in provider.calls[index][1].content
        assert "sections" not in payload and "evidence" not in payload
    all_sources = json.loads(provider.calls[2][1].content)
    assert [item["text"] for item in all_sources["evidence"]] == [item.text for item in evidence]
    assert tuple(item.model_dump_json() for item in evidence) == evidence_before
    assert draft.model_dump_json() == draft_before


def test_source_first_rejects_sibling_indices_even_for_negative_support():
    payload = reasoned_review()
    payload["claims"][0].update(supported=False, sourceIndices=[1])
    provider = SchemaProvider((json.dumps(payload), json.dumps(payload)))
    with pytest.raises(ProviderResponseError):
        run(provider, prepared=materials(two_claims=True))
    assert len(provider.calls) == 2


def test_all_failed_check_reasons_are_preserved_with_application_in_feedback():
    payload = reasoned_review(complete=False, applicable=False, granular=False)
    payload["claims"][0]["application"] = "a" * 300
    payload["checkReasons"] = {flag: flag[0] * 80 for flag in (
        "complete", "applicable", "granular",
    )}
    provider = SchemaProvider((json.dumps(payload), audit()))
    result = run(provider)
    assert result.status is VerificationStatus.FAIL
    feedback = " ".join(result.review_feedback)
    assert payload["claims"][0]["application"] in feedback
    assert all(reason in feedback for reason in payload["checkReasons"].values())
    assert len(result.review_feedback) <= 80
    assert all(len(item) <= 900 for item in result.review_feedback)


def test_source_first_deterministic_failure_never_calls_provider():
    evidence, draft = materials()
    draft = draft.model_copy(update={"answer": draft.answer + " An unsupported extra statement."})
    provider = SchemaProvider(())
    result = run(provider, prepared=(evidence, draft))
    assert result.deterministic_pass is False
    assert result.semantic_pass is None
    assert result.review_feedback == ()
    assert provider.calls == ()


def test_default_isolated_schema_and_long_application_are_unchanged():
    payload = review()
    payload["claims"][0]["application"] = "x" * 600
    provider = SchemaProvider((json.dumps(payload), audit()))
    assert run(provider, enabled=False).status is VerificationStatus.PASS
    assert "checkReasons" not in provider.schemas[0]["properties"]
    assert list(json.loads(provider.calls[0][1].content)).index("claims") < list(
        json.loads(provider.calls[0][1].content)
    ).index("citedSources")
    assert len(provider.calls) == 2


@pytest.mark.parametrize("flag,value", list(product(
    ("complete", "applicable", "granular"), (True, False),
)))
def test_transmitted_schema_rejects_flag_reason_mismatch_without_server_shape_check(flag, value):
    provider = SchemaProvider((json.dumps(reasoned_review()), audit()))
    assert run(provider).status is VerificationStatus.PASS
    schema = provider.schemas[0]
    Draft202012Validator.check_schema(schema)
    invalid = reasoned_review()
    invalid[flag] = value
    invalid["checkReasons"][flag] = "Unexpected positive explanation." if value else None
    with pytest.raises(ValidationError):
        Draft202012Validator(schema).validate(invalid)


@pytest.mark.parametrize("flags", list(product((True, False), repeat=3)))
def test_transmitted_schema_accepts_every_valid_flag_reason_combination(flags):
    provider = SchemaProvider((json.dumps(reasoned_review()), audit()))
    assert run(provider).status is VerificationStatus.PASS
    schema = provider.schemas[0]
    Draft202012Validator.check_schema(schema)
    valid = reasoned_review()
    for flag, value in zip(("complete", "applicable", "granular"), flags, strict=True):
        valid[flag] = value
        valid["checkReasons"][flag] = None if value else "Synthetic premise is incomplete."
    Draft202012Validator(schema).validate(valid)


@pytest.mark.parametrize("attempt", [0, 1])
def test_source_first_system_instructions_include_effective_schema_on_both_attempts(attempt):
    invalid = reasoned_review()
    del invalid["checkReasons"]
    provider = SchemaProvider((json.dumps(invalid), json.dumps(reasoned_review()), audit()))
    assert run(provider).status is VerificationStatus.PASS
    assert len(provider.calls) == 3
    assert provider.schemas[0] == provider.schemas[1]
    effective_schema = provider.schemas[attempt]
    assert effective_schema["properties"]["claims"]["minItems"] == 1
    assert effective_schema["properties"]["claims"]["maxItems"] == 1
    item = resolve_schema(effective_schema, effective_schema["properties"]["claims"]["items"])
    assert item["properties"]["sourceIndices"]["items"]["enum"] == [0]
    assert len(effective_schema["allOf"]) == 3
    assert json.dumps(effective_schema, ensure_ascii=False) in provider.calls[attempt][0].content
    assert provider.calls[0][1:] == provider.calls[1][1:]


def test_legacy_initial_system_prompt_does_not_receive_full_effective_schema():
    provider = SchemaProvider((json.dumps(review()), audit()))
    assert run(provider, enabled=False).status is VerificationStatus.PASS
    assert json.dumps(provider.schemas[0], ensure_ascii=False) not in provider.calls[0][0].content
    assert len(provider.calls) == 2
