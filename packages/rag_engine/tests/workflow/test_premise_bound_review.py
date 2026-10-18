"""Independent synthetic contracts for source-owned premise review, not model accuracy."""

import asyncio
import copy
import importlib
import json

import pytest
from edu_law_rag.providers.chat import ProviderResponseError
from edu_law_rag.workflow.contracts import QuestionContext, VerificationStatus
from edu_law_rag.workflow.verification import CitationVerifier
from jsonschema import Draft202012Validator, ValidationError
from pydantic import ValidationError as ModelValidationError
from test_server_owned_rule_verification import Sources, materials, review
from test_source_first_rule_review import SchemaProvider, audit

QUESTION = "A signed request was submitted.\nApproval has not yet been granted."


def premise_api():
    return importlib.import_module("edu_law_rag.workflow.premise_review")


def source_rows():
    return [{
        "sourceIndex": 0, "evidenceId": "E1", "nodeId": "first",
        "documentId": "synthetic",
        "excerpt": "  Permission to request review.\r\n\nNo automatic approval.  ",
    }]


def catalog():
    return premise_api().build_premise_catalog(
        source_rows(), QUESTION, QuestionContext(program="Standard course", admission_year=2001),
    )


def premise(*, kind="RULE", status="SUPPORTED", indices=(0,), requirement="Review permission"):
    return {
        "kind": kind, "requirement": requirement, "status": status,
        "anchorIndices": list(indices),
    }


def payload(*, premises=None, **checks):
    return {
        "premises": premises if premises is not None else [premise()],
        "checks": {key: checks.get(key, "PASS") for key in (
            "application", "complete", "applicable", "granular",
        )},
        "failureCodes": [],
    }


def valid_review(content, anchors=None):
    api = premise_api()
    parsed = api.PremiseReview.model_validate_json(json.dumps(content))
    return api.valid_premise_review(parsed, anchors if anchors is not None else catalog())


def run(provider, *, prepared=None, enabled=True):
    evidence, draft = prepared or materials()
    settings = {
        "rule_bound_review": True, "server_owned_rule_witnesses": True,
        "isolated_rule_review": True,
    }
    if enabled:
        settings["premise_bound_rule_review"] = True
    return asyncio.run(CitationVerifier(provider, Sources(), **settings).verify(
        QUESTION, QuestionContext(program="Standard course"), evidence, draft,
    ))


@pytest.mark.parametrize("settings", [
    {}, {"rule_bound_review": True},
    {"rule_bound_review": True, "server_owned_rule_witnesses": True},
    {"rule_bound_review": True, "isolated_rule_review": True},
    {"rule_bound_review": True, "server_owned_rule_witnesses": True,
     "isolated_rule_review": True, "source_first_rule_review": True},
])
def test_premise_profile_requires_isolated_server_owned_contract_and_not_source_first(settings):
    provider = SchemaProvider(())
    with pytest.raises(ValueError):
        CitationVerifier(provider, Sources(), premise_bound_rule_review=True, **settings)
    assert provider.calls == ()


def test_catalog_is_deterministic_verbatim_ordered_and_owned_by_sources_not_draft():
    anchors = catalog()
    assert anchors == catalog()
    wire = [item.model_dump(mode="json", by_alias=True) for item in anchors]
    assert [item["anchorIndex"] for item in wire] == list(range(len(wire)))
    rules = [item for item in wire if item["kind"] == "RULE"]
    facts = [item for item in wire if item["kind"] == "FACT"]
    assert [item["text"] for item in rules] == [
        "  Permission to request review.", "No automatic approval.  ",
    ]
    for item in rules:
        assert source_rows()[0]["excerpt"][item["start"]:item["end"]] == item["text"]
        assert item["sourceIndex"] == 0
        assert item["evidenceId"] == "E1" and item["nodeId"] == "first"
        assert item["documentId"] == "synthetic" and item["location"] == "excerpt"
    question_facts = [item for item in facts if item["location"] == "question"]
    assert [item["text"] for item in question_facts] == QUESTION.splitlines()
    for item in question_facts:
        assert QUESTION[item["start"]:item["end"]] == item["text"]
        assert item["sourceIndex"] is None
    assert any(item["location"] == "context.program" and item["text"] == "Standard course"
               for item in facts)
    assert any(item["location"] == "context.admissionYear" and item["text"] == "2001"
               for item in facts)
    assert not any(item["text"] == "Review may be requested; approval is not automatic."
                   for item in facts)


def test_catalog_keeps_source_order_and_all_nonempty_lines_without_truncation():
    sources = source_rows() + [{
        "sourceIndex": 1, "evidenceId": "E2", "nodeId": "second",
        "documentId": "synthetic", "excerpt": "x" * 1400 + "\nA separate condition.",
    }]
    anchors = premise_api().build_premise_catalog(sources, QUESTION, QuestionContext())
    rules = [item for item in anchors if item.kind == "RULE"]
    assert [item.source_index for item in rules] == [0, 0, 1, 1]
    assert rules[2].text == "x" * 1400
    assert rules[-1].text == "A separate condition."


@pytest.mark.parametrize("status", ["SUPPORTED", "CONTRADICTED"])
@pytest.mark.parametrize("bad_index", [-1, 999, "0", True])
def test_strict_indices_never_accept_outside_catalog_or_coercible_values(status, bad_index):
    content = payload(premises=[premise(status=status, indices=[bad_index])])
    if status == "CONTRADICTED":
        content["checks"]["application"] = "FAIL"
        content["failureCodes"] = ["CONTRADICTION"]
    try:
        accepted = valid_review(content)
    except ModelValidationError:
        accepted = False
    assert not accepted


@pytest.mark.parametrize("mutation", [
    "duplicate-index", "empty-supported", "missing-with-anchor", "empty-contradicted",
    "fact-proves-rule", "rule-proves-fact", "no-rule", "missing-with-pass",
    "missing-no-code", "contradicted-with-pass", "all-pass-with-code",
    "applicable-fail-no-code", "granular-fail-wrong-code", "application-fail-no-code",
])
def test_wire_schema_and_server_reject_contradictory_premise_envelopes(mutation):
    anchors = catalog()
    fact_index = next(item.anchor_index for item in anchors if item.kind == "FACT")
    content = payload()
    first = content["premises"][0]
    if mutation == "duplicate-index":
        first["anchorIndices"] = [0, 0]
    elif mutation == "empty-supported":
        first["anchorIndices"] = []
    elif mutation == "missing-with-anchor":
        first["status"] = "MISSING"
        content["checks"].update(application="FAIL", complete="FAIL")
        content["failureCodes"] = ["MISSING_PREMISE"]
    elif mutation == "empty-contradicted":
        first.update(status="CONTRADICTED", anchorIndices=[])
        content["checks"]["application"] = "FAIL"
        content["failureCodes"] = ["CONTRADICTION"]
    elif mutation == "fact-proves-rule":
        first["anchorIndices"] = [fact_index]
    elif mutation == "rule-proves-fact":
        content["premises"].append(premise(kind="FACT"))
    elif mutation == "no-rule":
        first.update(kind="FACT", anchorIndices=[fact_index])
    elif mutation.startswith("missing-"):
        first.update(status="MISSING", anchorIndices=[])
        if mutation == "missing-no-code":
            content["checks"].update(application="FAIL", complete="FAIL")
    elif mutation == "contradicted-with-pass":
        first["status"] = "CONTRADICTED"
    elif mutation == "all-pass-with-code":
        content["failureCodes"] = ["BOUNDARY_ERROR"]
    elif mutation == "applicable-fail-no-code":
        content["checks"]["applicable"] = "FAIL"
    elif mutation == "granular-fail-wrong-code":
        content["checks"]["granular"] = "FAIL"
        content["failureCodes"] = ["WRONG_APPLICABILITY"]
    else:
        content["checks"]["application"] = "FAIL"
    schema = premise_api().premise_review_schema(anchors)
    Draft202012Validator.check_schema(schema)
    with pytest.raises(ValidationError):
        Draft202012Validator(schema).validate(content)
    try:
        accepted = valid_review(content, anchors)
    except ModelValidationError:
        accepted = False
    assert not accepted


@pytest.mark.parametrize("status,code", [
    ("MISSING", "MISSING_PREMISE"), ("CONTRADICTED", "CONTRADICTION"),
])
def test_valid_negative_is_semantic_failure_not_output_error_or_retry(status, code):
    content = payload(premises=[premise(status=status, indices=[] if status == "MISSING" else [0])],
                      application="FAIL", complete="FAIL" if status == "MISSING" else "PASS")
    content["failureCodes"] = [code]
    assert valid_review(content)
    provider = SchemaProvider((json.dumps(content), audit()))
    result = run(provider)
    assert result.status is VerificationStatus.FAIL
    assert result.deterministic_pass is True and result.semantic_pass is False
    assert "UNSUPPORTED_CLAIM_1" in result.issues
    if status == "MISSING":
        assert "INCOMPLETE_EVIDENCE" in result.issues
    assert code in " ".join(result.review_feedback)
    assert len(provider.calls) == 2


@pytest.mark.parametrize("flag,code,issue", [
    ("application", "BOUNDARY_ERROR", "UNSUPPORTED_CLAIM_1"),
    ("application", "WRONG_PROPERTY", "UNSUPPORTED_CLAIM_1"),
    ("complete", "EXCEPTION_IGNORED", "INCOMPLETE_EVIDENCE"),
    ("applicable", "WRONG_APPLICABILITY", "APPLICABILITY"),
    ("granular", "WRONG_GRANULARITY", "GRANULARITY"),
])
def test_anchored_premise_does_not_rescue_failed_application_or_independent_checks(
    flag, code, issue,
):
    content = payload(**{flag: "FAIL"})
    content["failureCodes"] = [code]
    provider = SchemaProvider((json.dumps(content), audit()))
    result = run(provider)
    assert result.status is VerificationStatus.FAIL
    assert issue in result.issues
    assert code in " ".join(result.review_feedback)
    assert len(provider.calls) == 2


def test_single_claim_input_puts_sources_first_and_never_uses_draft_as_fact():
    evidence, draft = materials()
    before = draft.model_dump_json(), tuple(item.model_dump_json() for item in evidence)
    provider = SchemaProvider((json.dumps(payload()), audit()))
    assert run(provider, prepared=(evidence, draft)).status is VerificationStatus.PASS
    local = json.loads(provider.calls[0][1].content)
    assert list(local)[0] == "citedSources"
    assert local["claim"] == draft.claims[0].model_dump(mode="json", by_alias=True)
    assert local["citedSources"][0]["excerpt"] == evidence[0].text
    assert "claims" not in local and "sections" not in local and "evidence" not in local
    assert not any(item["kind"] == "FACT" and item["text"] == draft.claims[0].text
                   for item in local["premiseCatalog"])
    assert before == (draft.model_dump_json(), tuple(item.model_dump_json() for item in evidence))
    assert json.dumps(provider.schemas[0], ensure_ascii=False) in provider.calls[0][0].content


def test_each_claim_catalog_isolated_and_holistic_preserves_original_order():
    evidence, draft = materials(two_claims=True)
    provider = SchemaProvider((json.dumps(payload()), json.dumps(payload()), audit(True)))
    assert run(provider, prepared=(evidence, draft)).status is VerificationStatus.PASS
    for index in range(2):
        local = json.loads(provider.calls[index][1].content)
        assert local["claim"] == draft.claims[index].model_dump(mode="json", by_alias=True)
        assert len(local["citedSources"]) == 1
        assert local["citedSources"][0]["sourceIndex"] == 0
        assert evidence[1 - index].text not in provider.calls[index][1].content
        assert draft.claims[1 - index].text not in provider.calls[index][1].content
    holistic = json.loads(provider.calls[2][1].content)
    assert [item["text"] for item in holistic["evidence"]] == [item.text for item in evidence]


def test_correction_keeps_own_input_catalog_schema_and_valid_negative_verdict():
    invalid = payload()
    invalid["premises"][0]["anchorIndices"] = [999]
    negative = payload(premises=[premise(status="MISSING", indices=[])],
                       application="FAIL", complete="FAIL")
    negative["failureCodes"] = ["MISSING_PREMISE"]
    provider = SchemaProvider((json.dumps(invalid), json.dumps(negative), audit()))
    result = run(provider)
    assert result.status is VerificationStatus.FAIL
    assert provider.calls[0][1:] == provider.calls[1][1:]
    assert provider.schemas[0] == provider.schemas[1]
    assert json.dumps(provider.schemas[1], ensure_ascii=False) in provider.calls[1][0].content
    assert len(provider.calls) == 3


@pytest.mark.parametrize("mutation", [
    "too-many-premises", "too-long-requirement", "empty-requirement", "unknown-code",
    "duplicate-code", "extra-field", "unknown-check", "missing-check", "old-envelope",
])
def test_malformed_output_has_two_attempts_and_no_audit(mutation):
    invalid = payload()
    if mutation == "too-many-premises":
        invalid["premises"] *= 17
    elif mutation == "too-long-requirement":
        invalid["premises"][0]["requirement"] = "x" * 161
    elif mutation == "empty-requirement":
        invalid["premises"][0]["requirement"] = "  "
    elif mutation == "unknown-code":
        invalid["checks"]["application"] = "FAIL"
        invalid["failureCodes"] = ["LEGAL_RULE_FROM_MEMORY"]
    elif mutation == "duplicate-code":
        invalid["checks"]["application"] = "FAIL"
        invalid["failureCodes"] = ["BOUNDARY_ERROR", "BOUNDARY_ERROR"]
    elif mutation == "extra-field":
        invalid["supported"] = True
    elif mutation == "unknown-check":
        invalid["checks"]["supported"] = "PASS"
    elif mutation == "missing-check":
        del invalid["checks"]["granular"]
    else:
        invalid = review()
    provider = SchemaProvider((json.dumps(invalid), json.dumps(invalid)))
    with pytest.raises(ProviderResponseError):
        run(provider)
    assert len(provider.calls) == 2
    assert provider.calls[0][1:] == provider.calls[1][1:]


def test_deterministic_failure_prevents_premise_review_and_holistic():
    evidence, draft = materials()
    broken = draft.model_copy(update={"answer": draft.answer + " An unattributed conclusion."})
    provider = SchemaProvider(())
    result = run(provider, prepared=(evidence, broken))
    assert result.deterministic_pass is False and result.semantic_pass is None
    assert provider.calls == () and result.review_feedback == ()


def test_default_isolated_contract_remains_legacy_without_premise_catalog():
    provider = SchemaProvider((json.dumps(review()), audit()))
    assert run(provider, enabled=False).status is VerificationStatus.PASS
    local = json.loads(provider.calls[0][1].content)
    assert "premiseCatalog" not in local and "claims" in local
    assert "premises" not in provider.schemas[0]["properties"]


def test_private_failure_feedback_stays_bounded_and_not_public():
    content = payload(premises=[premise(status="MISSING", indices=[], requirement="r" * 160)] * 16,
                      application="FAIL", complete="FAIL")
    content["failureCodes"] = ["MISSING_PREMISE", "INVALID_APPLICATION"]
    provider = SchemaProvider((json.dumps(content), audit()))
    result = run(provider)
    assert result.status is VerificationStatus.FAIL
    assert all(len(item) <= 900 for item in result.review_feedback)
    assert len(result.review_feedback) <= 80
    assert "r" * 160 in " ".join(result.review_feedback)
    assert all(code in " ".join(result.review_feedback) for code in content["failureCodes"])


def test_positive_fact_and_rule_anchors_are_admitted_without_invented_facts():
    anchors = catalog()
    fact_index = next(item.anchor_index for item in anchors if item.kind == "FACT")
    content = payload(premises=[premise(), premise(kind="FACT", indices=[fact_index])])
    assert valid_review(content, anchors)
    schema = premise_api().premise_review_schema(anchors)
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(content)
    duplicate = copy.deepcopy(content)
    duplicate["premises"][1]["anchorIndices"] *= 2
    with pytest.raises(ValidationError):
        Draft202012Validator(schema).validate(duplicate)


def test_missing_fact_is_not_filled_from_claim_or_an_existing_rule_anchor():
    content = payload(premises=[
        premise(), premise(kind="FACT", status="MISSING", indices=[],
                           requirement="Whether approval was granted"),
    ], application="FAIL", complete="FAIL")
    content["failureCodes"] = ["MISSING_PREMISE"]
    assert valid_review(content)
    provider = SchemaProvider((json.dumps(content), audit()))
    result = run(provider)
    assert result.issues == ("UNSUPPORTED_CLAIM_1", "INCOMPLETE_EVIDENCE")
    assert len(provider.calls) == 2


def test_given_assumption_can_bind_question_fact_without_requiring_rule_to_repeat_it():
    # One source line is index0; the submitted-request fact is question anchor1.
    content = payload(premises=[
        premise(), premise(kind="FACT", indices=[1], requirement="Submitted request"),
    ])
    provider = SchemaProvider((json.dumps(content), audit()))
    result = run(provider)
    assert result.status is VerificationStatus.PASS
    local = json.loads(provider.calls[0][1].content)
    assert local["premiseCatalog"][1]["text"] == QUESTION.splitlines()[0]
    assert local["premiseCatalog"][1]["kind"] == "FACT"


def test_primary_citation_catalog_uses_selected_excerpt_without_neighbor_expansion():
    evidence, draft = materials()
    selected = "A signed request permits review"
    evidence = (evidence[0].model_copy(update={"text": selected}),)
    content = payload(premises=[premise(status="MISSING", indices=[],
                                      requirement="Limits on automatic approval")],
                      application="FAIL", complete="FAIL")
    content["failureCodes"] = ["MISSING_PREMISE"]
    provider = SchemaProvider((json.dumps(content), audit()))
    result = run(provider, prepared=(evidence, draft))
    assert result.status is VerificationStatus.FAIL
    local = json.loads(provider.calls[0][1].content)
    assert local["citedSources"][0]["excerpt"] == selected
    rules = [anchor for anchor in local["premiseCatalog"] if anchor["kind"] == "RULE"]
    assert [anchor["text"] for anchor in rules] == [selected]
    assert "but not automatic approval" not in provider.calls[0][1].content


def test_more_than_sixteen_unique_anchors_is_rejected_by_server_and_wire():
    rows = source_rows()
    rows[0]["excerpt"] = "\n".join(f"Rule line {index}." for index in range(17))
    anchors = premise_api().build_premise_catalog(rows, QUESTION, QuestionContext())
    content = payload(premises=[premise(indices=list(range(17)))])
    schema = premise_api().premise_review_schema(anchors)
    with pytest.raises(ValidationError):
        Draft202012Validator(schema).validate(content)
    try:
        accepted = valid_review(content, anchors)
    except ModelValidationError:
        accepted = False
    assert not accepted


@pytest.mark.parametrize("rows,question", [
    ([], QUESTION), ([], ""),
    ([{**source_rows()[0], "excerpt": "\n  \n"}], QUESTION),
    (source_rows(), ""),
])
def test_empty_rule_or_fact_kind_catalog_still_produces_valid_schema(rows, question):
    anchors = premise_api().build_premise_catalog(rows, question, QuestionContext())
    schema = premise_api().premise_review_schema(anchors)
    Draft202012Validator.check_schema(schema)
    # Unavailable kinds cannot acquire SUPPORTED bindings. The representation
    # may be an empty enum or another equivalent constraint; test the behavior.
    for kind in ("RULE", "FACT"):
        if not any(anchor.kind == kind for anchor in anchors):
            invalid = payload(premises=[
                premise(status="MISSING", indices=[]), premise(kind=kind, indices=[0]),
            ], application="FAIL", complete="FAIL")
            invalid["failureCodes"] = ["MISSING_PREMISE"]
            with pytest.raises(ValidationError):
                Draft202012Validator(schema).validate(invalid)
            assert not valid_review(invalid, anchors)


def test_missing_rule_with_only_fact_catalog_is_valid_failure_without_provider_error():
    anchors = premise_api().build_premise_catalog([], QUESTION, QuestionContext())
    content = payload(premises=[
        premise(status="MISSING", indices=[], requirement="Rule governing approval"),
        premise(kind="FACT", indices=[0], requirement="Submitted application"),
    ], application="FAIL", complete="FAIL")
    content["failureCodes"] = ["MISSING_PREMISE"]
    assert valid_review(content, anchors)
    schema = premise_api().premise_review_schema(anchors)
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(content)


def test_only_rule_catalog_allows_supported_rule_without_requiring_a_fact_premise():
    anchors = premise_api().build_premise_catalog(source_rows(), "", QuestionContext())
    content = payload()
    assert valid_review(content, anchors)
    schema = premise_api().premise_review_schema(anchors)
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(content)
