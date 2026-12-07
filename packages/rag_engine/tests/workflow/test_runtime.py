from pathlib import Path

import pytest
from edu_law_eval.legacy_workflow.index_validation import validate_standard_index
from edu_law_rag.providers.chat import ProviderSettingsError
from edu_law_rag.workflow.runtime import build_workflow_runtime


def test_explicit_bundle_override_is_forwarded_without_changing_default(monkeypatch, tmp_path):
    from types import SimpleNamespace

    import edu_law_rag.workflow.runtime as module
    from edu_law_rag.retrieval.hierarchical_rag.bundle import HierarchicalRAGConfig

    supplied = HierarchicalRAGConfig(bundle_path=Path('data/indexes/replay-only'))
    received = []

    def capture(root, providers, resources, **kwargs):
        received.append(kwargs['hierarchical_rag_config'])
        return module.WorkflowRuntime(workflow=None, sources=None, resources=resources.pop_all())

    monkeypatch.setattr(module, '_build_runtime', capture)
    for kwargs in ({}, {'hierarchical_rag_config': supplied}):
        runtime = module.build_workflow_runtime(
            tmp_path, {}, providers=SimpleNamespace(), **kwargs,
        )
        runtime.close()
    assert received == [None, supplied]


def test_runtime_borrows_comparison_providers_without_rebuilding_or_closing(monkeypatch, tmp_path):
    from contextlib import ExitStack
    from types import SimpleNamespace

    import edu_law_rag.workflow.runtime as module

    providers = SimpleNamespace()
    monkeypatch.setattr(module, "build_query_providers", lambda _: pytest.fail("Double clients"))
    def capture(root, actual, resources, **kwargs):
        assert actual is providers
        assert kwargs["cross_encoder"] is None
        return module.WorkflowRuntime(workflow=None, sources=None, resources=resources.pop_all())
    monkeypatch.setattr(module, "_build_runtime", capture)
    runtime = module.build_workflow_runtime(tmp_path, {}, providers=providers)
    assert isinstance(runtime.resources, ExitStack)
    runtime.close()


@pytest.mark.parametrize(
    "source_review,source_first", [(False, False), (True, False), (True, True)],
)
def test_runtime_source_first_profile_is_explicit_not_environment_controlled(
    monkeypatch, tmp_path, source_review, source_first,
):
    from types import SimpleNamespace

    import edu_law_rag.workflow.runtime as module

    providers = SimpleNamespace()
    monkeypatch.setattr(module, "build_query_providers", lambda _: pytest.fail("Double clients"))

    def capture(root, actual, resources, **kwargs):
        assert actual is providers
        assert kwargs["development_source_review"] is source_review
        assert kwargs["development_source_first_review"] is source_first
        return module.WorkflowRuntime(workflow=None, sources=None, resources=resources.pop_all())

    monkeypatch.setattr(module, "_build_runtime", capture)
    runtime = module.build_workflow_runtime(
        tmp_path, {"SOURCE_FIRST_RULE_REVIEW": "1"}, providers=providers,
        development_source_review=source_review,
        development_source_first_review=source_first,
    )
    runtime.close()


def test_runtime_source_first_requires_source_review_before_providers(monkeypatch, tmp_path):
    import edu_law_rag.workflow.runtime as module

    monkeypatch.setattr(module, "build_query_providers", lambda _: pytest.fail("Provider opened"))
    monkeypatch.setattr(
        module, "load_hierarchical_rag_config", lambda _: pytest.fail("Artifact opened")
    )
    with pytest.raises(ValueError, match="Source-first"):
        module.build_workflow_runtime(tmp_path, {}, development_source_first_review=True)


@pytest.mark.parametrize(
    "settings",
    [
        {"HIERARCHICAL_RAG_SELECTION_POLICY": "unknown"},
        {"HIERARCHICAL_RAG_SUPPORT_MODE": "unknown"},
        {
            "HIERARCHICAL_RAG_SUPPORT_MODE": "REQUIREMENT_SUPPORT",
            "HIERARCHICAL_RAG_SELECTION_POLICY": "FACET_COVERAGE",
        },
        {
            "HIERARCHICAL_RAG_SUPPORT_MODE": "REQUIREMENT_SUPPORT",
            "RETRIEVAL_RERANKER": "VIETNAMESE_REMOTE",
        },
        {
            "HIERARCHICAL_RAG_SUPPORT_MODE": "SPAN_SUPPORT",
            "HIERARCHICAL_RAG_SELECTION_POLICY": "FACET_COVERAGE",
        },
        {
            "HIERARCHICAL_RAG_SUPPORT_MODE": "SPAN_SUPPORT",
            "RETRIEVAL_RERANKER": "VIETNAMESE_REMOTE",
        },
        {
            "HIERARCHICAL_RAG_SELECTION_POLICY": "FACET_COVERAGE",
            "HIERARCHICAL_RAG_EVIDENCE_RERANK_MODE": "RELEVANCE",
        },
        {
            "HIERARCHICAL_RAG_SELECTION_POLICY": "FACET_COVERAGE",
            "RETRIEVAL_RERANKER": "VIETNAMESE_REMOTE",
        },
    ],
)
def test_facet_settings_fail_before_providers(tmp_path: Path, settings: dict[str, str]) -> None:
    with pytest.raises(ProviderSettingsError, match="SELECTION_POLICY|RERANK|SUPPORT_MODE"):
        build_workflow_runtime(tmp_path, settings)


def test_runtime_requires_remote_before_loading_artifacts(tmp_path: Path) -> None:
    with pytest.raises(ProviderSettingsError, match="REMOTE_LLM_BASE_URL"):
        build_workflow_runtime(
            tmp_path,
            {
                "WORKFLOW_LLM_PROVIDER": "QWEN_REMOTE",
                "FPT_LLM_API_KEY": "stale-fpt-key",
                "DEEPSEEK_MODEL": "deepseek-flash",
            },
        )


def test_runtime_requires_empiriolabs_key_before_loading_artifacts(tmp_path: Path) -> None:
    with pytest.raises(ProviderSettingsError, match="EMPIRIOLABS_API_KEY"):
        build_workflow_runtime(
            tmp_path,
            {"WORKFLOW_LLM_PROVIDER": "EMPIRIOLABS", "DEEPSEEK_API_KEY": "judge-test-only"},
        )


@pytest.mark.parametrize("enabled", [False, True])
def test_runtime_premise_profile_explicit_no_environment_activation(monkeypatch, tmp_path, enabled):
    from types import SimpleNamespace

    import edu_law_rag.workflow.runtime as module

    providers = SimpleNamespace()
    monkeypatch.setattr(module, "build_query_providers", lambda _: pytest.fail("Double clients"))

    def capture(root, actual, resources, **kwargs):
        assert actual is providers
        assert kwargs["development_premise_review"] is enabled
        return module.WorkflowRuntime(workflow=None, sources=None, resources=resources.pop_all())

    monkeypatch.setattr(module, "_build_runtime", capture)
    runtime = module.build_workflow_runtime(
        tmp_path, {"PREMISE_BOUND_RULE_REVIEW": "1"}, providers=providers,
        development_source_review=enabled, development_premise_review=enabled,
    )
    runtime.close()


@pytest.mark.parametrize("settings", [
    {"development_premise_review": True},
    {"development_premise_review": True, "development_source_review": True,
     "development_source_first_review": True},
])
def test_runtime_premise_guard_precedes_provider_or_artifacts(monkeypatch, tmp_path, settings):
    import edu_law_rag.workflow.runtime as module

    monkeypatch.setattr(module, "build_query_providers", lambda _: pytest.fail("Provider reached"))
    monkeypatch.setattr(module, "_build_runtime", lambda *a, **kw: pytest.fail("Artifacts reached"))
    with pytest.raises(ValueError):
        module.build_workflow_runtime(tmp_path, {}, **settings)


def test_runtime_accepts_empiriolabs_before_loading_local_artifacts(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="hierarchical-rag-v1.yaml"):
        build_workflow_runtime(
            tmp_path,
            {"WORKFLOW_LLM_PROVIDER": "EMPIRIOLABS", "EMPIRIOLABS_API_KEY": "test-only"},
        )


def test_runtime_uses_qwen_settings_without_vendor_keys(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="hierarchical-rag-v1.yaml"):
        build_workflow_runtime(
            tmp_path,
            {
                "WORKFLOW_LLM_PROVIDER": "QWEN_REMOTE",
                "REMOTE_LLM_BASE_URL": "https://remote.example/v1",
                "REMOTE_LLM_TOKEN": "test-only",
            },
        )


def test_span_mode_requires_remote_config_before_any_artifacts(tmp_path: Path) -> None:
    with pytest.raises(ProviderSettingsError, match="REMOTE_LLM_BASE_URL"):
        build_workflow_runtime(
            tmp_path,
            {
                "WORKFLOW_LLM_PROVIDER": "QWEN_REMOTE",
                "HIERARCHICAL_RAG_SUPPORT_MODE": "SPAN_SUPPORT",
            },
        )


def test_runtime_rejects_vendor_query_time_configuration(tmp_path: Path) -> None:
    with pytest.raises(ProviderSettingsError, match="QWEN_REMOTE"):
        build_workflow_runtime(tmp_path, {"WORKFLOW_LLM_PROVIDER": "DEEPSEEK"})


def test_standard_index_validation_fails_when_manifest_is_missing(tmp_path: Path) -> None:
    config = tmp_path / "configs/retrieval/standard-v1-3.yaml"
    config.parent.mkdir(parents=True)
    config.write_text(
        "collectionName: test\n"
        "cleanTreePath: data/processed/tree.json\n"
        "indexPath: data/indexes/test/qdrant\n"
        "manifestPath: data/indexes/test/manifest.json\n"
        "denseModelCachePath: data/model_cache/test-dense\n"
        "sparseModelCachePath: data/model_cache/test-sparse\n"
        "contentStrategy: ARTICLE_ONLY\n"
        "denseModel: dense\n"
        "denseModelRevision: 0123456789abcdef0123456789abcdef01234567\n"
        "denseDimension: 2\n"
        'denseQueryPrefix: "query:"\n'
        'densePassagePrefix: "passage:"\n'
        "sparseModel: sparse\n"
        "candidateLimit: 20\n"
        "topK: 5\n"
        "denseRrfWeight: 1\n"
        "lexicalRrfWeight: 10\n",
        encoding="utf-8",
    )
    with pytest.raises(FileNotFoundError, match="manifest"):
        validate_standard_index(tmp_path, config)


def test_invalid_evidence_unit_profile_fails_before_providers(tmp_path: Path) -> None:
    with pytest.raises(ProviderSettingsError, match="ADAPTIVE_EVIDENCE_UNIT_PROFILE"):
        build_workflow_runtime(tmp_path, {"ADAPTIVE_EVIDENCE_UNIT_PROFILE": "BIG_UNITS"})


def _captured_profiles(monkeypatch, environment):
    from types import SimpleNamespace

    import edu_law_rag.workflow.runtime as module

    received = []

    def capture(root, providers, resources, **kwargs):
        received.append(kwargs)
        return module.WorkflowRuntime(workflow=None, sources=None, resources=resources.pop_all())

    monkeypatch.setattr(module, '_build_runtime', capture)
    root = Path(__file__).resolve().parents[4]
    module.build_workflow_runtime(root, environment, providers=SimpleNamespace()).close()
    return received[0]


@pytest.mark.local_artifacts("data/indexes")  # the profile names a graph release under it
def test_deployment_environment_is_the_research_profile_and_keeps_explicit_settings(monkeypatch):
    """ADR-0119 (user 07/11): the served app runs the configuration every T164-R number was
    measured on; the ADR-0113 profile it replaced stays available for the T163 harness."""
    from edu_law_rag.retrieval.hierarchical_rag.operators import HierarchicalRAGRankingProfile
    from edu_law_rag.workflow.contracts import Route
    from edu_law_rag.workflow.evidence_selection import ReasoningMode
    from edu_law_rag.workflow.runtime import (
        ADR_0113_PROFILE_ENVIRONMENT,
        BEST_PROFILE_ENVIRONMENT,
        RESEARCH_PROFILE_ENVIRONMENT,
        deployment_environment,
        profile_overrides,
    )

    assert BEST_PROFILE_ENVIRONMENT is RESEARCH_PROFILE_ENVIRONMENT
    best = _captured_profiles(monkeypatch, deployment_environment({}))
    assert best['router_profile'].value == 'V14_ENSEMBLE'  # ADR-0132
    assert best['hierarchical_rag_profile'].value == 'GRAPH_NATIVE_V1'
    assert best['hierarchical_rag_answer_profile'].value == 'LEGACY'
    assert best['grounded_answer_profile'].value == 'COMPACT_V2'
    assert best['hybrid_profile'].value == 'FAMILY_V1'
    assert best['evidence_unit_profile'].value == 'ARTICLE_MERGE_V1'
    assert best['clarification_profile'].value == 'APPLICABILITY_V1'
    assert best['answer_context_bytes'] == 6000  # ADR-0132
    assert best['consistency'].value == 'USC_K3_V1'  # ADR-0132: K3 on (off in freeze-20261118)
    assert best['consistency_routes'] == (Route.HIERARCHICAL_RAG,)
    assert best['default_reasoning_mode'] is ReasoningMode.DEEP
    assert best['clarification_response'] is False
    assert best['scope_guard'].value == 'CORPUS_V2'  # F65 (user 07/12): refusal before routing
    assert best['not_regulated'].value == 'ABSTAIN_V1'
    ranking = best['hierarchical_rag_ranking']
    assert ranking.profile is HierarchicalRAGRankingProfile.GRAPH_PRIOR_V1 and ranking.graph_pool
    # ADR-0132 (user 18/11): Graph v3 is r4e; every other data release stays r3.
    graph_v3 = RESEARCH_PROFILE_ENVIRONMENT['ADAPTIVE_GRAPH_V3_RELEASE']
    assert graph_v3.endswith('-curated-r4e-20261118')
    assert all(value.endswith('-curated-r3-20261030') for key, value in
               RESEARCH_PROFILE_ENVIRONMENT.items()
               if value.startswith('data/indexes/') and key != 'ADAPTIVE_GRAPH_V3_RELEASE')
    assert deployment_environment({'ADAPTIVE_ROUTER_PROFILE': 'LEGACY'})[
        'ADAPTIVE_ROUTER_PROFILE'] == 'LEGACY'
    assert set(deployment_environment({'OTHER': 'x'})) == {*RESEARCH_PROFILE_ENVIRONMENT, 'OTHER'}
    assert profile_overrides({'ADAPTIVE_ROUTER_PROFILE': 'V4', 'OTHER': 'x',
                              'ADAPTIVE_GRAPH_WALK': 'ANCHORS_COMPACT_V2'}) == (
        'ADAPTIVE_ROUTER_PROFILE',)
    assert ADR_0113_PROFILE_ENVIRONMENT['ADAPTIVE_ROUTER_PROFILE'] == 'V4'
    assert (
        ADR_0113_PROFILE_ENVIRONMENT["ADAPTIVE_HIERARCHICAL_RAG_ANSWER_PROFILE"] == "PLAN_SOLVE_V1"
    )


def test_reasoning_mode_and_consistency_routes_flags_are_validated(tmp_path):
    from edu_law_rag.providers.chat import ProviderSettingsError

    with pytest.raises(ProviderSettingsError, match='Invalid ADAPTIVE_REASONING_MODE'):
        build_workflow_runtime(tmp_path, {'ADAPTIVE_REASONING_MODE': 'FAST'})


def test_factory_defaults_stay_legacy_for_experiment_harnesses(monkeypatch):
    legacy = _captured_profiles(monkeypatch, {})
    assert legacy['router_profile'].value == 'LEGACY'
    assert legacy['hierarchical_rag_answer_profile'].value == 'LEGACY'
    assert legacy['hierarchical_rag_ranking'] is None


def test_runtime_rejects_settings_named_before_the_hierarchical_rag_rename(tmp_path):
    from edu_law_rag.providers.chat import ProviderSettingsError
    from edu_law_rag.workflow.runtime import build_workflow_runtime

    with pytest.raises(ProviderSettingsError, match="ADAPTIVE_BOOKRAG_PROFILE"):
        build_workflow_runtime(tmp_path, {"ADAPTIVE_BOOKRAG_PROFILE": "GRAPH_NATIVE_V1"})
