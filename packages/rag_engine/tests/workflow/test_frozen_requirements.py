"""Requirements exist independently of a draft, and survive review intact."""

import asyncio
import json
from importlib import import_module

import pytest
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.grounded import QuestionPart


@pytest.fixture
def api():
    return import_module("edu_law_rag.workflow.answer_requirements")


def make(api):
    return api.freeze_requirements(
        question="Với dữ kiện đã cho, kết quả ban đầu và kết quả cuối là gì?",
        context=QuestionContext(),
        sources=(
            {
                "evidenceId": "E1",
                "nodeId": "n1",
                "documentId": "d1",
                "excerpt": "Quy tắc phân loại ban đầu.\nNgoại lệ làm thay đổi kết quả cuối.",
            },
        ),
        question_parts=(QuestionPart(question_id="Q1", question="Kết quả?"),),
        plan=api.RequirementPlan.model_validate(
            {
                "items": [
                    {
                        "questionId": "Q1",
                        "scope": "Kết quả cuối, không phải chỉ kết quả ban đầu",
                        "target": "FINAL_RESULT",
                        "dependsOn": [],
                        "ruleAnchors": [0, 1],
                        "inputAnchors": [],
                        "missingInputs": [],
                        "missingRules": [],
                    },
                ]
            }
        ),
    )


def test_ids_hash_and_requirements_are_frozen(api):
    ledger = make(api)
    assert ledger.items[0].requirement_id == "R1"
    assert len(ledger.input_sha256) == 64
    assert ledger == make(api)
    with pytest.raises(ValueError):
        ledger.items[0].scope = "Đổi kết quả cuối thành ban đầu"


@pytest.mark.parametrize("anchors", [[0, 0], [900], [-1], [True]])
def test_rule_anchor_bounds_types_duplicates(api, anchors):
    with pytest.raises(ValueError):
        plan = api.RequirementPlan.model_validate(
            {
                "items": [
                    {
                        "questionId": "Q1",
                        "scope": "Kết quả",
                        "target": "RULE",
                        "dependsOn": [],
                        "ruleAnchors": anchors,
                        "inputAnchors": [],
                        "missingInputs": [],
                        "missingRules": [],
                    }
                ]
            }
        )
        api.freeze_requirements(
            question="Kết quả?",
            context=QuestionContext(),
            sources=(
                {"evidenceId": "E1", "nodeId": "n1", "documentId": "d1", "excerpt": "Một quy tắc"},
            ),
            question_parts=(),
            plan=plan,
        )


def test_fact_cannot_bind_rule_and_uncovered_question_cannot_disappear(api):
    plan = api.RequirementPlan.model_validate(
        {
            "items": [
                {
                    "questionId": "Q1",
                    "scope": "Quyền",
                    "target": "PERMISSION",
                    "dependsOn": [],
                    "ruleAnchors": [1],
                    "inputAnchors": [],
                    "missingInputs": [],
                    "missingRules": [],
                }
            ]
        }
    )
    with pytest.raises(ValueError):
        api.freeze_requirements(
            question="Dữ kiện",
            context=QuestionContext(),
            sources=(
                {"evidenceId": "E1", "nodeId": "n1", "documentId": "d1", "excerpt": "Một quy tắc"},
            ),
            question_parts=(),
            plan=plan,
        )
    ledger = make(api)
    with pytest.raises(ValueError):
        api.freeze_requirements(
            question=ledger.question,
            context=QuestionContext(),
            sources=ledger.sources,
            question_parts=(
                QuestionPart(question_id="Q1", question="Một ý"),
                QuestionPart(question_id="Q2", question="Ý còn lại"),
            ),
            plan=api.RequirementPlan(items=tuple(item.plan for item in ledger.items)),
        )


def review(api, **updates):
    row = {
        "requirementId": "R1",
        "verdict": "SUPPORTED",
        "claimIndices": [0],
        "application": "Áp dụng cả phân loại và ngoại lệ.",
        "derivedValues": [],
    }
    row.update(updates)
    return api.RequirementReview.model_validate(
        {"items": [row], "claims": [True], "applicable": True, "granular": True}
    )


def test_review_cannot_omit_change_or_duplicate_requirement(api):
    ledger = make(api)
    assert api.valid_requirement_review(review(api), ledger, 1)
    assert not api.valid_requirement_review(review(api, requirementId="R2"), ledger, 1)
    row = review(api).items[0]
    assert not api.valid_requirement_review(
        api.RequirementReview(items=(row, row), claims=(True,), applicable=True, granular=True),
        ledger,
        1,
    )


def test_valid_semantic_failure_is_not_output_error(api):
    ledger = make(api)
    result = review(api, verdict="MISSING", claimIndices=[], application="Thiếu căn cứ")
    assert api.valid_requirement_review(result, ledger, 1)
    assert api.requirement_issues(result, ledger, (ledger.sources,))


def test_planned_rule_cannot_be_discarded_by_pass_and_citation(api):
    ledger = make(api)
    assert api.requirement_issues(review(api), ledger, ((),)) == ("REQUIREMENT_UNCITED_RULE:R1:E1",)
    assert not api.requirement_issues(review(api), ledger, (ledger.sources,))


def test_same_label_but_wrong_child_excerpt_does_not_own_required_rule(api):
    ledger = make(api)
    cited_child = dict(ledger.sources[0], nodeId="other-child", excerpt="Unrelated child rule")
    assert api.requirement_issues(review(api), ledger, ((cited_child,),)) == (
        "REQUIREMENT_UNCITED_RULE:R1:E1",
    )


def test_input_binding_detects_question_and_source_drift(api):
    ledger = make(api)
    assert api.requirements_match(ledger, ledger.question, QuestionContext(), ledger.sources)
    assert not api.requirements_match(ledger, "Câu hỏi khác", QuestionContext(), ledger.sources)
    sources = tuple(dict(source, excerpt="Đã thay nguồn") for source in ledger.sources)
    assert not api.requirements_match(ledger, ledger.question, QuestionContext(), sources)


def test_planner_input_never_contains_draft_gold_and_has_two_attempt_cap(api):
    class Provider:
        calls = []

        async def complete_json(self, messages):
            self.calls.append(messages)
            return "{}"

    provider = Provider()
    with pytest.raises(Exception) as error:
        asyncio.run(
            api.RequirementPlanner(provider).plan(
                "Một câu hỏi?",
                QuestionContext(),
                ({"evidenceId": "E1", "nodeId": "n1", "documentId": "d1", "excerpt": "Quy tắc"},),
            )
        )
    assert type(error.value).__name__ == "ProviderResponseError"
    assert len(provider.calls) == 2
    payload = json.loads(provider.calls[0][1].content)
    assert set(payload) == {"question", "context", "questionParts", "catalog"}


@pytest.mark.parametrize("missing", ["target", "dependsOn"])
def test_omitted_scope_or_dependency_contract_is_not_defaulted(api, missing):
    item = make(api).items[0].plan.model_dump(by_alias=True)
    item.pop(missing)
    with pytest.raises(ValueError):
        api.RequirementPlan.model_validate({"items": [item]})


def test_sentence_anchor_offsets_preserve_decimals_and_original_source(api):
    source = {
        "evidenceId": "E1",
        "nodeId": "n1",
        "documentId": "d1",
        "excerpt": "GPA 3.70 đạt ngưỡng. Ngoại lệ phải xét;\nMột quy tắc khác.",
    }
    catalog = api.requirement_catalog((source,), "Câu hỏi?", QuestionContext())
    rules = [anchor for anchor in catalog if anchor.kind.value == "RULE"]
    assert len(rules) == 3 and "3.70" in rules[0].text
    assert all(source["excerpt"][a.start : a.end] == a.text for a in rules)
