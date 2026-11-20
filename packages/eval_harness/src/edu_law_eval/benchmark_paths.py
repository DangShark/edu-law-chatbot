"""Benchmark file locations after the v1 datasets moved to the tracked archive (T163A6, ADR-0114).

Frozen locks, plans and receipts keep the paths they were written with; read them through
`resolve_recorded_path` so a recorded `data/benchmarks/<name>` of a moved v1 file resolves to
`data/benchmarks/archive/v1/<name>`. The files were moved byte-for-byte.
"""
from __future__ import annotations

from pathlib import Path, PurePosixPath

BENCHMARK_DIR = PurePosixPath('data/benchmarks')
ARCHIVE_V1_DIR = BENCHMARK_DIR / 'archive' / 'v1'
MOVED_V1_FILES = frozenset(
    {
        "gold-300-candidates-v1.json",
        "gold-300-candidates-v1.approval.json",
        "gold-300-candidates-v1.lock.json",
        "rule-chain-v1.json",
        "rule-chain-v1.manifest.json",
        "hierarchical-rag-stress-v2.json",
        "hierarchical-rag-stress-v2.manifest.json",
        "hierarchical-rag-stress-pilot-v1.json",
        "hierarchical-rag-stress-pilot-v1.manifest.json",
        "t140-split-v1.json",
    }
)
GOLD_360_V1 = ARCHIVE_V1_DIR / 'gold-300-candidates-v1.json'
GOLD_360_V1_APPROVAL = ARCHIVE_V1_DIR / 'gold-300-candidates-v1.approval.json'
GOLD_360_V1_LOCK = ARCHIVE_V1_DIR / 'gold-300-candidates-v1.lock.json'
RULE_CHAIN_V1 = ARCHIVE_V1_DIR / 'rule-chain-v1.json'
RULE_CHAIN_V1_MANIFEST = ARCHIVE_V1_DIR / 'rule-chain-v1.manifest.json'
STRESS_V2 = ARCHIVE_V1_DIR / 'hierarchical-rag-stress-v2.json'
STRESS_V2_MANIFEST = ARCHIVE_V1_DIR / 'hierarchical-rag-stress-v2.manifest.json'
STRESS_PILOT_V1 = ARCHIVE_V1_DIR / 'hierarchical-rag-stress-pilot-v1.json'
STRESS_PILOT_V1_MANIFEST = ARCHIVE_V1_DIR / 'hierarchical-rag-stress-pilot-v1.manifest.json'
T140_SPLIT_V1 = ARCHIVE_V1_DIR / 't140-split-v1.json'
BENCHMARK_V2 = BENCHMARK_DIR / 'edu-law-benchmark-v2.json'
# v2 after the 26/10 source audit (same case IDs and dev/held-out membership); T163F measures on it.
BENCHMARK_V2_1 = BENCHMARK_DIR / 'edu-law-benchmark-v2.1.json'
BENCHMARK_V2_1_SPLIT = BENCHMARK_DIR / 'edu-law-benchmark-v2.1-split-v1.json'
# 300-case score-blind subset of v2.1 (user 26/10); same rows, IDs and dev/held-out membership.
BENCHMARK_V2_2 = BENCHMARK_DIR / 'edu-law-benchmark-v2.2.json'
BENCHMARK_V2_2_SPLIT = BENCHMARK_DIR / 'edu-law-benchmark-v2.2-split-v1.json'
# v2.2 + wording corrections of 54 cases (user 28/10); same IDs, labels, evidence and split.
BENCHMARK_V2_3 = BENCHMARK_DIR / 'edu-law-benchmark-v2.3.json'
BENCHMARK_V2_3_SPLIT = BENCHMARK_DIR / 'edu-law-benchmark-v2.3-split-v1.json'


def current_location(recorded: str | PurePosixPath) -> PurePosixPath:
    """Repository-relative current location of a recorded benchmark path."""
    path = PurePosixPath(str(recorded).replace('\\', '/'))
    if path.parent == BENCHMARK_DIR and path.name in MOVED_V1_FILES:
        return ARCHIVE_V1_DIR / path.name
    return path


def resolve_recorded_path(root: Path, recorded: str | PurePosixPath) -> Path:
    """Absolute current path under `root` for a path written into a frozen record."""
    return root / Path(current_location(recorded))
