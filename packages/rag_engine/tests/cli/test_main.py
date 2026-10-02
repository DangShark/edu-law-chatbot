import importlib
from pathlib import Path
from types import SimpleNamespace

import pytest
from edu_law_rag.cli import main

entity_commands = importlib.import_module("edu_law_rag.cli.entity_commands")
graph_commands = importlib.import_module("edu_law_rag.cli.graph_commands")
relation_commands = importlib.import_module("edu_law_rag.cli.relation_commands")


def test_entity_smoke_requires_explicit_live_confirmation(
    capsys: pytest.CaptureFixture[str],
) -> None:
    exit_code = main(["extract-entity-smoke"])

    captured = capsys.readouterr()
    assert exit_code == 2
    assert "--confirm-live-api" in captured.err


def test_workflow_provider_smoke_requires_explicit_live_confirmation(
    capsys: pytest.CaptureFixture[str],
) -> None:
    exit_code = main(["workflow-provider-smoke"])

    captured = capsys.readouterr()
    assert exit_code == 2
    assert "--confirm-live-api" in captured.err


def test_workflow_route_report_requires_separate_eighteen_call_confirmation(
    capsys: pytest.CaptureFixture[str],
) -> None:
    exit_code = main(["workflow-route-dev-report", "--output", "tmp/test-route.json"])

    captured = capsys.readouterr()
    assert exit_code == 2
    assert "--confirm-18-live-calls" in captured.err


def test_workflow_route_report_uses_shared_query_provider_factory(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    workflow_commands = importlib.import_module("edu_law_rag.cli.workflow_commands")
    captured: list[object] = []

    def fake_settings(values: object) -> object:
        captured.append(values)
        raise workflow_commands.ProviderSettingsError("stop-before-network")

    monkeypatch.setattr(workflow_commands, "load_dotenv", lambda **kwargs: None)
    monkeypatch.setattr(workflow_commands, "build_query_providers", fake_settings)
    assert (
        main(
            [
                "workflow-route-dev-report",
                "--confirm-18-live-calls",
                "--output",
                "tmp/test-route.json",
            ]
        )
        == 2
    )
    assert len(captured) == 1


@pytest.mark.parametrize(
    "destination", ["data/main_data/result.json", "../result.json", "tmp/existing.json"]
)
def test_route_report_rejects_unsafe_or_existing_output_before_provider(
    destination: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    workflow_commands = importlib.import_module("edu_law_rag.cli.workflow_commands")
    existing = tmp_path / "tmp/existing.json"
    existing.parent.mkdir()
    existing.write_text("preserve", encoding="utf-8")

    def forbidden(*args: object, **kwargs: object) -> None:
        pytest.fail("Invalid report destination must fail before secrets/network access")

    monkeypatch.setattr(workflow_commands, "load_dotenv", forbidden)
    monkeypatch.setattr(workflow_commands, "build_query_providers", forbidden)
    assert (
        main(
            [
                "workflow-route-dev-report",
                "--repository-root",
                str(tmp_path),
                "--confirm-18-live-calls",
                "--output",
                destination,
            ]
        )
        == 2
    )
    assert existing.read_text(encoding="utf-8") == "preserve"


def test_full_entity_extraction_requires_explicit_live_confirmation(
    capsys: pytest.CaptureFixture[str],
) -> None:
    exit_code = main(["extract-entities"])

    captured = capsys.readouterr()
    assert exit_code == 2
    assert "--confirm-live-api" in captured.err


def test_entity_failure_retry_requires_explicit_live_confirmation(
    capsys: pytest.CaptureFixture[str],
) -> None:
    exit_code = main(["retry-entity-failures"])

    captured = capsys.readouterr()
    assert exit_code == 2
    assert "--confirm-live-api" in captured.err


def test_relation_smoke_requires_explicit_live_confirmation(
    capsys: pytest.CaptureFixture[str],
) -> None:
    exit_code = main(["extract-relation-smoke"])

    captured = capsys.readouterr()
    assert exit_code == 2
    assert "--confirm-live-api" in captured.err


def test_entity_resolution_requires_explicit_live_confirmation(
    capsys: pytest.CaptureFixture[str],
) -> None:
    exit_code = main(["review-entity-identities"])

    captured = capsys.readouterr()
    assert exit_code == 2
    assert "--confirm-live-api" in captured.err


def test_isolate_review_requires_explicit_live_confirmation(
    capsys: pytest.CaptureFixture[str],
) -> None:
    exit_code = main(["review-isolates-v4"])

    captured = capsys.readouterr()
    assert exit_code == 2
    assert "--confirm-live-api" in captured.err


def test_isolate_repair_publication_requires_explicit_confirmation(
    capsys: pytest.CaptureFixture[str],
) -> None:
    exit_code = main(["apply-isolate-repairs-v4"])

    captured = capsys.readouterr()
    assert exit_code == 2
    assert "--confirm-publication" in captured.err


def test_ownership_repair_publication_requires_explicit_confirmation(
    capsys: pytest.CaptureFixture[str],
) -> None:
    exit_code = main(["apply-ownership-repairs-v4"])

    captured = capsys.readouterr()
    assert exit_code == 2
    assert "--confirm-publication" in captured.err


def test_consolidate_entities_reports_candidates_and_closed_coverage(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[dict[str, Path]] = []

    def fake_build(**paths: Path) -> tuple[object, object]:
        calls.append(paths)
        return (
            SimpleNamespace(raw_candidate_count=900, candidate_count=700),
            SimpleNamespace(target_count=2950, decision_counts={"ENTITY_REVIEW": 4}),
        )

    monkeypatch.setattr(entity_commands, "build_closed_entity_candidate_set", fake_build)

    exit_code = main(
        [
            "consolidate-entities",
            "--repository-root",
            str(tmp_path),
        ]
    )

    captured = capsys.readouterr()
    assert exit_code == 0
    assert calls[0]["extraction_report_path"].name == "entity-full-v4.json"
    assert calls[0]["candidate_output_path"].name == "entity-candidates-v4.json"
    assert calls[0]["disposition_output_path"].name == "entity-dispositions-v4.json"
    assert '"targetCount": 2950' in captured.out


def test_prepare_entity_identity_source_v4_is_offline(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[dict[str, Path]] = []

    def fake_build(**paths: Path) -> object:
        calls.append(paths)
        return SimpleNamespace(
            base_entity_count=839,
            retained_base_entity_count=500,
            retired_base_entity_count=339,
            approved_candidate_count=942,
            rejected_candidate_count=3,
            exact_id_merge_count=300,
            output_entity_count=1481,
            unresolved_disposition_count=16,
        )

    monkeypatch.setattr(entity_commands, "build_entity_identity_source_v4", fake_build)

    exit_code = main(
        [
            "prepare-entity-identity-source-v4",
            "--repository-root",
            str(tmp_path),
        ]
    )

    captured = capsys.readouterr()
    assert exit_code == 0
    assert calls[0]["base_canonical_path"].name == "canonical-entities-v2.json"
    assert calls[0]["semantic_review_path"].name == "entity-review-final-v4.json"
    assert calls[0]["graph_output_path"].name == "entity-identity-source-v4.json"
    assert '"outputEntityCount": 1481' in captured.out


def test_consolidate_relations_is_offline_and_reports_counts(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[Path, Path]] = []

    def fake_build(
        *,
        extraction_report_path: Path,
        output_path: Path,
        repository_root: Path,
    ) -> object:
        assert repository_root == tmp_path.resolve()
        calls.append((extraction_report_path, output_path))
        return SimpleNamespace(
            source_context_count=167,
            raw_candidate_count=80,
            candidate_count=72,
        )

    monkeypatch.setattr(relation_commands, "build_relation_candidate_set", fake_build)

    exit_code = main(
        [
            "consolidate-relations",
            "--repository-root",
            str(tmp_path),
            "--report",
            "relation-full.json",
            "--output",
            "relation-candidates.json",
        ]
    )

    captured = capsys.readouterr()
    assert exit_code == 0
    assert calls == [
        (
            (tmp_path / "relation-full.json").resolve(),
            (tmp_path / "relation-candidates.json").resolve(),
        )
    ]
    assert '"candidateCount": 72' in captured.out


def test_visualize_graph_is_offline_and_reports_topology(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    fixture = next(
        parent / "fixtures/entity-graph-v1.json"
        for parent in Path(__file__).resolve().parents
        if (parent / "fixtures").is_dir()
    )
    graph_path = tmp_path / "output/archives/legacy-processed/clean-graph.json"
    graph_path.parent.mkdir(parents=True)
    graph_path.write_text(fixture.read_text(encoding="utf-8"), encoding="utf-8")

    exit_code = main(["visualize-graph", "--repository-root", str(tmp_path)])

    captured = capsys.readouterr()
    assert exit_code == 0
    assert '"nodeCount": 2' in captured.out
    assert (tmp_path / "data/reports/clean-graph-topology.json").is_file()
    assert (tmp_path / "data/reports/clean-graph-visualization.html").is_file()


def test_audit_graph_quality_is_offline_and_reports_layered_counts(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[dict[str, Path]] = []

    def fake_build(**paths: Path) -> object:
        calls.append(paths)
        return SimpleNamespace(
            status="PASS",
            tree=SimpleNamespace(node_count=1513, isolated_node_count=0),
            graph=SimpleNamespace(
                entity_count=854,
                relation_count=869,
                full_isolated_entity_count=111,
                semantic_isolated_entity_count=565,
                structural_only_entity_count=454,
            ),
            mapping=SimpleNamespace(is_consistent=True),
            integrity=SimpleNamespace(is_consistent=True),
        )

    monkeypatch.setattr(graph_commands, "build_processed_artifact_quality_report", fake_build)

    exit_code = main(["audit-graph-quality", "--repository-root", str(tmp_path)])

    captured = capsys.readouterr()
    assert exit_code == 0
    assert calls == [
        {
            "clean_tree_path": (
                tmp_path / "output/archives/legacy-processed/clean-tree.json"
            ).resolve(),
            "graph_path": (
                tmp_path / "output/archives/legacy-processed/clean-graph.json"
            ).resolve(),
            "mapping_path": (
                tmp_path / "output/archives/legacy-processed/entity-tree-mapping.json"
            ).resolve(),
            "manifest_path": (
                tmp_path / "output/archives/legacy-processed/clean-graph.manifest.json"
            ).resolve(),
            "output_path": (tmp_path / "data/reports/processed-artifact-quality-v1.json").resolve(),
            "repository_root": tmp_path.resolve(),
        }
    ]
    assert '"semanticIsolatedEntities": 565' in captured.out


def test_audit_graph_quality_accepts_explicit_v5_tree(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[dict[str, Path]] = []

    def fake_build(**paths: Path) -> object:
        calls.append(paths)
        return SimpleNamespace(
            status="PASS",
            tree=SimpleNamespace(node_count=1513, isolated_node_count=0),
            graph=SimpleNamespace(
                entity_count=3001,
                relation_count=3550,
                full_isolated_entity_count=0,
                semantic_isolated_entity_count=0,
                structural_only_entity_count=0,
            ),
            mapping=SimpleNamespace(is_consistent=True),
            integrity=SimpleNamespace(is_consistent=True),
        )

    monkeypatch.setattr(graph_commands, "build_processed_artifact_quality_report", fake_build)
    assert main(
        [
            "audit-graph-quality",
            "--repository-root",
            str(tmp_path),
            "--clean-tree",
            "data/processed/clean-tree-v1-1.json",
        ]
    ) == 0
    assert calls[0]["clean_tree_path"] == (
        tmp_path / "data/processed/clean-tree-v1-1.json"
    ).resolve()


def test_finalize_entity_resolution_passes_explicit_review_gate(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[dict[str, object]] = []

    def fake_finalize(**arguments: object) -> object:
        calls.append(arguments)
        return SimpleNamespace(
            reviewer="fixture-reviewer",
            decisions=tuple(range(253)),
            rejected_entities=(1, 2, 3),
            additional_alias_suppressions=(1,),
        )

    monkeypatch.setattr(entity_commands, "finalize_entity_resolution_review", fake_finalize)

    exit_code = main(
        [
            "finalize-entity-resolution",
            "--repository-root",
            str(tmp_path),
            "--reviewer",
            "fixture-reviewer",
            "--confirm-review",
        ]
    )

    captured = capsys.readouterr()
    assert exit_code == 0
    assert calls[0]["confirmed"] is True
    assert calls[0]["reviewer"] == "fixture-reviewer"
    assert calls[0]["source_graph_path"] == (
        tmp_path / "output/archives/legacy-processed/clean-graph.json"
    ).resolve()
    assert '"decisionCount": 253' in captured.out


def test_publish_canonical_entities_reports_identity_counts(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[dict[str, Path]] = []

    def fake_publish(**paths: Path) -> tuple[object, object]:
        calls.append(paths)
        return (
            SimpleNamespace(
                entities=tuple(range(839)),
                rejected_entity_ids=(1, 2, 3),
                ambiguous_phrases=tuple(range(5)),
            ),
            SimpleNamespace(redirects=tuple(range(12))),
        )

    monkeypatch.setattr(entity_commands, "publish_canonical_entity_set", fake_publish)

    exit_code = main(["publish-canonical-entities", "--repository-root", str(tmp_path)])

    captured = capsys.readouterr()
    assert exit_code == 0
    assert (
        calls[0]["case_manifest_path"]
        == (tmp_path / "data/graph_extraction/entity-identity-cases-v1.json").resolve()
    )
    assert '"canonicalEntityCount": 839' in captured.out
    assert '"redirectCount": 12' in captured.out
