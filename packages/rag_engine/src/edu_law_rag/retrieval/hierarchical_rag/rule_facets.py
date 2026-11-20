"""Rule properties an enumeration can list by (ADR-0116 P4, T164).

Every Legal Rule Graph rule card records who decides, its exceptions, deadline, thresholds and
consequence; :data:`HOLDS` says whether a card holds each property.
"""

from __future__ import annotations

from collections.abc import Callable
from enum import StrEnum

from edu_law_rag.retrieval.rule_graph.contracts import RuleCard, RuleType


class RuleFacet(StrEnum):
    AUTHORITY = "AUTHORITY"
    EXCEPTION = "EXCEPTION"
    DEADLINE = "DEADLINE"
    THRESHOLD = "THRESHOLD"
    CONSEQUENCE = "CONSEQUENCE"


FACETS: dict[RuleFacet, str] = {
    RuleFacet.AUTHORITY: "ai quyết định, ai có thẩm quyền, ai cho phép/phê duyệt",
    RuleFacet.EXCEPTION: "ngoại lệ, trừ trường hợp, trường hợp đặc biệt/cần thiết",
    RuleFacet.DEADLINE: "thời hạn, trong bao lâu, chậm nhất khi nào",
    RuleFacet.THRESHOLD: "mức, ngưỡng, tối thiểu/tối đa, từ ... trở lên",
    RuleFacet.CONSEQUENCE: "hệ quả, chế tài, bị gì (bị điểm 0, buộc thôi học, cảnh báo)",
}

# A rule card holds a facet when the matching field is filled or its type says so.
HOLDS: dict[RuleFacet, Callable[[RuleCard], bool]] = {
    RuleFacet.AUTHORITY: lambda rule: rule.authority is not None,
    RuleFacet.EXCEPTION: lambda rule: bool(rule.exceptions),
    RuleFacet.DEADLINE: lambda rule: (rule.deadline is not None
                                      or rule.rule_type is RuleType.DEADLINE),
    RuleFacet.THRESHOLD: lambda rule: (bool(rule.thresholds)
                                       or rule.rule_type is RuleType.THRESHOLD),
    RuleFacet.CONSEQUENCE: lambda rule: (rule.consequence is not None
                                         or rule.rule_type is RuleType.CONSEQUENCE),
}
