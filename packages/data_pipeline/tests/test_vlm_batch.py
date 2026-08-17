from pathlib import Path

import pytest
from edu_law_data.pipeline import VlmQueueItem
from edu_law_data.vlm_batch import process_vlm_queue, select_review_required


class FakeVlmClient:
    def __init__(self, response: str) -> None:
        self.response = response
        self.calls: list[Path] = []

    def extract_page(self, image_path: Path) -> str:
        self.calls.append(image_path)
        return self.response


def _queue_item() -> VlmQueueItem:
    return VlmQueueItem(
        document_id="vnu_qd_5115_2014",
        document_number="5115/QĐ-ĐHQGHN",
        canonical_page=1,
        canonical_path="data/main_data/canonical/source.pdf",
        image_path="rendered/vnu_qd_5115_2014/page_001.png",
    )


def test_process_vlm_queue_writes_resumable_page_result(tmp_path: Path) -> None:
    image_path = tmp_path / _queue_item().image_path
    image_path.parent.mkdir(parents=True)
    image_path.write_bytes(b"png")
    client = FakeVlmClient("#### Điều 1. Phạm vi\nNội dung")

    first = process_vlm_queue(output_dir=tmp_path, queue=(_queue_item(),), client=client)
    second = process_vlm_queue(output_dir=tmp_path, queue=(_queue_item(),), client=client)

    result_path = tmp_path / "vlm_results/vnu_qd_5115_2014/page_001.md"
    assert result_path.read_text(encoding="utf-8") == "#### Điều 1. Phạm vi\nNội dung\n"
    assert first.processed_pages == 1
    assert second.skipped_pages == 1
    assert client.calls == [image_path]


def test_process_vlm_queue_rejects_missing_rendered_image(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="page_001.png"):
        process_vlm_queue(
            output_dir=tmp_path,
            queue=(_queue_item(),),
            client=FakeVlmClient("text"),
        )


def test_process_vlm_queue_flags_uncertain_transcription_for_review(tmp_path: Path) -> None:
    image_path = tmp_path / _queue_item().image_path
    image_path.parent.mkdir(parents=True)
    image_path.write_bytes(b"png")

    report = process_vlm_queue(
        output_dir=tmp_path,
        queue=(_queue_item(),),
        client=FakeVlmClient("[KHÔNG ĐỌC ĐƯỢC]"),
    )

    assert report.review_required_pages == ("vnu_qd_5115_2014:1",)


def test_select_review_required_only_returns_existing_uncertain_results(tmp_path: Path) -> None:
    result_path = tmp_path / "vlm_results/vnu_qd_5115_2014/page_001.md"
    result_path.parent.mkdir(parents=True)
    result_path.write_text("[KHÔNG ĐỌC ĐƯỢC]\n", encoding="utf-8")

    selected = select_review_required(output_dir=tmp_path, queue=(_queue_item(),))

    assert selected == (_queue_item(),)
