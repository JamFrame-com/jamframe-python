from __future__ import annotations

import asyncio
from typing import Any, List

import httpx
import pytest

from jamframe import (
    AsyncClient,
    BadRequestError,
    ConflictError,
    InternalServerError,
    NotFoundError,
    RateLimitError,
    RenderJobCanceledError,
    RenderJobFailedError,
    SDKError,
)

from .conftest import (
    DESIGN,
    POST,
    RESULT,
    STORAGE_CONNECTION,
    STORAGE_RESULT,
    FakeTime,
    MockAPI,
    job,
    json_response,
    make_async_client,
)


def run(coro: Any) -> Any:
    return asyncio.run(coro)


def test_async_whoami_and_headers(api: MockAPI, fake_time: FakeTime) -> None:
    async def go() -> Any:
        async with make_async_client(api, fake_time) as client:
            return await client.whoami()

    api.add("POST", "/auth", json_response(200, {"workspaceId": "ws_1", "username": "Jane"}))
    assert run(go()) == {"workspaceId": "ws_1", "username": "Jane"}
    assert api.last.headers["authorization"].startswith("Bearer ")


def test_async_render_waits_for_202(api: MockAPI, fake_time: FakeTime) -> None:
    api.add("POST", "/render", json_response(202, {"data": {"jobId": "job_1", "status": "running"}}))
    api.add("GET", "/render-jobs/job_1", json_response(200, {"job": job("running")}), json_response(200, {"job": job("succeeded")}))

    async def go() -> Any:
        client = make_async_client(api, fake_time)
        try:
            return await client.render("tpl_1", response={"format": "mp4"})
        finally:
            await client.close()

    out = run(go())
    assert out["data"]["format"] == "mp4"
    assert fake_time.sleeps == [1.0]


def test_async_render_and_wait_failed(api: MockAPI, fake_time: FakeTime) -> None:
    api.add("POST", "/render", json_response(202, {"data": {"jobId": "job_1", "status": "queued"}}))
    api.add("GET", "/render-jobs/job_1", json_response(200, {"job": job("failed")}))
    client = make_async_client(api, fake_time)
    with pytest.raises(RenderJobFailedError):
        run(client.render_and_wait("tpl_1"))
    assert api.body(0)["async"] is True


def test_async_render_and_wait_canceled(api: MockAPI, fake_time: FakeTime) -> None:
    api.add("POST", "/render", json_response(202, {"data": {"jobId": "job_1", "status": "queued"}}))
    api.add("GET", "/render-jobs/job_1", json_response(200, {"job": job("queued")}), json_response(200, {"job": job("canceled")}))
    client = make_async_client(api, fake_time)
    with pytest.raises(RenderJobCanceledError) as info:
        run(client.render_and_wait("tpl_1", tag="order-1042"))
    assert str(info.value) == "The render job was canceled. No credits were charged."
    assert info.value.job["status"] == "canceled"
    assert api.body(0)["tag"] == "order-1042"
    assert fake_time.sleeps == [1.0]


def test_async_wait_stops_on_an_unknown_status(api: MockAPI, fake_time: FakeTime) -> None:
    api.add("GET", "/render-jobs/job_1", json_response(200, {"job": job("archived")}))
    client = make_async_client(api, fake_time)
    with pytest.raises(SDKError, match="'archived'"):
        run(client.render_jobs.wait("job_1"))
    assert fake_time.sleeps == []
    assert len(api.requests) == 1


def test_async_render_jobs_list_iter_and_cancel(api: MockAPI, fake_time: FakeTime) -> None:
    api.add(
        "GET",
        "/render-jobs",
        json_response(200, {"jobs": [job("queued", id="a")], "pagination": {"nextCursor": "a", "hasMore": True}}),
        json_response(200, {"jobs": [job("queued", id="b")], "pagination": {"nextCursor": None, "hasMore": False}}),
    )
    api.add("POST", "/render-jobs/a/cancel", json_response(200, {"job": job("canceled", id="a")}))
    api.add(
        "POST",
        "/render-jobs/b/cancel",
        json_response(409, {"error": "CONFLICT", "message": "The render job already finished (succeeded)"}),
    )
    client = make_async_client(api, fake_time)

    async def go() -> List[str]:
        return [j["id"] async for j in client.render_jobs.iter(status="queued", limit=1)]

    assert run(go()) == ["a", "b"]
    assert [r.url.params.get("cursor") for r in api.requests] == [None, "a"]
    assert all(r.url.params["status"] == "queued" for r in api.requests)
    page = run(client.render_jobs.list(status="queued", cursor="a"))
    assert page["jobs"][0]["id"] == "b"
    assert run(client.render_jobs.cancel("a"))["status"] == "canceled"
    with pytest.raises(ConflictError) as info:
        run(client.render_jobs.cancel("b"))
    assert info.value.message == "The render job already finished (succeeded)"


def test_async_render_file(api: MockAPI, fake_time: FakeTime) -> None:
    pdf = b"%PDF-1.7 ..."
    headers = {
        "Content-Type": "application/pdf",
        "Content-Disposition": 'inline; filename="invoice-1042.pdf"',
        "X-Render-Id": "rnd_9",
        "X-Render-Credits": "2",
        "X-Render-Pages": "1,2",
        "X-Render-Ms": "1840",
        "X-Render-Warnings": '["Unknown key: titel"]',
    }
    api.add(
        "POST",
        "/render",
        httpx.Response(200, content=pdf, headers=headers),
        json_response(400, {"error": "VALIDATION_ERROR", "message": 'response.type "file" can\'t be used with a video'}),
    )
    client = make_async_client(api, fake_time)
    file = run(client.render_file("tpl_1", response={"format": "pdf", "name": "invoice-1042"}))
    assert file.content == pdf
    assert (file.content_type, file.file_name, file.render_id) == ("application/pdf", "invoice-1042.pdf", "rnd_9")
    assert (file.credits, file.pages, file.duration_ms, file.ai_credits) == (2, [1, 2], 1840, None)
    assert file.warnings == ["Unknown key: titel"]
    assert api.body() == {"templateId": "tpl_1", "response": {"format": "pdf", "name": "invoice-1042", "type": "file"}}
    with pytest.raises(BadRequestError) as info:
        run(client.render_file("tpl_1", response={"format": "mp4"}))
    assert info.value.code == "VALIDATION_ERROR"
    assert len(api.requests) == 2


def test_async_render_refuses_the_file_type(api: MockAPI, fake_time: FakeTime) -> None:
    client = make_async_client(api, fake_time)
    with pytest.raises(SDKError, match="render_file"):
        run(client.render("tpl_1", response={"type": "file"}))
    assert api.requests == []


def test_async_wait_refuses_a_success_without_result(api: MockAPI, fake_time: FakeTime) -> None:
    api.add("GET", "/render-jobs/job_1", json_response(200, {"job": job("succeeded", result=None)}))
    client = make_async_client(api, fake_time)
    with pytest.raises(SDKError, match="without a result"):
        run(client.render_jobs.wait("job_1"))


def test_async_iter_designs(api: MockAPI, fake_time: FakeTime) -> None:
    api.add(
        "GET",
        "/designs",
        json_response(200, {"designs": [dict(DESIGN, id="a")], "pagination": {"nextCursor": "a", "hasMore": True}}),
        json_response(200, {"designs": [dict(DESIGN, id="b")], "pagination": {"nextCursor": None, "hasMore": False}}),
    )
    client = make_async_client(api, fake_time)

    async def go() -> List[str]:
        return [d["id"] async for d in client.designs.iter(source="library", q="reel")]

    assert run(go()) == ["a", "b"]
    assert [r.url.params.get("cursor") for r in api.requests] == [None, "a"]
    assert [r.url.params.get("q") for r in api.requests] == ["reel", "reel"]


def test_async_designs_in_one_folder(api: MockAPI, fake_time: FakeTime) -> None:
    api.add(
        "GET",
        "/designs",
        json_response(200, {"designs": [dict(DESIGN, id="a")], "pagination": {"nextCursor": "a", "hasMore": True}}),
        json_response(200, {"designs": [dict(DESIGN, id="b")], "pagination": {"nextCursor": None, "hasMore": False}}),
    )
    client = make_async_client(api, fake_time)

    async def go() -> List[str]:
        return [d["id"] async for d in client.designs.iter(folder="Sunny Bakery")]

    assert run(go()) == ["a", "b"]
    assert [r.url.params.get("folder") for r in api.requests] == ["Sunny Bakery", "Sunny Bakery"]


def test_async_templates_and_brand_library(api: MockAPI, fake_time: FakeTime) -> None:
    asset = {"id": "ast_1", "kind": "image", "name": "Logo", "url": "https://cdn.example.com/logo.png", "tags": []}
    api.add("POST", "/designs/tpl_1/duplicate", json_response(201, {"design": dict(DESIGN, id="tpl_2")}))
    api.add("PATCH", "/designs/tpl_2", json_response(200, {"design": dict(DESIGN, id="tpl_2")}))
    api.add("POST", "/assets/upload", json_response(201, {"asset": asset}))
    api.add(
        "GET",
        "/assets",
        json_response(200, {"assets": [asset], "pagination": {"nextCursor": "ast_1", "hasMore": True}}),
        json_response(200, {"assets": [dict(asset, id="ast_2")], "pagination": {"nextCursor": None, "hasMore": False}}),
    )
    client = make_async_client(api, fake_time)

    async def go() -> List[str]:
        copy = await client.designs.duplicate("tpl_1")
        assert api.last.content == b""
        await client.designs.update(copy["id"], folder=None)
        assert api.body() == {"folder": None}
        await client.assets.upload(file=b"PNGDATA", filename="logo.png", tags=["logo", "white"])
        assert b"logo,white" in api.last.content
        return [a["id"] async for a in client.assets.iter(kind="image")]

    assert run(go()) == ["ast_1", "ast_2"]


def test_async_renders_get(api: MockAPI, fake_time: FakeTime) -> None:
    item = {"id": "rnd_1", "status": "succeeded", "outputs": []}
    api.add("GET", "/renders/rnd_1", json_response(200, {"render": item}))
    client = make_async_client(api, fake_time)
    assert run(client.renders.get("rnd_1")) == item
    assert api.last.url.path == "/v1/renders/rnd_1"


def test_async_render_sends_storage_and_reads_the_result(api: MockAPI, fake_time: FakeTime) -> None:
    api.add("POST", "/render", json_response(200, {"data": dict(RESULT, storage=STORAGE_RESULT)}))
    client = make_async_client(api, fake_time)
    out = run(client.render("tpl_1", response={"format": "pdf", "storage": {"connection": "sc_1", "folder": "invoices/2026"}}))
    assert out["data"].get("storage") == STORAGE_RESULT
    assert api.body()["response"] == {"format": "pdf", "storage": {"connection": "sc_1", "folder": "invoices/2026"}}


def test_async_storage_connections(api: MockAPI, fake_time: FakeTime) -> None:
    api.add("GET", "/storage-connections", json_response(200, {"connections": [STORAGE_CONNECTION]}))
    api.add("GET", "/storage-connections/sc_1", json_response(200, {"connection": STORAGE_CONNECTION}))
    api.add("GET", "/storage-connections/nope", json_response(404, {"error": "NOT_FOUND", "message": "Storage connection nope not found in this workspace"}))
    client = make_async_client(api, fake_time)
    assert run(client.storage_connections.list()) == [STORAGE_CONNECTION]
    assert run(client.storage_connections.get("sc_1")) == STORAGE_CONNECTION
    with pytest.raises(NotFoundError):
        run(client.storage_connections.get("nope"))
    assert api.calls() == [
        "GET /v1/storage-connections",
        "GET /v1/storage-connections/sc_1",
        "GET /v1/storage-connections/nope",
    ]


def test_async_retries(api: MockAPI, fake_time: FakeTime) -> None:
    api.add(
        "POST",
        "/render",
        json_response(429, {"error": "RATE_LIMITED", "message": "x"}, {"Retry-After": "2"}),
        json_response(200, {"data": RESULT}),
    )
    api.add("GET", "/social/posts/post_1", httpx.ConnectError("refused"), json_response(200, {"post": POST}))
    api.add("POST", "/social/posts", json_response(502, {"error": "INTERNAL", "message": "x"}))
    client = make_async_client(api, fake_time)
    assert run(client.render("tpl_1"))["data"] == RESULT
    assert run(client.social.posts.get("post_1")) == POST
    with pytest.raises(InternalServerError):
        run(client.social.posts.create(renderId="r", accounts=["a"]))
    assert fake_time.sleeps == [2.0, 0.5]
    assert api.calls().count("POST /v1/social/posts") == 1


def test_async_rate_limit_too_long(api: MockAPI, fake_time: FakeTime) -> None:
    api.add("GET", "/social/accounts", json_response(429, {"error": "RATE_LIMITED", "message": "x"}, {"Retry-After": "90"}))
    client = make_async_client(api, fake_time)
    with pytest.raises(RateLimitError):
        run(client.social.accounts.list())


def test_async_own_http_client_not_closed(api: MockAPI) -> None:
    http = httpx.AsyncClient(transport=httpx.MockTransport(api.handler))

    async def go() -> None:
        async with AsyncClient("k", base_url="https://api.test", http_client=http):
            pass

    run(go())
    assert not http.is_closed
