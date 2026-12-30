from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, List

import httpx
import pytest

import jamframe
from jamframe import (
    APIError,
    BadRequestError,
    Client,
    ConflictError,
    NotFoundError,
    RenderFile,
    RenderJobCanceledError,
    RenderJobFailedError,
    SDKError,
    WaitTimeoutError,
    file_urls,
)
from jamframe._base import content_disposition_filename, normalize_base_url
from jamframe.types import TableRow

from .conftest import (
    BASE,
    DESIGN,
    KEY,
    POST,
    RESULT,
    STORAGE_CONNECTION,
    STORAGE_RESULT,
    SUBSCRIPTION,
    FakeTime,
    MockAPI,
    job,
    json_response,
    make_client,
)

PAGE_END = {"nextCursor": None, "hasMore": False}

# ---------------------------------------------------------------- construction


def test_version_matches_pyproject() -> None:
    text = (Path(__file__).resolve().parents[1] / "pyproject.toml").read_text()
    match = re.search(r'^version = "([^"]+)"', text, re.M)
    assert match and match.group(1) == jamframe.__version__


def test_brand_aliases() -> None:
    assert jamframe.JamFrame is jamframe.Client
    assert jamframe.AsyncJamFrame is jamframe.AsyncClient
    assert jamframe.PRODUCT_NAME == "JamFrame"


@pytest.mark.parametrize(
    "given, expected",
    [
        ("https://api.example.com", "https://api.example.com/v1"),
        ("https://api.example.com/", "https://api.example.com/v1"),
        ("https://api.example.com/v1", "https://api.example.com/v1"),
        ("https://api.example.com/v1/", "https://api.example.com/v1"),
        ("http://localhost:3100", "http://localhost:3100/v1"),
        # The older address keeps working as given.
        ("https://app.example.com/api/v1", "https://app.example.com/api/v1"),
        ("https://app.example.com/api/v1/", "https://app.example.com/api/v1"),
    ],
)
def test_base_url_normalisation(given: str, expected: str) -> None:
    assert normalize_base_url(given) == expected


def test_bad_base_url() -> None:
    with pytest.raises(SDKError):
        Client("k", base_url="app.example.com")


def test_reads_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JAMFRAME_API_KEY", "jf_live_env")
    monkeypatch.setenv("JAMFRAME_BASE_URL", "http://localhost:3100")
    with Client() as client:
        assert client.api_key == "jf_live_env"
        assert client.base_url == "http://localhost:3100/v1"
        assert "jf_live_env" not in repr(client)


def test_default_base_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("JAMFRAME_BASE_URL", raising=False)
    with Client("k") as client:
        assert client.base_url == "https://api.jamframe.com/v1"


def test_missing_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("JAMFRAME_API_KEY", raising=False)
    with pytest.raises(SDKError, match="JAMFRAME_API_KEY"):
        Client()


def test_headers(api: MockAPI, client: Client) -> None:
    api.add("POST", "/auth", json_response(200, {"workspaceId": "ws_1", "username": "Jane"}))
    assert client.whoami() == {"workspaceId": "ws_1", "username": "Jane"}
    request = api.last
    assert str(request.url) == f"{BASE}/v1/auth"
    assert request.headers["authorization"] == f"Bearer {KEY}"
    assert request.headers["accept"] == "application/json"
    assert request.headers["user-agent"] == f"jamframe-python/{jamframe.__version__}"


def test_custom_user_agent(api: MockAPI, fake_time: FakeTime) -> None:
    client = make_client(api, fake_time, user_agent="my-app/2.0")
    api.add("POST", "/auth", json_response(200, {"username": "Jane"}))
    client.whoami()
    assert api.last.headers["user-agent"] == f"my-app/2.0 jamframe-python/{jamframe.__version__}"


def test_own_http_client_not_closed(api: MockAPI, fake_time: FakeTime) -> None:
    http = httpx.Client(transport=httpx.MockTransport(api.handler))
    with Client("k", base_url=BASE, http_client=http):
        pass
    assert not http.is_closed


# ---------------------------------------------------------------- render


def test_render_sync(api: MockAPI, client: Client) -> None:
    api.add("POST", "/render", json_response(200, {"data": RESULT, "warnings": ["Unknown key: titel"]}))
    out = client.render("tpl_1", {"title": "Hi", "page2@title.color": "#fff"}, response={"format": "png", "scale": 2})
    assert out == {"data": RESULT, "warnings": ["Unknown key: titel"]}
    assert api.body() == {
        "templateId": "tpl_1",
        "modifications": {"title": "Hi", "page2@title.color": "#fff"},
        "response": {"format": "png", "scale": 2},
    }
    assert api.last.headers["content-type"] == "application/json"


def test_render_without_warnings_gives_empty_list(api: MockAPI, client: Client) -> None:
    api.add("POST", "/render", json_response(200, {"data": RESULT}))
    assert client.render("tpl_1")["warnings"] == []
    assert api.body() == {"templateId": "tpl_1"}


def test_render_waits_for_a_202(api: MockAPI, client: Client, fake_time: FakeTime) -> None:
    api.add("POST", "/render", json_response(202, {"data": {"jobId": "job_1", "status": "running"}}))
    api.add(
        "GET",
        "/render-jobs/job_1",
        json_response(200, {"job": job("running")}),
        json_response(200, {"job": job("succeeded", warnings=["w"])}),
    )
    out = client.render("tpl_1", response={"format": "mp4"})
    assert out["data"]["content"] == "https://cdn.example.com/r/1.mp4"
    assert out["data"].get("duration") == 13
    assert out["warnings"] == ["w"]
    assert "async" not in api.body(0)
    assert fake_time.sleeps == [1.0]


def test_render_sends_storage_and_reads_the_result(api: MockAPI, client: Client) -> None:
    data = dict(RESULT, format="pdf", name="Invoice-1042", storage=STORAGE_RESULT)
    api.add("POST", "/render", json_response(200, {"data": data}))
    out = client.render(
        "tpl_1",
        response={"format": "pdf", "name": "Invoice 1042", "storage": {"connection": "sc_1", "folder": "invoices/2026"}},
    )
    assert out["data"].get("storage") == STORAGE_RESULT
    assert api.body()["response"] == {
        "format": "pdf",
        "name": "Invoice 1042",
        "storage": {"connection": "sc_1", "folder": "invoices/2026"},
    }


def test_render_sends_table_rows_as_given(api: MockAPI, client: Client) -> None:
    api.add("POST", "/render", json_response(200, {"data": dict(RESULT, format="pdf")}))
    items: List[TableRow] = [
        {"description": "Menu board redesign", "qty": 1, "rate": 450},
        {"_row": "group", "description": "Photos"},
        {"description": "Retouching", "_indent": 1, "qty": 30, "rate": 8},
        ["Rush fee", 1, 150, None],
    ]
    client.render("doc-invoice", {"items": items, "currency": "EUR"}, response={"format": "pdf"})
    assert api.body()["modifications"] == {"items": items, "currency": "EUR"}


def test_render_failed_upload_is_a_warning(api: MockAPI, client: Client) -> None:
    storage: Any = {"connection": "sc_9", "provider": None, "status": "failed", "files": [], "error": "The storage connection was deleted"}
    warning = "response.storage: the files weren't saved to your storage: The storage connection was deleted. They are still in JamFrame."
    api.add("POST", "/render", json_response(200, {"data": dict(RESULT, storage=storage), "warnings": [warning]}))
    out = client.render("tpl_1", response={"storage": {"connection": "sc_9"}})
    assert out["data"].get("storage") == storage
    assert out["warnings"] == [warning]
    assert api.body()["response"] == {"storage": {"connection": "sc_9"}}


def test_render_and_wait_reads_the_job_result_storage(api: MockAPI, client: Client) -> None:
    storage = {"connection": "sc_2", "provider": "google_drive", "status": "succeeded", "files": [{"path": "JamFrame renders/Promo.mp4", "url": "https://drive.google.com/file/d/abc/view"}]}
    succeeded = job("succeeded")
    succeeded["result"]["storage"] = storage
    api.add("POST", "/render", json_response(202, {"data": {"jobId": "job_1", "status": "queued"}}))
    api.add("GET", "/render-jobs/job_1", json_response(200, {"job": succeeded}))
    done = client.render_and_wait("tpl_1", response={"format": "mp4", "storage": {"connection": "sc_2"}})
    assert done["result"] is not None and done["result"].get("storage") == storage
    assert api.body(0)["response"] == {"format": "mp4", "storage": {"connection": "sc_2"}}
    assert api.body(0)["async"] is True


def test_render_async(api: MockAPI, client: Client) -> None:
    api.add("POST", "/render", json_response(202, {"data": {"jobId": "job_1", "status": "queued"}}))
    accepted = client.render_async("tpl_1", {"title": "Hi"}, response={"format": "mp4"}, webhook_url="https://x.test/cb")
    assert accepted == {"jobId": "job_1", "status": "queued"}
    assert api.body() == {
        "templateId": "tpl_1",
        "modifications": {"title": "Hi"},
        "response": {"format": "mp4"},
        "async": True,
        "webhookUrl": "https://x.test/cb",
    }


def test_render_and_wait_polls_with_backoff(api: MockAPI, client: Client, fake_time: FakeTime) -> None:
    api.add("POST", "/render", json_response(202, {"data": {"jobId": "job_1", "status": "queued"}}))
    api.add(
        "GET",
        "/render-jobs/job_1",
        *[json_response(200, {"job": job("running")}) for _ in range(6)],
        json_response(200, {"job": job("succeeded")}),
    )
    done = client.render_and_wait("tpl_1", response={"format": "png"})
    assert done["status"] == "succeeded"
    assert done["result"] is not None and done["result"]["renderId"] == "rnd_1"
    assert fake_time.sleeps == [1.0, 1.5, 2.25, 3.375, 5.0, 5.0]


def test_render_and_wait_failed(api: MockAPI, client: Client) -> None:
    api.add("POST", "/render", json_response(202, {"data": {"jobId": "job_1", "status": "queued"}}))
    api.add("GET", "/render-jobs/job_1", json_response(200, {"job": job("failed")}))
    with pytest.raises(RenderJobFailedError) as info:
        client.render_and_wait("tpl_1")
    assert info.value.code == "VALIDATION_ERROR"
    assert info.value.message == "Video failed to load"
    assert info.value.job_id == "job_1"
    assert info.value.job["status"] == "failed"


def test_render_sends_tag_lang_and_translate_note(api: MockAPI, client: Client) -> None:
    api.add(
        "POST",
        "/render",
        json_response(202, {"data": {"jobId": "job_1", "status": "queued"}}),
        json_response(200, {"data": RESULT}),
    )
    client.render_async("tpl_1", response={"format": "webm", "frameRate": 24}, tag="order-1042", lang="tr")
    assert api.body() == {
        "templateId": "tpl_1",
        "response": {"format": "webm", "frameRate": 24},
        "async": True,
        "tag": "order-1042",
        "lang": "tr",
    }
    client.render("tpl_1", translate=True, lang="es", translate_note="real estate listing")
    assert api.body() == {"templateId": "tpl_1", "translate": True, "lang": "es", "translateNote": "real estate listing"}


def test_render_and_wait_canceled(api: MockAPI, client: Client, fake_time: FakeTime) -> None:
    api.add("POST", "/render", json_response(202, {"data": {"jobId": "job_1", "status": "queued"}}))
    api.add(
        "GET",
        "/render-jobs/job_1",
        json_response(200, {"job": job("queued")}),
        json_response(200, {"job": job("canceled", tag="order-1042")}),
    )
    with pytest.raises(RenderJobCanceledError) as info:
        client.render_and_wait("tpl_1", tag="order-1042")
    assert not isinstance(info.value, RenderJobFailedError)
    assert str(info.value) == "The render job was canceled. No credits were charged."
    assert info.value.message == str(info.value)
    assert info.value.job_id == "job_1"
    assert info.value.job["tag"] == "order-1042"
    assert fake_time.sleeps == [1.0]


def test_render_waiting_for_a_202_canceled(api: MockAPI, client: Client) -> None:
    api.add("POST", "/render", json_response(202, {"data": {"jobId": "job_1", "status": "queued"}}))
    api.add("GET", "/render-jobs/job_1", json_response(200, {"job": job("canceled")}))
    with pytest.raises(RenderJobCanceledError):
        client.render("tpl_1", response={"format": "gif"})


def test_wait_stops_on_an_unknown_status(api: MockAPI, client: Client, fake_time: FakeTime) -> None:
    api.add(
        "GET",
        "/render-jobs/job_1",
        json_response(200, {"job": job("running")}),
        json_response(200, {"job": job("paused")}),
    )
    with pytest.raises(SDKError, match="'paused'") as info:
        client.render_jobs.wait("job_1")
    assert type(info.value) is SDKError
    assert "job_1" in str(info.value)
    assert fake_time.sleeps == [1.0]  # one poll while running, none after


def test_wait_refuses_a_success_without_result(api: MockAPI, client: Client, fake_time: FakeTime) -> None:
    api.add("GET", "/render-jobs/job_1", json_response(200, {"job": job("succeeded", result=None)}))
    with pytest.raises(SDKError, match="without a result") as info:
        client.render_jobs.wait("job_1")
    assert type(info.value) is SDKError
    assert fake_time.sleeps == []


def test_wait_polls_while_queued_or_running(api: MockAPI, client: Client, fake_time: FakeTime) -> None:
    api.add(
        "GET",
        "/render-jobs/job_1",
        json_response(200, {"job": job("queued")}),
        json_response(200, {"job": job("running")}),
        json_response(200, {"job": job("succeeded")}),
    )
    assert client.render_jobs.wait("job_1")["status"] == "succeeded"
    assert fake_time.sleeps == [1.0, 1.5]


def test_wait_timeout(api: MockAPI, client: Client, fake_time: FakeTime) -> None:
    api.add("GET", "/render-jobs/job_1", json_response(200, {"job": job("running")}))
    with pytest.raises(WaitTimeoutError) as info:
        client.render_jobs.wait("job_1", timeout=10, poll_interval=2)
    assert info.value.job_id == "job_1"
    assert info.value.last_job is not None and info.value.last_job["status"] == "running"
    assert sum(fake_time.sleeps) == pytest.approx(10)
    assert "still running" in str(info.value)


def test_render_jobs_list_and_iter(api: MockAPI, client: Client) -> None:
    api.add(
        "GET",
        "/render-jobs",
        json_response(200, {"jobs": [job("queued", id="job_2", tag="order-2")], "pagination": {"nextCursor": "job_2", "hasMore": True}}),
        json_response(200, {"jobs": [job("succeeded")], "pagination": PAGE_END}),
    )
    page = client.render_jobs.list(status="queued", limit=1)
    assert page["jobs"][0]["tag"] == "order-2"
    assert page["pagination"] == {"nextCursor": "job_2", "hasMore": True}
    assert dict(api.last.url.params) == {"status": "queued", "limit": "1"}
    assert [j["id"] for j in client.render_jobs.iter(status="succeeded", limit=1)] == ["job_1"]
    assert dict(api.last.url.params) == {"status": "succeeded", "limit": "1"}


def test_render_jobs_iter_follows_cursors(api: MockAPI, client: Client) -> None:
    api.add(
        "GET",
        "/render-jobs",
        json_response(200, {"jobs": [job("failed", id="a")], "pagination": {"nextCursor": "a", "hasMore": True}}),
        json_response(200, {"jobs": [job("canceled", id="b")], "pagination": PAGE_END}),
    )
    assert [j["id"] for j in client.render_jobs.iter()] == ["a", "b"]
    assert [r.url.params.get("cursor") for r in api.requests] == [None, "a"]


def test_render_jobs_cancel(api: MockAPI, client: Client) -> None:
    api.add("POST", "/render-jobs/job_1/cancel", json_response(200, {"job": job("canceled")}))
    canceled = client.render_jobs.cancel("job_1")
    assert canceled["status"] == "canceled"
    assert api.last.method == "POST" and api.last.url.path == "/v1/render-jobs/job_1/cancel"

    conflict = {"error": "CONFLICT", "message": "The render job already started (running)"}
    api.add("POST", "/render-jobs/job_2/cancel", json_response(409, conflict))
    with pytest.raises(ConflictError) as info:
        client.render_jobs.cancel("job_2")
    assert info.value.code == "CONFLICT"
    assert info.value.message == "The render job already started (running)"
    assert api.calls().count("POST /v1/render-jobs/job_2/cancel") == 1  # not retried


def test_render_job_get_escapes_id(api: MockAPI, client: Client) -> None:
    api.add("GET", "/render-jobs/a/b", json_response(200, {"job": job("queued")}))  # url.path is decoded
    assert client.render_jobs.get("a/b")["status"] == "queued"
    assert api.last.url.raw_path == b"/v1/render-jobs/a%2Fb"


def test_empty_id_refused(client: Client) -> None:
    with pytest.raises(SDKError):
        client.designs.get("")
    with pytest.raises(SDKError):
        client.render("")


# ---------------------------------------------------------------- render_file

PNG = b"\x89PNG\r\n\x1a\n" + bytes(range(256))


def test_render_file_returns_the_bytes(api: MockAPI, client: Client) -> None:
    headers = {
        "Content-Type": "image/png",
        "Content-Disposition": 'inline; filename="Valentine-card.png"',
        "X-Render-Id": "rnd_9",
        "X-Render-Credits": "1",
        "X-Render-Pages": "2",
        "X-Render-Ms": "1840",
        "X-Render-Warnings": '["Unknown key: t\\u00eftle", "Second"]',
    }
    api.add("POST", "/render", httpx.Response(200, content=PNG, headers=headers))
    file = client.render_file(
        "tpl_1",
        {"title": "Hi"},
        response={"type": "url", "format": "png", "includePages": [2], "name": "Valentine card"},
        lang="tr",
    )
    assert isinstance(file, RenderFile)
    assert file.content == PNG
    assert file.content_type == "image/png"
    assert file.file_name == "Valentine-card.png"
    assert file.render_id == "rnd_9"
    assert file.credits == 1
    assert file.pages == [2]
    assert file.duration_ms == 1840
    assert file.ai_credits is None
    assert file.warnings == ["Unknown key: t\u00eftle", "Second"]
    assert "content=" not in repr(file) and "PNG" not in repr(file)  # a big file stays out of logs
    assert api.body() == {
        "templateId": "tpl_1",
        "modifications": {"title": "Hi"},
        "response": {"type": "file", "format": "png", "includePages": [2], "name": "Valentine card"},
        "lang": "tr",
    }
    assert api.last.headers["accept"] == "*/*"


def test_render_file_pdf_with_ai_and_no_name(api: MockAPI, client: Client) -> None:
    headers = {
        "Content-Type": "application/pdf",
        "X-Render-Id": "rnd_9",
        "X-Render-Credits": "2",
        "X-Render-Pages": "1,2",
        "X-Render-Ms": "2210",
        "X-Render-AI-Credits": "3",
    }
    api.add("POST", "/render", httpx.Response(200, content=b"%PDF-1.7 ...", headers=headers))
    file = client.render_file("tpl_1", response={"format": "pdf", "pdf": {"title": "Invoice", "dpi": 300}})
    assert file.content.startswith(b"%PDF")
    assert file.content_type == "application/pdf"
    assert file.file_name is None
    assert (file.credits, file.pages, file.duration_ms, file.ai_credits, file.warnings) == (2, [1, 2], 2210, 3, [])
    assert api.body()["response"] == {"format": "pdf", "pdf": {"title": "Invoice", "dpi": 300}, "type": "file"}


def test_render_file_sends_storage_and_a_failed_upload_is_a_warning(api: MockAPI, client: Client) -> None:
    warning = 'response.storage: the files weren\'t saved to "Invoices bucket": Access Denied. They are still in JamFrame.'
    headers = {"Content-Type": "image/png", "X-Render-Id": "rnd_9", "X-Render-Warnings": json.dumps([warning])}
    api.add("POST", "/render", httpx.Response(200, content=PNG, headers=headers))
    file = client.render_file("tpl_1", response={"format": "png", "storage": {"connection": "sc_1", "folder": ""}})
    assert file.content == PNG
    assert file.warnings == [warning]
    assert api.body()["response"] == {"format": "png", "storage": {"connection": "sc_1", "folder": ""}, "type": "file"}


def test_render_file_error_is_the_json_envelope(api: MockAPI, client: Client) -> None:
    message = 'response.type "file" returns one file, and this render makes 3 images.'
    api.add("POST", "/render", json_response(400, {"error": "VALIDATION_ERROR", "message": message}))
    with pytest.raises(BadRequestError) as info:
        client.render_file("tpl_1")
    assert info.value.code == "VALIDATION_ERROR"
    assert info.value.message == message
    assert len(api.requests) == 1  # a render isn't retried on errors


def test_render_file_retries_a_429(api: MockAPI, client: Client, fake_time: FakeTime) -> None:
    api.add(
        "POST",
        "/render",
        json_response(429, {"error": "RATE_LIMITED", "message": "Slow down"}, {"Retry-After": "2"}),
        httpx.Response(200, content=PNG, headers={"Content-Type": "image/png", "X-Render-Id": "rnd_9"}),
    )
    assert client.render_file("tpl_1").content == PNG
    assert fake_time.sleeps == [2.0]


def test_render_file_refuses_a_json_answer(api: MockAPI, client: Client) -> None:
    api.add(
        "POST",
        "/render",
        json_response(200, {"data": RESULT}),
        httpx.Response(200, content=b'{"title": "x"}', headers={"Content-Type": "application/problem+json"}),
    )
    with pytest.raises(APIError) as info:
        client.render_file("tpl_1")
    assert info.value.code == "INVALID_RESPONSE"
    assert info.value.body == {"data": RESULT}
    with pytest.raises(APIError, match="without the file"):
        client.render_file("tpl_1")


def test_render_file_without_headers(api: MockAPI, client: Client) -> None:
    api.add("POST", "/render", httpx.Response(200, content=PNG, headers={"X-Render-Warnings": "not json"}))
    file = client.render_file("tpl_1")
    assert file.content == PNG
    assert file.content_type == "application/octet-stream"
    assert (file.file_name, file.render_id, file.credits, file.pages, file.duration_ms) == (None, "", 0, [], 0)
    assert file.ai_credits is None
    assert file.warnings == ["not json"]


def test_render_refuses_the_file_type(api: MockAPI, client: Client) -> None:
    with pytest.raises(SDKError, match="render_file") as info:
        client.render("tpl_1", response={"type": "file", "format": "png"})
    assert not isinstance(info.value, APIError)
    assert api.requests == []  # nothing sent, nothing charged


@pytest.mark.parametrize(
    "header, expected",
    [
        ('inline; filename="invoice-1042.pdf"', "invoice-1042.pdf"),
        ("inline; filename=invoice-1042.pdf", "invoice-1042.pdf"),
        ('attachment; filename="a \\"b\\".png"', 'a "b".png'),
        ("attachment; filename*=UTF-8''caf%C3%A9.png", "caf\u00e9.png"),
        ('inline; filename="x.png"; filename*=UTF-8\'\'y.png', "y.png"),
        ('inline; filename="../../etc/passwd"', "passwd"),
        ("inline", None),
        ("", None),
        (None, None),
    ],
)
def test_content_disposition_filename(header: Any, expected: Any) -> None:
    assert content_disposition_filename(header) == expected


def test_file_urls() -> None:
    assert file_urls("https://a/1.png") == ["https://a/1.png"]
    assert file_urls(["https://a/1.png", "https://a/2.png"]) == ["https://a/1.png", "https://a/2.png"]
    sized = [
        {"size": "original", "name": "Original", "width": 1, "height": 1, "pages": [1], "url": "https://a/o.png"},
        {"size": "story", "name": "Story", "width": 1, "height": 2, "pages": [1, 2], "urls": ["https://a/s1.png", "https://a/s2.png"]},
    ]
    assert file_urls(sized) == ["https://a/o.png", "https://a/s1.png", "https://a/s2.png"]


# ---------------------------------------------------------------- designs and pagination


def test_designs_list_query(api: MockAPI, client: Client) -> None:
    api.add("GET", "/designs", json_response(200, {"designs": [dict(DESIGN, animated=True)], "pagination": PAGE_END}))
    page = client.designs.list(source="library", q="promo reel", limit=10, cursor="c1")
    assert page["designs"][0]["id"] == "tpl_1"
    assert page["designs"][0]["pages"] == 2
    assert page["designs"][0]["animated"] is True
    assert dict(api.last.url.params) == {"source": "library", "q": "promo reel", "limit": "10", "cursor": "c1"}
    client.designs.list()
    assert dict(api.last.url.params) == {"source": "workspace"}


def test_designs_in_one_folder(api: MockAPI, client: Client) -> None:
    folder = {"id": "fld_1", "name": "Sunny Bakery"}
    api.add(
        "GET",
        "/designs",
        json_response(200, {"designs": [dict(DESIGN, folder=folder)], "pagination": PAGE_END}),
        json_response(200, {"designs": [dict(DESIGN, id="a", folder=folder)], "pagination": {"nextCursor": "a", "hasMore": True}}),
        json_response(200, {"designs": [dict(DESIGN, id="b", folder=folder)], "pagination": PAGE_END}),
    )
    page = client.designs.list(folder="Sunny Bakery", q="poster")
    assert page["designs"][0].get("folder") == folder
    assert dict(api.last.url.params) == {"source": "workspace", "q": "poster", "folder": "Sunny Bakery"}
    assert [d["id"] for d in client.designs.iter(folder="fld_1")] == ["a", "b"]
    assert [(r.url.params["folder"], r.url.params.get("cursor")) for r in api.requests[1:]] == [("fld_1", None), ("fld_1", "a")]


def test_designs_folder_not_found(api: MockAPI, client: Client) -> None:
    message = 'No folder "Bakery" in this workspace. Its folders: "Sunny Bakery".'
    api.add("GET", "/designs", json_response(404, {"error": "NOT_FOUND", "message": message}))
    with pytest.raises(NotFoundError, match='Its folders: "Sunny Bakery"'):
        client.designs.list(folder="Bakery")


def test_designs_duplicate(api: MockAPI, client: Client) -> None:
    api.add("POST", "/designs/tpl_1/duplicate", json_response(201, {"design": dict(DESIGN, id="tpl_2")}))
    assert client.designs.duplicate("tpl_1", name="Spring menu", folder="Sunny Bakery")["id"] == "tpl_2"
    assert api.body() == {"name": "Spring menu", "folder": "Sunny Bakery"}
    client.designs.duplicate("tpl_1", folder=None)
    assert api.body() == {"folder": None}
    # An empty object would be refused.
    client.designs.duplicate("tpl_1")
    assert api.last.content == b""


def test_designs_update_and_delete(api: MockAPI, client: Client) -> None:
    api.add("PATCH", "/designs/tpl_1", json_response(200, {"design": DESIGN}))
    api.add("DELETE", "/designs/tpl_1", httpx.Response(204))
    client.designs.update("tpl_1", name="Summer menu")
    assert api.body() == {"name": "Summer menu"}  # the folder stays
    client.designs.update("tpl_1", folder=None)
    assert api.body() == {"folder": None}
    client.designs.delete("tpl_1")
    assert api.last.method == "DELETE"


ASSET = {"id": "ast_1", "kind": "image", "name": "Logo", "url": "https://cdn.example.com/logo.png", "tags": ["logo"], "meta": None}


def test_assets_list_and_iter(api: MockAPI, client: Client) -> None:
    api.add(
        "GET",
        "/assets",
        json_response(200, {"assets": [ASSET], "pagination": PAGE_END}),
        json_response(200, {"assets": [ASSET], "pagination": {"nextCursor": "ast_1", "hasMore": True}}),
        json_response(200, {"assets": [dict(ASSET, id="ast_2")], "pagination": PAGE_END}),
    )
    assert client.assets.list(kind="image", tag="logo", q="white", limit=1)["assets"][0]["name"] == "Logo"
    assert dict(api.last.url.params) == {"kind": "image", "tag": "logo", "q": "white", "limit": "1"}
    assert [a["id"] for a in client.assets.iter(tag="logo")] == ["ast_1", "ast_2"]


def test_assets_upload_from_a_url_or_a_file(api: MockAPI, client: Client) -> None:
    api.add("POST", "/assets/upload", json_response(201, {"asset": ASSET}))
    assert client.assets.upload(url="https://example.com/logo.png", name="Logo", tags=["logo", "acme.com"])["id"] == "ast_1"
    assert api.body() == {"url": "https://example.com/logo.png", "name": "Logo", "tags": ["logo", "acme.com"]}

    client.assets.upload(file=b"FONTDATA", filename="acme.woff2", kind="font", weight=700, tags=["logo", "acme.com"])
    content = api.last.content
    assert api.last.headers["content-type"].startswith("multipart/form-data; boundary=")
    assert b'name="file"; filename="acme.woff2"' in content and b"FONTDATA" in content
    assert b'name="tags"\r\n\r\nlogo,acme.com' in content
    assert b'name="weight"\r\n\r\n700' in content
    assert b'name="family"' not in content
    # One tag as a plain string is one tag, not its letters.
    client.assets.upload(url="https://example.com/logo.png", tags="logo")
    assert api.body()["tags"] == ["logo"]


def test_assets_color_get_update_delete(api: MockAPI, client: Client) -> None:
    color = dict(ASSET, kind="color", url="#e11d48", hex="#e11d48")
    api.add("POST", "/assets/colors", json_response(201, {"asset": color}))
    api.add("GET", "/assets/ast_1", json_response(200, {"asset": ASSET}))
    api.add("PATCH", "/assets/ast_1", json_response(200, {"asset": dict(ASSET, tags=[])}))
    api.add("DELETE", "/assets/ast_1", httpx.Response(204))
    assert client.assets.create_color("#e11d48", name="Brand red").get("hex") == "#e11d48"
    assert api.body() == {"hex": "#e11d48", "name": "Brand red"}
    assert client.assets.get("ast_1")["kind"] == "image"
    assert client.assets.update("ast_1", tags=[])["tags"] == []
    assert api.body() == {"tags": []}
    client.assets.delete("ast_1")
    assert api.last.method == "DELETE"


def test_social_posts_update(api: MockAPI, client: Client) -> None:
    api.add("PATCH", "/social/posts/post_1", json_response(200, {"post": POST, "checks": []}))
    changed = client.social.posts.update("post_1", scheduled_at="2026-11-12T09:00", timezone="Europe/Paris")
    assert changed["post"]["id"] == POST["id"]
    assert api.body() == {"scheduledAt": "2026-11-12T09:00", "timezone": "Europe/Paris"}
    client.social.posts.update("post_1", scheduled_at=None)
    assert api.body() == {"scheduledAt": None}


def test_designs_iter_follows_cursors(api: MockAPI, client: Client) -> None:
    def page(ids: list[str], cursor: Any) -> httpx.Response:
        return json_response(
            200,
            {"designs": [dict(DESIGN, id=i) for i in ids], "pagination": {"nextCursor": cursor, "hasMore": cursor is not None}},
        )

    api.add("GET", "/designs", page(["a", "b"], "b"), page(["c", "d"], "d"), page(["e"], None))
    assert [d["id"] for d in client.designs.iter(q="coffee", limit=2)] == ["a", "b", "c", "d", "e"]
    cursors = [r.url.params.get("cursor") for r in api.requests]
    assert cursors == [None, "b", "d"]
    assert all(r.url.params["source"] == "workspace" for r in api.requests)
    assert all(r.url.params["q"] == "coffee" for r in api.requests)


def test_designs_get(api: MockAPI, client: Client) -> None:
    detail = dict(DESIGN, pages=3, parameters=[{"key": "title", "type": "text", "pages": [1], "example": "x"}], sizes=[])
    api.add("GET", "/designs/tpl_1", json_response(200, {"design": detail}))
    assert client.designs.get("tpl_1")["pages"] == 3


# ---------------------------------------------------------------- renders log


def test_renders_list_and_iter(api: MockAPI, client: Client) -> None:
    item = {"id": "rnd_1", "outputs": []}
    totals = {"creditsUsed": 1}
    api.add(
        "GET",
        "/renders",
        json_response(200, {"renders": [item], "pagination": {"nextCursor": "rnd_1", "hasMore": True}, "totals": totals}),
        json_response(200, {"renders": [dict(item, id="rnd_0")], "pagination": PAGE_END, "totals": totals}),
    )
    page = client.renders.list(status="failed", design_id="tpl_1", limit=1)
    assert page["totals"] == totals
    assert dict(api.last.url.params) == {"status": "failed", "designId": "tpl_1", "limit": "1"}
    assert [r["id"] for r in client.renders.iter(design_id="tpl_1")] == ["rnd_0"]


def test_renders_get(api: MockAPI, client: Client) -> None:
    item = {"id": "rnd/1", "status": "succeeded", "outputs": [{"url": "https://cdn/r/1.png", "page": 1}]}
    api.add("GET", "/renders/rnd/1", json_response(200, {"render": item}))  # url.path is decoded
    assert client.renders.get("rnd/1") == item
    assert api.last.url.raw_path == b"/v1/renders/rnd%2F1"
    api.add("GET", "/renders/nope", json_response(404, {"error": "NOT_FOUND", "message": "Render nope not found in this workspace"}))
    with pytest.raises(NotFoundError):
        client.renders.get("nope")
    with pytest.raises(SDKError):
        client.renders.get("")


# ---------------------------------------------------------------- storage connections


def test_storage_connections_list(api: MockAPI, client: Client) -> None:
    drive = {
        "id": "sc_2",
        "name": "Team Drive",
        "provider": "google_drive",
        "folder": "JamFrame renders",
        "googleAccount": {"id": "wc_1", "email": "team@example.com", "status": "active"},
        "createdAt": "2026-12-01T09:05:00.000Z",
        "lastUsedAt": "2026-12-01T09:12:31.000Z",
    }
    api.add("GET", "/storage-connections", json_response(200, {"connections": [STORAGE_CONNECTION, drive]}))
    assert client.storage_connections.list() == [STORAGE_CONNECTION, drive]
    assert api.calls() == ["GET /v1/storage-connections"]


def test_storage_connections_get(api: MockAPI, client: Client) -> None:
    api.add("GET", "/storage-connections/sc/1", json_response(200, {"connection": STORAGE_CONNECTION}))  # url.path is decoded
    assert client.storage_connections.get("sc/1") == STORAGE_CONNECTION
    assert api.last.method == "GET"
    assert api.last.url.raw_path == b"/v1/storage-connections/sc%2F1"
    with pytest.raises(SDKError):
        client.storage_connections.get("")


def test_storage_connections_get_404(api: MockAPI, client: Client) -> None:
    message = "Storage connection nope not found in this workspace"
    api.add("GET", "/storage-connections/nope", json_response(404, {"error": "NOT_FOUND", "message": message}))
    with pytest.raises(NotFoundError) as info:
        client.storage_connections.get("nope")
    assert info.value.code == "NOT_FOUND"
    assert info.value.message == message


# ---------------------------------------------------------------- signed URLs


def test_signed_urls(api: MockAPI, client: Client) -> None:
    signed = {"data": {"url": "https://app/r/s/x.png", "templateId": "tpl_1", "format": "png", "expiresAt": "2026"}}
    api.add("POST", "/signed-urls", json_response(200, signed))
    api.add("POST", "/signed-urls/rotate-key", json_response(200, {"data": {"rotatedAt": "2026-11-09T15:20:00.000Z"}}))
    assert client.signed_urls.create("tpl_1", {"title": "OG"}, response={"format": "png"}, expires_in=60, cache_seconds=0) == signed
    assert api.body() == {
        "templateId": "tpl_1",
        "modifications": {"title": "OG"},
        "response": {"format": "png"},
        "expiresIn": 60,
        "cacheSeconds": 0,
    }
    assert client.signed_urls.rotate_key() == {"rotatedAt": "2026-11-09T15:20:00.000Z"}


# ---------------------------------------------------------------- social


def test_social_accounts(api: MockAPI, client: Client) -> None:
    account = {"id": "acc_1", "platform": "linkedin", "sandbox": True}
    api.add("GET", "/social/accounts", json_response(200, {"accounts": [account]}))
    assert client.social.accounts.list() == [account]


def test_social_post_create_merges_kwargs(api: MockAPI, client: Client) -> None:
    api.add("POST", "/social/posts", json_response(201, {"post": POST, "checks": []}))
    created = client.social.posts.create(
        {"caption": "Hello", "accounts": ["acc_1"]},
        template_id="tpl_1",
        modifications={"title": "Hi"},
        scheduled_at="2026-11-10T09:00",
        timezone="Europe/Paris",
    )
    assert created == {"post": POST, "checks": []}
    assert api.body() == {
        "caption": "Hello",
        "accounts": ["acc_1"],
        "templateId": "tpl_1",
        "modifications": {"title": "Hi"},
        "scheduledAt": "2026-11-10T09:00",
        "timezone": "Europe/Paris",
    }


def test_social_posts_read_cancel_retry(api: MockAPI, client: Client) -> None:
    api.add("GET", "/social/posts", json_response(200, {"posts": [POST], "pagination": PAGE_END}))
    api.add("GET", "/social/posts/post_1", json_response(200, {"post": POST}))
    api.add("POST", "/social/posts/post_1/cancel", json_response(200, {"post": dict(POST, status="canceled")}))
    api.add("POST", "/social/posts/post_1/retry", json_response(200, {"post": dict(POST, status="queued")}))
    assert client.social.posts.list(status="queue")["posts"] == [POST]
    assert dict(api.last.url.params) == {"status": "queue"}
    assert [p["id"] for p in client.social.posts.iter()] == ["post_1"]
    assert client.social.posts.get("post_1") == POST
    assert client.social.posts.cancel("post_1")["status"] == "canceled"
    assert client.social.posts.retry("post_1", target_id="tgt_1")["status"] == "queued"
    assert api.body() == {"targetId": "tgt_1"}
    client.social.posts.retry("post_1")
    assert api.body() == {}


# ---------------------------------------------------------------- webhook subscriptions


def test_webhook_subscriptions(api: MockAPI, client: Client) -> None:
    api.add("GET", "/webhooks/subscriptions", json_response(200, {"subscriptions": [SUBSCRIPTION], "pagination": PAGE_END}))
    api.add("POST", "/webhooks/subscriptions", json_response(201, {"subscription": SUBSCRIPTION, "signingSecret": "wh_sec_x"}))
    api.add("GET", "/webhooks/subscriptions/sub_1", json_response(200, {"subscription": SUBSCRIPTION}))
    api.add("DELETE", "/webhooks/subscriptions/sub_1", httpx.Response(204))
    api.add("POST", "/webhooks/subscriptions/sub_1/test", json_response(202, {"delivery": {"id": "d"}, "sample": {}}))
    api.add("POST", "/webhooks/subscriptions/sub_1/rotate-secret", json_response(200, {"subscription": SUBSCRIPTION, "signingSecret": "wh_sec_y"}))

    subs = client.webhooks.subscriptions
    assert subs.list(limit=5)["subscriptions"] == [SUBSCRIPTION]
    assert [s["id"] for s in subs.iter()] == ["sub_1"]
    created = subs.create("https://example.com/hook", ["render.completed", "render.failed"])
    assert created["signingSecret"] == "wh_sec_x"
    assert api.body() == {"url": "https://example.com/hook", "events": ["render.completed", "render.failed"]}
    assert subs.get("sub_1") == SUBSCRIPTION
    assert subs.delete("sub_1") is None
    assert subs.test("sub_1", "render.completed") == {"delivery": {"id": "d"}, "sample": {}}
    assert api.body() == {"eventType": "render.completed"}
    assert subs.rotate_secret("sub_1")["signingSecret"] == "wh_sec_y"
    assert api.calls()[-4:] == [
        "GET /v1/webhooks/subscriptions/sub_1",
        "DELETE /v1/webhooks/subscriptions/sub_1",
        "POST /v1/webhooks/subscriptions/sub_1/test",
        "POST /v1/webhooks/subscriptions/sub_1/rotate-secret",
    ]


def test_client_exposes_signature_helpers(client: Client) -> None:
    assert client.webhooks.verify_signature is jamframe.verify_signature
    assert client.webhooks.construct_event is jamframe.construct_event
