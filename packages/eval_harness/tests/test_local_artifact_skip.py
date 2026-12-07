"""F62.1: the repository conftest turns a failure caused by an absent local artifact folder into a
skip, and leaves every other failure a failure."""

from pathlib import Path

import pytest

CONFTEST = Path(__file__).resolve().parents[3] / "conftest.py"


def _use_repository_conftest(pytester: pytest.Pytester) -> None:
    # Its own ini file makes the inner session's rootdir the pytester folder, not this repository.
    pytester.makeini("[pytest]\n")
    pytester.makeconftest(CONFTEST.read_text(encoding="utf-8"))


def test_a_test_needing_an_absent_artifact_folder_is_skipped(pytester: pytest.Pytester) -> None:
    _use_repository_conftest(pytester)
    pytester.makepyfile(
        test_reads_artifacts="""
        from pathlib import Path

        import pytest


        def test_reads_an_index():
            Path("data/indexes/release/manifest.json").read_text()


        @pytest.fixture
        def tree():
            return Path("data/processed/clean-tree.json").read_text()


        def test_fixture_reads_the_tree(tree):
            assert tree


        def test_wrapped_error():
            try:
                Path("output/archives/report.json").read_text()
            except FileNotFoundError as error:
                raise ValueError("cannot load the archived report") from error
        """
    )
    result = pytester.runpytest("-rs")
    result.assert_outcomes(skipped=3)
    result.stdout.fnmatch_lines(["*needs the local folder data/indexes/*"])


def test_other_failures_stay_failures(pytester: pytest.Pytester) -> None:
    _use_repository_conftest(pytester)
    (pytester.path / "data" / "indexes").mkdir(parents=True)
    pytester.makepyfile(
        test_still_fails="""
        from pathlib import Path


        def test_file_missing_in_an_existing_artifact_folder():
            Path("data/indexes/missing.json").read_text()


        def test_file_missing_outside_the_artifact_folders():
            Path("configs/missing.yaml").read_text()


        def test_plain_failure():
            assert 1 == 2
        """
    )
    pytester.runpytest().assert_outcomes(failed=3)


def test_the_marker_skips_only_when_a_declared_folder_is_absent(
    pytester: pytest.Pytester,
) -> None:
    _use_repository_conftest(pytester)
    (pytester.path / "data" / "processed").mkdir(parents=True)
    pytester.makepyfile(
        test_marked="""
        import pytest


        @pytest.mark.local_artifacts("data/indexes")
        def test_needs_indexes():
            raise RuntimeError("runs only when data/indexes exists")


        @pytest.mark.local_artifacts("data/processed")
        def test_needs_processed():
            assert False, "data/processed exists, so this runs and fails"
        """
    )
    result = pytester.runpytest("-rs", "--strict-markers")
    result.assert_outcomes(skipped=1, failed=1)
    result.stdout.fnmatch_lines(["*needs the local folder data/indexes/*"])


def test_a_basetemp_under_a_missing_folder_works(pytester: pytest.Pytester) -> None:
    _use_repository_conftest(pytester)
    pytester.makepyfile(
        test_uses_tmp_path="""
        def test_writes(tmp_path):
            (tmp_path / "x.txt").write_text("ok")
        """
    )
    assert not (pytester.path / "tmp").exists()
    pytester.runpytest("--basetemp=tmp/pytest").assert_outcomes(passed=1)
