import hashlib
from pathlib import Path
from zipfile import ZipFile

from edu_law_eval.cli import _parser

REPO_ROOT = Path(__file__).resolve().parents[3]
REPORTS = REPO_ROOT / "data/reports"
ARCHIVED = REPO_ROOT / "output/archives/legacy-reports"

CURRENT_REPORTS = {
    "clean-graph-v4-2-topology.json",
    "clean-graph-v4-2-visualization.html",
    "clean-graph-v5-topology.json",
    "clean-graph-v5-visualization.html",
    "gold-pilot-20-candidates-qc-v1.md",
    "graph-v5-input-audit.json",
    "hierarchical-rag-pilot-v4-2.json",
    "hierarchical-rag-pilot-v4-2-control.json",
    "hierarchical-rag-pilot-v4-2-embedding-v1-2.json",
    "hierarchical-rag-pilot-v4-2-embedding-v1-2-repeat.json",
    "hierarchical-rag-pilot-v4-2-matched.json",
    "hierarchical-rag-pilot-v4-2-matched-comparison.json",
    "hierarchical-rag-pilot-v4-2-matched-repeat.json",
    "hierarchical-rag-pilot-v4-2-v5-matched-comparison.json",
    "hierarchical-rag-pilot-v5-matched.json",
    "hierarchical-rag-pilot-v5-matched-repeat.json",
    "processed-artifact-quality-v4-2.json",
    "processed-artifact-quality-v5.json",
    "workflow-route-dev-v1.json",
}


def test_current_report_directory_has_only_current_and_gold_reports() -> None:
    assert {path.name for path in REPORTS.iterdir() if path.is_file()} == CURRENT_REPORTS
    assert (REPORTS / "bookrag-v5/a905a8c1afba79f1/regulates-precision-v5.json").is_file()
    assert not (REPORTS / "_archive").exists()


def test_legacy_report_archive_keeps_r2_lock_inputs() -> None:
    files = {path.name for path in ARCHIVED.iterdir() if path.is_file()}
    assert len(files) == 35
    assert files.isdisjoint(CURRENT_REPORTS)
    assert {
        "hierarchical-rag-pilot.json",
        "hierarchical-rag-pilot-v4-1.json",
        "processed-artifact-quality-v4-1.json",
        "clean-graph-v4-1-topology.json",
        "hierarchical-rag-pilot-v4-v4-1-comparison.json",
    } <= files
    assert {
        path.name
        for path in (ARCHIVED / "_archive/cleanup-2026-08-30").iterdir()
        if path.is_file()
    } == {
        "hierarchical-rag-pilot-v4-1-rerun.json",
        "hierarchical-rag-pilot-v4-run1.json",
        "hierarchical-rag-pilot-v4-run2.json",
    }


def test_historical_pilot_cli_defaults_read_archive_and_write_temporary_output() -> None:
    parser = _parser()
    pilot = parser.parse_args(["hierarchical-pilot"])
    comparison = parser.parse_args(["compare-hierarchical-pilots"])

    assert pilot.output == Path("tmp/legacy-reports/hierarchical-rag-pilot.json")
    assert comparison.baseline == Path(
        "output/archives/legacy-reports/hierarchical-rag-pilot.json"
    )
    assert comparison.candidate == Path(
        "output/archives/legacy-reports/hierarchical-rag-pilot-v4.json"
    )
    assert comparison.output == Path(
        "tmp/legacy-reports/hierarchical-rag-pilot-v1-v4-comparison.json"
    )


def test_archived_reports_match_complete_backup_zip() -> None:
    backup = REPO_ROOT / "output/archives/legacy-reports-complete-2026-09-17.zip"
    with ZipFile(backup) as zipped:
        entries = [
            entry
            for entry in zipped.infolist()
            if not entry.filename.replace("\\", "/").endswith("/")
        ]
        assert len(entries) == 38
        for entry in entries:
            relative = Path(*entry.filename.replace("\\", "/").split("/"))
            archived = (ARCHIVED / relative).resolve()
            assert archived.is_relative_to(ARCHIVED.resolve())
            assert archived.is_file()
            assert hashlib.sha256(zipped.read(entry)).digest() == hashlib.sha256(
                archived.read_bytes()
            ).digest()
