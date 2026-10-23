from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import pytest
from edu_law_eval.benchmark_paths import GOLD_360_V1, RULE_CHAIN_V1
from edu_law_eval.benchmark_v2 import (
    RELABEL_SCHEMA,
    assemble_benchmark,
    build_split,
    locate_quote_pages,
    normalize_evidence_pages,
    reasoning_issues,
    render_review_packet,
    run_benchmark_v2_command,
    select_review_sample,
    select_stratified,
    to_v2_case,
)
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[3]
DOC_A = 'vnu_qd_5115_2014'
DOC_B = 'vnu_qd_3626_2022'


def _evidence(number: int, document: str = DOC_A) -> dict[str, Any]:
    return {'evidenceId': f'ev-{number}', 'documentId': document}


def _source(case_id: str, *, case_type: str = 'DIRECT',
            evidence: list[dict[str, Any]] | None = None, topic: str = 'topic') -> dict[str, Any]:
    return {
        'schemaVersion': 'answer-gold-candidate-v1', 'candidateStatus': 'CANDIDATE_UNREVIEWED',
        'caseId': case_id, 'caseType': case_type, 'coverage': {'topic': topic},
        'evidence': [_evidence(1)] if evidence is None else evidence,
    }


def _label(case_id: str, kind: str, path: list[dict[str, str]] | None = None,
           traits: list[str] | None = None) -> dict[str, Any]:
    return {'sourceCaseId': case_id, 'type': kind, 'traits': traits or [], 'path': path or []}


def _step(left: int, relation: str, right: int) -> dict[str, str]:
    return {'from': f'ev-{left}', 'relation': relation, 'to': f'ev-{right}'}


def test_to_v2_case_keeps_v1_fields_and_derives_reasoning() -> None:
    source = _source('pilot-001', case_type='SYNTHESIS_COMPARISON',
                     evidence=[_evidence(1, DOC_A), _evidence(2, DOC_B)])
    row = to_v2_case(source, _label('pilot-001', 'R1_CROSS_DOCUMENT',
                                    [_step(1, 'CORRESPONDS_TO', 2)]), 'bench-007')
    assert list(row)[:4] == ['schemaVersion', 'candidateStatus', 'caseId', 'sourceCaseId']
    assert row['schemaVersion'] == 'answer-gold-candidate-v2'
    assert (row['caseId'], row['sourceCaseId']) == ('bench-007', 'pilot-001')
    assert row['evidence'] == source['evidence'] and row['coverage'] == source['coverage']
    assert row['reasoning'] == {
        'type': 'R1_CROSS_DOCUMENT', 'expectedRoute': 'HIERARCHICAL_RAG', 'traits': [],
        'hops': 1, 'documents': [DOC_B, DOC_A], 'path': [_step(1, 'CORRESPONDS_TO', 2)]}
    assert reasoning_issues(row) == []
    assert source['schemaVersion'] == 'answer-gold-candidate-v1'


def test_to_v2_case_rejects_label_for_other_case() -> None:
    with pytest.raises(ValueError, match='applied to'):
        to_v2_case(_source('pilot-001'), _label('pilot-002', 'L1_LOOKUP'), 'bench-001')


@pytest.mark.parametrize(('kind', 'evidence', 'path', 'message'), [
    ('L1_LOOKUP', [_evidence(1), _evidence(2)], [_step(1, 'SAME_PARENT', 2)], 'hops = 0'),
    ('L2_LIGHT_REASONING', [_evidence(1), _evidence(2)], [_step(1, 'LEADS_TO', 2)],
     'only use SAME_PARENT'),
    ('L2_LIGHT_REASONING', [_evidence(1, DOC_A), _evidence(2, DOC_B)], [], 'one document'),
    ('R1_CROSS_DOCUMENT', [_evidence(1), _evidence(2)], [_step(1, 'CORRESPONDS_TO', 2)],
     'two documents'),
    ('R2_REFERENCE_EXCEPTION', [_evidence(1), _evidence(2)], [_step(1, 'SAME_PARENT', 2)],
     'REFERS_TO'),
    ('R3_MULTI_HOP_CHAIN', [_evidence(1), _evidence(2)], [], 'LEADS_TO'),
    ('R5_STRUCTURE_AGGREGATE', [_evidence(1), _evidence(2)], [], 'path needs'),
    ('R2_REFERENCE_EXCEPTION', [_evidence(1)], [_step(1, 'REFERS_TO', 9)], 'endpoint'),
])
def test_reasoning_issues_enforce_taxonomy(kind: str, evidence: list[dict[str, Any]],
                                           path: list[dict[str, str]], message: str) -> None:
    row = to_v2_case(_source('pilot-001', evidence=evidence), _label('pilot-001', kind, path),
                     'bench-001')
    assert any(message in issue for issue in reasoning_issues(row))


def test_reasoning_issues_check_case_type_route_and_counts() -> None:
    row = to_v2_case(_source('pilot-001'), _label('pilot-001', 'L1_LOOKUP'), 'bench-001')
    broken = copy.deepcopy(row)
    broken['reasoning'].update(expectedRoute='HIERARCHICAL_RAG', hops=2, documents=[])
    broken['reasoning']['traits'] = ['L1_LOOKUP', 'UNKNOWN']
    issues = reasoning_issues(broken)
    for fragment in ('expectedRoute', 'hops', 'documents', 'unknown traits', 'repeated'):
        assert any(fragment in issue for issue in issues), fragment
    out_of_scope = to_v2_case(_source('pilot-002', case_type='DIRECT', evidence=[]),
                              _label('pilot-002', 'OUT_OF_SCOPE'), 'bench-002')
    assert any('caseType' in issue for issue in reasoning_issues(out_of_scope))
    grounded_without_evidence = to_v2_case(_source('pilot-003', evidence=[]),
                                           _label('pilot-003', 'L1_LOOKUP'), 'bench-003')
    assert 'grounded case needs evidence' in reasoning_issues(grounded_without_evidence)


def test_select_stratified_is_deterministic_and_balances_documents() -> None:
    candidates = [{'sourceCaseId': f'pilot-{i:03d}', 'documents': [DOC_A if i < 8 else DOC_B],
                   'topic': f't{i % 2}'} for i in range(10)]
    first = select_stratified(candidates, 4, seed=7)
    assert first == select_stratified(list(reversed(candidates)), 4, seed=7)
    assert len(set(first)) == 4
    picked_b = [case_id for case_id in first if int(case_id[-3:]) >= 8]
    assert len(picked_b) == 2
    picked_a = [candidates[int(case_id[-3:])]['topic'] for case_id in first
                if int(case_id[-3:]) < 8]
    assert sorted(picked_a) == ['t0', 't1']
    assert select_stratified(candidates, 20, seed=7) == [c['sourceCaseId'] for c in candidates]


def test_assemble_benchmark_selects_to_targets_and_numbers_cases() -> None:
    sources = [_source(f'pilot-{i:03d}', topic=f't{i}') for i in range(1, 6)]
    relabel = {'schemaVersion': RELABEL_SCHEMA,
               'labels': [_label(f'pilot-{i:03d}', 'L1_LOOKUP') for i in range(1, 5)],
               'dropped': [{'sourceCaseId': 'pilot-005', 'reason': 'gold undetermined'}]}
    new_case = to_v2_case(_source('pilot-999', case_type='OUT_OF_SCOPE', evidence=[]),
                          _label('pilot-999', 'OUT_OF_SCOPE'), 'bench-000')
    new_case['sourceCaseId'] = 'new-001'
    rows, report = assemble_benchmark(
        sources, relabel, [new_case], seed=1,
        targets={'L1_LOOKUP': 3, 'OUT_OF_SCOPE': 1})
    assert [row['caseId'] for row in rows] == ['bench-001', 'bench-002', 'bench-003', 'bench-004']
    assert rows[0]['sourceCaseId'] == 'new-001'
    assert report['types']['L1_LOOKUP']['selected'] == 3
    assert len(report['types']['L1_LOOKUP']['notSelected']) == 1
    assert report['dropped'] == ['pilot-005']


def test_assemble_benchmark_rejects_contract_violations_and_double_labels() -> None:
    sources = [_source('pilot-001')]
    bad = {'schemaVersion': RELABEL_SCHEMA,
           'labels': [_label('pilot-001', 'R3_MULTI_HOP_CHAIN')], 'dropped': []}
    with pytest.raises(ValueError, match='contract violations'):
        assemble_benchmark(sources, bad, [], seed=1)
    twice = {'schemaVersion': RELABEL_SCHEMA, 'labels': [_label('pilot-001', 'L1_LOOKUP')],
             'dropped': [{'sourceCaseId': 'pilot-001', 'reason': 'x'}]}
    with pytest.raises(ValueError, match='labelled twice'):
        assemble_benchmark(sources, twice, [], seed=1)
    with pytest.raises(ValueError, match='unsupported relabel'):
        assemble_benchmark(sources, {'schemaVersion': 'x', 'labels': []}, [], seed=1)


def test_repository_relabels_satisfy_contract_and_v2_schema() -> None:
    benchmarks = ROOT / 'data/benchmarks'
    sources = (json.loads((ROOT / GOLD_360_V1).read_text(encoding='utf-8'))
               + json.loads((ROOT / RULE_CHAIN_V1).read_text(encoding='utf-8')))
    relabel = json.loads((benchmarks / 'v2-authoring/relabel-v1.json')
                         .read_text(encoding='utf-8'))
    schema = json.loads((benchmarks / 'edu-law-benchmark-v2.schema.json')
                        .read_text(encoding='utf-8'))
    validator = Draft202012Validator(schema)
    by_id = {case['caseId']: case for case in sources}
    labelled = {label['sourceCaseId'] for label in relabel['labels']}
    dropped = {item['sourceCaseId'] for item in relabel['dropped']}
    assert labelled | dropped == set(by_id) and not labelled & dropped
    for label in relabel['labels']:
        row = to_v2_case(by_id[label['sourceCaseId']], label, 'bench-001')
        assert reasoning_issues(row) == [], label['sourceCaseId']
        assert not list(validator.iter_errors(row)), label['sourceCaseId']


def test_v2_schema_constrains_out_of_scope_rows() -> None:
    schema = json.loads((ROOT / 'data/benchmarks/edu-law-benchmark-v2.schema.json')
                        .read_text(encoding='utf-8'))
    validator = Draft202012Validator(schema)
    row: dict[str, Any] = {
        'schemaVersion': 'answer-gold-candidate-v2', 'candidateStatus': 'CANDIDATE_UNREVIEWED',
        'caseId': 'bench-001', 'sourceCaseId': 'new-001', 'questionFamilyId': 'family-oos-weather',
        'question': 'Hôm nay Hà Nội có mưa không?', 'userContext': {'providedFacts': []},
        'caseType': 'OUT_OF_SCOPE',
        'coverage': {'topic': 'Ngoài phạm vi', 'questionStyle': 'NATURAL', 'sourceForms': [],
                     'sourceScope': 'NONE'},
        'applicability': {'requestedRegulationYears': [], 'cohortYear': None,
                          'basis': 'Không thuộc quy chế đào tạo.',
                          'scopeNote': 'Từ chối nhẹ nhàng.'},
        'referenceAnswer': 'Câu hỏi nằm ngoài phạm vi quy chế đào tạo.',
        'requiredClaims': [{'claimId': 'claim-1', 'text': 'Nêu ngoài phạm vi.',
                            'supportOptions': []}],
        'prohibitedClaims': [], 'evidence': [], 'missingInformation': [], 'sourceSearchPlan': [],
        'reasoning': {'type': 'OUT_OF_SCOPE', 'expectedRoute': 'GENERAL_LLM', 'traits': [],
                      'hops': 0, 'documents': [], 'path': []},
    }
    assert not list(validator.iter_errors(row))
    assert reasoning_issues(row) == []
    row['coverage']['sourceScope'] = 'SINGLE_PASSAGE'
    assert list(validator.iter_errors(row))


def _built(kind: str, case_id: str, source: str) -> dict[str, Any]:
    row = to_v2_case(_source('pilot-001'), _label('pilot-001', kind), case_id)
    row['sourceCaseId'] = source
    row['question'] = f'Câu {case_id}?'
    row['userContext'] = {'providedFacts': []}
    row['referenceAnswer'] = 'Đáp án.'
    row['evidence'] = [{**_evidence(1), 'legalLocation': 'Điều 1', 'canonicalPdfPage': 1,
                        'quote': 'a\n b'}]
    return row


def test_build_split_is_stratified_and_deterministic() -> None:
    rows = ([_built('L1_LOOKUP', f'bench-{i:03d}', f'pilot-{i:03d}') for i in range(1, 7)]
            + [_built('R4_CALCULATION', f'bench-{i:03d}', f'pilot-{i:03d}') for i in range(7, 11)])
    split = build_split(rows, seed=3)
    assert split == build_split(list(reversed(rows)), seed=3)
    assert split['devCounts'] == {'L1_LOOKUP': 3, 'R4_CALCULATION': 2}
    assert split['heldOutCounts'] == {'L1_LOOKUP': 3, 'R4_CALCULATION': 2}
    assert not set(split['devCaseIds']) & set(split['heldOutCaseIds'])
    with pytest.raises(ValueError):
        build_split(rows, seed=3, dev_fraction=1)


def test_review_sample_keeps_all_new_cases_and_renders_packet() -> None:
    rows = [_built('L1_LOOKUP', 'bench-001', 'new-001'),
            *[_built('R4_CALCULATION', f'bench-{i:03d}', f'pilot-{i:03d}') for i in range(2, 6)]]
    ids = select_review_sample(rows, seed=1, old_quotas={'R4_CALCULATION': 2})
    assert ids[0] == 'bench-001' and len(ids) == 3
    packet = render_review_packet(rows, ids)
    assert packet.count('## bench-') == 3 and 'tr. 1): a b' in packet


def test_run_command_refuses_overwrite_and_outside_tmp(tmp_path: Path) -> None:
    dataset = tmp_path / 'data.json'
    dataset.write_text(json.dumps([_built('L1_LOOKUP', 'bench-001', 'new-001')]),
                       encoding='utf-8')
    options = {'dataset': Path('data.json'), 'output_dir': Path('review'), 'seed': 1}
    with pytest.raises(ValueError, match='under tmp'):
        run_benchmark_v2_command('benchmark-v2-review', options, repository_root=tmp_path)
    split_options = {'dataset': Path('data.json'), 'output': Path('split.json'), 'seed': 1}
    assert 'Split' in run_benchmark_v2_command('benchmark-v2-split', split_options,
                                               repository_root=tmp_path)
    assert b'\r\n' not in (tmp_path / 'split.json').read_bytes()
    with pytest.raises(ValueError, match='exists'):
        run_benchmark_v2_command('benchmark-v2-split', split_options, repository_root=tmp_path)


def _node(text: str, fragments: list[tuple[int, str]]) -> dict[str, Any]:
    return {'normalizedText': text,
            'sourceFragments': [{'canonicalPage': page, 'text': part} for page, part in fragments]}


def test_locate_quote_pages_maps_and_splits_by_fragment_page() -> None:
    node = _node('2. Năm đào tạo Sau mỗi học kỳ:\n| Năm | Chuẩn |\n| Một | 35 |',
                 [(15, '2. Năm đào tạo'), (15, 'Sau mỗi học kỳ:'), (16, '| Năm | Chuẩn |'),
                  (16, '| Một | 35 |')])
    assert locate_quote_pages(node, '| Một | 35 |') == [(16, '| Một | 35 |')]
    assert locate_quote_pages(node, 'Sau mỗi học kỳ:\n| Năm | Chuẩn |') == [
        (15, 'Sau mỗi học kỳ:'), (16, '| Năm | Chuẩn |')]
    assert locate_quote_pages(node, 'không có') is None


def test_normalize_evidence_pages_fixes_page_and_splits_support() -> None:
    node = _node('A dòng một\nB dòng hai', [(3, 'A dòng một'), (4, 'B dòng hai')])
    row = to_v2_case(_source('pilot-001', evidence=[
        {**_evidence(1), 'nodeId': 'n1', 'canonicalPdfPage': 3, 'quote': 'B dòng hai'},
        {**_evidence(2), 'nodeId': 'n1', 'canonicalPdfPage': 3,
         'quote': 'A dòng một\nB dòng hai'}]),
        _label('pilot-001', 'L2_LIGHT_REASONING', [_step(1, 'SAME_PARENT', 2)]), 'bench-001')
    row['requiredClaims'] = [{'claimId': 'claim-1',
                              'supportOptions': [{'allOfEvidenceIds': ['ev-2']}]}]
    changes = normalize_evidence_pages(row, {'n1': node})
    assert [item['canonicalPdfPage'] for item in row['evidence']] == [4, 3, 4]
    assert [item['evidenceId'] for item in row['evidence']] == ['ev-1', 'ev-2', 'ev-3']
    assert row['evidence'][1]['quote'] == 'A dòng một'
    assert row['evidence'][2]['quote'] == 'B dòng hai'
    assert row['requiredClaims'][0]['supportOptions'][0]['allOfEvidenceIds'] == ['ev-2', 'ev-3']
    assert [change['pages'] for change in changes] == [[4], [3, 4]]
    assert row['reasoning']['path'] == [_step(1, 'SAME_PARENT', 2)]


def test_assemble_benchmark_applies_revisions_with_reason_and_matching_type() -> None:
    sources = [_source('pilot-001'), _source('pilot-002')]
    relabel = {'schemaVersion': RELABEL_SCHEMA, 'dropped': [],
               'labels': [_label('pilot-001', 'L1_LOOKUP'), _label('pilot-002', 'L1_LOOKUP')]}
    revised = to_v2_case(_source('pilot-002'), _label('pilot-002', 'L1_LOOKUP'), 'bench-000')
    revised['question'] = 'Câu đã sửa?'
    rows, report = assemble_benchmark(
        sources, relabel, [], seed=1,
        revisions=[{'sourceCaseId': 'pilot-002', 'reason': 'rà A5b', 'row': revised}],
        targets={'L1_LOOKUP': 2})
    assert {row['sourceCaseId']: row.get('question') for row in rows}['pilot-002'] == 'Câu đã sửa?'
    assert report['revised'] == ['pilot-002']
    with pytest.raises(ValueError, match='invalid revision'):
        assemble_benchmark(sources, relabel, [], seed=1,
                           revisions=[{'sourceCaseId': 'pilot-002', 'reason': '', 'row': revised}])
    other = copy.deepcopy(revised)
    other['reasoning']['type'] = 'R4_CALCULATION'
    with pytest.raises(ValueError, match='type differs'):
        assemble_benchmark(sources, relabel, [], seed=1,
                           revisions=[{'sourceCaseId': 'pilot-002', 'reason': 'x', 'row': other}])
