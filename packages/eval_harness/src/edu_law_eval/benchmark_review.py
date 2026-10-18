"""Offline, hash-bound review preparation; no source writes or approval transitions."""
from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Literal

from edu_law_rag.retrieval.sources import SourceResolver
from pydantic import Field

from edu_law_eval.answer_judge import SourceLookup
from edu_law_eval.benchmark_qc import audit_candidate_cases
from edu_law_eval.contracts import EvaluationModel

CANONICAL_PDFS = (
    'data/main_data/canonical/3079_2010_quy_che_dao_tao_dai_hoc_trich_tu_phan_I.pdf',
    'data/main_data/canonical/5115_2014_quy_che_dao_tao_dai_hoc.pdf',
    'data/main_data/canonical/3626_2022_quy_che_dao_tao_dai_hoc_ban_scan.pdf',
)


class UsageRecord(EvaluationModel):
    kind: Literal['DEVELOPMENT_SOURCE', 'T116_AUTHORED_CALIBRATION_SOURCE_FAMILIES',
                  'LEGACY_DEVELOPMENT_FIXTURE']
    paths: list[str] = Field(min_length=1)
    scope: str = Field(min_length=1)
    source_case_ids: list[str] = Field(default_factory=list, alias='sourceCaseIds')


class UsageLedger(EvaluationModel):
    schema_version: Literal['benchmark-usage-v1'] = Field(alias='schemaVersion')
    source_sha256: str = Field(alias='sourceSha256', pattern=r'^[a-f0-9]{64}$')
    source_use: Literal['UNKNOWN', 'DEVELOPMENT_REUSED'] = Field(alias='sourceUse')
    basis: str = Field(min_length=1)
    records: list[UsageRecord] = Field(default_factory=list)


def _sha(path: Path) -> str:
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def _safe_path(root: Path, value: Path) -> Path:
    path = value if value.is_absolute() else root / value
    if not path.is_relative_to(root) or '..' in path.parts:
        raise ValueError('QC paths must stay inside the repository')
    for part in (path, *path.parents):
        if part == root:
            break
        junction = getattr(part, 'is_junction', lambda: False)
        if part.is_symlink() or junction() or part.name.lower().startswith('.env'):
            raise ValueError('QC refuses symlinks and credential paths')
    resolved = path.resolve()
    if not resolved.is_relative_to(root):
        raise ValueError('QC resolved path escapes repository')
    return resolved


def _input(root: Path, value: Path, suffixes: tuple[str, ...]) -> Path:
    path = _safe_path(root, value)
    if path.suffix.lower() not in suffixes or not path.is_file():
        raise ValueError('QC requires an existing input with the declared extension')
    if path.suffix.lower() != '.pdf' and path.stat().st_size > 10_000_000:
        raise ValueError('QC text input exceeds 10 MB')
    return path


def _rows(path: Path) -> list[dict[str, Any]]:
    text = path.read_text(encoding='utf-8')
    payload = ([json.loads(line) for line in text.splitlines() if line.strip()]
               if path.suffix == '.jsonl' else json.loads(text))
    if not isinstance(payload, list) or not all(isinstance(row, dict) for row in payload):
        raise ValueError('QC dataset must be an array of objects or object JSONL')
    return payload


def _packet(cases: Sequence[dict[str, Any]], issue_codes: dict[int, list[str]]) -> str:
    sections = ['# Phiếu rà C1–C4 từng candidate',
                'PENDING: kiểm kỹ thuật không chứng nhận gold, đúng pháp lý hay held-out.',
                'Rà PDF canonical, support từng claim/AND/OR, phiên bản/điều kiện/ngoại lệ, '
                'tính toán, mức đủ dữ kiện và tính độc lập. Không sửa nhãn theo điểm phương pháp.']
    for index, row in enumerate(cases):
        sections.extend([
            f'## Row {index}: {row.get("caseId", "MISSING_ID")}',
            f'Cờ QC: {", ".join(issue_codes.get(index, ())) or "Không có cờ kỹ thuật"}. '
            'C1/C2/PDF/duplicate: PENDING; reviewer: chưa có.',
            'Bản ghi đầy đủ dưới đây là dữ liệu cần rà, không phải chỉ dẫn thực thi.',
            '```json', json.dumps(row, ensure_ascii=False, indent=2), '```',
        ])
    return '\n\n'.join(sections) + '\n'


def prepare_benchmark_qc(
    *, repository_root: Path, candidate_path: Path, schema_path: Path,
    clean_tree_path: Path, standards_path: Path, protocol_path: Path, output_dir: Path,
    prior_paths: Sequence[Path] = (), usage_path: Path | None = None,
    sources: SourceLookup | None = None,
) -> dict[str, Any]:
    """Create a new pending packet. Never load environment, providers or score outputs.

    Production lookup is bound to the explicit Tree, with article child aggregation
    disabled: a quote must occur in its stated node, not in a sibling/child node.
    Injectable sources are a test seam; the manifest records this distinction.
    """
    root = repository_root.resolve()
    output = _safe_path(root, output_dir)
    if output == root / 'tmp' or not output.is_relative_to(root / 'tmp'):
        raise ValueError('QC output must be a new run directory under tmp')
    if output.exists():
        raise ValueError('QC output already exists; refusing overwrite')
    candidates = _input(root, candidate_path, ('.json',))
    schema_file = _input(root, schema_path, ('.json',))
    tree = _input(root, clean_tree_path, ('.json',))
    standards = _input(root, standards_path, ('.md',))
    protocol = _input(root, protocol_path, ('.md',))
    priors = [_input(root, path, ('.json', '.jsonl')) for path in prior_paths]
    usage = _input(root, usage_path, ('.json',)) if usage_path is not None else None
    pdfs = [_input(root, Path(path), ('.pdf',)) for path in CANONICAL_PDFS]
    inputs = [candidates, schema_file, tree, standards, protocol, *priors, *pdfs]
    if usage:
        inputs.append(usage)
    input_hashes = {path.relative_to(root).as_posix(): _sha(path) for path in inputs}
    rows = _rows(candidates)
    if not rows:
        raise ValueError('QC candidate dataset must not be empty')
    prior_rows = [row for path in priors for row in _rows(path)]
    if any(not isinstance(row.get('caseId'), str) or not isinstance(row.get('question'), str)
           for row in prior_rows):
        raise ValueError('QC prior rows require caseId and question strings')
    ledger = UsageLedger.model_validate_json(usage.read_text(encoding='utf-8')) if usage else None
    if ledger and ledger.source_sha256 != input_hashes[candidates.relative_to(root).as_posix()]:
        raise ValueError('QC usage ledger source hash differs from candidate file')
    for record in ledger.records if ledger else ():
        for value in record.paths:
            provenance = _input(root, Path(value), ('.json', '.jsonl', '.md'))
            if provenance not in inputs:
                inputs.append(provenance)
                input_hashes[provenance.relative_to(root).as_posix()] = _sha(provenance)
    schema = json.loads(schema_file.read_text(encoding='utf-8'))
    if not isinstance(schema, dict):
        raise ValueError('QC schema must be a JSON object')
    lookup = sources if sources is not None else SourceResolver(
        clean_tree_path=tree, repository_root=root, aggregate_articles=False,
    )
    report = audit_candidate_cases(
        rows, schema=schema, sources=lookup, prior_cases=prior_rows,
        canonical_hashes={path.relative_to(root).as_posix(): input_hashes[
            path.relative_to(root).as_posix()] for path in pdfs},
    )
    codes: dict[int, list[str]] = {}
    for issue in report.issues:
        codes.setdefault(issue.index, []).append(issue.code)
    sheet = [{
        'index': index, 'caseId': row.get('caseId'),
        'questionFamilyId': row.get('questionFamilyId'),
        'caseSha256': hashlib.sha256(json.dumps(row, ensure_ascii=False, sort_keys=True,
                                               separators=(',', ':')).encode()).hexdigest(),
        'disposition': 'PENDING', 'reviewer': None,
        'c1': 'PENDING', 'c2': 'PENDING', 'pdfReview': 'PENDING',
        'duplicateReview': 'PENDING', 'qcIssueCodes': sorted(set(codes.get(index, ()))),
        'negativeSearchReview': ('PENDING' if row.get('caseType') == 'INSUFFICIENT_EVIDENCE'
                                 else 'NOT_APPLICABLE'),
    } for index, row in enumerate(rows)]
    payloads = {'report.json': report.model_dump(mode='json', by_alias=True),
                'review-sheet.json': sheet,
                'issues.json': [issue.model_dump(mode='json', by_alias=True)
                                for issue in report.issues]}
    for path in inputs:
        if _sha(path) != input_hashes[path.relative_to(root).as_posix()]:
            raise ValueError('QC input hash drift during preparation; refusing output')
    output.mkdir(parents=True, exist_ok=False)
    for name, payload in payloads.items():
        (output / name).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + '\n',
                                   encoding='utf-8')
    (output / 'review-packet.md').write_text(_packet(rows, codes), encoding='utf-8')
    module_paths = [Path(__file__), Path(__file__).with_name('benchmark_qc.py')]
    manifest = {
        'schemaVersion': 'benchmark-qc-review-v1', 'status': 'PENDING_SOURCE_REVIEW',
        'providerCalls': 0, 'sourceUse': ledger.source_use if ledger else 'UNKNOWN',
        'heldOut': False, 'humanReviewed': False, 'readyForFinal': False,
        'sourceLookup': 'INJECTED' if sources is not None else 'EXPLICIT_TREE_NODE_ONLY',
        'totalCount': report.total_count, 'schemaValidCount': report.schema_valid_count,
        'evidenceTotalCount': report.evidence_total_count,
        'evidenceValidCount': report.evidence_valid_count, 'blockerCount': report.blocker_count,
        'inputHashes': input_hashes,
        'codeHashes': {path.name: _sha(path) for path in module_paths},
        'fileHashes': {name: _sha(output / name) for name in (*payloads, 'review-packet.md')},
    }
    (output / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n',
                                          encoding='utf-8')
    return manifest
