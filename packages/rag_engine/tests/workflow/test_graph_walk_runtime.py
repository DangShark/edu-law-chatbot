"""T163C GRAPH_V3_WALK runtime wiring (ADR-0114): configuration errors before any I/O."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest
from edu_law_rag.providers.chat import ProviderSettingsError
from edu_law_rag.retrieval.hierarchical_rag.bookindex_operators import BookIndexAblation
from edu_law_rag.retrieval.rule_graph.graph_v3_release import GraphV3Release
from edu_law_rag.workflow.runtime import (
    ADR_0113_PROFILE_ENVIRONMENT,
    GRAPH_V3_FROZEN,
    GRAPH_V3_SERVED,
    RESEARCH_PROFILE_ENVIRONMENT,
    RESEARCH_PROFILE_V7_ENVIRONMENT,
    build_workflow_runtime,
    load_graph_v3_release,
    load_hierarchical_rag_config,
)

WALK = {"ADAPTIVE_HIERARCHICAL_RAG_PROFILE": "GRAPH_V3_WALK"}
TREE = "data/indexes/bundle/citation-tree.json"


def test_walk_profile_needs_a_graph_v3_release_inside_data_indexes(tmp_path: Path) -> None:
    with pytest.raises(ProviderSettingsError, match="requires ADAPTIVE_GRAPH_V3_RELEASE"):
        build_workflow_runtime(tmp_path, WALK)
    with pytest.raises(ProviderSettingsError, match="requires ADAPTIVE_GRAPH_V3_RELEASE"):
        load_graph_v3_release(tmp_path, "")
    (tmp_path / "elsewhere").mkdir()
    with pytest.raises(ProviderSettingsError, match="data/indexes"):
        load_graph_v3_release(tmp_path, "elsewhere")
    (tmp_path / "data/indexes/broken").mkdir(parents=True)
    with pytest.raises(ProviderSettingsError, match="invalid"):
        load_graph_v3_release(tmp_path, "data/indexes/broken")


def test_walk_profile_fixes_its_anchors(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="BOOKINDEX_V3 only"):
        build_workflow_runtime(tmp_path, WALK, bookindex_ablation=BookIndexAblation.NO_TEXT)
    with pytest.raises(ValueError, match="BOOKINDEX_V3 only"):
        build_workflow_runtime(tmp_path, WALK, bookindex_legacy_planner=True)


def test_the_served_default_moved_from_the_walk_off_profile_to_the_native_branch() -> None:
    """ADR-0113 kept the Graph v3 walk off; ADR-0119 (user 07/11) serves the measured
    text-free branch with the r3 Graph v3 release."""
    assert (
        ADR_0113_PROFILE_ENVIRONMENT.get("ADAPTIVE_HIERARCHICAL_RAG_PROFILE", "PAPER_V1")
        == "PAPER_V1"
    )
    assert "ADAPTIVE_GRAPH_V3_RELEASE" not in ADR_0113_PROFILE_ENVIRONMENT
    assert RESEARCH_PROFILE_ENVIRONMENT["ADAPTIVE_HIERARCHICAL_RAG_PROFILE"] == "GRAPH_NATIVE_V1"
    # ADR-0132 (user 18/11): the served profile reads r4e; r4b (ADR-0129) stays the release of
    # the runs measured before 18/11; the V7 arms keep r3.
    assert RESEARCH_PROFILE_ENVIRONMENT["ADAPTIVE_GRAPH_V3_RELEASE"] == GRAPH_V3_SERVED
    assert GRAPH_V3_SERVED.endswith("-r4e-20261118")
    assert GRAPH_V3_FROZEN.endswith("-r4b-20261116")
    assert RESEARCH_PROFILE_V7_ENVIRONMENT["ADAPTIVE_GRAPH_V3_RELEASE"].endswith("-r3-20261030")


def test_the_frozen_graph_is_r3_plus_the_curated_edges_on_the_served_tree() -> None:
    """ADR-0129: r4b holds every r3 edge plus 51 CURATED ones, on the Tree the branch reads."""
    from edu_law_rag.retrieval.rule_graph.graph_v3_release import load_release

    root = Path(__file__).resolve().parents[4]
    frozen = load_release(root / GRAPH_V3_FROZEN)
    r3 = load_release(root / RESEARCH_PROFILE_V7_ENVIRONMENT["ADAPTIVE_GRAPH_V3_RELEASE"])
    ids = {e.edge_id for e in frozen.edges}
    assert {e.edge_id for e in r3.edges} <= ids
    assert sum(e.method.value == "CURATED" for e in frozen.edges) == 51 == len(ids) - len(r3.edges)
    tree = root / load_hierarchical_rag_config(root).bundle_path / "citation-tree.json"
    assert frozen.tree_sha256 == hashlib.sha256(tree.read_bytes()).hexdigest()


def test_release_names_the_tree_it_was_built_on() -> None:
    def release(inputs: dict[str, str]) -> GraphV3Release:
        return GraphV3Release("r", (), {"staging": {"inputs": inputs}})

    assert release({TREE: "a" * 64, "data/reports/x.jsonl": "b" * 64}).tree_sha256 == "a" * 64
    with pytest.raises(ValueError, match="exactly one Tree"):
        _ = release({"data/reports/x.jsonl": "b" * 64}).tree_sha256


def test_native_profile_needs_the_same_graph_v3_release(tmp_path: Path) -> None:
    native = {"ADAPTIVE_HIERARCHICAL_RAG_PROFILE": "GRAPH_NATIVE_V1"}
    with pytest.raises(ProviderSettingsError, match="requires ADAPTIVE_GRAPH_V3_RELEASE"):
        build_workflow_runtime(tmp_path, native)
    with pytest.raises(ValueError, match="BOOKINDEX_V3 only"):
        build_workflow_runtime(tmp_path, native, bookindex_ablation=BookIndexAblation.NO_TEXT)
    assert (
        ADR_0113_PROFILE_ENVIRONMENT.get("ADAPTIVE_HIERARCHICAL_RAG_PROFILE", "PAPER_V1")
        == "PAPER_V1"
    )


def test_concept_aliases_need_the_native_profile_and_a_release(tmp_path: Path) -> None:
    from edu_law_rag.workflow.runtime import release_path

    with pytest.raises(ProviderSettingsError, match="needs GRAPH_NATIVE_V1"):
        build_workflow_runtime(tmp_path, {"ADAPTIVE_HIERARCHICAL_RAG_PROFILE": "GRAPH_V3_WALK",
                                          "ADAPTIVE_GRAPH_V3_RELEASE": "data/indexes/x",
                                          "ADAPTIVE_CONCEPT_ALIASES": "data/indexes/y"})
    (tmp_path / "elsewhere").mkdir()
    with pytest.raises(ProviderSettingsError, match="data/indexes"):
        release_path(tmp_path, "elsewhere", "ADAPTIVE_CONCEPT_ALIASES")


def test_t163f_tuning_flags_are_checked_before_any_io(tmp_path: Path) -> None:
    native = {"ADAPTIVE_HIERARCHICAL_RAG_PROFILE": "GRAPH_NATIVE_V1"}
    walk = {"ADAPTIVE_HIERARCHICAL_RAG_PROFILE": "GRAPH_V3_WALK"}
    cases = [
        ({**native, "ADAPTIVE_CONCEPT_ALIAS_SCOPE": "X"}, "Invalid ADAPTIVE_CONCEPT_ALIAS_SCOPE"),
        ({**native, "ADAPTIVE_CONCEPT_ALIAS_SCOPE": "CANDIDATES"}, "needs ADAPTIVE_CONCEPT_ALIAS"),
        ({**walk, "ADAPTIVE_ARTICLE_SELECTION": "QWEN_V1"}, "ARTICLE_SELECTION needs GRAPH_NATIVE"),
        ({**native, "ADAPTIVE_ARTICLE_SELECTION": "X"}, "Invalid ADAPTIVE_ARTICLE_SELECTION"),
        ({**walk, "ADAPTIVE_GRAPH_NATIVE_PACK": "SUPPORT_TAIL_V1"}, "PACK needs GRAPH_NATIVE"),
        ({**native, "ADAPTIVE_GRAPH_NATIVE_PACK": "X"}, "Invalid ADAPTIVE_GRAPH_NATIVE_PACK"),
        ({**walk, "ADAPTIVE_GRAPH_NATIVE_PACK": "ANCHORED_V1"}, "PACK needs GRAPH_NATIVE"),
    ]
    for environment, message in cases:
        with pytest.raises(ProviderSettingsError, match=message):
            build_workflow_runtime(tmp_path, environment)



def test_the_evidence_set_flag_is_validated_and_needs_the_native_profile(tmp_path: Path) -> None:
    with pytest.raises(ProviderSettingsError, match="Invalid ADAPTIVE_EVIDENCE_SET"):
        build_workflow_runtime(tmp_path, {"ADAPTIVE_EVIDENCE_SET": "TEXT_V1"})
    with pytest.raises(ProviderSettingsError, match="EVIDENCE_SET needs GRAPH_NATIVE_V1"):
        build_workflow_runtime(tmp_path, {"ADAPTIVE_EVIDENCE_SET": "QWEN_V1"})
