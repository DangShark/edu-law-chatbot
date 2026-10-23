"""Review packets never overwrite sources, read credentials or promote final gold."""
import hashlib
import importlib
import json
from pathlib import Path

import pytest
from edu_law_eval.benchmark_paths import GOLD_360_V1
from test_benchmark_qc import CANONICAL, ROOT, SCHEMA, Sources, case


def api():
    return importlib.import_module('edu_law_eval.benchmark_review')


def setup(root):
    paths = {'candidates':'data/benchmarks/cases.json', 'schema':'data/benchmarks/schema.json',
             'tree':'data/processed/clean-tree-v1-1.json', 'standards':'docs/standards.md',
             'protocol':'docs/protocol.md', 'prior':'data/benchmarks/prior.jsonl'}
    row = case()
    for path in SCHEMA['properties']['evidence']['items']['properties']['canonicalPdfPath']['enum']:
        file = root/path
        file.parent.mkdir(parents=True,exist_ok=True)
        file.write_bytes(b'fixture PDF bytes')
    row['evidence'][0]['canonicalPdfSha256'] = hashlib.sha256(
        (root/CANONICAL).read_bytes()).hexdigest()
    values = {'candidates':json.dumps([row],ensure_ascii=False), 'schema':json.dumps(SCHEMA),
              'tree':'{}', 'standards':'# C1-C4', 'protocol':'# development protocol',
              'prior':json.dumps({'caseId':'dev-001','question':row['question']})}
    for key,path in paths.items():
        file=root/path
        file.parent.mkdir(parents=True,exist_ok=True)
        file.write_text(values[key],encoding='utf8')
    return {key:root/path for key,path in paths.items()}


def prepare(root, paths, **overrides):
    kwargs = dict(repository_root=root, candidate_path=paths['candidates'],
                  schema_path=paths['schema'], clean_tree_path=paths['tree'],
                  standards_path=paths['standards'], protocol_path=paths['protocol'],
                  output_dir=root/'tmp/review', prior_paths=(paths['prior'],), sources=Sources())
    kwargs.update(overrides)
    return api().prepare_benchmark_qc(**kwargs)


def test_pending_packet_is_hash_bound_and_never_ready_for_final(tmp_path,monkeypatch):
    paths=setup(tmp_path)
    monkeypatch.setattr('socket.socket',lambda *a,**kw: pytest.fail('No network in QC'))
    before=paths['candidates'].read_bytes()
    manifest=prepare(tmp_path,paths)
    assert manifest['providerCalls']==0 and manifest['status']=='PENDING_SOURCE_REVIEW'
    assert manifest['heldOut'] is False and manifest['humanReviewed'] is False
    assert manifest['sourceUse']=='UNKNOWN'
    assert paths['candidates'].read_bytes()==before
    sheet=json.loads((tmp_path/'tmp/review/review-sheet.json').read_text(encoding='utf8'))
    assert len(sheet)==1 and sheet[0]['disposition']=='PENDING'
    assert sheet[0]['reviewer'] is None
    assert all(sheet[0][key]=='PENDING' for key in ('c1','c2','pdfReview','duplicateReview'))
    assert len(manifest['fileHashes'])>=4 and manifest['inputHashes']
    with pytest.raises(ValueError,match='exist|overwrite'):
        prepare(tmp_path,paths)


@pytest.mark.parametrize('unsafe', ['outside','env','root-output'])
def test_rejects_unsafe_inputs_before_output(tmp_path,unsafe):
    paths=setup(tmp_path)
    kwargs={}
    if unsafe=='env':
        file=tmp_path/'.env'
        file.write_text('DO_NOT_READ',encoding='utf8')
        kwargs['candidate_path']=file
    elif unsafe=='outside':
        kwargs['candidate_path']=ROOT/GOLD_360_V1.as_posix()
    else:
        kwargs['output_dir']=tmp_path/'tmp'
    with pytest.raises(ValueError):
        prepare(tmp_path,paths,**kwargs)
    assert not (tmp_path/'tmp/review').exists()


def test_usage_ledger_cannot_be_attached_to_another_source(tmp_path):
    paths=setup(tmp_path)
    usage=tmp_path/'docs/usage.json'
    usage.write_text(json.dumps({'schemaVersion':'benchmark-usage-v1','sourceSha256':'a'*64,
        'sourceUse':'DEVELOPMENT_REUSED','basis':'Reviewed development source, not all cases run'}),
        encoding='utf8')
    with pytest.raises(ValueError,match='hash|source'):
        prepare(tmp_path,paths,usage_path=usage)
    assert not (tmp_path/'tmp/review').exists()


def test_cli_qc_is_offline_without_live_or_reviewed_flags():
    from edu_law_eval.cli import _parser
    args=_parser().parse_args(['benchmark-qc','--candidates','data/a.json',
                              '--output-dir','tmp/a','--prior-inputs','data/dev.jsonl'])
    assert args.prior_inputs==[Path('data/dev.jsonl')]
    assert not hasattr(args,'confirm_live_api') and not hasattr(args,'reviewed')


def test_input_drift_during_source_lookup_is_rejected_without_packet(tmp_path):
    paths = setup(tmp_path)

    class DriftingSources(Sources):
        def resolve(self, node_id):
            paths['standards'].write_text('changed during audit', encoding='utf8')
            return super().resolve(node_id)

    with pytest.raises(ValueError, match='drift'):
        prepare(tmp_path, paths, sources=DriftingSources())
    assert not (tmp_path/'tmp/review').exists()


def test_valid_development_usage_and_output_hashes(tmp_path):
    paths = setup(tmp_path)
    usage = tmp_path/'docs/usage.json'
    usage.write_text(json.dumps({
        'schemaVersion':'benchmark-usage-v1',
        'sourceSha256':hashlib.sha256(paths['candidates'].read_bytes()).hexdigest(),
        'sourceUse':'DEVELOPMENT_REUSED', 'basis':'Development source; subset not all rows',
    }), encoding='utf8')
    manifest = prepare(tmp_path, paths, usage_path=usage)
    assert manifest['sourceUse']=='DEVELOPMENT_REUSED' and manifest['heldOut'] is False
    for name, expected in manifest['fileHashes'].items():
        assert hashlib.sha256((tmp_path/'tmp/review'/name).read_bytes()).hexdigest()==expected


def test_empty_candidates_and_malformed_prior_fail_before_output(tmp_path):
    paths = setup(tmp_path)
    paths['prior'].write_text('{"caseId":"bad"}', encoding='utf8')
    with pytest.raises(ValueError, match='prior'):
        prepare(tmp_path, paths)
    paths['candidates'].write_text('[]', encoding='utf8')
    with pytest.raises(ValueError, match='empty'):
        prepare(tmp_path, paths)
    assert not (tmp_path/'tmp/review').exists()


def test_usage_provenance_is_hashed_and_credentials_cannot_be_referenced(tmp_path):
    paths = setup(tmp_path)
    usage = tmp_path/'docs/usage.json'
    (tmp_path/'docs/history.md').write_text('Subset development history', encoding='utf8')
    ledger = {
        'schemaVersion':'benchmark-usage-v1',
        'sourceSha256':hashlib.sha256(paths['candidates'].read_bytes()).hexdigest(),
        'sourceUse':'DEVELOPMENT_REUSED', 'basis':'Recorded development history',
        'records':[{'kind':'DEVELOPMENT_SOURCE', 'paths':['docs/history.md'],
                    'scope':'Subset selection, not all rows run'}],
    }
    usage.write_text(json.dumps(ledger), encoding='utf8')
    manifest = prepare(tmp_path, paths, usage_path=usage)
    assert 'docs/history.md' in manifest['inputHashes']
    ledger['records'][0]['paths'] = ['.env']
    usage.write_text(json.dumps(ledger), encoding='utf8')
    with pytest.raises(ValueError, match='credential'):
        prepare(tmp_path, paths, usage_path=usage, output_dir=tmp_path/'tmp/unsafe')
    assert not (tmp_path/'tmp/unsafe').exists()


def test_negative_search_is_pending_not_automatically_approved(tmp_path):
    paths = setup(tmp_path)
    row = case()
    row.update(caseType='INSUFFICIENT_EVIDENCE', evidence=[], sourceSearchPlan=['Rà corpus'])
    row['coverage'].update(sourceScope='NONE', sourceForms=[])
    row['requiredClaims'][0]['supportOptions'] = []
    paths['candidates'].write_text(json.dumps([row]), encoding='utf8')
    prepare(tmp_path, paths)
    sheet = json.loads((tmp_path/'tmp/review/review-sheet.json').read_text(encoding='utf8'))
    assert sheet[0]['negativeSearchReview']=='PENDING'
    assert sheet[0]['c1']=='PENDING' and sheet[0]['disposition']=='PENDING'
