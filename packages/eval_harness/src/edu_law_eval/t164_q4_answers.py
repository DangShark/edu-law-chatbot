"""T164 Q4: thinking × Plan-and-Solve × worked examples at the answer step (ADR-0116 §5).

Every arm answers the same gold-routed cases of benchmark v2.2 (oracle route = gold
``expectedRoute``; router V7 still decides GENERAL_LLM/clarification) with the same retrieval:
Hybrid is deterministic and the Hierarchical branch (the T164 configuration that passed the
retrieval gate) replays its planner, concept, Article and facet choices. Only the answer step
differs:

- ``FAST``: no thinking; ``DEEP``: thinking forced;
- ``DEEP_PS``: DEEP + Plan-and-Solve for router reasoning types R1–R5 (both branches);
- ``DEEP_ICL``: DEEP + the worked examples (both branches);
- ``DEEP_PS_ICL``: both.

An arm replays only the retrieval/router journals and its own journal: the replay key holds
messages and schema, not the role or the thinking mode, so another arm's answers could come
back for identical messages (T163F v12 trap). The report pairs every arm with ``DEEP``.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
from collections import Counter, defaultdict
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from contextlib import ExitStack
from dataclasses import replace
from math import comb
from pathlib import Path
from typing import Any, cast

from edu_law_rag.providers.chat import DeepSeekOpenAIChatClient
from edu_law_rag.providers.query_factory import QueryChatClient, build_query_providers
from edu_law_rag.workflow.answer_augmentation import ICL_V1_SHA256
from edu_law_rag.workflow.contracts import Route
from edu_law_rag.workflow.evidence_selection import ReasoningMode
from edu_law_rag.workflow.route_escalation import ESCALATED
from edu_law_rag.workflow.runtime import (
    RESEARCH_PROFILE_ENVIRONMENT,
    RESEARCH_PROFILE_V7_ENVIRONMENT,
    build_workflow_runtime,
)

from edu_law_eval.answer_judge import AnswerJudge
from edu_law_eval.behavior_judge import (
    MEANING_PROMPT_SHA256,
    SCORED_BEHAVIOUR,
    UNSCORED_CASE_TYPES,
    MeaningJudge,
    judgment_is_current,
    text_sha256,
)
from edu_law_eval.benchmark_paths import (
    BENCHMARK_V2_2,
    BENCHMARK_V2_2_SPLIT,
    BENCHMARK_V2_3,
    BENCHMARK_V2_3_SPLIT,
)
from edu_law_eval.context_oracle import (
    OracleContext,
    gold_and_rest,
    gold_complete,
    gold_present,
    gold_shown,
    presentation_for,
)
from edu_law_eval.development_quality_check import run_candidate_answer_case
from edu_law_eval.diagnostic_budget import (
    DiagnosticBudget,
    DiagnosticStop,
    append_receipt,
    wrap_diagnostic_providers,
)
from edu_law_eval.judge_provider import judge_config_manifest, make_deepseek_judge_settings
from edu_law_eval.presentation_noise import KEEP, ShuffledTail
from edu_law_eval.t140_dev_answer import _overall, _strict
from edu_law_eval.t145_adaptive_dev import preflight
from edu_law_eval.t153_g3_offline import load_responses
from edu_law_eval.t163_dev_live import LedgerJudge, ReplayThenLive, _metrics
from edu_law_eval.t163_f9_answers import NATIVE_V14, RETRIEVAL_JOURNALS

DATASET, SPLIT = Path(BENCHMARK_V2_2), Path(BENCHMARK_V2_2_SPLIT)
OUTPUT = Path("tmp/t164/q4")
# The configuration that passed the T164 retrieval gate (receipt tmp/t164/native-p4c.json).
T164_HIERARCHICAL = {
    **NATIVE_V14,
    "ADAPTIVE_GT_LINK_REPAIR": "data/indexes/gt-link-repair-v2-20261026",
    "ADAPTIVE_GRAPH_WALK": "ANCHORS_COMPACT_V1",
    "ADAPTIVE_GRAPH_DEFINES": "V1",
    "ADAPTIVE_CONCEPT_EQUIVALENCE": "data/indexes/concept-equivalence-v1-20261026",
    "ADAPTIVE_RULE_FACETS": "QWEN_V1",
}
JOURNALS = (*RETRIEVAL_JOURNALS,
            "tmp/t164/native-p1.budget/attempts.jsonl",
            "tmp/t164/native-p1b.budget/attempts.jsonl",
            "tmp/t164/native-p4.budget/attempts.jsonl",
            "tmp/t164/router-v7.budget/attempts.jsonl",
            "tmp/t164/router-v7b.budget/attempts.jsonl")
# The retrieval chosen after the T164 gate (user 27/10): equivalence v3 (v2-verified minus the
# three audit-false links) and P5 on every walked Article; receipt tmp/t164/native-v3-p5v2.json.
# Held-out confirmation of the answer policy runs on it, in its own output folder.
FINAL_HIERARCHICAL = {
    **T164_HIERARCHICAL,
    "ADAPTIVE_GRAPH_WALK": "ANCHORS_COMPACT_V2",
    "ADAPTIVE_CONCEPT_EQUIVALENCE": "data/indexes/concept-equivalence-v3-20261027",
}
FINAL_JOURNALS = (*JOURNALS,
                  "tmp/t164/native-noeq.budget/attempts.jsonl",
                  "tmp/t164/native-v2v.budget/attempts.jsonl")
# The promoted configuration (T164-R, user 28/10): the curated r2 data releases and Qwen's
# evidence-set choice (QWEN_V2) on benchmark v2.3; retrieval receipt tmp/t164/r2/hier-b2.json.
R2_HIERARCHICAL = {
    **FINAL_HIERARCHICAL,
    "ADAPTIVE_RULE_GRAPH_BUNDLE": "data/indexes/legal-rule-graph-v1-curated-r2-20261028",
    "ADAPTIVE_GRAPH_V3_RELEASE": "data/indexes/legal-rule-graph-v3-curated-r2-20261028",
    "ADAPTIVE_GT_LINK_REPAIR": "data/indexes/gt-link-repair-v3-curated-r2-20261028",
    "ADAPTIVE_CONCEPT_ALIASES": "data/indexes/concept-aliases-v2-curated-r2-20261028",
    "ADAPTIVE_CONCEPT_EQUIVALENCE": "data/indexes/concept-equivalence-v3-curated-r2-20261028",
    "ADAPTIVE_EVIDENCE_SET": "QWEN_V2",
}
R2_JOURNALS = (*FINAL_JOURNALS,
               "tmp/t164/r23/hier.budget/attempts.jsonl",
               "tmp/t164/r23/hybrid.budget/attempts.jsonl",
               "tmp/t164/r2/hier.budget/attempts.jsonl",
               "tmp/t164/r2/hier-b2.budget/attempts.jsonl")
# The promoted configuration since 31/10 (user): the r3 Link data releases (NN2) on the r2 profile;
# retrieval receipt tmp/t164/r3/hier-b2.json (24 KB allFound 0,927 -> 0,949 on 137 gold-Hier cases).
R3_HIERARCHICAL = {
    **R2_HIERARCHICAL,
    "ADAPTIVE_RULE_GRAPH_BUNDLE": "data/indexes/legal-rule-graph-v1-curated-r3-20261030",
    "ADAPTIVE_GRAPH_V3_RELEASE": "data/indexes/legal-rule-graph-v3-curated-r3-20261030",
    "ADAPTIVE_GT_LINK_REPAIR": "data/indexes/gt-link-repair-v3-curated-r3-20261030",
    "ADAPTIVE_CONCEPT_ALIASES": "data/indexes/concept-aliases-v2-curated-r3-20261030",
    "ADAPTIVE_CONCEPT_EQUIVALENCE": "data/indexes/concept-equivalence-v3-curated-r3-20261030",
}
R3_JOURNALS = (*R2_JOURNALS,
               "tmp/t164/r3/hier.budget/attempts.jsonl",
               "tmp/t164/r3/hier-b2.budget/attempts.jsonl")
RETRIEVALS: dict[str, tuple[Path, Mapping[str, str], tuple[str, ...]]] = {
    "q4": (OUTPUT, T164_HIERARCHICAL, JOURNALS),
    "final": (Path("tmp/t164/q4-final"), FINAL_HIERARCHICAL, FINAL_JOURNALS),
    "r2": (Path("tmp/t164/r2-answers"), R2_HIERARCHICAL, R2_JOURNALS),
    "r3": (Path("tmp/t164/r3-answers"), R3_HIERARCHICAL, R3_JOURNALS),
}
# Benchmark of each retrieval; the earlier ones stay on v2.2 so their freezes still resume.
DATASETS = {name: (Path(BENCHMARK_V2_3), Path(BENCHMARK_V2_3_SPLIT)) for name in ("r2", "r3")}
# The worked examples are locked OFF on the control arms, never left to the environment.
ARMS: dict[str, tuple[ReasoningMode, Mapping[str, str]]] = {
    "FAST": (ReasoningMode.FAST, {"ADAPTIVE_ICL_GATE": "OFF"}),
    "DEEP": (ReasoningMode.DEEP, {"ADAPTIVE_ICL_GATE": "OFF"}),
    "DEEP_PS": (ReasoningMode.DEEP, {"ADAPTIVE_PLAN_SOLVE_GATE": "REASONING_R_V1",
                                     "ADAPTIVE_ICL_GATE": "OFF"}),
    "DEEP_ICL": (ReasoningMode.DEEP, {"ADAPTIVE_ICL_GATE": "ALL_V1"}),
    "DEEP_PS_ICL": (ReasoningMode.DEEP, {"ADAPTIVE_PLAN_SOLVE_GATE": "REASONING_R_V1",
                                         "ADAPTIVE_ICL_GATE": "ALL_V1"}),
    # Q5 (user 27/10, mentor's suggestion): does the relation block help? NOMAP drops the Graph
    # v3 block of the Hierarchical branch (Hybrid as DEEP: its flips are the noise floor);
    # RELMAP sends the Graph/Tree/Link block on both branches.
    "DEEP_NOMAP": (ReasoningMode.DEEP, {"ADAPTIVE_ICL_GATE": "OFF",
                                        "ADAPTIVE_BOOKRAG_ANSWER_PROFILE": "LEGACY",
                                        "ADAPTIVE_RELATION_MAP": "OFF"}),
    "DEEP_RELMAP": (ReasoningMode.DEEP, {"ADAPTIVE_ICL_GATE": "OFF",
                                         "ADAPTIVE_RELATION_MAP": "ALL_V1"}),
    # 2×2 (user 27/10): DEEP on the other branch than the gold route; paired with DEEP it gives
    # Hybrid on Hierarchical-gold questions and Hierarchical on Hybrid-gold questions.
    "DEEP_SWAP": (ReasoningMode.DEEP, {"ADAPTIVE_ICL_GATE": "OFF"}),
    # T164-R context oracle (user 27/10): DEEP on the replayed DEEP context, gold-complete
    # gold-Hierarchical cases only, presented gold-only or gold-first (``context_oracle``).
    "ORACLE_GOLD_ONLY": (ReasoningMode.DEEP, {"ADAPTIVE_ICL_GATE": "OFF"}),
    "ORACLE_GOLD_FIRST": (ReasoningMode.DEEP, {"ADAPTIVE_ICL_GATE": "OFF"}),
    # T164-R (b, user 29/10): DEEP with the answer-coverage checks (P1 question parts, P2
    # structure-scan Articles); P0, the arithmetic-verifier fix, is on for every arm.
    "DEEP_COVERAGE": (ReasoningMode.DEEP, {"ADAPTIVE_ICL_GATE": "OFF",
                                           "ADAPTIVE_QUESTION_PARTS": "COORDINATED_V1",
                                           "ADAPTIVE_SCAN_COVERAGE": "TREE_V1"}),
}
# T164-R (c, user 29/10): DEEP on the same context with the units after the first five shuffled
# (case id as seed): its flips against DEEP are the presentation-order noise floor.
ARMS["DEEP_SHUFFLE"] = (ReasoningMode.DEEP, {"ADAPTIVE_ICL_GATE": "OFF"})
SHUFFLED = frozenset({"DEEP_SHUFFLE"})
# T164-R NN1 (user 30/10): a smaller answer context (the retrieval pack is unchanged) and no
# Graph v3 relation block in the Hierarchical answer prompt (Q5: it did not help).
for _kb in (24, 18):
    ARMS[f"DEEP_{_kb}KB"] = (ReasoningMode.DEEP, {
        "ADAPTIVE_ICL_GATE": "OFF", "ADAPTIVE_BOOKRAG_ANSWER_PROFILE": "LEGACY",
        "ADAPTIVE_RELATION_MAP": "OFF", "ADAPTIVE_ANSWER_CONTEXT_BYTES": str(_kb * 1000)})
# User 31/10: DEEP_24KB is the chosen answer step; the shorter Qwen 4B prompt is measured on it.
ARMS["DEEP_24KB_4B"] = (ReasoningMode.DEEP, {**ARMS["DEEP_24KB"][1],
                                             "ADAPTIVE_ANSWER_PROMPT": "COMPACT_4B_V1"})
# User 01/11: self-consistency on the chosen answer step — three drafts in different context
# orders, one chosen by Qwen; its first draft replays DEEP_24KB (identical prompt).
ARMS["DEEP_24KB_SC3"] = (ReasoningMode.DEEP, {**ARMS["DEEP_24KB"][1],
                                              "ADAPTIVE_SELF_CONSISTENCY": "USC_K3_V1"})
# An arm that changes prompts only where its checks fire replays its base arm's answers for the
# unchanged prompts: same mode and gates, temperature 0 (Q5: 59/59 identical when re-sent), so
# every difference is the checks' own effect and unchanged cases cost no call.
ANSWER_BASE = {"DEEP_COVERAGE": "DEEP", "DEEP_24KB_SC3": "DEEP_24KB"}
SWAPPED = frozenset({"DEEP_SWAP"})
ORACLE = {"ORACLE_GOLD_ONLY": OracleContext.GOLD_ONLY,
          "ORACLE_GOLD_FIRST": OracleContext.GOLD_FIRST}
# T164-R-O2 (user 05/11): does the non-gold part of the chosen answer context help or hurt?
# On the r3 retrieval and the DEEP_24KB answer step, both branches, every gold-routed case:
# GOLD_ONLY keeps only the units covering a gold node inside DEEP_24KB's own 24 KB context (the
# hook runs after the answer-budget cut, so no gold the base never saw is added); SHUFFLE is the
# noise floor (re-sending the same prompt at temperature 0 returns the same answer, Q5 59/59).
# Both replay DEEP_24KB's answer where their prompt is unchanged.
ARMS["DEEP_24KB_GOLD_ONLY"] = (ReasoningMode.DEEP, dict(ARMS["DEEP_24KB"][1]))
ARMS["DEEP_24KB_SHUFFLE"] = (ReasoningMode.DEEP, dict(ARMS["DEEP_24KB"][1]))
ORACLE["DEEP_24KB_GOLD_ONLY"] = OracleContext.GOLD_ONLY
SHUFFLED = frozenset({*SHUFFLED, "DEEP_24KB_SHUFFLE"})
ANSWER_BASE.update({"DEEP_24KB_GOLD_ONLY": "DEEP_24KB", "DEEP_24KB_SHUFFLE": "DEEP_24KB"})
# The arm whose saved context an oracle arm re-presents, and the only retrieval it pairs with.
# The Q4 oracle arms keep their 28/10 scope (gold-complete gold-Hierarchical dev cases).
ORACLE_BASE = {"ORACLE_GOLD_ONLY": ("DEEP", "q4"), "ORACLE_GOLD_FIRST": ("DEEP", "q4"),
               "DEEP_24KB_GOLD_ONLY": ("DEEP_24KB", "r3")}
# T164-R-O3 (mentor's check, user 06/11): NO_GOLD removes every unit covering a gold node from
# the same DEEP_24KB context (the complement of GOLD_ONLY) — is the gold actually needed?
ARMS["DEEP_24KB_NO_GOLD"] = (ReasoningMode.DEEP, dict(ARMS["DEEP_24KB"][1]))
ORACLE["DEEP_24KB_NO_GOLD"] = OracleContext.NO_GOLD
ANSWER_BASE["DEEP_24KB_NO_GOLD"] = "DEEP_24KB"
ORACLE_BASE["DEEP_24KB_NO_GOLD"] = ("DEEP_24KB", "r3")
O2_ARMS = ("DEEP_24KB", "DEEP_24KB_SHUFFLE", "DEEP_24KB_GOLD_ONLY", "DEEP_24KB_NO_GOLD")
# The Hierarchical retrieval of Hybrid-gold questions was measured in Q3-C on the Q4 retrieval.
SWAP_JOURNALS = ("tmp/t164/native-q3c-hier.budget/attempts.jsonl",
                 "tmp/t164/native-q3c-hybrid.budget/attempts.jsonl")
# T164-F (user 07/11): the full system before the freeze — the served research profile
# (ADR-0119), the real router (no forced route), the engine's own DEEP default (no forced mode),
# every v2.3 case including the 55 behavior cases. Identical requests replay the r3 answer arms.
# FULL_SYSTEM is the 07/11 run (frozen to the profile of that day); FULL_SYSTEM_V2 the served
# profile after the 08/11 decisions (no clarification, router scope guard, abstain when the
# question is unregulated) — its router/retrieval requests replay FULL_SYSTEM's. Every arm on router
# V7 reads the profile under its own name: promoting V10.1 must not change what these arms measured.
AFTER_0711 = frozenset({"ADAPTIVE_CLARIFICATION_RESPONSE", "ADAPTIVE_SCOPE_GUARD",
                        "ADAPTIVE_NOT_REGULATED"})
ARMS["FULL_SYSTEM"] = (ReasoningMode.DEEP, {k: v for k, v in RESEARCH_PROFILE_V7_ENVIRONMENT.items()
                                            if k not in AFTER_0711})
ARMS["FULL_SYSTEM_V2"] = (ReasoningMode.DEEP, dict(RESEARCH_PROFILE_V7_ENVIRONMENT))
# T164-F F18 (user 09/11): the V7 profile with every grounded question forced to the Hybrid
# branch: what the router and the Hierarchical branch add over the shared answer pipeline. The
# router still runs (the scope guard stays) and a forced route never escalates. A question the
# router sent to Hybrid sends V2's prompts again, so it replays V2's answer.
ARMS["FULL_HYBRID_ONLY"] = (ReasoningMode.DEEP, dict(RESEARCH_PROFILE_V7_ENVIRONMENT))
FORCED_BRANCH = {"FULL_HYBRID_ONLY": Route.HYBRID_RAG}
# F21.3 (user 08/11): router V7 + the second tier: a Hybrid answer citing two Articles or writing a
# calculation is answered again on the Hierarchical branch. Identical requests replay earlier arms.
ARMS["FULL_TWO_TIER"] = (ReasoningMode.DEEP, {**RESEARCH_PROFILE_V7_ENVIRONMENT,
                                              "ADAPTIVE_ROUTE_ESCALATION": "ANSWER_EVIDENCE_V1"})
# ADR-0120 (user 09/11): the served profile, router V10.1, the flow question -> retrieval -> router
# -> one branch -> answer. Identical requests replay the earlier arms.
ARMS["FULL_V10_1"] = (ReasoningMode.DEEP, dict(RESEARCH_PROFILE_ENVIRONMENT))
FULL_SYSTEM = frozenset({"FULL_SYSTEM", "FULL_SYSTEM_V2", "FULL_HYBRID_ONLY", "FULL_TWO_TIER",
                         "FULL_V10_1"})
FULL_BASES_OF = {"FULL_SYSTEM": ("DEEP_24KB", "DEEP_24KB_SC3"),
                 "FULL_SYSTEM_V2": ("DEEP_24KB", "DEEP_24KB_SC3", "FULL_SYSTEM"),
                 "FULL_HYBRID_ONLY": ("DEEP_24KB", "DEEP_24KB_SC3", "FULL_SYSTEM",
                                      "FULL_SYSTEM_V2"),
                 "FULL_TWO_TIER": ("DEEP_24KB", "DEEP_24KB_SC3", "FULL_SYSTEM",
                                   "FULL_SYSTEM_V2", "FULL_HYBRID_ONLY"),
                 "FULL_V10_1": ("DEEP_24KB", "DEEP_24KB_SC3", "FULL_SYSTEM", "FULL_SYSTEM_V2",
                                "FULL_HYBRID_ONLY", "FULL_TWO_TIER")}
FULL_BASES = FULL_BASES_OF["FULL_SYSTEM"]
MEANING_FILE = "meaning-judge.jsonl"
CASE_CALLS = 30
ROUTES = {"HYBRID_RAG": Route.HYBRID_RAG, "HIERARCHICAL_RAG": Route.HIERARCHICAL_RAG}


def population(root: Path, side: str, retrieval: str = "q4",
               gold_route: str | None = None) -> list[dict[str, Any]]:
    """Gold-routed cases with evidence on ``side`` (dev, heldout or all), in split order, of
    the retrieval's benchmark; ``gold_route`` keeps one branch's gold cases."""
    dataset, split_path = DATASETS.get(retrieval, (DATASET, SPLIT))
    rows = {r["caseId"]: r for r in json.loads((root / dataset).read_text("utf-8"))}
    split = json.loads((root / split_path).read_text("utf-8"))
    keys = {"dev": ("devCaseIds",), "heldout": ("heldOutCaseIds",),
            "all": ("devCaseIds", "heldOutCaseIds")}[side]
    routes = set(ROUTES) if gold_route is None else {gold_route}
    return [rows[c] for key in keys for c in split[key]
            if rows[c]["reasoning"].get("expectedRoute") in routes and rows[c]["evidence"]]


def every_case(root: Path, retrieval: str, side: str = "all") -> list[dict[str, Any]]:
    """The measured scope of the retrieval's benchmark on ``side`` in split order: the grounded
    and the insufficient-evidence cases. Clarification and out-of-scope cases left it (user 08/11,
    09/11); the benchmark file stays byte-identical because receipts record its hash."""
    dataset, split_path = DATASETS.get(retrieval, (DATASET, SPLIT))
    rows = {r["caseId"]: r for r in json.loads((root / dataset).read_text("utf-8"))}
    split = json.loads((root / split_path).read_text("utf-8"))
    keys = {"dev": ("devCaseIds",), "heldout": ("heldOutCaseIds",),
            "all": ("devCaseIds", "heldOutCaseIds")}[side]
    return [rows[c] for key in keys for c in split[key]
            if rows[c]["caseType"] not in UNSCORED_CASE_TYPES]


def route_for(name: str, expected: str | None) -> Route | None:
    """The gold route, for a swapped arm the other branch, for the full system none (the
    router decides), for a forced arm its branch."""
    if name in FORCED_BRANCH:
        return FORCED_BRANCH[name]
    if name in FULL_SYSTEM:
        return None
    if expected is None:
        raise ValueError(f"{name} needs a gold route")
    if name not in SWAPPED:
        return ROUTES[expected]
    return Route.HIERARCHICAL_RAG if expected == "HYBRID_RAG" else Route.HYBRID_RAG


def rows_of(directory: Path) -> dict[str, dict[str, Any]]:
    sink = directory / "rows.jsonl"
    if not sink.exists():
        return {}
    return {r["caseId"]: r for r in map(json.loads, sink.read_text("utf-8").splitlines()) if r}


def freeze(name: str, retrieval: str = "q4") -> dict[str, Any]:
    """What an arm's answers depend on: its mode, its gates, the examples, the retrieval."""
    mode, env_arm = ARMS[name]
    return {"mode": mode.value, "gates": dict(sorted(env_arm.items())),
            "iclSha256": ICL_V1_SHA256 if env_arm.get("ADAPTIVE_ICL_GATE") == "ALL_V1" else None,
            "hierarchical": dict(sorted(RETRIEVALS[retrieval][1].items())),
            **({"retrieval": retrieval} if retrieval != "q4" else {}),
            **({"route": "SWAPPED"} if name in SWAPPED else {}),
            **({"oracleContext": ORACLE[name].value} if name in ORACLE else {}),
            **({"answerBase": ANSWER_BASE[name]} if name in ANSWER_BASE else {}),
            **({"presentation": "SHUFFLED_TAIL"} if name in SHUFFLED else {}),
            **({"route": "ROUTER", "answerBases": list(FULL_BASES_OF[name])}
               if name in FULL_SYSTEM else {}),
            **({"route": FORCED_BRANCH[name].value} if name in FORCED_BRANCH else {})}


def check_freeze(directory: Path, name: str, retrieval: str = "q4") -> None:
    """The first segment writes ``freeze.json``; a resume must see the same arm definition and,
    for an ICL arm, the same approved examples (hash)."""
    current = freeze(name, retrieval)
    path = directory / "freeze.json"
    if not path.exists():
        path.write_text(json.dumps(current, ensure_ascii=False, indent=1) + "\n", "utf-8")
        return
    if json.loads(path.read_text("utf-8")) != current:
        raise SystemExit(f"{name}: arm definition or ICL text changed since freeze.json")


def oracle_cases(root: Path, name: str, side: str, retrieval: str,
                 cases: Sequence[Mapping[str, Any]]
                 ) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    """The cases an oracle arm answers and the base rows whose contexts it re-presents."""
    base, only = ORACLE_BASE[name]
    if retrieval != only:
        raise SystemExit(f"{name} pairs with the {base} contexts of --retrieval {only} only")
    if only == "q4" and side != "dev":
        raise SystemExit("The Q4 context oracle pairs with the Q4 dev DEEP contexts only")
    rows = rows_of(root / RETRIEVALS[retrieval][0] / base)
    chosen = (gold_complete(cases, rows) if only == "q4"
              else gold_and_rest(cases, rows) if ORACLE[name] is OracleContext.NO_GOLD
              else gold_present(cases, rows))
    return [dict(c) for c in chosen], rows


def run_arm(root: Path, name: str, side: str, environment: Mapping[str, str], *,
            qwen_cap: int, judge_cap: int, retrieval: str = "q4",
            gold_route: str | None = None) -> dict[str, Any]:
    mode, env_arm = ARMS[name]
    output, hierarchical, journal_patterns = RETRIEVALS[retrieval]
    directory = root / output / name
    directory.mkdir(parents=True, exist_ok=True)
    check_freeze(directory, name, retrieval)
    done = rows_of(directory)
    if name in FULL_SYSTEM and (retrieval != "r3" or gold_route is not None):
        raise SystemExit("FULL_SYSTEM runs every case of --retrieval r3 with the real router")
    cases = (every_case(root, retrieval, side) if name in FULL_SYSTEM
             else population(root, side, retrieval, gold_route))
    deep: dict[str, dict[str, Any]] = {}
    if name in ORACLE:
        cases, deep = oracle_cases(root, name, side, retrieval, cases)
    cases = [c for c in cases if c["caseId"] not in done]
    own = sorted(directory.glob("budget-*/attempts.jsonl"))
    prior = sum(sum(1 for line in j.read_text("utf-8").splitlines() if '"event": "START"' in line)
                for j in own)
    budget = DiagnosticBudget(directory / f"budget-{len(list(directory.glob('budget-*')))}",
                              "DEVELOPMENT", prior_calls=prior)
    budget.cap, budget.workflow_limit = qwen_cap, CASE_CALLS
    patterns = (*journal_patterns, *(SWAP_JOURNALS if name in SWAPPED else ()),
                *((f"{output.as_posix()}/{ANSWER_BASE[name]}/budget-*/attempts.jsonl",)
                  if name in ANSWER_BASE else ()),
                *((f"{output.as_posix()}/{base}/budget-*/attempts.jsonl"
                   for base in FULL_BASES_OF[name]) if name in FULL_SYSTEM else ()))
    journals = [p for pattern in patterns for p in sorted(root.glob(pattern))]
    responses = load_responses([*journals, *own], ordered=True)
    env = {**environment, **hierarchical, **env_arm}
    judge_settings = make_deepseek_judge_settings(environment)
    judge_provider = LedgerJudge(DeepSeekOpenAIChatClient(judge_settings),
                                 directory / "judge.jsonl", judge_cap)
    stop: str | None = None
    with ExitStack() as resources:
        live = wrap_diagnostic_providers(
            resources.enter_context(build_query_providers(env, development_deep_thinking=True)),
            budget, allow_deep_thinking=True)

        def wrap(client: Any) -> QueryChatClient:
            return cast(QueryChatClient, ReplayThenLive(client, responses))

        providers = replace(live, decision=wrap(live.decision), planner=wrap(live.planner),
                            deep=wrap(live.deep), fast=wrap(live.fast))
        runtime = build_workflow_runtime(root, env, providers=providers)
        judge = AnswerJudge(judge_provider, runtime.sources)

        async def answer_all() -> None:
            for index, case in enumerate(cases, 1):
                before = (budget.calls, judge_provider.calls)
                budget.begin(str(case["caseId"]), name)
                hook: Any = (presentation_for(case, ORACLE[name], deep[case["caseId"]])
                             if name in ORACLE else
                             ShuffledTail(str(case["caseId"])) if name in SHUFFLED else None)
                try:
                    row = await run_candidate_answer_case(
                        runtime=runtime, judge=judge, case=case,
                        retrieval_route=route_for(name, case["reasoning"].get("expectedRoute")),
                        # The full system takes the engine's own default (DEEP), as the app does.
                        reasoning_mode=None if name in FULL_SYSTEM else mode,
                        evidence_presentation=hook)
                finally:
                    budget.end()
                append_receipt(directory / "rows.jsonl", {
                    "method": name, "reasoningTypeGold": case["reasoning"]["type"],
                    "expectedRoute": case["reasoning"].get("expectedRoute"),
                    "qwenCalls": budget.calls - before[0],
                    "judgeCalls": judge_provider.calls - before[1],
                    **({"oracleContext": hook.receipt()} if name in ORACLE else {}),
                    **({"presentation": hook.receipt()} if name in SHUFFLED else {}), **row})
                print(f"{name} {len(done) + index}/{len(done) + len(cases)} {case['caseId']} "
                      f"strict={_strict(row)} qwen={budget.calls}/{qwen_cap} "
                      f"judge={judge_provider.calls}/{judge_cap}", flush=True)
                if budget.stop_reason:
                    raise DiagnosticStop(budget.stop_reason)

        try:
            asyncio.run(answer_all())
        except (DiagnosticStop, OSError) as exc:
            stop = budget.stop_reason or f"{type(exc).__name__}: {exc}"
        finally:
            runtime.close()
    receipt = {"arm": name, "side": side, "written": len(rows_of(directory)),
               "stopReason": stop, "qwenCalls": budget.calls, "judgeCalls": judge_provider.calls,
               "judge": judge_config_manifest(judge_settings).model_dump(mode="json",
                                                                         by_alias=True)}
    append_receipt(directory / "segments.jsonl", receipt)
    return receipt


def sign_test(wins: int, losses: int) -> float:
    """Two-sided exact sign test on the discordant pairs (ties dropped)."""
    n = wins + losses
    if n == 0:
        return 1.0
    tail = sum(comb(n, k) for k in range(0, min(wins, losses) + 1)) / 2 ** n
    return float(round(min(1.0, 2 * tail), 4))


def report(root: Path, side: str, retrieval: str = "q4") -> dict[str, Any]:
    output = RETRIEVALS[retrieval][0]
    cases = {c["caseId"]: c for c in population(root, side, retrieval)}
    # The oracle arms answer a subset; they are paired with DEEP on their own cases below so
    # the common set of the other arms stays the full population.
    arms = {name: rows_of(root / output / name) for name in ARMS
            if name not in ORACLE and name not in FULL_SYSTEM}
    arms = {name: rows for name, rows in arms.items() if rows}
    common = sorted(set(cases).intersection(*(set(r) for r in arms.values())))
    summary: dict[str, Any] = {"schemaVersion": "t164-q4-report-v1", "side": side,
                               "cases": len(common), "arms": {}, "pairedWithDeep": {}}
    for name, rows in arms.items():
        groups: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
        for case_id in common:
            case = cases[case_id]
            for key in ("ALL", case["reasoning"]["type"], case["reasoning"]["expectedRoute"]):
                groups[key].append(rows[case_id])
        summary["arms"][name] = {
            key: {**_metrics(group),
                  "qwenPerCase": round(sum(r["qwenCalls"] for r in group) / len(group), 2),
                  "latencyMs": round(sum(r.get("latencyMs") or 0 for r in group) / len(group))}
            for key, group in sorted(groups.items())}
    if "DEEP" in arms:
        for name, rows in arms.items():
            if name == "DEEP":
                continue
            tally: dict[str, Counter[str]] = defaultdict(Counter)
            for case_id in common:
                a, b = _strict(rows[case_id]), _strict(arms["DEEP"][case_id])
                outcome = "win" if a > b else "loss" if a < b else "tie"
                for key in ("ALL", cases[case_id]["reasoning"]["type"]):
                    tally[key][outcome] += 1
            summary["pairedWithDeep"][name] = {
                key: {**dict(t), "signP": sign_test(t["win"], t["loss"])}
                for key, t in sorted(tally.items())}
    oracle = {name: rows_of(root / output / name) for name in ORACLE
              if ORACLE_BASE[name] == ("DEEP", "q4")}
    if "DEEP" in arms and any(oracle.values()):
        summary["oracle"] = oracle_report(cases, arms["DEEP"],
                                          {k: v for k, v in oracle.items() if v})
    if retrieval == "r3":
        every = {c["caseId"]: c for c in every_case(root, retrieval, side)}
        gold_routed = rows_of(root / output / "DEEP_24KB")
        runs = {name: rows_of(root / output / name)
                for name in ("FULL_SYSTEM", "FULL_SYSTEM_V2", "FULL_HYBRID_ONLY", "FULL_TWO_TIER",
                             "FULL_V10_1")}
        meanings = {name: meaning_judgments(root / output / name) for name in runs}
        if runs["FULL_SYSTEM_V2"] and runs["FULL_V10_1"]:
            split = json.loads((root / DATASETS[retrieval][1]).read_text("utf-8"))
            summary["routerV101"] = router_arm_report(
                every, runs["FULL_SYSTEM_V2"], runs["FULL_V10_1"], set(split["devCaseIds"]),
                meanings["FULL_SYSTEM_V2"], meanings["FULL_V10_1"])
        if runs["FULL_SYSTEM_V2"] and runs["FULL_TWO_TIER"]:
            split = json.loads((root / DATASETS[retrieval][1]).read_text("utf-8"))
            summary["twoTier"] = two_tier_report(
                every, runs["FULL_SYSTEM_V2"], runs["FULL_TWO_TIER"], set(split["devCaseIds"]),
                meanings["FULL_SYSTEM_V2"], meanings["FULL_TWO_TIER"])
        if runs["FULL_SYSTEM_V2"] and runs["FULL_HYBRID_ONLY"]:
            summary["hybridOnly"] = hybrid_only_report(
                every, runs["FULL_SYSTEM_V2"], runs["FULL_HYBRID_ONLY"],
                meanings["FULL_SYSTEM_V2"], meanings["FULL_HYBRID_ONLY"])
        if runs["FULL_SYSTEM"]:
            summary["fullSystem"] = full_system_report(every, runs["FULL_SYSTEM"], gold_routed,
                                                       meanings["FULL_SYSTEM"])
        if runs["FULL_SYSTEM_V2"]:
            summary["fullSystemV2"] = full_system_report(every, runs["FULL_SYSTEM_V2"],
                                                         gold_routed, meanings["FULL_SYSTEM_V2"])
            if runs["FULL_SYSTEM"]:
                summary["fullSystemV2"]["vsFullSystem"] = full_system_pair(
                    every, runs["FULL_SYSTEM"], runs["FULL_SYSTEM_V2"],
                    meanings["FULL_SYSTEM"], meanings["FULL_SYSTEM_V2"])
    if retrieval == "r3":
        study = {name: rows_of(root / output / name) for name in O2_ARMS}
        if study["DEEP_24KB"] and any(study[n] for n in O2_ARMS[1:]):
            summary["oracleStudy"] = oracle_study(cases, {k: v for k, v in study.items() if v})
        if study["DEEP_24KB"] and study["DEEP_24KB_NO_GOLD"]:
            mismatch = summary["oracleStudy"]["replayMismatch"].get("DEEP_24KB_NO_GOLD", [])
            needed = necessity(cases, study["DEEP_24KB"], study["DEEP_24KB_NO_GOLD"], mismatch)
            summary["necessity"] = {k: v for k, v in needed.items() if k != "review"}
            (root / output / "no-gold-review.json").write_bytes((json.dumps(
                needed["review"], ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
            (root / output / "no-gold-review.md").write_bytes(
                review_markdown(needed).encode("utf-8"))
    out = root / output / f"report-{side}.json"
    out.write_bytes((json.dumps(summary, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
    return summary


def oracle_report(cases: Mapping[str, Mapping[str, Any]], deep: Mapping[str, Mapping[str, Any]],
                  oracle: Mapping[str, Mapping[str, Mapping[str, Any]]]) -> dict[str, Any]:
    """Strict accuracy of DEEP and each oracle arm on the cases every oracle arm answered,
    pairs with DEEP and with each other, and the cases each arm still fails."""
    common = sorted(set(deep).intersection(*(set(r) for r in oracle.values())))
    arms = {"DEEP": deep, **oracle}
    result: dict[str, Any] = {"cases": len(common), "strict": {}, "paired": {}, "failing": {},
                              "replayMismatch": sorted(
                                  c for rows in oracle.values() for c in common
                                  if not rows[c].get("oracleContext", {}).get(
                                      "matchesDeepContext", False))}
    for name, rows in arms.items():
        result["strict"][name] = {
            key: round(sum(_strict(rows[c]) for c in group) / len(group), 4)
            for key, group in _groups(common, cases).items()}
        result["failing"][name] = [c for c in common if not _strict(rows[c])]
    names = list(arms)
    for i, first in enumerate(names):
        for second in names[i + 1:]:
            wins = sum(_strict(arms[second][c]) > _strict(arms[first][c]) for c in common)
            losses = sum(_strict(arms[second][c]) < _strict(arms[first][c]) for c in common)
            result["paired"][f"{second} vs {first}"] = {
                "win": wins, "loss": losses, "signP": sign_test(wins, losses)}
    return result


def routed(row: Mapping[str, Any]) -> str | None:
    """The branch the system answered from: the router's first choice (an escalation is
    reported apart), GENERAL_LLM for a general answer, None for a clarification."""
    response = row.get("workflowResponse") or {}
    trace = response.get("trace") or {}
    if row.get("actualResponseType") == "GENERAL_ANSWER":
        return "GENERAL_LLM"
    initial = trace.get("initialRoute") or response.get("route")
    return str(initial) if initial else None


def full_system_report(cases: Mapping[str, Mapping[str, Any]],
                       rows: Mapping[str, Mapping[str, Any]],
                       gold_routed: Mapping[str, Mapping[str, Any]],
                       meanings: Mapping[str, Mapping[str, Any]] | None = None) -> dict[str, Any]:
    """T164-F: every case answered by the full system — answer metrics (Overall first) on the
    grounded cases, behaviour match on the others, by type and gold route; router accuracy
    against the gold route; and the grounded cases paired with the gold-routed DEEP_24KB."""
    ids = [c for c in cases if c in rows]
    groups: dict[str, list[str]] = defaultdict(list)
    for case_id in ids:
        reasoning = cases[case_id]["reasoning"]
        for key in ("ALL", reasoning["type"], str(reasoning.get("expectedRoute") or "NONE")):
            groups[key].append(case_id)
    confusion: dict[str, Counter[str]] = defaultdict(Counter)
    escalated = []
    for case_id in ids:
        gold = cases[case_id]["reasoning"].get("expectedRoute")
        confusion[str(gold or "NONE")][str(routed(rows[case_id]) or "CLARIFICATION")] += 1
        trace = (rows[case_id].get("workflowResponse") or {}).get("trace") or {}
        if trace.get("retrievalEscalationReason"):
            escalated.append(case_id)
    with_route = [c for c in ids if cases[c]["reasoning"].get("expectedRoute") in ROUTES]
    route_hits = sum(routed(rows[c]) == cases[c]["reasoning"]["expectedRoute"]
                     for c in with_route)
    paired_ids = sorted(c for c in with_route if c in gold_routed)
    scored = [c for c in ids if _expected(cases[c]) == SCORED_BEHAVIOUR]
    grounded = [c for c in ids if cases[c]["evidence"]]
    points, unjudged = behaviour_points(rows, scored, meanings or {})
    behaviour = sum(points.values())
    by_response_type = sum(bool(rows[c]["behaviorMatched"]) for c in scored)
    end_to_end = ((sum(_overall(rows[c]) for c in grounded) + behaviour)
                  / (len(grounded) + len(scored))) if grounded or scored else None
    return {
        # User 09/11: insufficient evidence by the overall meaning of the text; the response-type
        # match stays as the secondary number.
        "scoredBehaviour": {"cases": len(scored), "matched": behaviour,
                            "rate": round(behaviour / len(scored), 4) if scored else None,
                            "unjudged": unjudged,
                            "failed": sorted(c for c, point in points.items() if not point),
                            "byResponseType": {
                                "matched": by_response_type,
                                "rate": round(by_response_type / len(scored), 4) if scored
                                else None}},
        "endToEnd": {"cases": len(grounded) + len(scored),
                     "overallOrBehaviour": round(end_to_end, 4) if end_to_end is not None
                     else None},
        "cases": len(ids), "missing": sorted(set(cases) - set(rows)),
        "metrics": {key: _metrics([rows[c] for c in group])
                    for key, group in sorted(groups.items())},
        "router": {"groundedCases": len(with_route),
                   "branchAccuracy": round(route_hits / len(with_route), 4) if with_route
                   else None,
                   "confusion": {gold: dict(sorted(c.items()))
                                 for gold, c in sorted(confusion.items())},
                   "escalated": escalated},
        "vsGoldRouted": _paired(gold_routed, rows, paired_ids) if paired_ids else None,
        "providerErrors": sorted(c for c in ids
                                 if rows[c].get("actualResponseType") == "ERROR"),
    }


def _expected(case: Mapping[str, Any]) -> str:
    """The case type of a behaviour case (OUT_OF_SCOPE, CLARIFICATION, INSUFFICIENT_EVIDENCE)."""
    return str(case.get("caseType") or case["reasoning"].get("type"))


def behaviour_points(rows: Mapping[str, Mapping[str, Any]], scored: Sequence[str],
                     meanings: Mapping[str, Mapping[str, Any]]
                     ) -> tuple[dict[str, int], list[str]]:
    """The 0/1 of every scored behaviour case, and the cases without a valid judgment of their
    current text (they score 0 and are reported, never hidden)."""
    points: dict[str, int] = {}
    unjudged: list[str] = []
    for case_id in scored:
        saved = meanings.get(case_id)
        if saved is not None and judgment_is_current(saved, rows[case_id]):
            points[case_id] = int(saved["score"])
        else:
            points[case_id] = 0
            unjudged.append(case_id)
    return points, unjudged


def meaning_judgments(directory: Path) -> dict[str, dict[str, Any]]:
    """The latest saved judgment of each case of an arm."""
    sink = directory / MEANING_FILE
    if not sink.exists():
        return {}
    return {r["caseId"]: r for r in map(json.loads, sink.read_text("utf-8").splitlines()) if r}


def judge_meanings(root: Path, name: str, environment: Mapping[str, str], *, judge_cap: int,
                   retrieval: str = "r3") -> dict[str, Any]:
    """T164-F: judge the saved insufficient-evidence responses of an arm (0 Qwen); a case whose
    current text already has a valid judgment costs nothing."""
    directory = root / RETRIEVALS[retrieval][0] / name
    rows, saved = rows_of(directory), meaning_judgments(directory)
    provider = LedgerJudge(DeepSeekOpenAIChatClient(make_deepseek_judge_settings(environment)),
                           directory / "meaning-judge-calls.jsonl", judge_cap)
    judge = MeaningJudge(provider)
    written, stop = 0, None
    for case in every_case(root, retrieval):
        case_id = case["caseId"]
        if _expected(case) != SCORED_BEHAVIOUR or case_id not in rows:
            continue
        if judgment_is_current(saved.get(case_id), rows[case_id]):
            continue
        try:
            judgment = judge.evaluate(str(case["question"]), rows[case_id])
        except DiagnosticStop as exc:
            stop = str(exc)
            break
        append_receipt(directory / MEANING_FILE, {
            "caseId": case_id, "textSha256": text_sha256(rows[case_id]),
            "promptSha256": MEANING_PROMPT_SHA256, **judgment.model_dump(mode="json")})
        written += 1
    return {"arm": name, "written": written, "stopReason": stop, "judgeCalls": provider.calls}


def full_system_pair(cases: Mapping[str, Mapping[str, Any]],
                     before: Mapping[str, Mapping[str, Any]],
                     after: Mapping[str, Mapping[str, Any]],
                     meanings_before: Mapping[str, Mapping[str, Any]] | None = None,
                     meanings_after: Mapping[str, Mapping[str, Any]] | None = None
                     ) -> dict[str, Any]:
    """FULL_SYSTEM_V2 against FULL_SYSTEM: grounded cases paired on strict/Overall; scored
    behaviour cases as fixed/broken lists."""
    common = [c for c in cases if c in before and c in after]
    grounded = [c for c in common if cases[c]["evidence"]]
    scored = [c for c in common if _expected(cases[c]) == SCORED_BEHAVIOUR]
    was, _ = behaviour_points(before, scored, meanings_before or {})
    now, _ = behaviour_points(after, scored, meanings_after or {})
    return {"grounded": _paired(before, after, grounded),
            "behaviourFixed": [c for c in scored if now[c] and not was[c]],
            "behaviourBroken": [c for c in scored if was[c] and not now[c]]}


def hybrid_only_report(cases: Mapping[str, Mapping[str, Any]],
                       adaptive: Mapping[str, Mapping[str, Any]],
                       hybrid_only: Mapping[str, Mapping[str, Any]],
                       meanings_adaptive: Mapping[str, Mapping[str, Any]] | None = None,
                       meanings_hybrid: Mapping[str, Mapping[str, Any]] | None = None
                       ) -> dict[str, Any]:
    """T164-F F18: the full system against the same profile forced to Hybrid. Grounded cases are
    paired (a win is Adaptive's) on the whole set, by the branch the router chose (only the
    Hierarchical group can differ), by gold route and by reasoning type."""
    common = [c for c in cases if c in adaptive and c in hybrid_only]
    grounded = [c for c in common if cases[c]["evidence"]]
    scored = [c for c in common if _expected(cases[c]) == SCORED_BEHAVIOUR]
    groups: dict[str, list[str]] = defaultdict(list)
    for case_id in grounded:
        reasoning = cases[case_id]["reasoning"]
        for key in ("ALL", f"ROUTER:{routed(adaptive[case_id])}",
                    f"GOLD:{reasoning.get('expectedRoute')}", str(reasoning["type"])):
            groups[key].append(case_id)
    points_adaptive, unjudged_adaptive = behaviour_points(adaptive, scored, meanings_adaptive or {})
    points_hybrid, unjudged_hybrid = behaviour_points(hybrid_only, scored, meanings_hybrid or {})

    def end_to_end(rows: Mapping[str, Mapping[str, Any]],
                   points: Mapping[str, int]) -> float | None:
        total = len(grounded) + len(scored)
        if not total:
            return None
        return round((sum(_overall(rows[c]) for c in grounded) + sum(points.values())) / total, 4)

    return {
        "cases": len(common), "missing": sorted(set(cases) - set(hybrid_only)),
        "groups": {key: {"adaptive": _metrics([adaptive[c] for c in ids]),
                         "hybridOnly": _metrics([hybrid_only[c] for c in ids]),
                         "paired": _paired(hybrid_only, adaptive, ids)}
                   for key, ids in sorted(groups.items())},
        "scoredBehaviour": {"cases": len(scored),
                            "adaptive": sum(points_adaptive.values()),
                            "hybridOnly": sum(points_hybrid.values()),
                            "unjudged": {"adaptive": unjudged_adaptive,
                                         "hybridOnly": unjudged_hybrid}},
        "endToEnd": {"cases": len(grounded) + len(scored),
                     "adaptive": end_to_end(adaptive, points_adaptive),
                     "hybridOnly": end_to_end(hybrid_only, points_hybrid)},
        "providerErrors": sorted(c for c in common
                                 if hybrid_only[c].get("actualResponseType") == "ERROR"),
    }


def hybrid_only_digest(study: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """The console view of ``hybrid_only_report``: every group without its case lists."""
    if not study:
        return None
    return {"cases": study["cases"], "missing": len(study["missing"]),
            "groups": {key: {"n": group["adaptive"]["n"],
                             "adaptive": group["adaptive"]["overall"],
                             "hybridOnly": group["hybridOnly"]["overall"],
                             "strict": group["paired"]["strict"],
                             "identicalAnswers": group["paired"]["identicalAnswers"]}
                       for key, group in study["groups"].items()},
            "scoredBehaviour": study["scoredBehaviour"], "endToEnd": study["endToEnd"],
            "providerErrors": study["providerErrors"]}


def router_arm_digest(study: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """The console view of ``router_arm_report``, without its case lists."""
    if not study:
        return None
    return {**{key: study[key] for key in ("cases", "router", "byGoldType", "toHierarchical",
                                           "fallbacks", "metrics", "scoredBehaviour", "endToEnd",
                                           "cost", "providerErrors")},
            "wrongMoves": len(study["wrongMoves"]), "missed": len(study["missed"]),
            "paired": {k: study["paired"][k] for k in ("strict", "overall", "identicalAnswers")}}


def router_arm_report(cases: Mapping[str, Mapping[str, Any]],
                      baseline: Mapping[str, Mapping[str, Any]],
                      arm: Mapping[str, Mapping[str, Any]], dev_ids: Collection[str],
                      meanings_baseline: Mapping[str, Mapping[str, Any]] | None = None,
                      meanings_arm: Mapping[str, Mapping[str, Any]] | None = None
                      ) -> dict[str, Any]:
    """ADR-0120: an arm with another router against FULL_SYSTEM_V2 (router V7): the router's own
    branch before any escalation, whole and per split side; the answers paired; the cost."""
    common = [c for c in cases if c in baseline and c in arm]
    grounded = [c for c in common if cases[c]["evidence"]]
    routable = [c for c in grounded if cases[c]["reasoning"].get("expectedRoute") in ROUTES]

    def expected(case_id: str) -> str:
        return str(cases[case_id]["reasoning"]["expectedRoute"])

    def accuracy(rows: Mapping[str, Mapping[str, Any]], ids: Sequence[str]) -> dict[str, Any]:
        hits = sum(routed(rows[c]) == expected(c) for c in ids)
        return {"correct": hits, "cases": len(ids),
                "rate": round(hits / len(ids), 4) if ids else None}

    sides = {"ALL": routable, "DEV": [c for c in routable if c in dev_ids],
             "HELDOUT": [c for c in routable if c not in dev_ids]}
    by_type: dict[str, list[str]] = defaultdict(list)
    for case_id in routable:
        by_type[str(cases[case_id]["reasoning"]["type"])].append(case_id)
    fallbacks: Counter[str] = Counter()
    for case_id in common:
        trace = (arm[case_id].get("workflowResponse") or {}).get("trace") or {}
        cause = (trace.get("routeDecision") or {}).get("fallbackCause")
        if cause:
            fallbacks[str(cause)] += 1
    scored = [c for c in common if _expected(cases[c]) == SCORED_BEHAVIOUR]
    points, unjudged = behaviour_points(arm, scored, meanings_arm or {})
    before, _ = behaviour_points(baseline, scored, meanings_baseline or {})
    total = len(grounded) + len(scored)

    def cost(rows: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
        calls = [sum(1 for _ in (rows[c].get("workflowResponse") or {}).get("trace", {}).get(
            "providerCalls") or ()) for c in grounded]
        seconds = [(rows[c].get("latencyMs") or 0) / 1000 for c in grounded]
        return {"answerProviderCallsPerCase": round(sum(calls) / len(calls), 2) if calls else None,
                "latencySecondsMean": round(sum(seconds) / len(seconds), 1) if seconds else None,
                "latencySecondsMax": round(max(seconds), 1) if seconds else None}

    return {
        "cases": len(common), "missing": sorted(set(cases) - set(arm)),
        "router": {side: {"v7": accuracy(baseline, ids), "arm": accuracy(arm, ids)}
                   for side, ids in sides.items()},
        "byGoldType": {kind: {"v7": accuracy(baseline, ids)["correct"],
                              "arm": accuracy(arm, ids)["correct"], "cases": len(ids)}
                       for kind, ids in sorted(by_type.items())},
        "toHierarchical": sum(routed(arm[c]) == "HIERARCHICAL_RAG" for c in routable),
        "wrongMoves": sorted(c for c in routable if routed(arm[c]) == "HIERARCHICAL_RAG"
                             and expected(c) == "HYBRID_RAG"),
        "missed": sorted(c for c in routable if routed(arm[c]) != "HIERARCHICAL_RAG"
                         and expected(c) == "HIERARCHICAL_RAG"),
        "sentGeneral": sorted(c for c in routable if routed(arm[c]) == "GENERAL_LLM"),
        "fallbacks": dict(fallbacks),
        "metrics": {"v2": _metrics([baseline[c] for c in grounded]),
                    "arm": _metrics([arm[c] for c in grounded])},
        "paired": _paired(baseline, arm, grounded),
        "scoredBehaviour": {"cases": len(scored), "matched": sum(points.values()),
                            "matchedV2": sum(before.values()), "unjudged": unjudged,
                            "failed": sorted(c for c, p in points.items() if not p)},
        "endToEnd": round((sum(_overall(arm[c]) for c in grounded) + sum(points.values()))
                          / total, 4) if total else None,
        "cost": {"v2": cost(baseline), "arm": cost(arm)},
        "providerErrors": sorted(c for c in common
                                 if arm[c].get("actualResponseType") == "ERROR"),
    }


def two_tier_digest(study: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """The console view of ``two_tier_report``."""
    if not study:
        return None
    return {key: study[key] for key in ("cases", "router", "metrics", "scoredBehaviour",
                                        "endToEnd", "movedCases", "providerErrors")} | {
        "moved": {k: study["moved"][k] for k in ("count", "grounded", "wrong")},
        "paired": {k: study["paired"][k] for k in ("strict", "overall", "identicalAnswers")},
    }


def final_branch(row: Mapping[str, Any]) -> str | None:
    """The branch whose answer the user received: the second tier's when it moved the question."""
    response = row.get("workflowResponse") or {}
    if row.get("actualResponseType") == "ANSWER" and response.get("route"):
        return str(response["route"])
    return routed(row)


def two_tier_report(cases: Mapping[str, Mapping[str, Any]],
                    adaptive: Mapping[str, Mapping[str, Any]],
                    tier: Mapping[str, Mapping[str, Any]], dev_ids: Collection[str],
                    meanings_adaptive: Mapping[str, Mapping[str, Any]] | None = None,
                    meanings_tier: Mapping[str, Mapping[str, Any]] | None = None
                    ) -> dict[str, Any]:
    """F21.3: branch accuracy of router V7 alone and of the two tiers, whole and per split side;
    what the second tier moved; the answers paired with FULL_SYSTEM_V2 and the cost of both."""
    common = [c for c in cases if c in adaptive and c in tier]
    grounded = [c for c in common if cases[c]["evidence"]]
    routable = [c for c in grounded if cases[c]["reasoning"].get("expectedRoute") in ROUTES]

    def accuracy(branch: Callable[[Mapping[str, Any]], str | None],
                 ids: Sequence[str]) -> dict[str, Any]:
        hits = sum(branch(tier[c]) == cases[c]["reasoning"]["expectedRoute"] for c in ids)
        return {"correct": hits, "cases": len(ids),
                "rate": round(hits / len(ids), 4) if ids else None}

    sides = {"ALL": routable, "DEV": [c for c in routable if c in dev_ids],
             "HELDOUT": [c for c in routable if c not in dev_ids]}
    reasons: dict[str, list[str]] = defaultdict(list)
    for case_id in common:
        trace = (tier[case_id].get("workflowResponse") or {}).get("trace") or {}
        if trace.get("retrievalEscalationReason"):
            reasons[str(trace["retrievalEscalationReason"])].append(case_id)
    moved = reasons.get(ESCALATED, [])
    wrong = [c for c in moved if c in routable
             and cases[c]["reasoning"]["expectedRoute"] == "HYBRID_RAG"]
    scored = [c for c in common if _expected(cases[c]) == SCORED_BEHAVIOUR]
    points, unjudged = behaviour_points(tier, scored, meanings_tier or {})
    before, _ = behaviour_points(adaptive, scored, meanings_adaptive or {})
    total = len(grounded) + len(scored)

    def cost(rows: Mapping[str, Mapping[str, Any]], ids: Sequence[str]) -> dict[str, Any]:
        return {"answerStepQwenPerCase": round(sum(rows[c]["qwenCalls"] for c in ids) / len(ids), 2)
                if ids else None,
                "latencySecondsMean": round(sum(rows[c].get("latencyMs") or 0 for c in ids)
                                            / len(ids) / 1000, 1) if ids else None}

    return {
        "cases": len(common), "missing": sorted(set(cases) - set(tier)),
        "router": {side: {"v7": accuracy(routed, ids), "twoTier": accuracy(final_branch, ids)}
                   for side, ids in sides.items()},
        "moved": {"count": len(moved), "wrong": sorted(wrong),
                  "grounded": sum(c in routable for c in moved), "reasons": dict(reasons)},
        "metrics": {"v2": _metrics([adaptive[c] for c in grounded]),
                    "twoTier": _metrics([tier[c] for c in grounded])},
        "paired": _paired(adaptive, tier, grounded),
        "scoredBehaviour": {"cases": len(scored), "matched": sum(points.values()),
                            "matchedV2": sum(before.values()), "unjudged": unjudged,
                            "failed": sorted(c for c, p in points.items() if not p)},
        "endToEnd": round((sum(_overall(tier[c]) for c in grounded) + sum(points.values()))
                          / total, 4) if total else None,
        "movedCases": cost(tier, moved),
        "providerErrors": sorted(c for c in common
                                 if tier[c].get("actualResponseType") == "ERROR"),
    }


def _answer_key(row: Mapping[str, Any]) -> tuple[str, tuple[str, ...]]:
    response = row.get("workflowResponse") or {}
    return (str(response.get("answer") or ""),
            tuple(str(c.get("nodeId")) for c in response.get("citations") or ()))


def _paired(first: Mapping[str, Mapping[str, Any]], second: Mapping[str, Mapping[str, Any]],
            ids: Sequence[str]) -> dict[str, Any]:
    """``second`` against ``first`` per case: strict and Overall wins/losses with the sign
    test, the Overall difference, and pairs whose answer is identical yet judged otherwise."""
    up = [c for c in ids if _strict(second[c]) > _strict(first[c])]
    down = [c for c in ids if _strict(second[c]) < _strict(first[c])]
    o_up = sum(_overall(second[c]) > _overall(first[c]) for c in ids)
    o_down = sum(_overall(second[c]) < _overall(first[c]) for c in ids)
    same = [c for c in ids if _answer_key(second[c]) == _answer_key(first[c])]
    return {"cases": len(ids),
            "strict": {"win": len(up), "loss": len(down), "signP": sign_test(len(up), len(down))},
            "overall": {"win": o_up, "loss": o_down, "signP": sign_test(o_up, o_down),
                        "delta": round(sum(_overall(second[c]) - _overall(first[c])
                                           for c in ids) / len(ids), 4) if ids else None},
            "strictUp": up, "strictDown": down, "identicalAnswers": len(same),
            "identicalAnswerJudgedOtherwise": [c for c in same
                                               if _overall(second[c]) != _overall(first[c])]}


def oracle_study(cases: Mapping[str, Mapping[str, Any]],
                 arms: Mapping[str, Mapping[str, Mapping[str, Any]]]) -> dict[str, Any]:
    """T164-R-O2: DEEP_24KB (A0), its shuffled tail (A0′, the noise floor) and its gold-only
    context (A1) on the cases every present arm answered; groups ALL, branch, R/L type and
    whether the base context covered every gold node (GOLD_COMPLETE / GOLD_PARTIAL)."""
    base = arms["DEEP_24KB"]
    common = sorted(set(cases).intersection(*(set(r) for r in arms.values())))
    complete: dict[str, bool] = {}
    for case_id in common:
        found, total = gold_shown(cases[case_id], base[case_id])
        complete[case_id] = found == total
    groups: dict[str, list[str]] = defaultdict(list)
    for case_id in common:
        reasoning = cases[case_id]["reasoning"]
        for key in ("ALL", reasoning["expectedRoute"], reasoning["type"],
                    "GOLD_COMPLETE" if complete[case_id] else "GOLD_PARTIAL"):
            groups[key].append(case_id)
    result: dict[str, Any] = {
        "cases": len(common),
        "notAnswered": {name: sorted(set(cases) & set(base) - set(rows))
                        for name, rows in arms.items() if name != "DEEP_24KB"},
        "metrics": {name: {key: _metrics([rows[c] for c in ids])
                           for key, ids in sorted(groups.items())}
                    for name, rows in arms.items()},
        "paired": {}}
    names = list(arms)
    for i, first in enumerate(names):
        for second in names[i + 1:]:
            result["paired"][f"{second} vs {first}"] = {
                key: _paired(arms[first], arms[second], ids)
                for key, ids in sorted(groups.items())}
    # A pair is only meaningful when the arm re-presented the base context: an oracle hook
    # records it; a shuffled context must hold the same units with the same first five.
    result["replayMismatch"] = {
        name: sorted(c for c in common if c in rows and (
            not _same_units(rows[c], base[c]) if name in SHUFFLED
            else not rows[c].get("oracleContext", {}).get("matchesDeepContext", False)))
        for name, rows in arms.items() if name != "DEEP_24KB"}
    return result


# T164-R-O3 outcome of a case the base answered correctly, once the gold units are removed.
NECESSITY_OUTCOMES = ("PROVIDER_ERROR", "NO_ANSWER", "CONCLUSION_WRONG", "REASONING_WRONG",
                      "CONCLUSION_ONLY", "ALL_CORRECT")


def necessity_outcome(row: Mapping[str, Any]) -> str:
    """ALL_CORRECT is the user's flag for a gold review (06/11); a right conclusion with a
    failed citation (CONCLUSION_ONLY) is reported apart, not flagged."""
    if row.get("actualResponseType") == "ERROR":
        return "PROVIDER_ERROR"
    score = row.get("judgeScore") or {}
    if row.get("actualResponseType") != "ANSWER" or score.get("status") != "SCORED":
        return "NO_ANSWER"
    if _strict(row):
        return "ALL_CORRECT"
    if score.get("conclusionScore") != 1:
        return "CONCLUSION_WRONG"
    return "CONCLUSION_ONLY" if score.get("citationScore") != 1 else "REASONING_WRONG"


def _cited_relation(node: str, gold: set[str]) -> str:
    """Where a cited unit sits relative to the gold: the same Article, another Article of a
    gold document, or another document (another regulation period)."""
    def article(node_id: str) -> str:
        parts = node_id.split(":")
        index = next((i for i, p in enumerate(parts) if p.startswith("article_")), None)
        return ":".join(parts[:index + 1]) if index is not None else node_id

    def document(node_id: str) -> str:
        parts = node_id.split(":")
        return parts[1] if len(parts) > 1 else node_id

    if article(node) in {article(g) for g in gold}:
        return "SAME_ARTICLE"
    return "SAME_DOCUMENT" if document(node) in {document(g) for g in gold} else "OTHER_DOCUMENT"


def necessity(cases: Mapping[str, Mapping[str, Any]], base: Mapping[str, Mapping[str, Any]],
              no_gold: Mapping[str, Mapping[str, Any]], exclude: Iterable[str] = ()
              ) -> dict[str, Any]:
    """T164-R-O3: outcomes without the gold on the cases the base answered strictly right,
    by branch and type, plus the review packet of every ALL_CORRECT case."""
    skip = set(exclude)
    ids = sorted(c for c in set(cases) & set(base) & set(no_gold)
                 if c not in skip and _strict(base[c]))
    outcome = {c: necessity_outcome(no_gold[c]) for c in ids}
    groups: dict[str, list[str]] = defaultdict(list)
    for case_id in ids:
        reasoning = cases[case_id]["reasoning"]
        for key in ("ALL", reasoning["expectedRoute"], reasoning["type"]):
            groups[key].append(case_id)
    review = []
    for case_id in ids:
        if outcome[case_id] != "ALL_CORRECT":
            continue
        case, row = cases[case_id], no_gold[case_id]
        gold = {e["nodeId"] for e in case["evidence"]}
        texts = {item["nodeId"]: item.get("text", "") for item in row.get("finalContext") or ()}
        score = row.get("judgeScore") or {}
        review.append({
            "caseId": case_id, "type": case["reasoning"]["type"],
            "route": case["reasoning"]["expectedRoute"], "question": case["question"],
            "referenceAnswer": case.get("referenceAnswer"),
            "gold": [{"nodeId": e["nodeId"], "legalLocation": e.get("legalLocation"),
                      "quote": e.get("quote")} for e in case["evidence"]],
            "answer": (row.get("workflowResponse") or {}).get("answer"),
            "cited": [{"nodeId": c.get("nodeId"),
                       "relation": _cited_relation(str(c.get("nodeId")), gold),
                       "text": texts.get(str(c.get("nodeId")), "")}
                      for c in (row.get("workflowResponse") or {}).get("citations") or ()],
            "judge": {k: score.get(k) for k in ("citationReason", "reasoningReason",
                                                 "conclusionReason")}})
    return {"cases": len(ids), "excluded": sorted(skip & set(no_gold)),
            "outcomes": {key: {o: sum(outcome[c] == o for c in group)
                               for o in NECESSITY_OUTCOMES}
                         for key, group in sorted(groups.items())},
            "byCase": outcome, "review": review}


def review_markdown(study: Mapping[str, Any]) -> str:
    """The ALL_CORRECT cases as a Vietnamese review sheet for the user."""
    lines = ["# T164-R-O3: câu vẫn đúng cả 3 tiêu chí khi đã bỏ gold — cần rà data", "",
             f"Câu A0 đúng được xét: {study['cases']}; cờ rà: {len(study['review'])}.", ""]
    for item in study["review"]:
        lines += [f"## {item['caseId']} ({item['type']}, {item['route']})", "",
                  f"**Câu hỏi:** {item['question']}", "",
                  f"**Đáp án tham chiếu:** {item['referenceAnswer']}", "", "**Gold (đã bỏ):**", ""]
        lines += [f"- {g['legalLocation']} `{g['nodeId']}`: {g['quote']}" for g in item["gold"]]
        lines += ["", f"**Trả lời khi không có gold:** {item['answer']}", "",
                  "**Unit được trích:**", ""]
        lines += [f"- [{c['relation']}] `{c['nodeId']}`: {c['text'][:600]}" for c in item["cited"]]
        lines += ["", "**Lý do judge:**", ""]
        lines += [f"- {k}: {v}" for k, v in item["judge"].items()]
        lines += ["", "**Kết luận rà (user điền):** căn cứ thay thế / judge dễ dãi / "
                  "câu đoán được / khác", ""]
    return "\n".join(lines) + "\n"


def full_system_digest(full: Mapping[str, Any] | None) -> dict[str, Any] | None:
    if not full:
        return None
    pick = ("n", "overall", "strict", "behaviorMatched", "providerErrors", "qwenCalls")
    return {"cases": full["cases"],
            **{key: {k: full["metrics"][key][k] for k in pick}
               for key in ("ALL", "HYBRID_RAG", "HIERARCHICAL_RAG", "NONE")
               if key in full["metrics"]},
            "routerBranchAccuracy": full["router"]["branchAccuracy"],
            "scoredBehaviour": full.get("scoredBehaviour"), "endToEnd": full.get("endToEnd"),
            "vsGoldRouted": {k: full["vsGoldRouted"][k] for k in ("strict", "overall")}
            if full["vsGoldRouted"] else None}


def oracle_study_digest(study: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """The console view of ``oracle_study``: ALL metrics and ALL pairs without case lists."""
    if not study:
        return None
    return {"cases": study["cases"],
            "ALL": {name: {k: groups["ALL"][k] for k in ("overall", "strict")}
                    for name, groups in study["metrics"].items()},
            "paired": {pair: {k: groups["ALL"][k] for k in ("strict", "overall")}
                       for pair, groups in study["paired"].items()},
            "replayMismatch": study["replayMismatch"]}


def _same_units(row: Mapping[str, Any], base: Mapping[str, Any]) -> bool:
    ids = [item["nodeId"] for item in row.get("finalContext") or ()]
    base_ids = [item["nodeId"] for item in base.get("finalContext") or ()]
    return sorted(ids) == sorted(base_ids) and ids[:KEEP] == base_ids[:KEEP]


def _groups(common: Sequence[str],
            cases: Mapping[str, Mapping[str, Any]]) -> dict[str, list[str]]:
    groups: dict[str, list[str]] = defaultdict(list)
    for case_id in common:
        for key in ("ALL", cases[case_id]["reasoning"]["type"]):
            groups[key].append(case_id)
    return dict(sorted(groups.items()))


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m edu_law_eval.t164_q4_answers")
    parser.add_argument("mode", choices=("run", "report", "meaning-judge"))
    parser.add_argument("--arm", choices=list(ARMS))
    parser.add_argument("--side", choices=("dev", "heldout", "all"), default="dev")
    parser.add_argument("--qwen-cap", type=int, default=600)
    parser.add_argument("--judge-cap", type=int, default=200)
    parser.add_argument("--retrieval", choices=sorted(RETRIEVALS), default="q4",
                        help="q4: the frozen Q4 contexts; final: the chosen T164 retrieval; "
                             "r2: the T164-R configuration of 28/10; r3: the promoted one "
                             "(31/10), both on benchmark v2.3")
    parser.add_argument("--gold-route", choices=sorted(ROUTES), default=None,
                        help="Answer only the cases of this gold branch")
    parser.add_argument("--confirm-live-api", action="store_true")
    args = parser.parse_args(argv)
    root = Path.cwd().resolve()
    if args.mode == "report":
        summary = report(root, args.side, args.retrieval)
        print(json.dumps({"cases": summary["cases"],
                          "ALL": {k: v["ALL"] for k, v in summary["arms"].items()},
                          "paired": {k: v.get("ALL") for k, v in
                                     summary["pairedWithDeep"].items()},
                          "oracle": summary.get("oracle", {}).get("strict"),
                          "oracleStudy": oracle_study_digest(summary.get("oracleStudy")),
                          "necessity": summary.get("necessity", {}).get("outcomes", {}).get("ALL"),
                          "fullSystem": full_system_digest(summary.get("fullSystem")),
                          "fullSystemV2": full_system_digest(summary.get("fullSystemV2")),
                          "hybridOnly": hybrid_only_digest(summary.get("hybridOnly")),
                          "twoTier": two_tier_digest(summary.get("twoTier")),
                          "routerV101": router_arm_digest(summary.get("routerV101"))},
                         ensure_ascii=False, indent=1))
        return 0
    if not args.confirm_live_api or args.arm is None:
        raise SystemExit("Q4 runs require --arm and --confirm-live-api")
    from dotenv import load_dotenv

    load_dotenv(root / ".env", override=False)  # credentials are never logged
    environment = dict(os.environ)
    if args.mode == "meaning-judge":
        print(json.dumps(judge_meanings(root, args.arm, environment, judge_cap=args.judge_cap,
                                        retrieval=args.retrieval)))
        return 0
    preflight({**environment, **RETRIEVALS[args.retrieval][1]})
    receipt = run_arm(root, args.arm, args.side, environment, qwen_cap=args.qwen_cap,
                      judge_cap=args.judge_cap, retrieval=args.retrieval,
                      gold_route=args.gold_route)
    print(json.dumps({k: receipt[k] for k in ("arm", "side", "written", "stopReason",
                                              "qwenCalls", "judgeCalls")}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
