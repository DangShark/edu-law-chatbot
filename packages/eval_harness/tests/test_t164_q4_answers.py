"""T164 Q4: answer-step arms and their paired report helpers (0 LLM)."""

from __future__ import annotations

from pathlib import Path

from edu_law_eval.t164_q4_answers import ARMS, JOURNALS, population, sign_test

ROOT = Path(__file__).resolve().parents[3]


def test_population_is_every_gold_routed_case_with_evidence() -> None:
    dev = population(ROOT, "dev")
    every = population(ROOT, "all")
    assert dev and len(every) == 245  # 137 Hierarchical + 108 Hybrid gold in v2.2
    assert {c["reasoning"]["expectedRoute"] for c in every} == {"HYBRID_RAG", "HIERARCHICAL_RAG"}
    assert len(dev) + len(population(ROOT, "heldout")) == len(every)


def test_arms_differ_only_at_the_answer_step_and_never_replay_answers() -> None:
    assert set(ARMS) == {"FAST", "DEEP", "DEEP_PS", "DEEP_ICL", "DEEP_PS_ICL", "DEEP_NOMAP",
                         "DEEP_RELMAP", "DEEP_SWAP", "ORACLE_GOLD_ONLY", "ORACLE_GOLD_FIRST"}
    assert ARMS["DEEP_NOMAP"][1]["ADAPTIVE_BOOKRAG_ANSWER_PROFILE"] == "LEGACY"
    assert ARMS["DEEP_RELMAP"][1]["ADAPTIVE_RELATION_MAP"] == "ALL_V1"
    assert all("q4" not in pattern for pattern in JOURNALS)


def test_sign_test_is_two_sided_on_discordant_pairs() -> None:
    assert sign_test(0, 0) == 1.0
    assert sign_test(5, 5) == 1.0
    assert sign_test(10, 0) == 0.002


def test_control_arms_lock_icl_off_and_a_changed_example_text_refuses_resume(tmp_path) -> None:  # type: ignore[no-untyped-def]
    import json

    import pytest
    from edu_law_eval import t164_q4_answers as q4

    assert all(env.get("ADAPTIVE_ICL_GATE") == "OFF"
               for name, (_, env) in q4.ARMS.items() if "ICL" not in name)
    assert q4.freeze("DEEP")["iclSha256"] is None and q4.freeze("DEEP_ICL")["iclSha256"]
    q4.check_freeze(tmp_path, "DEEP_ICL")
    q4.check_freeze(tmp_path, "DEEP_ICL")  # same definition: resume allowed
    frozen = json.loads((tmp_path / "freeze.json").read_text("utf-8"))
    (tmp_path / "freeze.json").write_text(json.dumps({**frozen, "iclSha256": "0" * 64}), "utf-8")
    with pytest.raises(SystemExit, match="changed"):
        q4.check_freeze(tmp_path, "DEEP_ICL")


def test_final_retrieval_has_its_own_folder_and_freeze_and_q4_freezes_are_unchanged() -> None:
    from edu_law_eval import t164_q4_answers as q4

    assert "retrieval" not in q4.freeze("DEEP")  # the Q4 dev freezes still match on resume
    final = q4.freeze("DEEP", "final")
    assert final["retrieval"] == "final"
    assert final["hierarchical"]["ADAPTIVE_CONCEPT_EQUIVALENCE"].endswith("v3-20261027")
    assert final["hierarchical"]["ADAPTIVE_GRAPH_WALK"] == "ANCHORS_COMPACT_V2"
    assert q4.RETRIEVALS["final"][0] != q4.OUTPUT
    assert all("q4" not in pattern for pattern in q4.FINAL_JOURNALS)


def test_the_swapped_arm_answers_on_the_other_branch_and_freezes_it() -> None:
    from edu_law_eval import t164_q4_answers as q4
    from edu_law_rag.workflow.contracts import Route

    assert q4.route_for("DEEP_SWAP", "HYBRID_RAG") is Route.HIERARCHICAL_RAG
    assert q4.route_for("DEEP_SWAP", "HIERARCHICAL_RAG") is Route.HYBRID_RAG
    assert q4.route_for("DEEP", "HYBRID_RAG") is Route.HYBRID_RAG
    assert q4.freeze("DEEP_SWAP")["route"] == "SWAPPED" and "route" not in q4.freeze("DEEP")
    assert all("q4" not in pattern for pattern in q4.SWAP_JOURNALS)


def test_oracle_arms_are_deep_with_a_frozen_presentation_and_pair_only_on_their_cases() -> None:
    from edu_law_eval import t164_q4_answers as q4

    assert q4.ARMS["ORACLE_GOLD_ONLY"] == q4.ARMS["DEEP"] == q4.ARMS["ORACLE_GOLD_FIRST"]
    assert q4.freeze("ORACLE_GOLD_FIRST")["oracleContext"] == "GOLD_FIRST"
    assert "oracleContext" not in q4.freeze("DEEP")
    cases = {c: {"reasoning": {"type": t}} for c, t in (("a", "R1"), ("b", "R3"), ("c", "R3"))}
    ok, bad = {"judgeScore": {"status": "SCORED", "citationScore": 1, "reasoningScore": 1,
                              "conclusionScore": 1}}, {"judgeScore": {"status": "SCORED"}}
    matched = {"oracleContext": {"matchesDeepContext": True}}
    deep = {"a": ok, "b": bad, "c": bad}
    only = {"a": {**ok, **matched}, "b": {**ok, **matched}}  # c not answered yet
    result = q4.oracle_report(cases, deep, {"ORACLE_GOLD_ONLY": only})
    assert result["cases"] == 2 and result["replayMismatch"] == []
    assert result["strict"]["DEEP"] == {"ALL": 0.5, "R1": 1.0, "R3": 0.0}
    assert result["paired"]["ORACLE_GOLD_ONLY vs DEEP"] == {"win": 1, "loss": 0, "signP": 1.0}
    assert result["failing"] == {"DEEP": ["b"], "ORACLE_GOLD_ONLY": []}


def test_the_promoted_r2_retrieval_reads_v2_3_and_answers_one_gold_branch() -> None:
    from edu_law_eval import t164_q4_answers as q4

    r2 = q4.freeze("DEEP", "r2")["hierarchical"]
    assert r2["ADAPTIVE_RULE_GRAPH_BUNDLE"].endswith("legal-rule-graph-v1-curated-r2-20261028")
    assert r2["ADAPTIVE_GRAPH_V3_RELEASE"].endswith("legal-rule-graph-v3-curated-r2-20261028")
    assert r2["ADAPTIVE_EVIDENCE_SET"] == "QWEN_V2"
    assert q4.RETRIEVALS["r2"][0] not in {q4.OUTPUT, q4.RETRIEVALS["final"][0]}
    hierarchical = q4.population(ROOT, "all", "r2", "HIERARCHICAL_RAG")
    assert len(hierarchical) == 137
    assert {c["reasoning"]["expectedRoute"] for c in hierarchical} == {"HIERARCHICAL_RAG"}
    assert len(q4.population(ROOT, "all", "r2")) == 245
    assert "DATASET" not in q4.freeze("DEEP", "final")  # the earlier freezes are unchanged
