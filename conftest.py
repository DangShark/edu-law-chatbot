"""Repository-wide pytest hooks: the temporary folder and tests that read local-only folders.

The Tree, the HierarchicalRAG indexes, the graph releases, the archived reports and the project
docs are kept on the author's machine and are not in Git (README, "Kiểm thử"). On a fresh clone
the tests that open them cannot run:

- a test that fails with ``FileNotFoundError`` for a path inside one of these folders is reported
  as a skip naming the folder, but only when the folder itself is absent: on a machine that has
  the folder, a missing file under it is still a failure;
- a test that needs a folder in another way (a configuration check, a CLI exit code) declares it
  with ``@pytest.mark.local_artifacts("data/indexes", ...)`` and is skipped when one is absent.
"""

from __future__ import annotations

from pathlib import Path

import pytest

pytest_plugins = ("pytester",)  # used by the tests of these hooks (test_local_artifact_skip.py)

# Folders listed in .gitignore whose files are read by tests.
LOCAL_ONLY_DIRS = (
    "data/processed",
    "data/indexes",
    "data/interim_markdown",
    "data/graph_extraction",
    "data/model_cache",
    "data/reports",
    "output",
    "docs",
)


def _skip_reason(folder: str) -> str:
    return f"needs the local folder {folder}/ (not in Git, see README)"


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers",
        "local_artifacts(*folders): skip when one of these local-only folders is absent",
    )
    # ``--basetemp=tmp/pytest`` (pyproject) needs ``tmp/``, which a fresh clone does not have.
    basetemp = config.option.basetemp
    if basetemp:
        base = Path(basetemp)
        if not base.is_absolute():
            base = config.invocation_params.dir / base
        base.parent.mkdir(parents=True, exist_ok=True)


def pytest_runtest_setup(item: pytest.Item) -> None:
    for mark in item.iter_markers("local_artifacts"):
        for folder in mark.args:
            if not (item.config.rootpath / folder).exists():
                pytest.skip(_skip_reason(folder))


def missing_local_folder(error: BaseException, root: Path) -> str | None:
    """The local-only folder (relative to the pytest ``root``) whose absence caused ``error``.

    A relative file name is resolved against the working directory, as the failed open did."""
    seen: set[int] = set()
    current: BaseException | None = error
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        if isinstance(current, FileNotFoundError) and current.filename is not None:
            path = Path(str(current.filename))
            if not path.is_absolute():
                path = Path.cwd() / path
            for folder in LOCAL_ONLY_DIRS:
                base = root / folder
                if (path == base or base in path.parents) and not base.exists():
                    return folder
        current = current.__cause__ or current.__context__
    return None


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo[None]):  # type: ignore[no-untyped-def]
    outcome = yield
    report = outcome.get_result()
    if report.when not in ("setup", "call") or not report.failed or call.excinfo is None:
        return
    folder = missing_local_folder(call.excinfo.value, item.config.rootpath)
    if folder is None:
        return
    path, line, _ = item.location
    report.outcome = "skipped"
    report.longrepr = (path, (line or 0) + 1, f"Skipped: {_skip_reason(folder)}")
