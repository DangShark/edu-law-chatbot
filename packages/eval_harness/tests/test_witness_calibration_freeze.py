import json

import pytest
from edu_law_eval.answer_judge import JudgeInstructionProfile
from edu_law_eval.calibration_freeze import freeze_calibration_review, validate_frozen_calibration
from test_calibration_freeze import Sources
from test_calibration_freeze import inputs as calibration_inputs


@pytest.fixture(name="inputs")
def witness_inputs(tmp_path):
    return calibration_inputs.__wrapped__(tmp_path)


def freeze_witness(paths, checklist):
    root, packet, review, authority, output = paths
    return freeze_calibration_review(
        repository_root=root,
        input_dir=packet,
        review_path=review,
        authorization_path=authority,
        output_dir=output,
        sources=Sources(),
        instruction_profile=JudgeInstructionProfile.ANSWER_WITNESS_V3,
        required_claims_path=checklist,
    )


def checklist(paths):
    path = paths[0] / "tmp/checklists.json"
    path.write_text(
        json.dumps(
            {f"cal-{i + 1:03d}": [{"claimId": "C1", "text": "Reference"}] for i in range(32)}
        ),
        encoding="utf8",
    )
    return path


def test_witness_freeze_requires_external_checklist_before_inference(inputs):
    with pytest.raises(ValueError, match="checklist"):
        freeze_witness(inputs, None)
    assert not inputs[-1].exists()


def test_witness_freeze_hashes_literal_checklist_and_keeps_historical_input(inputs):
    path = checklist(inputs)
    old_input = (inputs[1] / "blind-inputs.json").read_bytes()
    manifest = freeze_witness(inputs, path)
    assert "required-claims.json" in manifest["files"]
    state = validate_frozen_calibration(
        repository_root=inputs[0],
        frozen_dir=inputs[-1],
        sources=Sources(),
        allow_delegated_ai=True,
        instruction_profile=JudgeInstructionProfile.ANSWER_WITNESS_V3,
    )
    assert state.required_claims["cal-001"][0].claim_id == "C1"
    assert (inputs[1] / "blind-inputs.json").read_bytes() == old_input
    path.write_text(path.read_text(encoding="utf8") + " ", encoding="utf8")
    with pytest.raises(ValueError, match="checklist"):
        validate_frozen_calibration(
            repository_root=inputs[0],
            frozen_dir=inputs[-1],
            sources=Sources(),
            allow_delegated_ai=True,
            instruction_profile=JudgeInstructionProfile.ANSWER_WITNESS_V3,
        )


@pytest.mark.parametrize("kind", ["missing-case", "extra-case", "duplicate-id"])
def test_checklist_bijection_rejected_before_creating_frozen_output(inputs, kind):
    path = checklist(inputs)
    rows = json.loads(path.read_text(encoding="utf8"))
    if kind == "missing-case":
        rows.pop("cal-001")
    elif kind == "extra-case":
        rows["extra"] = rows["cal-001"]
    else:
        rows["cal-001"] *= 2
    path.write_text(json.dumps(rows), encoding="utf8")
    with pytest.raises(ValueError, match="checklist"):
        freeze_witness(inputs, path)
    assert not inputs[-1].exists()


def test_variant_questions_need_case_owned_checklist_not_family_answer(inputs):
    from edu_law_eval.calibration_freeze import prepare_reference_checklists

    root, packet, review, authority, out = inputs
    freeze_calibration_review(repository_root=root, input_dir=packet, review_path=review,
        authorization_path=authority, output_dir=out, sources=Sources(),
        instruction_profile=JudgeInstructionProfile.EXPLICIT_FRAMEWORK_V2)
    recipe = root / 'tmp/recipe.json'
    recipe.write_text(json.dumps({f'family-{i}': [{'claimId': 'C1', 'text': 'Reference'}]
                                 for i in range(8)}), encoding='utf8')
    with pytest.raises(ValueError, match='Variant'):
        prepare_reference_checklists(repository_root=root, frozen_dir=out, recipe_path=recipe,
            output_path=root / 'tmp/new-checklist.json', sources=Sources())
    assert not (root / 'tmp/new-checklist.json').exists()


def test_witness_run_cannot_reset_budget_via_another_output_directory(inputs):
    from edu_law_eval.judge_calibration_run import run_frozen_judge_calibration

    path = checklist(inputs)
    freeze_witness(inputs, path)
    class Provider:
        model = 'deepseek-flash'
        temperature = 0
        max_tokens = 2048
        thinking = 'disabled'
        calls = 0
        def complete_json(self, messages):
            self.calls += 1
            index = int(json.loads(messages[1].content)['question'].removeprefix('Question'))
            positive = index % 4 < 2
            return json.dumps({'citationScore': 1, 'reasoningScore': 1,
                'conclusionScore': int(positive), 'citationReason': 'Rule',
                'reasoningReason': 'Reason', 'conclusionReason': 'Answer',
                'errorType': None if positive else 'OMISSION',
                'requiredClaims': [{'claimId': 'C1', 'status': 'PRESENT' if positive else 'ABSENT',
                    'start': 0 if positive else None, 'end': 6 if positive else None,
                    'text': 'Answer' if positive else ''}]})
    provider = Provider()
    root, _, _, _, frozen_dir = inputs
    kwargs = dict(repository_root=root, frozen_dir=frozen_dir, provider=provider, sources=Sources(),
        confirm_live_api=True, allow_delegated_ai=True,
        instruction_profile=JudgeInstructionProfile.ANSWER_WITNESS_V3)
    report = run_frozen_judge_calibration(**kwargs, output_dir=root / 'tmp/run')
    assert report['gate'] == 'PASS' and provider.calls == 32
    with pytest.raises(FileExistsError):
        run_frozen_judge_calibration(**kwargs, output_dir=root / 'tmp/reset')
    assert provider.calls == 32 and not (root / 'tmp/reset').exists()
