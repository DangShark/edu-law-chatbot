import asyncio
import json

import httpx
from edu_law_rag.providers.chat import ChatMessage
from edu_law_rag.providers.output_schema import current_output_schema, output_schema
from edu_law_rag.providers.remote import QWEN_MODEL, RemoteChatClient, RemoteChatSettings
from edu_law_rag.providers.workflow import AsyncChatAdapter


def test_schema_is_sent_only_for_the_current_call_and_propagates_to_worker():
    seen = []

    def handle(request):
        seen.append(json.loads(request.content)['response_format'])
        return httpx.Response(200, json={
            'model': QWEN_MODEL,
            'choices': [{'message': {'content': '{"ok":true}'}, 'finish_reason': 'stop'}],
        })

    with RemoteChatClient(RemoteChatSettings.from_mapping({
        'REMOTE_LLM_BASE_URL': 'https://unit.example/v1', 'REMOTE_LLM_TOKEN': 'test-only',
    }), httpx.Client(transport=httpx.MockTransport(handle))) as client:
        provider = AsyncChatAdapter(client)

        async def run():
            schema = {'type': 'object', 'properties': {'ok': {'type': 'boolean'}}}
            with output_schema(schema):
                await provider.complete_json((ChatMessage(role='user', content='JSON'),))
            assert current_output_schema() is None
            await provider.complete_json((ChatMessage(role='user', content='JSON'),))

        asyncio.run(run())
    assert seen[0]['type'] == 'json_schema'
    assert seen[0]['json_schema']['schema']['properties']['ok']['type'] == 'boolean'
    assert seen[1] == {'type': 'json_object'}


def test_concurrent_schema_contexts_do_not_leak():
    async def run():
        async def call(name):
            with output_schema({'title': name}):
                await asyncio.sleep(0)
                return await asyncio.to_thread(current_output_schema)
        assert await asyncio.gather(call('generator'), call('verifier')) == [
            {'title': 'generator'}, {'title': 'verifier'},
        ]
        assert current_output_schema() is None
    asyncio.run(run())
