"""Frozen checklist coverage may be witnessed only in the candidate answer."""

import importlib
import json

import pytest
from pydantic import ValidationError


@pytest.fixture
def witness_api():
    # Late import lets RED name every missing behavior, rather than fail collection.
    return importlib.import_module("edu_law_eval.answer_witness")


def checklist(api):
    return (
        api.ChecklistClaim(claim_id="required-eligibility", text="State eligibility."),
        api.ChecklistClaim(claim_id="required-fee", text="State the fee obligation."),
    )


def payload(*, conclusion=1, required_claims=None):
    return {
        "citationScore": 1,
        "reasoningScore": 1,
        "conclusionScore": conclusion,
        "citationReason": "The claims stated have sufficient source support.",
        "reasoningReason": "The reasoning stated is consistent.",
        "conclusionReason": "Every requested conclusion is present.",
        "errorType": None,
        "requiredClaims": required_claims or [
            {
                "claimId": "required-eligibility",
                "status": "PRESENT",
                "start": 0,
                "end": 8,
                "text": "Eligible",
            },
            {
                "claimId": "required-fee",
                "status": "PRESENT",
                "start": 10,
                "end": 19,
                "text": "Fee owed.",
            },
        ],
    }


def parse(api, body, *, answer="Eligible. Fee owed.", claims=None):
    return api.parse_witness_json(
        json.dumps(body, ensure_ascii=False),
        answer=answer,
        checklist=checklist(api) if claims is None else claims,
    )


def test_present_claims_preserve_frozen_ids_and_independent_scores(witness_api):
    body = payload()
    body["reasoningScore"] = 0
    body["reasoningReason"] = "A displayed intermediate calculation is wrong."
    body["errorType"] = "ARITHMETIC"
    result = parse(witness_api, body)
    assert (result.citation_score, result.reasoning_score, result.conclusion_score) == (1, 0, 1)
    assert tuple(entry.claim_id for entry in result.required_claims) == (
        "required-eligibility", "required-fee"
    )


def test_validator_is_pure_and_keeps_frozen_checklist_content(witness_api):
    claims = checklist(witness_api)
    before = tuple(item.model_dump() for item in claims)
    judgment = witness_api.WitnessJudgment.model_validate(payload())
    result = witness_api.validate_witness_judgment(
        judgment, answer="Eligible. Fee owed.", checklist=claims
    )
    assert result == judgment
    assert tuple(item.model_dump() for item in claims) == before
    with pytest.raises(ValidationError):
        claims[0].text = "Silently narrow the reference requirement."


@pytest.mark.parametrize("empty_error", ["", "   "])
def test_all_pass_requires_null_error_type_not_empty_string(witness_api, empty_error):
    body = payload()
    body["errorType"] = empty_error
    with pytest.raises(ValueError):
        parse(witness_api, body)


@pytest.mark.parametrize("change", ["missing", "extra", "duplicate", "renamed"])
def test_claim_ids_must_be_an_exact_bijection_with_frozen_checklist(witness_api, change):
    body = payload()
    entries = body["requiredClaims"]
    if change == "missing":
        entries.pop()
    elif change == "extra":
        entries.append({**entries[1], "claimId": "reviewer-added"})
    elif change == "duplicate":
        entries[1]["claimId"] = entries[0]["claimId"]
    else:
        entries[1]["claimId"] = "easier-renamed-requirement"
    with pytest.raises(ValueError):
        parse(witness_api, body)


def test_frozen_checklist_itself_cannot_have_duplicate_ids(witness_api):
    claims = checklist(witness_api)
    with pytest.raises(ValueError):
        parse(witness_api, payload(), claims=(claims[0], claims[0]))


def test_empty_checklist_is_not_a_completeness_check(witness_api):
    body = payload()
    body["requiredClaims"] = []
    with pytest.raises(ValueError):
        parse(witness_api, body, claims=())


@pytest.mark.parametrize("status", ["PRESENT", "CONTRADICTED"])
def test_answer_witness_is_exact_raw_unicode_slice_not_stripped_or_normalized(witness_api, status):
    answer = "😀\n  Có phí.  \n"
    body = payload(conclusion=0 if status == "CONTRADICTED" else 1)
    body["requiredClaims"] = [
        {
            "claimId": "required-fee", "status": status,
            "start": 1, "end": len(answer), "text": answer[1:],
        }
    ]
    claims = (checklist(witness_api)[1],)
    result = parse(witness_api, body, answer=answer, claims=claims)
    assert result.required_claims[0].text == "\n  Có phí.  \n"
    assert result.required_claims[0].start == 1


@pytest.mark.parametrize("start,end,text", [
    (-1, 8, "Eligible"),
    (0, 99, "Eligible"),
    (8, 0, "Eligible"),
    (0, 0, ""),
    (True, 8, "Eligible"),
    (0, False, "Eligible"),
    ("0", 8, "Eligible"),
    (0, 8.0, "Eligible"),
    (None, 8, "Eligible"),
    (0, None, "Eligible"),
    (0, 8, "eligible"),
    (0, 8, "Eligible "),
])
def test_present_witness_rejects_invalid_bounds_types_or_nonliteral_text(
    witness_api, start, end, text
):
    body = payload()
    body["requiredClaims"][0].update(start=start, end=end, text=text)
    with pytest.raises(ValueError):
        parse(witness_api, body)


def test_reference_or_gold_only_text_cannot_be_used_as_an_answer_witness(witness_api):
    # Fee text is supplied in the checklist/reference meaning, but never appears in this answer.
    answer = "Eligible."
    body = payload()
    body["requiredClaims"][1].update(start=0, end=9, text="Fee owed.")
    with pytest.raises(ValueError):
        parse(witness_api, body, answer=answer)


@pytest.mark.parametrize("foreign_field", ["referenceStart", "goldStart", "sourceText"])
def test_witness_schema_does_not_accept_foreign_owner_fields(witness_api, foreign_field):
    body = payload()
    body["requiredClaims"][0][foreign_field] = 0
    with pytest.raises(ValueError):
        parse(witness_api, body)


def test_absent_claim_has_empty_witness_and_conclusion_zero_without_citation_penalty(witness_api):
    body = payload(conclusion=0)
    body["conclusionReason"] = "The required fee conclusion is omitted."
    body["requiredClaims"][1].update(status="ABSENT", start=None, end=None, text="")
    result = parse(witness_api, body, answer="Eligible.")
    assert (result.citation_score, result.reasoning_score, result.conclusion_score) == (1, 1, 0)
    assert result.required_claims[1].text == ""


@pytest.mark.parametrize("change", [
    {"start": 0}, {"end": 0}, {"text": "Fee owed."}, {"text": " "}
])
def test_absent_claim_cannot_smuggle_a_witness(witness_api, change):
    body = payload(conclusion=0)
    entry = body["requiredClaims"][1]
    entry.update(status="ABSENT", start=None, end=None, text="")
    entry.update(change)
    with pytest.raises(ValueError):
        parse(witness_api, body)


@pytest.mark.parametrize("status", ["ABSENT", "CONTRADICTED"])
def test_nonpresent_required_claim_rejects_conclusion_one_instead_of_forcing_score(
    witness_api, status
):
    body = payload(conclusion=1)
    entry = body["requiredClaims"][1]
    entry["status"] = status
    if status == "ABSENT":
        entry.update(start=None, end=None, text="")
    with pytest.raises(ValueError):
        parse(witness_api, body)
    assert body["conclusionScore"] == 1


def test_contradicted_claim_accepts_literal_witness_with_conclusion_zero(witness_api):
    body = payload(conclusion=0)
    body["requiredClaims"][1]["status"] = "CONTRADICTED"
    body["conclusionReason"] = "The stated fee conclusion contradicts the reviewed reference."
    assert parse(witness_api, body).conclusion_score == 0


@pytest.mark.parametrize("reason", ["citationReason", "reasoningReason", "conclusionReason"])
def test_missing_reason_is_an_output_error_not_a_partial_score(witness_api, reason):
    body = payload()
    del body[reason]
    with pytest.raises(ValueError):
        parse(witness_api, body)


def test_all_pass_cannot_declare_a_residual_error(witness_api):
    body = payload()
    body["errorType"] = "OMISSION"
    with pytest.raises(ValueError):
        parse(witness_api, body)


@pytest.mark.parametrize("duplicate", ["root", "witness"])
def test_duplicate_json_keys_are_rejected_even_when_the_last_value_looks_valid(
    witness_api, duplicate
):
    raw = json.dumps(payload())
    if duplicate == "root":
        raw = raw.replace('"conclusionScore": 1', '"conclusionScore": 0, "conclusionScore": 1')
    else:
        raw = raw.replace('"start": 0', '"start": 99, "start": 0', 1)
    with pytest.raises(ValueError):
        witness_api.parse_witness_json(
            raw, answer="Eligible. Fee owed.", checklist=checklist(witness_api)
        )
