from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from edu_law_data.pipeline import VlmQueueItem
from edu_law_data.vlm import clean_vlm_markdown


class PageTranscriber(Protocol):
    def extract_page(self, image_path: Path) -> str: ...


class VlmBatchReport(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: str = "1.0"
    selected_pages: int = Field(ge=0)
    processed_pages: int = Field(ge=0)
    skipped_pages: int = Field(ge=0)
    review_required_pages: tuple[str, ...]


def _safe_output_child(output_dir: Path, relative_path: str) -> Path:
    root = output_dir.resolve()
    candidate = (root / relative_path).resolve()
    if candidate != root and root not in candidate.parents:
        raise ValueError(f"path escapes output directory: {relative_path}")
    return candidate


def load_vlm_queue(queue_path: Path) -> tuple[VlmQueueItem, ...]:
    payload = json.loads(queue_path.read_text(encoding="utf-8"))
    items = TypeAdapter(list[VlmQueueItem]).validate_python(payload)
    return tuple(items)


def select_review_required(
    *, output_dir: Path, queue: Iterable[VlmQueueItem]
) -> tuple[VlmQueueItem, ...]:
    selected: list[VlmQueueItem] = []
    for item in queue:
        result_path = _safe_output_child(
            output_dir,
            f"vlm_results/{item.document_id}/page_{item.canonical_page:03d}.md",
        )
        if result_path.is_file() and "[KHÔNG ĐỌC ĐƯỢC]" in result_path.read_text(
            encoding="utf-8"
        ):
            selected.append(item)
    return tuple(selected)


def _write_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_suffix(f"{path.suffix}.tmp")
    temporary_path.write_text(text, encoding="utf-8")
    temporary_path.replace(path)


def process_vlm_queue(
    *,
    output_dir: Path,
    queue: Iterable[VlmQueueItem],
    client: PageTranscriber,
    limit: int | None = None,
    overwrite: bool = False,
) -> VlmBatchReport:
    if limit is not None and limit < 1:
        raise ValueError("limit must be at least 1")

    selected = list(queue)
    if limit is not None:
        selected = selected[:limit]

    processed = 0
    skipped = 0
    review_required: list[str] = []
    for item in selected:
        image_path = _safe_output_child(output_dir, item.image_path)
        if not image_path.is_file():
            raise FileNotFoundError(f"rendered page image does not exist: {image_path}")

        result_path = _safe_output_child(
            output_dir,
            f"vlm_results/{item.document_id}/page_{item.canonical_page:03d}.md",
        )
        if result_path.is_file() and not overwrite:
            skipped += 1
            content = result_path.read_text(encoding="utf-8")
        else:
            content = clean_vlm_markdown(client.extract_page(image_path))
            if not content:
                raise ValueError(
                    f"empty VLM transcription for {item.document_id} page {item.canonical_page}"
                )
            _write_atomic(result_path, content.rstrip() + "\n")
            processed += 1

        if "[KHÔNG ĐỌC ĐƯỢC]" in content:
            review_required.append(f"{item.document_id}:{item.canonical_page}")

    report = VlmBatchReport(
        selected_pages=len(selected),
        processed_pages=processed,
        skipped_pages=skipped,
        review_required_pages=tuple(review_required),
    )
    report_path = output_dir / "reports/vlm-batch.json"
    _write_atomic(
        report_path,
        json.dumps(report.model_dump(mode="json"), ensure_ascii=False, indent=2, sort_keys=True)
        + "\n",
    )
    return report
