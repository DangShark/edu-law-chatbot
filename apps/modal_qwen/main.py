"""Modal deployment wiring only; business logic lives in rag_engine/serving.

Sources: https://modal.com/docs/guide/webhooks and https://modal.com/docs/guide/images
"""

import os
from pathlib import Path

import modal

# Paused by the user for cost control. Only an explicit local opt-in may deploy.
if modal.is_local() and os.environ.get("EDU_LAW_MODAL_ENABLED") != "1":
    raise RuntimeError("Modal usage is paused; see docs/operations/modal-pause-20261008.md")

app = modal.App("edu-law-qwen35-4b")
cache = modal.Volume.from_name("edu-law-qwen35-hf-cache", create_if_missing=True)
image = (
    modal.Image.from_registry(
        "vllm/vllm-openai@sha256:8a69ffad015f138d7170c4ddc429e230a3bc1c1719f67e14324749df200a4b90",
        # The pinned registry image has python3 only. Modal requires `python`;
        # alias its existing interpreter to retain the installed vLLM dependencies.
        setup_dockerfile_commands=[
            "RUN ln -sf /usr/bin/python3 /usr/local/bin/python",
            "RUN python -m pip --version",
            'RUN python -c "import sys, fastapi, httpx, pydantic; '
            "from importlib.metadata import version; "
            "assert sys.version_info[:2] == (3, 12); "
            "print(sys.version); print('vLLM:', version('vllm'))\"",
        ],
    )
    .entrypoint([])
    .env(
        {
            "HF_HOME": "/cache/huggingface",
            "VLLM_NO_USAGE_STATS": "1",
            "DO_NOT_TRACK": "1",
            "PYTHONPATH": "/opt",
            "HF_HUB_DISABLE_TELEMETRY": "1",
        }
    )
)

if modal.is_local():
    # Modal imports this module as /root/main.py in the container. Only the
    # deployment client has the local repository and packages sources for upload.
    host_source = (
        Path(__file__).resolve().parents[2] / "packages/rag_engine/src/edu_law_rag/serving"
    )
    # Namespace parent prevents importing local retrieval/__init__ and its dependencies.
    image = image.add_local_dir(host_source, remote_path="/opt/edu_law_rag/serving")


@app.function(
    image=image,
    gpu="L4",
    cpu=4,
    memory=32768,
    volumes={"/cache": cache},
    secrets=[modal.Secret.from_name("edu-law-qwen-host")],
    min_containers=0,
    max_containers=1,
    scaledown_window=60,
    timeout=1200,
    startup_timeout=1200,
)
@modal.concurrent(max_inputs=8)
@modal.asgi_app()
def serve():
    from edu_law_rag.serving.settings import HostSettings
    from edu_law_rag.serving.vllm_backend import create_vllm_app
    from pydantic import SecretStr

    return create_vllm_app(HostSettings(token=SecretStr(os.environ.get("REMOTE_LLM_TOKEN", ""))))
