from contextlib import closing

import pytest
from edu_law_rag.retrieval.content import ContentUnit
from edu_law_rag.retrieval.standard.validation import validate_payloads
from qdrant_client import QdrantClient, models


def test_payload_validation_rejects_modified_text_and_missing_nodes() -> None:
    unit = ContentUnit(
        node_id="article",
        document_id="vnu_qd_3626_2022",
        node_type="ARTICLE",
        text="Văn bản canonical.",
        hierarchy_path=("Điều 1",),
        page_start=1,
        page_end=1,
        canonical_path="data/main_data/canonical/2022.pdf",
    )
    with closing(QdrantClient(location=":memory:")) as client:
        client.create_collection(
            "test",
            vectors_config={"dense": models.VectorParams(size=2, distance=models.Distance.COSINE)},
        )
        with pytest.raises(ValueError, match="payload"):
            validate_payloads(client, "test", (unit,))
        payload = unit.model_dump(mode="json", by_alias=True)
        client.upsert(
            "test", [models.PointStruct(id=1, vector={"dense": [1.0, 0.0]}, payload=payload)]
        )
        validate_payloads(client, "test", (unit,))
        client.set_payload("test", {"text": "Quy định giả."}, points=[1])
        with pytest.raises(ValueError, match="payload"):
            validate_payloads(client, "test", (unit,))
