# jamframe (Python)

The Python client for the [JamFrame](https://jamframe.com) API: render your
templates to images, carousels, PDFs and videos (MP4, MOV, WebM, GIF), design new
templates with AI, run workflows, post to social accounts and read their
analytics, and verify webhooks.

- Python 3.9 or later. One dependency: [httpx](https://www.python-httpx.org/).
- Sync (`Client`) and async (`AsyncClient`) clients with the same methods.
- Fully typed (`py.typed`, `TypedDict` for every API shape, `mypy --strict` clean).
- Retries 429s (honouring `Retry-After`) and, for idempotent calls only,
  5xx answers, connection errors and timeouts.

API reference: [app.jamframe.com/docs/api](https://app.jamframe.com/docs/api)
(the OpenAPI spec is [app.jamframe.com/openapi.yaml](https://app.jamframe.com/openapi.yaml)).
The [Node.js SDK](https://github.com/JamFrame-com/jamframe-node) has the same surface.

## Install

```sh
pip install jamframe
```

## Quick start

Create an API key in the app under **Developers → API Keys** (it starts with
`jf_live_`), then:

```python
from jamframe import Client

client = Client(api_key="jf_live_...")  # or set JAMFRAME_API_KEY

result = client.render(
    "clx8m2k3p0001abcd1234efgh",            # a template id (yours or a library one)
    {"title": "Summer sale ends Sunday", "title.color": "#FF4D4F"},
    response={"format": "png", "scale": 2},
)
print(result["data"]["content"])        # the image URL
print(result["data"]["credits"])        # 1
print(result["warnings"])               # e.g. keys that matched nothing, or a text too long for its box
```

`Client()` with no arguments reads `JAMFRAME_API_KEY` and, if set,
`JAMFRAME_BASE_URL`. `base_url` is the API's origin
(`https://api.jamframe.com`) or its root (`…/v1`); both work, and so does
the older `https://app.jamframe.com/api/v1`.

Use it as a context manager (or call `close()`) to release connections:

```python
with Client() as client:
    print(client.whoami())  # {'workspaceId': '…', 'username': 'Jane Doe'}
```

## Templates

```python
# Your workspace's templates, newest first (one page).
page = client.designs.list(limit=25)
page["designs"], page["pagination"]["nextCursor"]

# Every template, page after page.
for design in client.designs.iter():
    print(design["id"], design["name"], design["orientation"])

# The template library (ready-made templates any workspace can render).
for design in client.designs.iter(source="library"):
    ...

# A picker's search box: names containing the text, ignoring case (either source).
# Each design has its page count and `animated` (a video template: render it as mp4).
for design in client.designs.iter(source="library", q="reel"):
    print(design["name"], design["pages"], "video" if design["animated"] else "still")

# One folder of the app's Templates page, by its name (ignoring case) or id. Your own templates only.
# A template's folder is {"id": …, "name": …}, or None when it isn't in one.
for design in client.designs.iter(folder="Sunny Bakery"):
    print(design["name"], design.get("folder"))

# What a template takes: parameters (keys for `modifications`), page count, saved sizes.
detail = client.designs.get("clx8m2k3p0002abcd1234efgh")
for p in detail["parameters"]:
    print(p["key"], p["type"], p["pages"], p["example"])
```

Modification keys: `title` sets every layer (and `{{title}}` placeholder)
with that key, `page2@title` only on page 2, `title.color` overrides a style
property, `page2@title.color` both. See the API reference for the full list
(`fontSize`, `hidden`, `fill`, `audio`, `audio.volume`, `subtitles`,
`voiceover`, …). `"photo.autoCrop": True` crops this render's picture around
its faces and main subject (free). Keys that match nothing come back in
`warnings`.

Text can have some of its words in another style, with HTML tags: `<b>`,
`<i>`, `<u>`, `<s>`, and `<span style="…">` for a color, font or size
(`{"headline": "Save <b>50%</b> today"}`). On a layer that already has styled
words in the template, `**words**` gives them that style
(`"Save **50%** today"`).

A value too long for its text box is also in `warnings`, with about how many
characters fit. With `"title.shrinkToFit": True` the text shrinks to its
`title.minFontSize`, and below that, down to 12 px, if it would still be cut
off.

### Copy, rename, move and delete

```python
# A copy to work with, of your own template or of one from the library.
copy = client.designs.duplicate("tpl_id", name="Spring menu", folder="Sunny Bakery")
# Without a name, the copy of "Poster" is "Poster (copy)", in the same folder.
client.designs.duplicate("tpl_id")

client.designs.update(copy["id"], name="Summer menu")  # the folder stays
client.designs.update(copy["id"], folder=None)         # out of its folder

# For good: there is no undo. Workflows and scheduled posts that use it fail from then on.
client.designs.delete(copy["id"])
```

A folder is one of the app's Templates page, by its name (ignoring case) or
id. One that doesn't exist raises `NotFoundError`, whose message names yours.

### Design a template with AI

```python
# Waits for the design (usually 10–40 s); 10 to 30 AI credits, refunded if it fails.
job = client.designs.generate(
    "Announce our summer sale, 30% off everything this weekend. Bold and playful.",
    size="instagram-portrait",   # or "linkedin-carousel" with pages=5, or "1200x630"
    # brand=False, or {"colors": ["#0b1f4d", "#ff6b5b"], "fonts": ["Poppins"]}; default: your brand library
)
job["design"]["id"]          # render it like any other template
job["design"]["parameters"]  # [{'key': 'title', …}, {'key': 'photo', …}]
job["design"]["editorUrl"]   # open it in the editor

# Or start it and come back later (webhook_url= is called when it ends).
started = client.designs.generate_async("A teaser video for our app launch", video=True)
done = client.design_jobs.wait(started["jobId"])
```

A failed generation raises `DesignJobFailedError` (`.code`, `.message`, `.job`).

## Brand library

Your logos, pictures, videos, audio, fonts and colors, as the editor shows
them. These calls use no credits.

```python
from pathlib import Path

# Add a file from your disk (bytes, a Path or an open file), or from a public URL.
logo = client.assets.upload(file=Path("logo.png"), name="Logo on white", tags=["logo", "acme.com"])
font = client.assets.upload(url="https://example.com/brand/Acme-Bold.woff2", kind="font")
client.assets.create_color("#e11d48", name="Brand red", tags=["acme.com"])

# An asset's url fills an image, video or audio parameter; a font's family works with .fontFamily.
client.render("tpl_id", {"logo": logo["url"], "title.fontFamily": font["family"]})

# Find them by kind, tag or text.
for asset in client.assets.iter(kind="image", tag="logo"):
    print(asset["name"], asset["url"])

client.assets.update(logo["id"], tags=["logo", "spring-2027"])  # replaces the whole list
client.assets.delete(logo["id"])  # for good: templates that use it show an empty place
```

Images can be up to 10 MB (SVG 5 MB), videos 100 MB and 5 minutes, audio
30 MB and fonts 2 MB. A workspace can upload 120 files per 10 minutes.

## Rendering

Credits: 1 per image or PDF page, 1 per second of video (rounded up),
charged only when a render succeeds.

```python
# A carousel: one URL per page.
r = client.render("tpl_id", {"title": "5 ways to brew", "page2@title": "1. Grind fresh"},
                  response={"format": "jpeg", "quality": 90})
r["data"]["content"]           # ['https://…-p1.jpg', 'https://…-p2.jpg', …]

# A library template by its slug, as a PDF of pages 1 and 2, with links that work for an hour.
client.render("tool-quote-card-paper", {"quote": "Stay curious"},
              response={"format": "pdf", "includePages": [1, 2]}, expires_in=3600)

# Smart Resize: one size …
client.render("tpl_id", {"title": "Hi"}, response={"format": "png", "size": "story"})
# … or up to 50 in one call (content is one entry per size; a template with 5 pages takes 10 sizes).
r = client.render("tpl_id", {"title": "Hi"}, response={"sizes": ["original", "story", "1200x630"]})
for entry in r["data"]["content"]:
    print(entry["size"], entry["width"], entry["height"], entry.get("url") or entry.get("urls"))
r["data"]["urls"]              # every file's link in one list

# AVIF: the smallest images, for web pages (social platforms don't take them).
client.render("tpl_id", {"title": "Hi"}, response={"format": "avif"})

# Translate every text layer with AI (AI credits; cached per text and language).
# translate_note tells the AI what the design is about.
client.render("tpl_id", translate=True, lang="es", translate_note="real estate listing",
              ai={"onError": "fallback"})

# lang on its own is free and changes no text. It sets the design's language,
# so uppercase is right in Turkish and Chinese, Japanese and Korean lines break well.
client.render("tpl_id", {"city": "istanbul"}, lang="tr")

# Name the files, and fill in the PDF's title, author, subject and keywords.
r = client.render("tpl_id", response={"format": "pdf", "name": "Invoice 1042",
                                      "pdf": {"title": "Invoice 1042", "author": "Acme Ltd"}})
r["data"]["name"]              # 'Invoice-1042' (the cleaned name)
```

`jamframe.file_urls(content)` flattens any `content` (a URL, a list of URLs
or the per-size entries) into a list of URLs. File links work for
`expires_in` seconds (5 minutes by default, at most 7 days;
`data["expiresAt"]` says until when).

**Experimental, PDF only:** `response={"format": "pdf", "cmyk": True}` (or
`{"profile": "gracol2013"}`) converts the colours to CMYK for print, and
`"compress": True` (or `{"preset": "printer"}`) makes the file smaller.
Their options and output may still change.

`"pdf": {"dpi": 300}` sets the paper size for a design made at print pixel
sizes: a 2480×3508 design at 300 dpi prints as A4. For a print shop, add
`"bleed": "3mm"` (paper past the cut on every side) and `"cropMarks": True`
(lines that show where to cut). If it wants no fonts in the file, add
`"outlineText": True`: the text is drawn as shapes, and can't be selected or
searched any more.

### Tables

A table's key takes its rows: a list of dicts keyed by column, or text with one
row per line and cells split by `|`. `client.designs.get(id)` lists a table as a
parameter of type `table`, with its `columns` and sample `rows`. A table can add
pages for long lists, and its columns can work values out with formulas, like
the library invoices' amounts from `qty * rate`.

```python
# A library invoice: the items go into its table; it adds pages when they don't fit.
client.render(
    "doc-invoice",
    {
        "client": "Corner Café",
        "currency": "EUR",
        "items": [
            {"description": "Menu board redesign", "qty": 1, "rate": 450},
            {"_row": "group", "description": "Photos"},
            {"description": "Retouching", "_indent": 1, "qty": 30, "rate": 8},
        ],
        "total": "€690.00",
    },
    response={"format": "pdf"},
)
```

`"_row": "group"` makes a heading across the table, `"_row": "subtotal"` a bold
row with a line above, and `"_indent"` (1 to 3) moves a row in. At most 500 rows.

A repeating group (a product card, a team member, an address label) draws its
layers once per item. Its key takes the items like a table's key takes rows, a
dict per item keyed by field (`{{ row.name }}` in the group's texts).
`client.designs.get(id)` lists it as a `table` parameter with `"repeat": True`.

```python
client.render(
    "tpl_id",
    {
        "products": [
            {"name": "Boston fern", "price": 12, "photo": "https://example.com/fern.jpg"},
            {"name": "Snake plant", "price": 18, "photo": "https://example.com/snake.jpg"},
        ],
        "photo.autoCrop": True,
    },
)
```

### The file itself

`render_file()` gives you the file's bytes instead of a link. Use it for one
image (one page) or a PDF. Nothing is stored.

```python
from pathlib import Path

file = client.render_file("tpl_id", {"customer_name": "Jane Doe"},
                          response={"format": "pdf", "name": "invoice-1042"})
Path(file.file_name or "invoice.pdf").write_bytes(file.content)
file.content_type   # 'application/pdf'
file.file_name      # 'invoice-1042.pdf'
file.render_id, file.credits, file.pages, file.duration_ms, file.warnings
```

`file.ai_credits` is set when the render used AI. Errors raise the usual
exceptions. Videos, `sizes` and an image render that makes more than one
file are a `400`: pick one page with `includePages`, or render a PDF.
`render()` refuses `"type": "file"` before it sends anything: use
`render_file()` for that.

### Videos and render jobs

Videos (`mp4`, `mov`, `mkv`, `webm`, `gif`), and any render sent as `async`,
run as **render jobs**. `mov` and `mkv` hold the same video as `mp4` in
another kind of file.

```python
# Simplest: render() waits. The API answers an MP4 within 90 s, or hands
# back a job, which render() then polls (up to wait_timeout seconds).
video = client.render("tpl_id", {"title": "New menu"}, response={"format": "mp4"})
video["data"]["content"], video["data"]["duration"]

# Queue it and get the job id at once …
job = client.render_async("tpl_id", {"title": "New menu"}, response={"format": "mp4"},
                          webhook_url="https://example.com/hooks/render-done")
job["jobId"]  # poll it, or wait for the webhook_url callback

# … poll it yourself …
client.render_jobs.get(job["jobId"])["progress"]  # 0 to 1

# … or wait for it (polls every 1 s, then 1.5x longer each time, at most 5 s).
done = client.render_jobs.wait(job["jobId"], timeout=600)
done["result"]["content"]

# Queue and wait in one call.
done = client.render_and_wait("tpl_id", {"title": "New menu"}, response={"format": "mp4"})

# Video options: frame rate, length in seconds, one transition between every page.
client.render("tpl_id", response={"format": "webm", "frameRate": 24, "length": 15,
                                  "transition": {"type": "flip", "duration": 0.8}})
# Only part of the video (seconds 2 to 12), or one GIF per page.
client.render("tpl_id", response={"format": "mp4", "from": 2, "to": 12})
r = client.render("tpl_id", response={"format": "gif", "splitPages": True})
r["data"]["content"], r["data"]["durations"]   # one URL and one length per page

# Subtitles made from the video's own sound, word by word (AI credits: 1 per minute).
client.render("tpl_id", {"subtitles": "auto"}, response={"format": "mp4"})

# A template's voiceover script says this render's values ({{price}}), in another
# voice here. "voiceover" sends new words: a paragraph per page.
client.render("tpl_id", {"price": "$29", "voiceover.voice": "Puck"}, response={"format": "mp4"})
```

A failed job raises `RenderJobFailedError` (`.code`, `.message`, `.job`;
failed renders cost nothing). A canceled job raises `RenderJobCanceledError`
(`.message`, `.job`). Running past the timeout raises `WaitTimeoutError`
(`.job_id`, `.last_job`); the job keeps running, so you can wait again. The
wait stops with an error on a job status this SDK doesn't know, or on a
`succeeded` job without a `result`, so it never waits for nothing.

The `webhook_url` callback is not signed. Treat it as a hint and fetch the
job with `render_jobs.get()` before trusting it, or subscribe to the signed
`render.completed` / `render.failed` webhook events instead. The callback
gets `render.completed`, `render.failed` or `render.canceled`.

### Tag a job

Add `tag` (up to 1,024 characters, such as your order id) to a render job.
It comes back as the job's `tag`: in `render_jobs.get()`, the job list, the
`webhook_url` callback and the `render.*` webhook events.

```python
job = client.render_async("tpl_id", {"title": "New menu"}, response={"format": "mp4"},
                          tag="order-1042")
client.render_jobs.get(job["jobId"])["tag"]   # 'order-1042'
```

`tag` is for render jobs only. A still image or PDF rendered without
`async` and with a `tag` is a `400`.

### List jobs

```python
page = client.render_jobs.list(status="queued", limit=20)   # newest first
page["jobs"], page["pagination"]["nextCursor"]

# Every job, page after page. status is queued, running, succeeded, failed or canceled.
for job in client.render_jobs.iter(status="failed"):
    print(job["id"], job["tag"], job["error"])
```

### Cancel a job

```python
from jamframe import ConflictError

try:
    job = client.render_jobs.cancel(job_id)   # now "canceled"; nothing is charged
except ConflictError:
    pass                                       # it already started or ended
```

Only a job that is still `queued` can be canceled.

### Save to your own storage

`"storage"` in `response` also saves the files to your own S3 or R2 bucket,
Azure Blob Storage container or Google Drive folder. Add the connection
once on the app's **Storage** page, then name it in a render. The files
still get their usual links.

```python
r = client.render("tpl_id", response={
    "format": "pdf", "name": "Invoice 1042",
    "storage": {"connection": "sc4f1d0c3a9b2e7f6a1c5d8e09", "folder": "invoices/2026"},
})
r["data"]["storage"]
# {'connection': 'sc4f…', 'provider': 's3', 'status': 'succeeded',
#  'files': [{'path': 'invoices/2026/Invoice-1042.pdf', 'url': 'https://…'}]}

# Find the connection ids (the API never returns their secrets).
for c in client.storage_connections.list():
    print(c["id"], c["name"], c["provider"], c["folder"])
client.storage_connections.get("sc4f1d0c3a9b2e7f6a1c5d8e09")
```

Without `folder`, files go to the connection's own folder (`""` is the top
of the bucket). It works with every response type, with `sizes`, with
render jobs (`job["result"]["storage"]`) and with `render_file()`. An
unknown connection is a `400` before anything renders. A failed upload never
fails the render: `storage["status"]` is `"failed"`, `storage["error"]` says
why, and `warnings` has a line about it (with `render_file()`, only the
warning).

## Render log

```python
page = client.renders.list(status="failed", limit=10)
page["totals"]["creditsRemaining"]          # this billing period
for render in client.renders.iter(design_id="tpl_id"):
    print(render["id"], render["status"], [o["url"] for o in render["outputs"]])

# One render by id (the `renderId` of a render, or of a job's `result`).
render = client.renders.get(result["data"]["renderId"])
render["status"], render["credits"], render["outputs"]
render["filesExpireAt"]   # when the files are deleted (Data retention, 90 days by default)

# Delete the files now. The render stays in the log, with filesDeleted True.
client.renders.delete_files(render["id"])
```

## Signed URLs

A tamper-proof link that renders when opened, for `<img src>`, emails and
`og:image`. Creating it is free; opening it renders (and caches) the image.

```python
signed = client.signed_urls.create("tpl_id", {"title": "How we cut render times"},
                                   response={"format": "png"}, expires_in=30 * 24 * 3600)
signed["data"]["url"]

client.signed_urls.rotate_key()  # revoke every signed URL of the workspace
```

## Workflows

Workflows render a template for each row of a Google Sheet, a CSV or XLSX
file, an Airtable table, a Notion database or a webhook, and deliver the
files. Build them in the app (or with `workflows.create()`), then run them
from code.

```python
workflows = client.workflows.list()

# Run one and wait for it to end; each row costs render credits.
run = client.workflows.run_and_wait(workflows[0]["id"], max_rows=2)   # a test run
run["status"]                             # 'succeeded', 'partial', 'failed' or 'canceled' (check it)
[row["urls"] for row in run["rows"]]      # each row's files

# A webhook-payload source: send the rows yourself.
client.workflows.run("wf_id", payload=[{"Quote": "Stay curious", "Author": "Ada"}])

for r in client.workflows.runs.iter("wf_id"):
    print(r["id"], r["status"])
client.workflows.runs.cancel("wf_id", "run_id")
client.workflows.update("wf_id", status="active")   # turns on its schedule or trigger
```

## Social posts

Accounts are connected in the app, which shows the networks you can
connect. Each account a post goes to spends posting credits, a monthly pool
apart from render credits (`targets[].credits` says what each spent); a
template render costs the usual render credits.

```python
accounts = client.social.accounts.list()
ids = [a["id"] for a in accounts if a["status"] == "active"]

created = client.social.posts.create(
    template_id="tpl_id",
    modifications={"title": "Spring sale"},
    response={"format": "jpeg"},
    accounts=ids,
    caption="Spring sale starts today #sale",
    scheduled_at="2026-11-10T09:00",
    timezone="Europe/Paris",
    # options={"pinterest": {"boardId": "…"}, "threads": {"replyControl": "followers_only"}, "tiktok": {"draft": True}, "buffer": {"mode": "next"}},
)
post = created["post"]          # created["checks"]: per-account warnings

client.social.posts.get(post["id"])["targets"]   # each account's status and permalink
client.social.posts.list(status="attention")      # failed or partly failed

# Change a scheduled post or a draft: what you leave out stays. scheduled_at=None posts it now.
client.social.posts.update(post["id"], scheduled_at="2026-11-12T09:00", timezone="Europe/Paris")

client.social.posts.cancel(post["id"])
client.social.posts.retry(post["id"])             # or target_id="…" for one account
```

A first comment goes up right after the post, for example with a link. LinkedIn
accounts can always have one. A Facebook Page can only when its account's
`firstComment` is `True` (it was connected with permission to comment), so
check that first:

```python
page = next((a for a in accounts if a["platform"] == "facebook" and a.get("firstComment")), None)
if page:
    client.social.posts.create(
        render_id="render_id",
        accounts=[page["id"]],
        caption="Spring sale starts today",
        options={"facebook": {"firstComment": "Shop the sale: https://example.com/sale"}},  # or linkedin, linkedin_page
    )
```

If the comment can't be posted, the post still goes out, with a warning in
`targets[].warnings`.

`create()` takes the API body as a dict, as keyword arguments, or both;
`template_id`, `render_id`, `media_urls` and `scheduled_at` are accepted for
`templateId`, `renderId`, `mediaUrls` and `scheduledAt`.

### Analytics

```python
import datetime

overview = client.social.analytics.overview(from_=datetime.date(2026, 10, 1), to="2026-10-31",
                                            platform=["instagram", "linkedin"])
overview["totals"]["impressions"], overview["change"]["engagement"]   # change in % from the period before
days = client.social.analytics.daily(from_="2026-10-01")["days"]
insights = client.social.analytics.insights()
insights["bestTimes"]["bestWeekday"], insights["bestTimes"]["bestHour"]
```

A metric is `None` when the platforms in scope don't report it. (`from_` has
an underscore because `from` is a Python keyword.)

## AI tools

```python
from pathlib import Path

# Cut the subject out of a picture (a URL or a file); a transparent PNG in your brand library. 1 AI credit.
cutout = client.ai.remove_background(file=Path("product.jpg"))
client.render("tpl_id", {"photo": cutout["url"]})

# Subtitles from speech (a URL or a file, up to 100 MB). 1 AI credit per minute of audio.
subs = client.ai.transcribe(url="https://example.com/voiceover.mp3", style="short")
client.render("tpl_id", {"subtitles": subs["cues"]}, response={"format": "mp4"})

# Whether AI is available, the prices and your AI credits this period. Free.
client.ai.status()["credits"]["remaining"]
```

`file=` takes bytes, a `pathlib.Path` or a file opened in binary mode
(`open("product.jpg", "rb")`).

## Webhooks

Subscribe a URL to events (`design.created`, `design.updated`,
`design.deleted`, `render.completed`, `render.failed`,
`social.post.published`, `social.post.failed`, `workflow.run.completed`,
`workflow.run.failed`):

```python
created = client.webhooks.subscriptions.create(
    "https://example.com/hooks/jamframe", ["render.completed", "render.failed"]
)
secret = created["signingSecret"]   # shown once: store it
client.webhooks.subscriptions.test(created["subscription"]["id"], "render.completed")
client.webhooks.subscriptions.delete(created["subscription"]["id"])
```

Verify every delivery against the **raw** body:

```python
# Flask
from flask import Flask, request, abort
from jamframe import WebhookSignatureError, construct_event

app = Flask(__name__)

@app.post("/hooks/jamframe")
def jamframe_hook():
    try:
        event = construct_event(request.get_data(), request.headers, SECRET)
    except WebhookSignatureError:
        abort(400)
    # Deliveries are at-least-once: deduplicate on request.headers["X-Webhook-Delivery"].
    if event["type"] == "render.completed":
        print(event["data"]["result"]["content"])
    return "", 204
```

```python
# FastAPI
from fastapi import FastAPI, HTTPException, Request
from jamframe import verify_signature

app = FastAPI()

@app.post("/hooks/jamframe")
async def jamframe_hook(request: Request):
    body = await request.body()
    if not verify_signature(body, request.headers.get("x-webhook-signature", ""), SECRET):
        raise HTTPException(400)
    ...
```

`verify_signature(payload, header, secret, tolerance=300)` returns a bool;
`construct_event` raises `WebhookSignatureError` and returns the parsed event.
`header` is the `X-Webhook-Signature` value or the request's headers;
`secret` may be a list (old and new while you rotate). Signatures older or
newer than `tolerance` seconds are refused (replay protection).

## Errors

Every error answer raises a subclass of `jamframe.APIError` with `status`,
`code` (the API's `error`, e.g. `QUOTA_EXCEEDED`), `message` (safe to show
to users) and `detail`:

| Status | Exception | Typical `code` |
| --- | --- | --- |
| 400 | `BadRequestError` | `VALIDATION_ERROR`, `INVALID_REQUEST`, `WEBHOOK_URL_INVALID` |
| 401 | `AuthenticationError` | `MISSING_API_KEY`, `INVALID_API_KEY`, `EXPIRED_API_KEY` |
| 402 | `PaymentRequiredError` | `QUOTA_EXCEEDED`, `WORKSPACE_QUOTA_EXCEEDED`, `AI_CREDITS_EXCEEDED`, `PLAN_LIMIT_EXCEEDED`, `WEBHOOK_LIMIT_REACHED` |
| 403 | `PermissionDeniedError` | `ORG_ON_HOLD`, `ORG_SUSPENDED` |
| 404 | `NotFoundError` | `NOT_FOUND` |
| 409 | `ConflictError` | `CONFLICT` |
| 422 | `UnprocessableEntityError` | `VALIDATION_ERROR` (a media URL that won't load), `AI_CONTENT_REFUSED`, `AI_BAD_REQUEST` |
| 429 | `RateLimitError` (`.retry_after`) | `RATE_LIMITED`, `AI_RATE_LIMITED` |
| 5xx | `InternalServerError` | `INTERNAL`, `AI_BAD_OUTPUT`, `AI_UPSTREAM_ERROR`, `AI_UNAVAILABLE`, `VIDEO_UNAVAILABLE`, `AI_TIMEOUT` |

A body that isn't the API's JSON envelope (a proxy's HTML page) still
raises the right class, with `code` `HTTP_<status>`. Network failures raise
`APIConnectionError`, timeouts `APITimeoutError`. A failed render job raises
`RenderJobFailedError`, a canceled one `RenderJobCanceledError`, a failed
AI design `DesignJobFailedError`, a wait past its timeout
`WaitTimeoutError`. Everything derives from `jamframe.SDKError`.

```python
from jamframe import PaymentRequiredError, BadRequestError

try:
    client.render("tpl_id", {"titel": "typo is a warning, not an error"})
except PaymentRequiredError as e:
    print("Out of credits:", e.detail.get("remaining"))
except BadRequestError as e:
    print(e.code, e.message, e.detail.get("issues"))
```

## Retries and timeouts

- **429** is retried for every call (`max_retries`, default 2): the rate
  limiter refuses a request before anything happens. The client waits for
  `Retry-After` (or `detail.retryAfter`); if that's over 60 s it raises
  `RateLimitError` instead.
- **5xx, connection errors and timeouts** are retried only for idempotent
  calls: reads, deletes, `whoami()`, `signed_urls.create()`, and
  `workflows.update()`, `designs.update()` and `assets.update()`. A render,
  an AI call, a social post or a change to one, a copy, an upload, a workflow
  run or a subscription isn't retried: it may have happened before the error.
- Backoff is 0.5 s, 1 s, 2 s … (at most 8 s), with jitter.
- `timeout` (default 120 s) is per HTTP request. It must cover a synchronous
  video, which the API holds for up to 90 s. Waiting for a job has its own
  `timeout` / `wait_timeout` (default 600 s).

```python
client = Client(timeout=30, max_retries=4, user_agent="my-app/1.2")
```

`user_agent` is prepended to `jamframe-python/<version>`. Pass
`http_client=httpx.Client(...)` (or `httpx.AsyncClient` for the async
client) for proxies, custom TLS or transports; the SDK won't close a client
you pass in.

## Async

```python
import asyncio
from jamframe import AsyncClient

async def main():
    async with AsyncClient() as client:
        job = await client.render_and_wait("tpl_id", {"title": "Hi"}, response={"format": "mp4"})
        async for design in client.designs.iter(source="library"):
            print(design["name"])

asyncio.run(main())
```

## Why httpx

One dependency buys a lot here: the same request code drives a sync and an
async client, timeouts are real (connect, read, write and pool), connections
are pooled and kept alive across calls, and `httpx.MockTransport` lets the
tests run the real client code against a fake API with no server. The
standard library's `urllib` has no async client, no keep-alive pooling and
coarse timeouts, so it would mean either a sync-only SDK or a second HTTP
stack for async.

## Development

```sh
uv sync --extra dev    # or: python -m venv .venv && pip install -e ".[dev]"
uv run pytest          # unit tests (no network: httpx.MockTransport)
uv run mypy            # strict type check of src/jamframe
```

`tests/test_spec.py` checks the SDK against the API spec in
[`spec/openapi.yaml`](spec/openapi.yaml): every endpoint has a method (or is
skipped on purpose), the types have exactly the spec's fields and enum
values, and the async client has the same methods as the sync one.
`python scripts/update_spec.py` downloads the live spec; CI does that every
Monday, so a new API feature shows up as a failing check.

The live smoke test runs only when `JAMFRAME_SMOKE_API_KEY` is set. It
renders 3 or 4 PNGs of a library template (one as the file itself, and one
render job it tries to cancel; 3 or 4 credits), lists designs, renders and
render jobs, signs a URL, reads AI status, workflows and analytics, creates
and deletes a webhook subscription, and posts to an active *sandbox* social
account if the workspace has one:

```sh
JAMFRAME_SMOKE_API_KEY=jf_live_... JAMFRAME_SMOKE_BASE_URL=https://api.jamframe.com \
  uv run pytest tests/test_live_smoke.py -s
```

Use a throwaway key and revoke it afterwards.

## Releasing

1. Update `version` in `pyproject.toml` and `src/jamframe/_version.py` (a
   test checks they match) and add the release to [CHANGELOG.md](CHANGELOG.md).
2. Commit, then tag the commit with the bare version (`0.1.1`) and push the tag.
3. [`publish.yml`](.github/workflows/publish.yml) runs the checks, builds,
   publishes to TestPyPI, then (after approval in the `pypi` environment)
   to PyPI, through trusted publishing: no token is stored anywhere.

## License

[MIT](LICENSE)
