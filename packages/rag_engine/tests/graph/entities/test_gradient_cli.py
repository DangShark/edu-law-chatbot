from edu_law_rag.cli.gradient_commands import _provider_limits
from edu_law_rag.cli.main import build_parser, main


def test_gradient_extraction_requires_explicit_live_opt_in(capsys):
    assert main(["gradient-v5-extract"]) == 2
    assert "allow-live" in capsys.readouterr().out


def test_gradient_er_requires_explicit_live_opt_in(capsys):
    assert main(["gradient-v5-er"]) == 2
    assert "allow-live" in capsys.readouterr().out


def test_gradient_review_requires_explicit_live_opt_in(capsys):
    assert main(["gradient-v5-review"]) == 2
    assert "allow-live" in capsys.readouterr().out


def test_gradient_ownership_requires_explicit_live_opt_in(capsys):
    assert main(["gradient-v5-ownership-extract"]) == 2
    assert "allow-live" in capsys.readouterr().out


def test_gradient_ownership_review_requires_explicit_live_opt_in(capsys):
    assert (
        main(
            [
                "gradient-v5-ownership-review",
                "--candidate-manifest",
                "candidate.json",
                "--ownership-run-manifest",
                "ownership.json",
            ]
        )
        == 2
    )
    assert "allow-live" in capsys.readouterr().out


def test_gradient_isolate_review_requires_explicit_live_opt_in(capsys):
    assert (
        main(
            [
                "gradient-v5-isolate-review",
                "--ownership-closure-manifest",
                "ownership-closure.manifest.json",
            ]
        )
        == 2
    )
    assert "allow-live" in capsys.readouterr().out


def test_gradient_isolate_relation_review_requires_explicit_live_opt_in(capsys):
    assert (
        main(
            [
                "gradient-v5-isolate-relation-review",
                "--ownership-closure-manifest",
                "ownership-closure.manifest.json",
            ]
        )
        == 2
    )
    assert "allow-live" in capsys.readouterr().out


def test_gradient_isolate_review_uses_its_locked_output_and_timeout_limits():
    assert _provider_limits("gradient-v5-isolate-review") == (32_768, 600)
    assert _provider_limits("gradient-v5-ownership-review") == (8192, 180)
    args = build_parser().parse_args(
        [
            "gradient-v5-isolate-review",
            "--ownership-closure-manifest",
            "ownership-closure.manifest.json",
        ]
    )
    assert args.workers == 4


def test_gradient_final_review_requires_explicit_proxy_confirmation(capsys):
    assert (
        main(
            [
                "gradient-v5-finalize-review",
                "--candidate-manifest",
                "data/graph_extraction/bookrag-v5/er-runs/example/candidate-manifest.json",
            ]
        )
        == 2
    )
    assert "confirm-review" in capsys.readouterr().out


def test_gradient_final_isolate_review_requires_explicit_proxy_confirmation(capsys):
    assert (
        main(
            [
                "gradient-v5-finalize-isolate-review",
                "--ownership-closure-manifest",
                "ownership-closure.manifest.json",
            ]
        )
        == 2
    )
    assert "confirm-review" in capsys.readouterr().out


def test_gradient_v5_publication_requires_explicit_confirmation(capsys):
    assert (
        main(
            [
                "gradient-v5-publish",
                "--ownership-closure-manifest",
                "ownership-closure.manifest.json",
                "--precision-review",
                "regulates-precision-v5.json",
            ]
        )
        == 2
    )
    assert "confirm-publication" in capsys.readouterr().out
