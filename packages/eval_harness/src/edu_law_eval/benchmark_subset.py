"""Benchmark v2.2: a fixed-size subset of v2.1 chosen without looking at any system's score.

A selection file names every removed case with its group and reason (open gold defects from
an audit, a lower-level duplicate of a kept case in the same question family) and asks for a
seeded trim per reasoning type to restore the type mix. The seeded trim orders the remaining
cases of a type by ``sha256("<seed>:<caseId>")``, so it is reproducible and score-blind. Kept
rows are copied byte-for-byte with their case IDs, order and dev/held-out membership, so v2.1
and v2.2 scores stay comparable case by case. No model is called.
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from edu_law_eval.benchmark_corrections import same_cases_split

SUBSET_SCHEMA = 'benchmark-v2-subset-v1'
MANIFEST_SCHEMA = 'benchmark-v2-subset-manifest-v1'
_GROUPS = ('DEFECT', 'FAMILY_DUPLICATE')


def trim_order(case_id: str, seed: int) -> str:
    """Sort key of the seeded trim: independent of content and of any measured score."""
    return hashlib.sha256(f'{seed}:{case_id}'.encode()).hexdigest()


def _kind(row: Mapping[str, Any]) -> str:
    return str(row['reasoning']['type'])


def select_subset(rows: Sequence[Mapping[str, Any]], selection: Mapping[str, Any],
                  defect_ids: Sequence[str]) -> tuple[list[Mapping[str, Any]], dict[str, Any]]:
    """The kept rows (original order) and a report of what was removed and why."""
    if selection.get('schemaVersion') != SUBSET_SCHEMA:
        raise ValueError('unsupported subset selection file')
    by_id = {str(row['caseId']): row for row in rows}
    removed = list(selection['removed'])
    ids = [str(item['caseId']) for item in removed]
    if len(set(ids)) != len(ids) or set(ids) - set(by_id):
        raise ValueError(f"duplicate or unknown removed cases {sorted(set(ids) - set(by_id))}")
    for item in removed:
        if item.get('group') not in _GROUPS or not item.get('reason'):
            raise ValueError(f"{item['caseId']}: a removal needs a known group and a reason")
    defects = {str(item['caseId']) for item in removed if item['group'] == 'DEFECT'}
    if defects != set(defect_ids):
        raise ValueError(f'DEFECT removals differ from the audit list: '
                         f'{sorted(defects ^ set(defect_ids))}')
    for item in removed:
        if item['group'] != 'FAMILY_DUPLICATE':
            continue
        kept = str(item['keeps'])
        if kept in ids or kept not in by_id:
            raise ValueError(f"{item['caseId']}: the kept partner {kept} must stay in the subset")
        if by_id[kept]['questionFamilyId'] != by_id[str(item['caseId'])]['questionFamilyId']:
            raise ValueError(f"{item['caseId']}: not in the same question family as {kept}")
    trim = selection['seededTrim']
    trimmed: list[str] = []
    for kind, count in trim['counts'].items():
        pool = sorted((cid for cid, row in by_id.items() if cid not in ids and _kind(row) == kind),
                      key=lambda cid: trim_order(cid, int(trim['seed'])))
        if len(pool) <= count:
            raise ValueError(f'the trim would remove every {kind} case')
        trimmed += pool[:count]
    dropped = set(ids) | set(trimmed)
    kept_rows = [row for row in rows if str(row['caseId']) not in dropped]
    if len(kept_rows) != int(selection['targetSize']):
        raise ValueError(f"subset has {len(kept_rows)} cases, expected {selection['targetSize']}")
    if missing := sorted(set(map(_kind, rows)) - set(map(_kind, kept_rows))):
        raise ValueError(f'reasoning types lost: {missing}')
    family = Counter(str(row['questionFamilyId']) for row in kept_rows)
    report = {
        'removed': {group: sorted(str(i['caseId']) for i in removed if i['group'] == group)
                    for group in _GROUPS},
        'trimmed': sorted(trimmed),
        'countsBefore': dict(sorted(Counter(map(_kind, rows)).items())),
        'countsAfter': dict(sorted(Counter(map(_kind, kept_rows)).items())),
        'sharedFamilies': sorted(name for name, n in family.items() if n > 1),
    }
    return kept_rows, report


def subset_split(split: Mapping[str, Any], kept_ids: Sequence[str]) -> dict[str, Any]:
    """The parent split restricted to the kept cases (membership never moves)."""
    keep = set(kept_ids)
    return {**split, 'devCaseIds': [i for i in split['devCaseIds'] if i in keep],
            'heldOutCaseIds': [i for i in split['heldOutCaseIds'] if i in keep]}


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _new(root: Path, path: Path) -> Path:
    target = (root / path).resolve()
    if not target.is_relative_to(root) or target.exists():
        raise ValueError(f'{path} must be a new file inside the repository')
    return target


def _dump(payload: Any) -> bytes:
    return (json.dumps(payload, ensure_ascii=False, indent=2) + '\n').encode('utf-8')


def build_subset_files(*, repository_root: Path, dataset: Path, split: Path, selection: Path,
                       output: Path, split_output: Path) -> dict[str, Any]:
    """Write the subset dataset, its manifest and the restricted split (new files)."""
    root = repository_root.resolve()
    target = _new(root, output)
    manifest_path = _new(root, output.with_suffix('.manifest.json'))
    split_target = _new(root, split_output)
    rows = json.loads((root / dataset).read_text('utf-8'))
    choice = json.loads((root / selection).read_text('utf-8'))
    defect_source = Path(choice['defectSource'])
    defect_ids = [str(item['caseId'])
                  for item in json.loads((root / defect_source).read_text('utf-8'))]
    kept, report = select_subset(rows, choice, defect_ids)
    target.write_bytes(_dump(kept))
    relative = target.relative_to(root).as_posix()
    parent_split = json.loads((root / split).read_text('utf-8'))
    split_payload = same_cases_split(
        subset_split(parent_split, [str(row['caseId']) for row in kept]), kept,
        relative, _sha(target))
    split_target.write_bytes(_dump(split_payload))
    manifest = {
        'schemaVersion': MANIFEST_SCHEMA, 'datasetPath': relative, 'datasetSha256': _sha(target),
        'splitPath': split_target.relative_to(root).as_posix(), 'splitSha256': _sha(split_target),
        'inputs': {path.as_posix(): _sha(root / path)
                   for path in (dataset, split, selection, defect_source)},
        'total': len(kept), 'dev': len(split_payload['devCaseIds']),
        'heldOut': len(split_payload['heldOutCaseIds']), **report,
    }
    manifest_path.write_bytes(_dump(manifest))
    return manifest
