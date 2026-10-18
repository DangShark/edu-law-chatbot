"""Synthetic operational smoke, never a legal benchmark or score-based retry."""

import json
from pathlib import Path
from typing import Any

from edu_law_rag.reranking.contracts import ScoreDocument, ScoreRequest
from edu_law_rag.retrieval.cross_encoder import CrossEncoderClient


async def run_classifier_smoke(client: CrossEncoderClient, output: Path) -> dict[str, Any]:
    health = client.health()
    request = ScoreRequest(
        query="Trí tuệ nhân tạo là gì?",
        documents=(
            ScoreDocument(
                id="match",
                text="Trí tuệ nhân tạo là công nghệ giúp máy móc học hỏi và giải quyết vấn đề.",
            ),
            ScoreDocument(id="noise", text="Thời tiết hôm nay rất đẹp và trời có nắng."),
        ),
    )
    responses = [await client.score(request) for _ in range(3)]
    vectors = [[s.score for s in r.scores] for r in responses]
    max_difference = max(
        abs(a - b) for vector in vectors for a, b in zip(vector, vectors[0], strict=True)
    )
    long_request = ScoreRequest(
        query="Chuỗi kiểm thử cuối cùng là gì?",
        documents=(
            ScoreDocument(
                id="long",
                text="Đây là nội dung giới thiệu của phép kiểm thử. " * 1400
                + "Chuỗi kiểm thử cuối cùng là ALPHA_END.",
            ),
        ),
    )
    long_response = await client.score(long_request)
    tail = long_response.scores[0]
    tail_fully_scored = len(tail.windows) > 1 and tail.windows[-1].end == tail.passage_tokens
    passed = vectors[0][0] > vectors[0][1] and max_difference < 1e-5 and tail_fully_scored
    report = {
        "status": "PASS" if passed else "FAIL",
        "health": health,
        "repeatedMaxAbsoluteDifference": max_difference,
        "repeatedResponses": [r.model_dump(mode="json", by_alias=True) for r in responses],
        "longResponse": long_response.model_dump(mode="json", by_alias=True),
        "tailFullyScored": tail_fully_scored,
        "physicalRequests": 4,
        "limitations": ["SYNTHETIC_OPERATIONAL_ONLY", "NOT_LEGAL_ACCURACY"],
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report
