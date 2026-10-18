"""Generation grammar compatibility never weakens premise-review acceptance."""

import copy
import json

import pytest
from edu_law_rag.providers.chat import ProviderResponseError
from edu_law_rag.workflow.contracts import QuestionContext, VerificationStatus
from jsonschema import Draft202012Validator, ValidationError
from test_premise_bound_review import catalog, payload, premise, premise_api, run, valid_review
from test_source_first_rule_review import SchemaProvider, audit


def grammar(anchors=None):
    return premise_api().premise_transport_schema(anchors if anchors is not None else catalog())


def all_keys(value):
    if isinstance(value, dict):
        for key, item in value.items():
            yield key
            yield from all_keys(item)
    elif isinstance(value, list):
        for item in value:
            yield from all_keys(item)


def acceptance_invalid(mutation):
    content = payload()
    if mutation == "duplicate-anchor":
        content["premises"][0]["anchorIndices"] = [0, 0]
    elif mutation == "no-rule":
        fact = next(item.anchor_index for item in catalog() if item.kind == "FACT")
        content["premises"] = [premise(kind="FACT", indices=[fact])]
    elif mutation == "missing-with-pass":
        content["premises"][0].update(status="MISSING", anchorIndices=[])
    elif mutation == "flag-code-inconsistent":
        content["checks"]["granular"] = "FAIL"
    elif mutation == "duplicate-code":
        content["checks"]["application"] = "FAIL"
        content["failureCodes"] = ["BOUNDARY_ERROR", "BOUNDARY_ERROR"]
    else:
        raise AssertionError(mutation)
    return content


def test_transport_grammar_is_separate_valid_schema_without_unsupported_keywords():
    api = premise_api()
    anchors = catalog()
    before = copy.deepcopy(api.premise_review_schema(anchors))
    schema = grammar(anchors)
    Draft202012Validator.check_schema(schema)
    assert not {"contains", "uniqueItems"}.intersection(all_keys(schema))
    assert schema != before
    assert before == api.premise_review_schema(anchors)
    assert {"contains", "uniqueItems"}.issubset(set(all_keys(before)))
    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == {"premises", "checks", "failureCodes"}
    assert schema["properties"]["premises"]["minItems"] == 1
    assert schema["properties"]["premises"]["maxItems"] == 16
    assert schema["properties"]["failureCodes"]["maxItems"] == 8


@pytest.mark.parametrize("mutation", [
    "out-of-bounds", "wrong-kind", "missing-with-anchor", "supported-empty", "bool-index",
    "unknown-status", "too-long-requirement", "too-many-premises", "extra-field",
    "missing-check", "unknown-failure-code",
])
def test_transport_retains_typed_bounds_and_kind_status_index_binding(mutation):
    content = payload()
    if mutation == "out-of-bounds":
        content["premises"][0]["anchorIndices"] = [999]
    elif mutation == "wrong-kind":
        fact = next(item.anchor_index for item in catalog() if item.kind == "FACT")
        content["premises"][0]["anchorIndices"] = [fact]
    elif mutation == "missing-with-anchor":
        content["premises"][0]["status"] = "MISSING"
    elif mutation == "supported-empty":
        content["premises"][0]["anchorIndices"] = []
    elif mutation == "bool-index":
        content["premises"][0]["anchorIndices"] = [True]
    elif mutation == "unknown-status":
        content["premises"][0]["status"] = "MAYBE"
    elif mutation == "too-long-requirement":
        content["premises"][0]["requirement"] = "x" * 161
    elif mutation == "too-many-premises":
        content["premises"] *= 17
    elif mutation == "extra-field":
        content["supported"] = True
    elif mutation == "missing-check":
        del content["checks"]["complete"]
    else:
        content["failureCodes"] = ["IGNORE_ACCEPTANCE"]
    with pytest.raises(ValidationError):
        Draft202012Validator(grammar()).validate(content)


@pytest.mark.parametrize("mutation", [
    "duplicate-anchor", "no-rule", "missing-with-pass", "flag-code-inconsistent",
    "duplicate-code",
])
def test_generation_valid_does_not_mean_accepted_review(mutation):
    content = acceptance_invalid(mutation)
    Draft202012Validator(grammar()).validate(content)
    with pytest.raises(ValidationError):
        Draft202012Validator(premise_api().premise_review_schema(catalog())).validate(content)
    assert valid_review(content) is False


@pytest.mark.parametrize("mutation", ["duplicate-anchor", "no-rule", "missing-with-pass"])
def test_grammar_valid_acceptance_failure_has_two_attempts_no_verdict_and_no_audit(mutation):
    invalid = acceptance_invalid(mutation)
    provider = SchemaProvider((json.dumps(invalid), json.dumps(invalid)))
    with pytest.raises(ProviderResponseError):
        run(provider)
    assert len(provider.calls) == 2
    assert provider.calls[0][1:] == provider.calls[1][1:]
    assert provider.schemas[0] == provider.schemas[1]
    assert not {"contains", "uniqueItems"}.intersection(all_keys(provider.schemas[0]))
    # Both replies really meet the submitted grammar; rejection must occur at
    # acceptance, not because the provider silently used the old full schema.
    Draft202012Validator(provider.schemas[0]).validate(invalid)


def test_invalid_then_valid_missing_is_fail_and_audit_cannot_rescue_it():
    invalid = acceptance_invalid("duplicate-anchor")
    negative = payload(premises=[premise(status="MISSING", indices=[])],
                       application="FAIL", complete="FAIL")
    negative["failureCodes"] = ["MISSING_PREMISE"]
    provider = SchemaProvider((json.dumps(invalid), json.dumps(negative), audit()))
    result = run(provider)
    assert result.status is VerificationStatus.FAIL
    assert result.issues == ("UNSUPPORTED_CLAIM_1", "INCOMPLETE_EVIDENCE")
    assert len(provider.calls) == 3
    assert provider.calls[0][1:] == provider.calls[1][1:]
    assert provider.schemas[0] == provider.schemas[1]
    local = json.loads(provider.calls[0][1].content)
    anchors = premise_api().build_premise_catalog(
        local["citedSources"], local["question"],
        QuestionContext.model_validate(local["context"]),
    )
    assert provider.schemas[0] == grammar(anchors)
    full = premise_api().premise_review_schema(anchors)
    for index in (0, 1):
        system = provider.calls[index][0].content
        assert json.dumps(full, ensure_ascii=False) in system
        assert json.dumps(provider.schemas[index], ensure_ascii=False) in system
        assert "acceptance" in system.lower()
        assert "grammar" in system.lower()


def test_valid_negative_requires_one_local_call_not_retry_for_pass():
    negative = payload(premises=[premise(status="CONTRADICTED")], application="FAIL")
    negative["failureCodes"] = ["CONTRADICTION"]
    provider = SchemaProvider((json.dumps(negative), audit()))
    result = run(provider)
    assert result.status is VerificationStatus.FAIL
    assert len(provider.calls) == 2
    assert "CONTRADICTION" in " ".join(result.review_feedback)
