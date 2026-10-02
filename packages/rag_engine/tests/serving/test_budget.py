import threading
from types import SimpleNamespace

import pytest
from edu_law_rag.serving.contracts import CompletionRequest, HostFailure, check_context_budget
from edu_law_rag.serving.qwen import QwenBackend


def test_prompt_and_output_share_context_budget_without_truncation() -> None:
    check_context_budget(24000, 8000, 32000)
    with pytest.raises(HostFailure, match="CONTEXT_LIMIT"):
        check_context_budget(24001, 8000, 32000)


def test_context_error_does_not_poison_backend_or_call_generate() -> None:
    from edu_law_rag.providers.remote import QWEN_MODEL, QWEN_REVISION

    class FakeOOM(RuntimeError):
        pass

    backend = object.__new__(QwenBackend)
    backend.ready = True
    backend.lock = threading.Lock()
    backend.context_tokens = 32768
    backend.torch = SimpleNamespace(cuda=SimpleNamespace(OutOfMemoryError=FakeOOM))

    def template(*args: object, **kwargs: object) -> SimpleNamespace:
        # Transformers 5.18 defaults to BatchEncoding, not a token tensor.
        assert kwargs.get("return_dict") is False
        return SimpleNamespace(shape=(1, 32000))

    backend.tokenizer = SimpleNamespace(apply_chat_template=template)
    request = CompletionRequest(
        model=QWEN_MODEL,
        model_revision=QWEN_REVISION,
        messages=[{"role": "user", "content": "test"}],
        max_tokens=1024,
    )
    with pytest.raises(HostFailure, match="CONTEXT_LIMIT"):
        backend.complete(request)
    assert backend.ready and not backend.lock.locked()


def test_waiting_request_rechecks_readiness_after_worker_failure() -> None:
    from edu_law_rag.providers.remote import QWEN_MODEL, QWEN_REVISION

    backend = object.__new__(QwenBackend)
    backend.ready = True
    backend.torch = SimpleNamespace(cuda=SimpleNamespace(OutOfMemoryError=MemoryError))

    def forbidden_template(*args: object, **kwargs: object) -> None:
        pytest.fail("A queued request must not generate after the preceding OOM")

    backend.tokenizer = SimpleNamespace(apply_chat_template=forbidden_template)

    class FailingWorkerLock:
        released = False

        def acquire(self, *, timeout: int) -> bool:
            backend.ready = False  # Previous GPU request failed while this one waited.
            return True

        def release(self) -> None:
            self.released = True

    lock = FailingWorkerLock()
    backend.lock = lock
    request = CompletionRequest(
        model=QWEN_MODEL,
        model_revision=QWEN_REVISION,
        messages=[{"role": "user", "content": "test"}],
        max_tokens=1024,
    )
    with pytest.raises(HostFailure, match="NOT_READY"):
        backend.complete(request)
    assert lock.released
