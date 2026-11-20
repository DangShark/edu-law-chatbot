import hashlib
import json
from pathlib import Path

import pytest
from edu_law_eval.benchmark_paths import GOLD_360_V1
from edu_law_eval.development_protocol import freeze_development_protocol, validate_run_pairs

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / GOLD_360_V1


@pytest.fixture
def inputs(tmp_path: Path) -> tuple[Path, Path, Path, Path]:
    source = tmp_path / "candidates.json"
    source.write_bytes(SOURCE.read_bytes())
    protocol = tmp_path / "protocol.md"
    protocol.write_text("Development protocol pending review.\n", encoding="utf-8")
    return tmp_path, source, protocol, tmp_path / "tmp/protocol"


def freeze(inputs: tuple[Path, Path, Path, Path]) -> dict[str, object]:
    root, source, protocol, output = inputs
    return freeze_development_protocol(
        repository_root=root,
        candidate_path=source,
        protocol_path=protocol,
        output_dir=output,
    )


def test_freeze_reuses_stratified_sampler_and_pins_eligibility_without_outcomes(
    inputs: tuple[Path, Path, Path, Path],
) -> None:
    manifest = freeze(inputs)
    assert freeze(inputs) == manifest
    output = inputs[-1]
    stored = json.loads((output / "protocol-manifest.json").read_text("utf-8"))
    assert stored == manifest
    assert manifest["status"] == "DEVELOPMENT_PROTOCOL_PENDING_REVIEW"
    assert manifest["heldOut"] is False and manifest["humanReviewed"] is False
    assert manifest["denominators"] == {"allCases": 50, "grounded": 45, "nonGrounded": 5}
    # Proportional to the live benchmark composition (360 cases since ADR-0108/T153D).
    assert manifest["allocation"] == {
        "DIRECT": 12,
        "SYNTHESIS_COMPARISON": 13,
        "SCENARIO_CALCULATION": 20,
        "CLARIFICATION": 2,
        "INSUFFICIENT_EVIDENCE": 3,
    }
    assert len(manifest["caseIds"]) == len(manifest["familyIds"]) == 50
    assert manifest["scorerVersion"] == "2.2-fragment-visible-context"
    assert manifest["scorerSha256"] and manifest["judgePromptSha256"]
    assert (
        manifest["sampleSha256"]
        == hashlib.sha256((output / "sample/sample.json").read_bytes()).hexdigest()
    )
    assert manifest["queryProfile"]["provider"] == "EMPIRIOLABS"
    assert manifest["queryProfile"]["thinking"] is False
    assert manifest["judgeProfile"]["provider"] == "DEEPSEEK_API"
    assert manifest["judgeProfile"]["temperature"] == 0
    assert manifest["answerStage"] == "POST_VERIFIER"
    assert "API_KEY" not in json.dumps(manifest)


@pytest.mark.parametrize("changed", ["protocol", "source", "sample", "manifest"])
def test_drift_is_rejected_without_overwriting_locked_artifacts(
    inputs: tuple[Path, Path, Path, Path], changed: str
) -> None:
    freeze(inputs)
    _, source, protocol, output = inputs
    target = {
        "protocol": protocol,
        "source": source,
        "sample": output / "sample/sample.json",
        "manifest": output / "protocol-manifest.json",
    }[changed]
    target.write_bytes(target.read_bytes() + b" ")
    # Whitespace source/protocol/sample changes still count as integrity drift.
    before = (output / "protocol-manifest.json").read_bytes()
    with pytest.raises(ValueError, match="differ|drift"):
        freeze(inputs)
    assert (output / "protocol-manifest.json").read_bytes() == before


def test_cannot_freeze_protocol_after_results_exist(
    inputs: tuple[Path, Path, Path, Path],
) -> None:
    output = inputs[-1]
    output.mkdir(parents=True)
    (output / "case-results.jsonl").write_text("{}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="unexpected|result"):
        freeze(inputs)
    assert not (output / "protocol-manifest.json").exists()


def test_output_and_protocol_inputs_are_scoped_and_do_not_load_env(
    inputs: tuple[Path, Path, Path, Path],
) -> None:
    root, source, protocol, _ = inputs
    with pytest.raises(ValueError, match="tmp"):
        freeze_development_protocol(
            repository_root=root,
            candidate_path=source,
            protocol_path=protocol,
            output_dir=root / "outside",
        )
    env = root / ".env"
    env.write_text("TEST_ONLY=not-a-secret\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Markdown"):
        freeze_development_protocol(
            repository_root=root,
            candidate_path=source,
            protocol_path=env,
            output_dir=root / "tmp/new",
        )


@pytest.mark.parametrize("mutation", ["drop_error", "duplicate", "unexpected_method", "extra_case"])
def test_pair_audit_does_not_allow_dropping_errors_or_extra_pairs(
    inputs: tuple[Path, Path, Path, Path],
    mutation: str,
) -> None:
    manifest = freeze(inputs)
    pairs = [(method, case) for method in manifest["methods"] for case in manifest["caseIds"]]
    validate_run_pairs(manifest, pairs)
    if mutation == "drop_error":
        pairs.pop()
    elif mutation == "duplicate":
        pairs.append(pairs[0])
    elif mutation == "unexpected_method":
        pairs[0] = ("HIERARCHICAL_RAG_AS_GRAPH_BASELINE", pairs[0][1])
    else:
        pairs[0] = (pairs[0][0], "unknown-case")
    with pytest.raises(ValueError, match="pair"):
        validate_run_pairs(manifest, pairs)


def test_cli_freezes_offline_without_reading_env_or_constructing_http_clients(
    inputs: tuple[Path, Path, Path, Path],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    from edu_law_eval.cli import main

    def unexpected(*args: object, **kwargs: object) -> None:
        pytest.fail("Protocol freeze must not load dotenv or construct API clients")

    monkeypatch.setattr("httpx.Client", unexpected)
    monkeypatch.setattr("dotenv.load_dotenv", unexpected)
    root, source, protocol, output = inputs
    monkeypatch.chdir(root)
    monkeypatch.setattr(
        "sys.argv",
        [
            "edu-law-eval",
            "protocol-freeze",
            "--candidates",
            str(source),
            "--protocol",
            str(protocol),
            "--output-dir",
            str(output),
        ],
    )
    main()
    assert "DEVELOPMENT_PROTOCOL_PENDING_REVIEW" in capsys.readouterr().out
    assert (output / "protocol-manifest.json").exists()
