"""Authored source inventories must cover new files without reading credentials."""

import hashlib
import json
from pathlib import Path

import pytest
from edu_law_eval import branch_ablation_protocol
from edu_law_eval.benchmark_paths import GOLD_360_V1


def create(root: Path, relative: str, content: str = "synthetic source") -> Path:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def test_authored_inventory_hashes_all_source_roots_and_config_formats(tmp_path):
    names = (
        "packages/rag_engine/src/edu_law_rag/runtime.py",
        "packages/eval_harness/src/edu_law_eval/runner.py",
        "packages/query_api/src/edu_law_api/app.py",
        "packages/data_pipeline/src/edu_law_data/source.py",
        "apps/api/main.py", "configs/workflow.yaml", "configs/other.yml",
        "configs/nested/model.json",
    )
    files = [create(tmp_path, name, name) for name in names]
    expected = {
        str(path.resolve()): hashlib.sha256(path.read_bytes()).hexdigest() for path in files
    }
    result = branch_ablation_protocol.authored_inputs(tmp_path)
    assert result == expected
    assert list(result) == sorted(result)
    assert branch_ablation_protocol.authored_inputs(tmp_path) == result


def test_content_drift_changes_hash_without_changing_inventory_membership(tmp_path):
    path = create(tmp_path, "packages/rag_engine/src/new.py", "before")
    before = branch_ablation_protocol.authored_inputs(tmp_path)
    path.write_text("after", encoding="utf-8")
    after = branch_ablation_protocol.authored_inputs(tmp_path)
    assert before.keys() == after.keys()
    assert before[str(path.resolve())] != after[str(path.resolve())]


def test_new_untracked_runtime_file_is_not_silently_excluded(tmp_path):
    first = create(tmp_path, "apps/api/original.py")
    before = branch_ablation_protocol.authored_inputs(tmp_path)
    added = create(tmp_path, "packages/eval_harness/src/untracked_module.py")
    after = branch_ablation_protocol.authored_inputs(tmp_path)
    assert set(before) == {str(first.resolve())}
    assert set(after) == {str(first.resolve()), str(added.resolve())}


def test_inventory_excludes_credentials_generated_bytecode_and_external_caches(tmp_path):
    kept = create(tmp_path, "packages/rag_engine/src/kept.py")
    # These are synthetic sentinels inside pytest tmp_path, never real .env files.
    for name in (
        ".env", "configs/.env", "packages/rag_engine/src/.env",
        "packages/rag_engine/src/__pycache__/kept.cpython-312.pyc",
        "tmp/cache/generated.py", ".venv/Lib/cache.py",
    ):
        create(tmp_path, name, "synthetic excluded sentinel")
    assert branch_ablation_protocol.authored_inputs(tmp_path) == {
        str(kept.resolve()): hashlib.sha256(kept.read_bytes()).hexdigest(),
    }


def test_explicit_noncode_contract_is_included_in_same_source_inventory(tmp_path):
    source = create(tmp_path, "apps/api/main.py")
    contract = create(tmp_path, "docs/evaluation/locked-protocol.md", "approved contract")
    result = branch_ablation_protocol.authored_inputs(tmp_path, extra_files=(contract,))
    assert set(result) == {str(source.resolve()), str(contract.resolve())}
    assert result[str(contract.resolve())] == hashlib.sha256(contract.read_bytes()).hexdigest()


@pytest.mark.parametrize("name", [".env", "configs/.env"])
def test_explicit_credential_path_is_rejected_not_hashed(tmp_path, name):
    sentinel = create(tmp_path, name, "synthetic sentinel, not a credential")
    with pytest.raises(ValueError):
        branch_ablation_protocol.authored_inputs(tmp_path, extra_files=(sentinel,))


def test_explicit_path_escape_is_rejected_before_any_hashing(tmp_path):
    root = tmp_path / "workspace"
    root.mkdir()
    outside = create(tmp_path, "outside-contract.md")
    with pytest.raises(ValueError):
        branch_ablation_protocol.authored_inputs(root, extra_files=(outside,))


def test_explicit_missing_input_cannot_disappear_from_freeze(tmp_path):
    with pytest.raises((ValueError, FileNotFoundError)):
        branch_ablation_protocol.authored_inputs(
            tmp_path, extra_files=(tmp_path / "docs/missing-contract.md",),
        )


def test_source_symlink_is_rejected_even_when_target_stays_in_workspace(tmp_path, monkeypatch):
    target = create(tmp_path, "source-original.py")
    link = tmp_path / "apps/api/linked.py"
    link.parent.mkdir(parents=True)
    try:
        link.symlink_to(target)
    except OSError:
        # Exercise the same guard on accounts without Windows symlink privilege.
        link.write_text("synthetic link marker", encoding="utf-8")
        original = Path.is_symlink
        monkeypatch.setattr(Path, "is_symlink", lambda path: path == link or original(path))
    with pytest.raises(ValueError):
        branch_ablation_protocol.authored_inputs(tmp_path)


def test_explicit_symlink_to_external_input_is_rejected(tmp_path, monkeypatch):
    root = tmp_path / "workspace"
    root.mkdir()
    target = create(tmp_path, "outside.md")
    link = root / "contract.md"
    try:
        link.symlink_to(target)
    except OSError:
        link.write_text("synthetic link marker", encoding="utf-8")
        original = Path.is_symlink
        monkeypatch.setattr(Path, "is_symlink", lambda path: path == link or original(path))
    with pytest.raises(ValueError):
        branch_ablation_protocol.authored_inputs(root, extra_files=(link,))
def test_authored_inventory_rejects_symlinked_source_directory(tmp_path, monkeypatch):
    folder = tmp_path / "packages/rag_engine/src/hidden"
    folder.mkdir(parents=True)
    (folder / "module.py").write_text("value = 1\n", encoding="utf-8")
    original = type(folder).is_symlink
    monkeypatch.setattr(type(folder), "is_symlink",
                        lambda path: path == folder or original(path))
    with pytest.raises(ValueError):
        branch_ablation_protocol.authored_inputs(tmp_path)


def locked_fixture(tmp_path, monkeypatch):
    module = branch_ablation_protocol
    create(tmp_path, "packages/rag_engine/src/runtime.py", "synthetic = True")
    names = [module.APPROVAL, module.PROTOCOL_DOC, "pyproject.toml", "uv.lock",
             "tmp/consolidation/t113d-final-20261014/verification.json",
             GOLD_360_V1.as_posix(), "data/processed/clean-tree-v1-1.json",
             module.PROTOCOL_DIR + "/bootstrap-common/protocol-manifest.json",
             module.PROTOCOL_DIR + "/bootstrap-common/protocol.md",
             module.PROTOCOL_DIR + "/bootstrap-common/sample/sample.json"]
    extra = tuple(create(tmp_path, name) for name in names)
    sample = extra[-1]
    cases = [{"caseId": f"case-{index}", "caseType": "DIRECT" if index % 2 == 0
              else "SCENARIO_CALCULATION"} for index in range(50)]
    monkeypatch.setattr(module, "SAMPLE_SHA", hashlib.sha256(sample.read_bytes()).hexdigest())
    monkeypatch.setattr(module, "load_candidate_cases", lambda path: cases)
    manifest = {
        "schemaVersion": "branch-ablation-freeze-v1", "approval": module.APPROVAL,
        "policy": module.POLICY, "variants": list(module.VARIANTS),
        "authoredInputHashes": module.authored_inputs(tmp_path),
        "inputHashes": module.authored_inputs(tmp_path, extra),
        "smokePairs": module.ablation_pairs(cases, smoke=True),
        "developmentPairs": module.ablation_pairs(cases),
    }
    return manifest


def test_valid_frozen_recipe_is_accepted_before_testing_omissions(tmp_path, monkeypatch):
    manifest = locked_fixture(tmp_path, monkeypatch)
    create(tmp_path, branch_ablation_protocol.PROTOCOL_DIR + "/freeze.json", json.dumps(manifest))
    assert branch_ablation_protocol.validate_branch_protocol(tmp_path) == manifest


@pytest.mark.parametrize("omission", ["authored", "approval"])
def test_freeze_cannot_omit_mandatory_source_or_approval_hash(tmp_path, monkeypatch, omission):
    module = branch_ablation_protocol
    manifest = locked_fixture(tmp_path, monkeypatch)
    path = (next(iter(manifest["authoredInputHashes"])) if omission == "authored" else
            str((tmp_path / module.APPROVAL).resolve()))
    manifest["inputHashes"].pop(path)
    create(tmp_path, module.PROTOCOL_DIR + "/freeze.json", json.dumps(manifest))
    with pytest.raises(ValueError):
        module.validate_branch_protocol(tmp_path)

