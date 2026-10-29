"""Benchmark v2.2: score-blind 300-case subset of v2.1 (0 LLM)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest
from edu_law_eval.benchmark_subset import (
    SUBSET_SCHEMA,
    select_subset,
    subset_split,
    trim_order,
)

ROOT = Path(__file__).resolve().parents[3]
V2_1 = ROOT / 'data/benchmarks/edu-law-benchmark-v2.1.json'
V2_2 = ROOT / 'data/benchmarks/edu-law-benchmark-v2.2.json'
SELECTION = ROOT / 'data/benchmarks/v2-authoring/subset-v2.2.json'


def _row(case_id: str, kind: str, family: str) -> dict[str, Any]:
    return {'caseId': case_id, 'questionFamilyId': family, 'reasoning': {'type': kind}}


ROWS = [_row('bench-001', 'L1_LOOKUP', 'f1'), _row('bench-002', 'R1_CROSS_DOCUMENT', 'f1'),
        _row('bench-003', 'L1_LOOKUP', 'f3'), _row('bench-004', 'L1_LOOKUP', 'f4'),
        _row('bench-005', 'R2_REFERENCE_EXCEPTION', 'f5'),
        _row('bench-006', 'R2_REFERENCE_EXCEPTION', 'f6')]


def _selection(**change: Any) -> dict[str, Any]:
    return {'schemaVersion': SUBSET_SCHEMA, 'targetSize': 3, 'removed': [
        {'caseId': 'bench-005', 'group': 'DEFECT', 'reason': 'gold sai'},
        {'caseId': 'bench-001', 'group': 'FAMILY_DUPLICATE', 'keeps': 'bench-002',
         'reason': 'trùng family'}],
        'seededTrim': {'seed': 7, 'counts': {'L1_LOOKUP': 1}}, **change}


def test_selection_removes_named_cases_then_trims_by_seed_in_original_order() -> None:
    kept, report = select_subset(ROWS, _selection(), ['bench-005'])
    first = min(('bench-003', 'bench-004'), key=lambda cid: trim_order(cid, 7))
    assert report['trimmed'] == [first]
    assert [r['caseId'] for r in kept] == [
        cid for cid in ('bench-002', 'bench-003', 'bench-004', 'bench-006') if cid != first]
    assert kept[0] is ROWS[1]
    assert report['removed'] == {'DEFECT': ['bench-005'], 'FAMILY_DUPLICATE': ['bench-001']}
    assert report['countsAfter'] == {
        'L1_LOOKUP': 1, 'R1_CROSS_DOCUMENT': 1, 'R2_REFERENCE_EXCEPTION': 1}


def _without_reason() -> dict[str, Any]:
    selection = _selection()
    selection['removed'][0]['reason'] = ''
    return selection


def _losing_a_type() -> dict[str, Any]:
    selection = _selection(targetSize=2)
    selection['removed'].append({'caseId': 'bench-006', 'group': 'DEFECT', 'reason': 'gold sai'})
    return selection


def _other_family() -> dict[str, Any]:
    selection = _selection()
    selection['removed'][1]['keeps'] = 'bench-003'
    return selection


@pytest.mark.parametrize(('selection', 'defects', 'message'), [
    (_selection(schemaVersion='x'), ['bench-005'], 'unsupported'),
    (_without_reason(), ['bench-005'], 'needs a known group and a reason'),
    (_selection(), ['bench-005', 'bench-004'], 'differ from the audit list'),
    (_other_family(), ['bench-005'], 'same question family'),
    (_selection(targetSize=4), ['bench-005'], 'expected 4'),
    (_losing_a_type(), ['bench-005', 'bench-006'], 'types lost'),
    (_selection(seededTrim={'seed': 7, 'counts': {'L1_LOOKUP': 2}}), ['bench-005'],
     'remove every L1_LOOKUP'),
])
def test_a_selection_that_breaks_the_contract_is_refused(
        selection: dict[str, Any], defects: list[str], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        select_subset(ROWS, selection, defects)


def test_the_split_keeps_membership_of_the_kept_cases() -> None:
    split = {'devCaseIds': ['bench-001', 'bench-002'], 'heldOutCaseIds': ['bench-003']}
    assert subset_split(split, ['bench-002', 'bench-003']) == {
        'devCaseIds': ['bench-002'], 'heldOutCaseIds': ['bench-003']}


def test_repository_selection_reproduces_the_committed_v2_2_dataset() -> None:
    rows = json.loads(V2_1.read_text('utf-8'))
    selection = json.loads(SELECTION.read_text('utf-8'))
    defects = [i['caseId'] for i in json.loads(
        (ROOT / selection['defectSource']).read_text('utf-8'))]
    kept, report = select_subset(rows, selection, defects)
    text = json.dumps(kept, ensure_ascii=False, indent=2) + '\n'
    manifest = json.loads(V2_2.with_suffix('.manifest.json').read_text('utf-8'))
    assert hashlib.sha256(text.encode('utf-8')).hexdigest() == manifest['datasetSha256']
    assert len(kept) == 300 and set(report['countsAfter']) == set(report['countsBefore'])
    by_id = {r['caseId']: r for r in rows}
    assert all(row == by_id[row['caseId']] for row in json.loads(V2_2.read_text('utf-8')))
    split = json.loads((ROOT / manifest['splitPath']).read_text('utf-8'))
    parent = json.loads(
        (ROOT / 'data/benchmarks/edu-law-benchmark-v2.1-split-v1.json').read_text('utf-8'))
    assert set(split['devCaseIds']) <= set(parent['devCaseIds'])
    assert set(split['heldOutCaseIds']) <= set(parent['heldOutCaseIds'])
    assert report['trimmed'] == manifest['trimmed']
