"""Prompt-boundary contracts, not proof of a live model's legal reasoning."""

import asyncio
import json

from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.premise_review import review_premises
from test_premise_bound_review import payload, source_rows
from test_source_first_rule_review import SchemaProvider


def test_target_entailment_instructions_follow_schemas_without_legal_examples():
    provider = SchemaProvider((json.dumps(payload()),))
    sources = source_rows()
    claim = {"text": "The signed request is automatically approved.", "references": []}
    asyncio.run(review_premises(
        provider, sources, claim, "A signed request was submitted.", QuestionContext(),
    ))
    system = provider.calls[0][0].content
    request = json.loads(provider.calls[0][1].content)
    assert request["claim"] == claim and request["citedSources"] == sources
    # Operational task instructions are last, not buried before both schemas.
    assert system.index("Grammar sinh JSON") < system.index("kết luận đích")
    assert "claim.text" in system
    assert "FACT chỉ" in system and "phép tính" in system
    assert "160 ký tự" in system and "MISSING" in system
    assert "nhắc lại" in system and "kết quả ban đầu" in system
    for benchmark_literal in ("3,70", "7/120", "6/120", "47(7)", "pilot-"):
        assert benchmark_literal not in system
