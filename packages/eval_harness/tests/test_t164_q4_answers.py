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
                         "DEEP_RELMAP", "DEEP_SWAP", "ORACLE_GOLD_ONLY", "ORACLE_GOLD_FIRST",
                         "DEEP_COVERAGE", "DEEP_SHUFFLE", "DEEP_24KB", "DEEP_18KB",
                         "DEEP_24KB_4B", "DEEP_24KB_SC3", "DEEP_24KB_GOLD_ONLY",
                         "DEEP_24KB_SHUFFLE", "DEEP_24KB_NO_GOLD", "FULL_SYSTEM",
                         "FULL_SYSTEM_V2", "FULL_HYBRID_ONLY", "FULL_TWO_TIER", "FULL_V10_1"}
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


def test_the_coverage_arm_is_deep_with_both_checks_and_replays_deep_answers() -> None:
    from edu_law_eval import t164_q4_answers as q4

    mode, env = q4.ARMS["DEEP_COVERAGE"]
    assert mode is q4.ARMS["DEEP"][0] and env["ADAPTIVE_ICL_GATE"] == "OFF"
    assert env["ADAPTIVE_QUESTION_PARTS"] == "COORDINATED_V1"
    assert env["ADAPTIVE_SCAN_COVERAGE"] == "TREE_V1"
    assert q4.freeze("DEEP_COVERAGE", "r2")["answerBase"] == "DEEP"
    assert "answerBase" not in q4.freeze("DEEP", "r2")


def test_the_shuffle_arm_is_deep_with_a_frozen_shuffled_tail() -> None:
    from edu_law_eval import t164_q4_answers as q4

    assert q4.ARMS["DEEP_SHUFFLE"] == q4.ARMS["DEEP"]
    assert q4.freeze("DEEP_SHUFFLE", "r2")["presentation"] == "SHUFFLED_TAIL"
    assert "presentation" not in q4.freeze("DEEP", "r2")
    assert "DEEP_SHUFFLE" not in q4.ANSWER_BASE  # its prompts all change: nothing to replay


def test_the_budget_arms_cut_only_the_answer_context_and_drop_the_graph_block() -> None:
    from edu_law_eval import t164_q4_answers as q4

    for kb in (24, 18):
        mode, env = q4.ARMS[f"DEEP_{kb}KB"]
        assert mode is q4.ARMS["DEEP"][0]
        assert env["ADAPTIVE_ANSWER_CONTEXT_BYTES"] == str(kb * 1000)
        assert env["ADAPTIVE_BOOKRAG_ANSWER_PROFILE"] == "LEGACY"
        assert env["ADAPTIVE_RELATION_MAP"] == "OFF"
        assert not any(key.startswith(("ADAPTIVE_GRAPH_WALK", "ADAPTIVE_EVIDENCE_SET"))
                       for key in env)  # retrieval stays the promoted r2 configuration


def test_the_compact_prompt_arm_is_the_chosen_24kb_answer_step_plus_the_prompt() -> None:
    from edu_law_eval import t164_q4_answers as q4

    env = q4.ARMS["DEEP_24KB_4B"][1]
    base = {k: v for k, v in env.items() if k != "ADAPTIVE_ANSWER_PROMPT"}
    assert base == q4.ARMS["DEEP_24KB"][1]
    assert env["ADAPTIVE_ANSWER_PROMPT"] == "COMPACT_4B_V1"


def test_the_promoted_r3_retrieval_swaps_only_the_five_data_releases() -> None:
    from edu_law_eval import t164_q4_answers as q4

    r2, r3 = q4.R2_HIERARCHICAL, q4.R3_HIERARCHICAL
    changed = {k for k in r3 if r3[k] != r2.get(k)}
    assert changed == {"ADAPTIVE_RULE_GRAPH_BUNDLE", "ADAPTIVE_GRAPH_V3_RELEASE",
                       "ADAPTIVE_GT_LINK_REPAIR", "ADAPTIVE_CONCEPT_ALIASES",
                       "ADAPTIVE_CONCEPT_EQUIVALENCE"}
    assert all(r3[k].endswith("-r3-20261030") for k in changed)
    assert q4.RETRIEVALS["r3"][0] != q4.RETRIEVALS["r2"][0]
    assert len(q4.population(ROOT, "all", "r3", "HIERARCHICAL_RAG")) == 137


def test_the_self_consistency_arm_is_the_chosen_answer_step_plus_three_drafts() -> None:
    from edu_law_eval import t164_q4_answers as q4

    env = q4.ARMS["DEEP_24KB_SC3"][1]
    base = {k: v for k, v in env.items() if k != "ADAPTIVE_SELF_CONSISTENCY"}
    assert base == q4.ARMS["DEEP_24KB"][1] and env["ADAPTIVE_SELF_CONSISTENCY"] == "USC_K3_V1"
    assert q4.freeze("DEEP_24KB_SC3", "r3")["answerBase"] == "DEEP_24KB"


def _row(scores: tuple[int, int, int] | None, answer: str = "a",
         context: tuple[str, ...] = (), **extra: object) -> dict[str, object]:
    judge = ({"status": "SCORED", "citationScore": scores[0], "reasoningScore": scores[1],
              "conclusionScore": scores[2]} if scores else {"status": "EVALUATION_FAILED"})
    return {"expectedBehavior": "GROUNDED_ANSWER", "behaviorMatched": True, "qwenCalls": 1,
            "judgeScore": judge, "workflowResponse": {"answer": answer, "citations": []},
            "finalContext": [{"nodeId": n, "coveredNodeIds": [n], "text": n} for n in context],
            **extra}


def test_overall_is_the_mean_of_the_three_axes_and_a_failed_judgment_scores_zero() -> None:
    from edu_law_eval.t140_dev_answer import _overall
    from edu_law_eval.t163_dev_live import _metrics

    assert _overall(_row((1, 1, 0))) == 2 / 3 and _overall(_row(None)) == 0.0
    metrics = _metrics([_row((1, 1, 1)), _row((1, 0, 0)), _row(None)])
    assert metrics["overall"] == round((1 + 1 / 3 + 0) / 3, 4)
    assert metrics["strict"] == round(1 / 3, 4)
    assert metrics["overall"] == round(
        (metrics["citationScore"] + metrics["reasoningScore"] + metrics["conclusionScore"]) / 3, 4)


def test_o2_arms_are_the_chosen_answer_step_and_replay_it_where_the_prompt_is_unchanged() -> None:
    from edu_law_eval import t164_q4_answers as q4

    for name in ("DEEP_24KB_GOLD_ONLY", "DEEP_24KB_SHUFFLE"):
        assert q4.ARMS[name] == q4.ARMS["DEEP_24KB"]
        assert q4.freeze(name, "r3")["answerBase"] == "DEEP_24KB"
    assert q4.freeze("DEEP_24KB_GOLD_ONLY", "r3")["oracleContext"] == "GOLD_ONLY"
    assert q4.freeze("DEEP_24KB_SHUFFLE", "r3")["presentation"] == "SHUFFLED_TAIL"
    assert "DEEP_24KB_SHUFFLE" not in q4.ORACLE and "DEEP_24KB_GOLD_ONLY" not in q4.SHUFFLED
    # The 28/10 Q4 oracle arms keep their freeze (a resume compares it as a whole).
    assert q4.freeze("ORACLE_GOLD_ONLY") == {
        "mode": "DEEP", "gates": {"ADAPTIVE_ICL_GATE": "OFF"}, "iclSha256": None,
        "hierarchical": dict(sorted(q4.T164_HIERARCHICAL.items())),
        "oracleContext": "GOLD_ONLY"}


def test_the_r3_gold_only_arm_answers_both_branches_with_some_gold_in_the_base_context(
        tmp_path) -> None:  # type: ignore[no-untyped-def]
    import json

    import pytest
    from edu_law_eval import t164_q4_answers as q4

    def case(case_id: str, route: str, *gold: str) -> dict[str, object]:
        return {"caseId": case_id, "reasoning": {"expectedRoute": route},
                "evidence": [{"nodeId": g} for g in gold]}

    base = tmp_path / q4.RETRIEVALS["r3"][0] / "DEEP_24KB"
    base.mkdir(parents=True)
    rows = {"full": ("g1", "x"), "part": ("g1",), "none": ("x",), "hyb": ("h1", "y")}
    base.joinpath("rows.jsonl").write_text("".join(
        json.dumps({"caseId": c, **_row((1, 1, 1), context=ctx)}) + "\n"
        for c, ctx in rows.items()), "utf-8")
    cases = [case("full", "HIERARCHICAL_RAG", "g1"), case("part", "HIERARCHICAL_RAG", "g1", "g2"),
             case("none", "HIERARCHICAL_RAG", "g1"), case("hyb", "HYBRID_RAG", "h1"),
             case("noRow", "HYBRID_RAG", "h1")]
    chosen, saved = q4.oracle_cases(tmp_path, "DEEP_24KB_GOLD_ONLY", "all", "r3", cases)
    assert [c["caseId"] for c in chosen] == ["full", "part", "hyb"]
    assert set(saved) == set(rows)
    with pytest.raises(SystemExit, match="r3"):
        q4.oracle_cases(tmp_path, "DEEP_24KB_GOLD_ONLY", "all", "r2", cases)
    with pytest.raises(SystemExit, match="dev"):
        q4.oracle_cases(tmp_path, "ORACLE_GOLD_ONLY", "heldout", "q4", cases)


def test_the_oracle_study_pairs_every_arm_per_case_on_strict_and_overall() -> None:
    from edu_law_eval import t164_q4_answers as q4

    def case(route: str, kind: str, *gold: str) -> dict[str, object]:
        return {"reasoning": {"expectedRoute": route, "type": kind},
                "evidence": [{"nodeId": g} for g in gold]}

    cases = {"a": case("HYBRID_RAG", "L1", "g"), "b": case("HIERARCHICAL_RAG", "R3", "g", "k"),
             "c": case("HIERARCHICAL_RAG", "R3", "g"), "z": case("HYBRID_RAG", "L1", "g")}
    head = ("g", "1", "2", "3", "4")
    base = {"a": _row((1, 1, 1), "same", head + ("x", "y")),
            "b": _row((0, 0, 0), "b0", head + ("x",)),
            "c": _row((1, 1, 0), "c0", head), "z": _row((1, 1, 1), "z", ("x",))}
    shuffle = {"a": _row((1, 1, 1), "s", head + ("y", "x")),
               "b": _row((0, 0, 0), "b1", head + ("x",)),
               "c": _row((1, 1, 1), "c0", ("1", "g", "2", "3", "4")),  # same answer, other score
               "z": _row((1, 1, 1), "z", ("x",))}
    matched = {"oracleContext": {"matchesDeepContext": True}}
    gold_only = {"a": _row((1, 1, 1), "same", ("g",), **matched),
                 "b": _row((1, 1, 1), "b2", ("g",), **matched),
                 "c": _row((0, 0, 0), "c2", ("g",), oracleContext={"matchesDeepContext": False})}
    study = q4.oracle_study(cases, {"DEEP_24KB": base, "DEEP_24KB_SHUFFLE": shuffle,
                                    "DEEP_24KB_GOLD_ONLY": gold_only})
    assert study["cases"] == 3 and study["notAnswered"]["DEEP_24KB_GOLD_ONLY"] == ["z"]
    assert set(study["metrics"]["DEEP_24KB"]) == {"ALL", "HYBRID_RAG", "HIERARCHICAL_RAG", "L1",
                                                  "R3", "GOLD_COMPLETE", "GOLD_PARTIAL"}
    assert study["metrics"]["DEEP_24KB"]["GOLD_PARTIAL"]["n"] == 1  # b: only g of g, k shown
    gold = study["paired"]["DEEP_24KB_GOLD_ONLY vs DEEP_24KB"]["ALL"]
    assert gold["strict"] == {"win": 1, "loss": 0, "signP": 1.0}
    assert (gold["strictUp"], gold["strictDown"]) == (["b"], [])
    assert gold["overall"]["win"] == 1 and gold["overall"]["loss"] == 1
    assert gold["overall"]["delta"] == round((0 + 1 - 2 / 3) / 3, 4)
    noise = study["paired"]["DEEP_24KB_SHUFFLE vs DEEP_24KB"]["ALL"]
    assert noise["identicalAnswerJudgedOtherwise"] == ["c"]
    assert study["paired"]["DEEP_24KB_GOLD_ONLY vs DEEP_24KB_SHUFFLE"]["ALL"]["cases"] == 3
    assert study["replayMismatch"] == {"DEEP_24KB_GOLD_ONLY": ["c"], "DEEP_24KB_SHUFFLE": ["c"]}


def test_the_no_gold_arm_removes_the_gold_units_of_the_chosen_answer_context() -> None:
    from edu_law_eval import t164_q4_answers as q4

    assert q4.ARMS["DEEP_24KB_NO_GOLD"] == q4.ARMS["DEEP_24KB"]
    frozen = q4.freeze("DEEP_24KB_NO_GOLD", "r3")
    assert frozen["oracleContext"] == "NO_GOLD" and frozen["answerBase"] == "DEEP_24KB"
    assert "DEEP_24KB_NO_GOLD" in q4.O2_ARMS


def test_necessity_classifies_each_base_correct_case_and_packs_the_review() -> None:
    from edu_law_eval import t164_q4_answers as q4

    def case(route: str, kind: str, *gold: str) -> dict[str, object]:
        return {"question": "q", "referenceAnswer": "r",
                "reasoning": {"expectedRoute": route, "type": kind},
                "evidence": [{"nodeId": g, "legalLocation": "L", "quote": "Q"} for g in gold]}

    gold = "node:doc_a:reg:article_5:clause_1"
    cases = {c: case("HYBRID_RAG", "L1", gold) for c in "abcdefgw"}
    base = {c: _row((1, 1, 1)) for c in "abcdefg"} | {"w": _row((0, 0, 0))}
    cited = {"answer": "x", "citations": [{"nodeId": "node:doc_a:reg:article_5:clause_2"},
                                         {"nodeId": "node:doc_b:reg:article_9"}]}
    no_gold = {"a": {**_row((1, 1, 1)), "actualResponseType": "ANSWER",
                     "workflowResponse": cited},
               "b": {**_row((0, 1, 1)), "actualResponseType": "ANSWER"},
               "c": {**_row((1, 1, 0)), "actualResponseType": "ANSWER"},
               "d": {**_row((1, 0, 1)), "actualResponseType": "ANSWER"},
               "e": {**_row(None), "actualResponseType": "ABSTENTION"},
               "f": {**_row(None), "actualResponseType": "ERROR"},
               "g": {**_row((1, 1, 1)), "actualResponseType": "ANSWER"},
               "w": {**_row((1, 1, 1)), "actualResponseType": "ANSWER"}}
    result = q4.necessity(cases, base, no_gold, exclude=["g"])
    assert result["cases"] == 6 and result["excluded"] == ["g"]  # w: the base was wrong
    assert result["byCase"] == {"a": "ALL_CORRECT", "b": "CONCLUSION_ONLY",
                                "c": "CONCLUSION_WRONG", "d": "REASONING_WRONG",
                                "e": "NO_ANSWER", "f": "PROVIDER_ERROR"}
    assert sum(result["outcomes"]["ALL"].values()) == 6
    [item] = result["review"]
    assert item["caseId"] == "a"
    assert [c["relation"] for c in item["cited"]] == ["SAME_ARTICLE", "OTHER_DOCUMENT"]
    assert "## a (L1, HYBRID_RAG)" in q4.review_markdown(result)


def test_the_served_research_profile_is_the_measured_r3_24kb_configuration() -> None:
    """ADR-0119 (user 07/11): app and full-system run use one configuration — the r3 retrieval
    plus the DEEP_24KB answer step every T164-R number was measured on, with self-consistency
    on the Hierarchical branch and every grounded answer DEEP (the harness forces DEEP)."""
    from edu_law_eval import t164_q4_answers as q4
    from edu_law_rag.workflow.runtime import (
        RESEARCH_PROFILE_ENVIRONMENT,
        RESEARCH_PROFILE_V7_ENVIRONMENT,
    )

    measured = {**q4.R3_HIERARCHICAL, **q4.ARMS["DEEP_24KB"][1]}
    added = {"ADAPTIVE_SELF_CONSISTENCY": "USC_K3_V1",
             "ADAPTIVE_SELF_CONSISTENCY_ROUTES": "HIERARCHICAL_RAG",
             "ADAPTIVE_REASONING_MODE": "DEEP",
             # T164-F (user 08/11): no clarification, router scope guard, abstain when unregulated.
             "ADAPTIVE_CLARIFICATION_RESPONSE": "OFF", "ADAPTIVE_SCOPE_GUARD": "CORPUS_V1",
             "ADAPTIVE_NOT_REGULATED": "ABSTAIN_V1"}
    assert dict(RESEARCH_PROFILE_V7_ENVIRONMENT) == {**measured, **added}
    assert q4.ARMS["DEEP_24KB"][0].value == "DEEP"
    # ADR-0120 (user 09/11): the promoted profile changes the router and nothing else.
    assert dict(RESEARCH_PROFILE_ENVIRONMENT) == {**measured, **added,
                                                  "ADAPTIVE_ROUTER_PROFILE": "V10_1"}


def test_the_full_system_arms_stay_on_the_v7_profile_they_were_measured_on() -> None:
    from edu_law_eval import t164_q4_answers as q4
    from edu_law_rag.workflow.runtime import RESEARCH_PROFILE_V7_ENVIRONMENT

    assert RESEARCH_PROFILE_V7_ENVIRONMENT["ADAPTIVE_ROUTER_PROFILE"] == "V7"
    assert q4.ARMS["FULL_SYSTEM_V2"][1] == dict(RESEARCH_PROFILE_V7_ENVIRONMENT)
    # The 07/11 run stays frozen to that day's profile (before the 08/11 decisions).
    assert q4.ARMS["FULL_SYSTEM"][1] == {k: v for k, v in RESEARCH_PROFILE_V7_ENVIRONMENT.items()
                                         if k not in q4.AFTER_0711}
    frozen = q4.freeze("FULL_SYSTEM", "r3")
    assert frozen["route"] == "ROUTER" and frozen["answerBases"] == ["DEEP_24KB", "DEEP_24KB_SC3"]
    assert q4.freeze("FULL_SYSTEM_V2", "r3")["answerBases"][-1] == "FULL_SYSTEM"
    assert q4.route_for("FULL_SYSTEM", None) is None
    assert q4.route_for("FULL_SYSTEM", "HYBRID_RAG") is None
    every = q4.every_case(ROOT, "r3")
    # User 08-09/11: clarification and out-of-scope cases left the scope; the file keeps all 300.
    assert len(every) == 265
    assert {c["caseType"] for c in every if not c["evidence"]} == {"INSUFFICIENT_EVIDENCE"}
    assert sum(1 for c in every if not c["evidence"]) == 20


def test_the_hybrid_only_arm_is_the_served_profile_forced_to_one_branch() -> None:
    """F18 (user 09/11): same profile, cases and replay of V2; only the branch is forced."""
    from edu_law_eval import t164_q4_answers as q4
    from edu_law_rag.workflow.contracts import Route

    assert q4.ARMS["FULL_HYBRID_ONLY"] == q4.ARMS["FULL_SYSTEM_V2"]
    assert q4.route_for("FULL_HYBRID_ONLY", None) is Route.HYBRID_RAG
    assert q4.route_for("FULL_HYBRID_ONLY", "HIERARCHICAL_RAG") is Route.HYBRID_RAG
    frozen = q4.freeze("FULL_HYBRID_ONLY", "r3")
    assert frozen["route"] == "HYBRID_RAG"
    assert frozen["answerBases"][-1] == "FULL_SYSTEM_V2"
    # The earlier arms keep the definitions their freeze.json files hold.
    assert q4.freeze("FULL_SYSTEM_V2", "r3")["route"] == "ROUTER"
    assert q4.route_for("FULL_SYSTEM_V2", "HYBRID_RAG") is None


def test_the_two_tier_arm_differs_from_the_v7_profile_only_by_the_second_tier() -> None:
    """F21.3: a measured experiment on router V7; the second tier was never promoted."""
    from edu_law_eval import t164_q4_answers as q4
    from edu_law_rag.workflow.runtime import (
        RESEARCH_PROFILE_ENVIRONMENT,
        RESEARCH_PROFILE_V7_ENVIRONMENT,
    )

    arm = q4.ARMS["FULL_TWO_TIER"][1]
    assert {k for k, v in arm.items() if RESEARCH_PROFILE_V7_ENVIRONMENT.get(k) != v} == {
        "ADAPTIVE_ROUTE_ESCALATION"}
    assert "ADAPTIVE_ROUTE_ESCALATION" not in RESEARCH_PROFILE_ENVIRONMENT
    assert arm["ADAPTIVE_ROUTER_PROFILE"] == "V7"
    assert q4.route_for("FULL_TWO_TIER", "HYBRID_RAG") is None
    frozen = q4.freeze("FULL_TWO_TIER", "r3")
    assert frozen["route"] == "ROUTER"
    assert frozen["answerBases"][-1] == "FULL_HYBRID_ONLY"


def test_the_v10_1_arm_is_the_promoted_profile_and_differs_from_v7_only_by_the_router() -> None:
    """ADR-0120: promoted by the user on 09/11 after this arm; what it measured is served."""
    from edu_law_eval import t164_q4_answers as q4
    from edu_law_rag.workflow.runtime import (
        RESEARCH_PROFILE_ENVIRONMENT,
        RESEARCH_PROFILE_V7_ENVIRONMENT,
    )

    arm = q4.ARMS["FULL_V10_1"][1]
    assert arm == dict(RESEARCH_PROFILE_ENVIRONMENT)
    assert {k for k, v in arm.items() if RESEARCH_PROFILE_V7_ENVIRONMENT.get(k) != v} == {
        "ADAPTIVE_ROUTER_PROFILE"}
    assert arm["ADAPTIVE_ROUTER_PROFILE"] == "V10_1"
    assert q4.route_for("FULL_V10_1", "HYBRID_RAG") is None
    frozen = q4.freeze("FULL_V10_1", "r3")
    assert frozen["route"] == "ROUTER"
    assert frozen["answerBases"][-1] == "FULL_TWO_TIER"
    # The earlier arms keep the definitions their freeze.json files hold.
    assert q4.freeze("FULL_TWO_TIER", "r3")["answerBases"][-1] == "FULL_HYBRID_ONLY"


def test_the_router_arm_report_reads_the_routers_own_branch_on_each_side() -> None:
    from edu_law_eval import t164_q4_answers as q4

    hier, hyb = "HIERARCHICAL_RAG", "HYBRID_RAG"

    def case(route: str, kind: str = "L1_LOOKUP") -> dict[str, object]:
        return {"evidence": [{}], "caseType": "DIRECT",
                "reasoning": {"type": kind, "expectedRoute": route}}

    cases = {"a": case(hier, "R2_REFERENCE_EXCEPTION"), "b": case(hyb), "c": case(hyb),
             "d": case(hier, "R3_MULTI_HOP_CHAIN")}
    before = {"a": _tier_row(hyb), "b": _tier_row(hyb), "c": _tier_row(hyb),
              "d": _tier_row(hyb)}
    after = {"a": _tier_row(hier, initial=hier), "b": _tier_row(hyb),
             "c": _tier_row(hier, initial=hier, score=0), "d": _tier_row(hyb)}
    after["b"]["workflowResponse"]["trace"]["routeDecision"] = {  # type: ignore[index]
        "fallbackCause": "ROUTER_FAILED"}
    study = q4.router_arm_report(cases, before, after, {"a", "b"})
    assert study["router"]["ALL"]["v7"]["correct"] == 2
    assert study["router"]["ALL"]["arm"]["correct"] == 2
    assert study["router"]["DEV"]["arm"] == {"correct": 2, "cases": 2, "rate": 1.0}
    assert study["router"]["HELDOUT"]["arm"]["correct"] == 0
    assert study["byGoldType"]["R2_REFERENCE_EXCEPTION"] == {"v7": 0, "arm": 1, "cases": 1}
    assert (study["wrongMoves"], study["missed"]) == (["c"], ["d"])
    assert study["toHierarchical"] == 2
    assert study["fallbacks"] == {"ROUTER_FAILED": 1}
    assert study["paired"]["overall"]["loss"] == 1
    assert study["missing"] == []
    assert q4.router_arm_digest(study)["wrongMoves"] == 1
    assert q4.router_arm_digest(None) is None


def _tier_row(route: str, *, initial: str = "HYBRID_RAG", reason: str | None = None,
              score: int = 1, kind: str = "ANSWER") -> dict[str, object]:
    return {"actualResponseType": kind, "qwenCalls": 2, "latencyMs": 1000.0,
            "expectedBehavior": "GROUNDED_ANSWER", "behaviorMatched": True,
            "judgeScore": {"status": "SCORED", "citationScore": score, "reasoningScore": score,
                           "conclusionScore": score},
            "workflowResponse": {"route": route, "answer": "a", "citations": [],
                                 "trace": {"initialRoute": initial,
                                           "retrievalEscalationReason": reason}}}


def test_the_two_tier_report_separates_v7_from_the_final_branch_and_the_split_sides() -> None:
    from edu_law_eval import t164_q4_answers as q4
    from edu_law_rag.workflow.route_escalation import ESCALATED

    hier, hyb = "HIERARCHICAL_RAG", "HYBRID_RAG"

    def case(route: str) -> dict[str, object]:
        return {"evidence": [{}], "caseType": "DIRECT",
                "reasoning": {"type": "L1_LOOKUP", "expectedRoute": route}}

    cases = {"a": case(hier), "b": case(hyb), "c": case(hyb), "d": case(hier)}
    before = {"a": _tier_row(hyb), "b": _tier_row(hyb), "c": _tier_row(hyb),
              "d": _tier_row(hier, initial=hier)}
    after = {"a": _tier_row(hier, reason=ESCALATED), "b": _tier_row(hyb),
             "c": _tier_row(hier, reason=ESCALATED, score=0), "d": _tier_row(hier, initial=hier)}
    study = q4.two_tier_report(cases, before, after, {"a", "b"})
    assert study["router"]["ALL"]["v7"]["correct"] == 3
    assert study["router"]["ALL"]["twoTier"]["correct"] == 3
    assert study["router"]["DEV"]["twoTier"] == {"correct": 2, "cases": 2, "rate": 1.0}
    assert study["router"]["HELDOUT"]["twoTier"]["correct"] == 1
    assert study["moved"]["count"] == 2 and study["moved"]["wrong"] == ["c"]
    assert study["paired"]["overall"]["loss"] == 1
    assert study["missing"] == []
    assert q4.two_tier_digest(study)["moved"]["count"] == 2
    assert q4.final_branch(after["a"]) == hier and q4.routed(after["a"]) == hyb


def test_the_hybrid_only_report_pairs_the_arms_by_the_routers_branch() -> None:
    from edu_law_eval import t164_q4_answers as q4
    from edu_law_eval.behavior_judge import MEANING_PROMPT_SHA256 as PROMPT
    from edu_law_eval.behavior_judge import text_sha256

    def case(kind: str, route: str | None) -> dict[str, object]:
        grounded = route is not None
        return {"caseType": "DIRECT" if grounded else kind,
                "evidence": [{"nodeId": "g"}] if grounded else [],
                "reasoning": {"type": kind, "expectedRoute": route}}

    def row(scores: tuple[int, int, int] | None, initial: str, answer: str = "x",
            behavior: str = "GROUNDED_ANSWER") -> dict[str, object]:
        return {**_row(scores, context=()), "expectedBehavior": behavior, "behaviorMatched": True,
                "actualResponseType": "ANSWER",
                "workflowResponse": {"answer": answer, "citations": [],
                                     "trace": {"initialRoute": initial}}}

    cases = {"kept": case("R3", "HIERARCHICAL_RAG"), "same": case("L1", "HYBRID_RAG"),
             "none": case("INSUFFICIENT_EVIDENCE", None)}
    adaptive = {"kept": row((1, 1, 1), "HIERARCHICAL_RAG", "h"),
                "same": row((1, 1, 1), "HYBRID_RAG"),
                "none": row(None, "HYBRID_RAG", "từ chối", "ABSTENTION")}
    hybrid = {"kept": row((0, 1, 1), "HYBRID_RAG", "y"), "same": row((1, 1, 1), "HYBRID_RAG"),
              "none": row(None, "HYBRID_RAG", "từ chối", "ABSTENTION")}
    judged = {"none": {"status": "SCORED", "score": 1, "promptSha256": PROMPT,
                       "textSha256": text_sha256(adaptive["none"])}}
    report = q4.hybrid_only_report(cases, adaptive, hybrid, judged, {})
    hierarchical = report["groups"]["ROUTER:HIERARCHICAL_RAG"]
    assert hierarchical["adaptive"]["overall"] == 1.0
    assert hierarchical["hybridOnly"]["overall"] == round(2 / 3, 4)
    assert hierarchical["paired"]["strict"]["win"] == 1  # a win is Adaptive's
    assert report["groups"]["ROUTER:HYBRID_RAG"]["paired"]["identicalAnswers"] == 1
    assert set(report["groups"]) == {"ALL", "ROUTER:HIERARCHICAL_RAG", "ROUTER:HYBRID_RAG",
                                     "GOLD:HIERARCHICAL_RAG", "GOLD:HYBRID_RAG", "R3", "L1"}
    behaviour = report["scoredBehaviour"]
    assert (behaviour["adaptive"], behaviour["hybridOnly"]) == (1, 0)
    assert behaviour["unjudged"] == {"adaptive": [], "hybridOnly": ["none"]}
    assert report["endToEnd"] == {"cases": 3, "adaptive": 1.0,
                                  "hybridOnly": round((2 / 3 + 1) / 3, 4)}
    assert q4.hybrid_only_digest(report)["groups"]["ALL"]["n"] == 2


def test_the_full_system_report_scores_answers_behaviour_and_the_router() -> None:
    from edu_law_eval import t164_q4_answers as q4
    from edu_law_eval.behavior_judge import MEANING_PROMPT_SHA256 as PROMPT
    from edu_law_eval.behavior_judge import text_sha256

    def case(kind: str, route: str | None) -> dict[str, object]:
        grounded = route in ("HYBRID_RAG", "HIERARCHICAL_RAG")
        return {"caseType": "DIRECT" if grounded else kind,
                "evidence": [{"nodeId": "g"}] if grounded else [],
                "reasoning": {"type": kind, "expectedRoute": route}}

    def row(scores: tuple[int, int, int] | None, response_type: str, initial: str | None,
            behavior: str = "GROUNDED_ANSWER", matched: bool = True) -> dict[str, object]:
        base = _row(scores, context=())
        return {**base, "expectedBehavior": behavior, "behaviorMatched": matched,
                "actualResponseType": response_type,
                "workflowResponse": {"answer": "x", "citations": [],
                                     "trace": {"initialRoute": initial}}}

    cases = {"h": case("R3", "HIERARCHICAL_RAG"), "y": case("L1", "HYBRID_RAG"),
             "i": case("INSUFFICIENT_EVIDENCE", None)}
    rows = {"h": row((1, 1, 1), "ANSWER", "HYBRID_RAG"),
            "y": row((1, 1, 0), "ANSWER", "HYBRID_RAG"),
            "i": row(None, "ANSWER", "HYBRID_RAG", "ABSTENTION", matched=False)}
    gold_routed = {"h": row((0, 0, 0), "ANSWER", "HIERARCHICAL_RAG"),
                   "y": row((1, 1, 1), "ANSWER", "HYBRID_RAG")}
    meanings = {"i": {"status": "SCORED", "score": 1, "promptSha256": PROMPT,
                      "textSha256": text_sha256(rows["i"])}}
    report = q4.full_system_report(cases, rows, gold_routed, meanings)
    assert report["cases"] == 3 and report["missing"] == []
    assert report["metrics"]["ALL"]["grounded"] == 2
    assert report["metrics"]["ALL"]["overall"] == round((1 + 2 / 3) / 2, 4)
    assert report["router"]["branchAccuracy"] == 0.5  # h went to Hybrid
    assert report["router"]["confusion"]["HIERARCHICAL_RAG"] == {"HYBRID_RAG": 1}
    paired = report["vsGoldRouted"]
    assert paired["cases"] == 2 and paired["strict"] == {"win": 1, "loss": 1, "signP": 1.0}
    assert q4.full_system_digest(report)["routerBranchAccuracy"] == 0.5
    # End-to-End = grounded Overall + the judged 0/1 of the insufficient-evidence cases.
    behaviour = report["scoredBehaviour"]
    assert (behaviour["cases"], behaviour["matched"], behaviour["rate"]) == (1, 1, 1.0)
    assert behaviour["byResponseType"]["matched"] == 0  # a cited "not regulated": secondary number
    assert report["endToEnd"] == {"cases": 3,
                                  "overallOrBehaviour": round((1 + 2 / 3 + 1) / 3, 4)}
    assert q4.full_system_pair(cases, rows, rows)["grounded"]["cases"] == 2


def test_behaviour_is_scored_by_the_judged_meaning_of_the_current_text() -> None:
    """A text that changed since its judgment is unjudged, scores 0 and is reported."""
    from edu_law_eval import t164_q4_answers as q4
    from edu_law_eval.behavior_judge import MEANING_PROMPT_SHA256 as PROMPT
    from edu_law_eval.behavior_judge import text_sha256

    def case() -> dict[str, object]:
        return {"caseType": "INSUFFICIENT_EVIDENCE", "evidence": [],
                "reasoning": {"type": "INSUFFICIENT_EVIDENCE"}}

    def row(text: str) -> dict[str, object]:
        return {**_row(None), "actualResponseType": "ANSWER", "behaviorMatched": False,
                "expectedBehavior": "ABSTENTION",
                "workflowResponse": {"answer": text, "citations": [],
                                     "trace": {"initialRoute": "HYBRID_RAG"}}}

    cases = {"cited": case(), "wrong": case(), "stale": case()}
    rows = {"cited": row("Quy chế không quy định số lần. [E1]"), "wrong": row("Em có 2 tuần."),
            "stale": row("Văn bản đã đổi.")}
    meanings = {
        "cited": {"status": "SCORED", "score": 1, "promptSha256": PROMPT,
                  "textSha256": text_sha256(rows["cited"])},
        "wrong": {"status": "SCORED", "score": 0, "promptSha256": PROMPT,
                  "textSha256": text_sha256(rows["wrong"])},
        "stale": {"status": "SCORED", "score": 1, "promptSha256": PROMPT, "textSha256": "khác"}}
    behaviour = q4.full_system_report(cases, rows, {}, meanings)["scoredBehaviour"]
    assert behaviour["matched"] == 1 and behaviour["unjudged"] == ["stale"]
    assert behaviour["failed"] == ["stale", "wrong"]
    pair = q4.full_system_pair(cases, rows, rows, {}, meanings)
    assert pair["behaviourFixed"] == ["cited"] and pair["behaviourBroken"] == []
