"""Deployment wiring for the pinned classifier; business logic is in rag_engine."""

import os
from pathlib import Path

import modal

# Paused by the user for cost control. Only an explicit local opt-in may deploy.
if modal.is_local() and os.environ.get("EDU_LAW_MODAL_ENABLED") != "1":
    raise RuntimeError("Modal usage is paused; see docs/operations/modal-pause-20261008.md")

app = modal.App("edu-law-vietnamese-reranker")
cache = modal.Volume.from_name("edu-law-vietnamese-reranker-cache", create_if_missing=True)
image = (
    modal.Image.from_registry(
        "vllm/vllm-openai@sha256:8a69ffad015f138d7170c4ddc429e230a3bc1c1719f67e14324749df200a4b90",
        setup_dockerfile_commands=["RUN ln -sf /usr/bin/python3 /usr/local/bin/python"],
    )
    .entrypoint([])
    .env(
        {
            "HF_HOME": "/cache/huggingface",
            "PYTHONPATH": "/opt",
            "HF_HUB_DISABLE_TELEMETRY": "1",
            "DO_NOT_TRACK": "1",
        }
    )
)
if modal.is_local():
    source = Path(__file__).resolve().parents[2] / "packages/rag_engine/src/edu_law_rag/reranking"
    image = image.add_local_dir(source, remote_path="/opt/edu_law_rag/reranking")


@app.function(
    image=image,
    gpu="L4",
    cpu=4,
    memory=16384,
    volumes={"/cache": cache},
    secrets=[modal.Secret.from_name("edu-law-qwen-host")],
    min_containers=0,
    max_containers=1,
    scaledown_window=60,
    timeout=1200,
    startup_timeout=1200,
)
@modal.asgi_app()
def serve():
    from edu_law_rag.reranking.classifier import VietnameseClassifier
    from edu_law_rag.reranking.host import create_reranker_app

    token = os.environ.get("REMOTE_LLM_TOKEN", "")
    if not token:
        raise ValueError("REMOTE_LLM_TOKEN required before model initialization")
    return create_reranker_app(VietnameseClassifier(), token)
