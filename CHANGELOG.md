# Changelog

## 0.1.11

- Images as AVIF: `"format": "avif"` makes the smallest files at the same
  quality, for web pages. `signed_urls.create` take it too. An AVIF can be at most
  20 megapixels, and social platforms don't take them.
- Videos as MOV and MKV: the same video as the MP4, for programs that ask for
  one of these files.
- Up to 50 sizes in one call: `response["sizes"]` takes 50 sizes instead of 10, and
  a call makes at most 50 pages in all (pages × sizes). `RenderOutputFile["size"]`
  says which size a file in the render log was made at.

## 0.1.10

- PDFs for a print shop: `response["pdf"]` takes `outlineText`, which draws the
  text as shapes, so that the file has no fonts.

## 0.1.9

- Templates: `designs.duplicate` copies one of your templates or a library
  template, `designs.update` renames it or moves it to another folder
  (`folder=None`: out of its folder), and `designs.delete` deletes it for good.
- Brand library: `client.assets` lists, uploads (a file or a public URL),
  changes and deletes your logos, pictures, videos, audio and fonts, and
  `assets.create_color` adds a named color. `BrandAsset` has `hex` for colors,
  and `family`, `weight` and `style` for fonts.
- Social posts: `social.posts.update` changes a scheduled post or a draft: its
  time, caption, accounts or picture. `scheduled_at=None` takes the time off.
- PDFs for a print shop: `response["pdf"]` takes `bleed` (such as `"3mm"`) and
  `cropMarks`.
- Styled words: a text value can have HTML tags (`Save <b>50%</b> today`), or
  `**words**` on a layer with styled words. It comes from the API; documented
  in the README.
- All of it in `AsyncClient` too.

## 0.1.8

- Folders: `designs.list` and `designs.iter` take `folder`, the name (ignoring
  case) or id of a folder on the app's Templates page, and return only the
  templates in it. It works with your own templates, not with
  `source="library"`. A folder that doesn't exist raises `NotFoundError`, whose
  message names your folders.
- `Design["folder"]` (`DesignFolder`: `id`, `name`) is the folder a template is
  in, or `None`. `designs.list`, `iter` and `get` have it; webhook events leave
  it out.

## 0.1.7

- Facebook first comment: `options["facebook"]["firstComment"]`
  (`FacebookPostOptions`, up to 1,250 characters) is posted as the Page's
  comment right after the post. It works only for Pages whose account has
  `firstComment` `True`. If it can't be posted, the post still goes out, with a
  warning.
- `SocialAccount["firstComment"]`: whether posts to the account can have a first
  comment. Always `True` for LinkedIn; for a Facebook Page, `True` when it was
  connected with permission to comment.
- Long text: `warnings` also says when a value is too long for its text box,
  and about how many characters fit. `shrinkToFit` text that would still be cut
  off now goes below `minFontSize`, down to 12 px. Both come from the API;
  documented in the README.

## 0.1.6

- Threads: `SocialPlatform` has `threads` (a Threads profile), with its
  options (`ThreadsPostOptions`: `altText`, `replyControl`, `topicTag`,
  `aiGenerated`) and its own caption in `captions["threads"]`.
- Repeating groups: `TemplateParameter["repeat"]` is `True` for a repeating
  group, listed as a `table` parameter whose `columns` are its fields. Its key
  takes a list of items, a dict per item keyed by field.
- `photo.autoCrop` (any image key): `True` crops this render's picture around
  its faces and main subject. Documented in the README and `Modifications`.

## 0.1.5

- Posting credits: `SocialPostTarget["credits"]` is what each account's post
  spent (`None` before it goes out, or when a failed or canceled post gave
  them back), and `SocialTargetIssues["credits"]` is what it will spend.

## 0.1.4

- `TemplateParameter` has the type `voiceover`: a video template's voiceover
  script, which each render fills with its values. `voiceover` replaces the
  script for one render (`None`: no voice); `voiceover.voice` and
  `voiceover.speed` change the voice and its speed.

## 0.1.3

- Tables: a modification value can be a list of rows for a table key
  (`TableRow`: a dict keyed by column, with `_row` and `_indent`, or the cells
  in column order). A table's key also takes text, one row per line.
- `TemplateParameter` has the type `table`, with `columns` (`TableColumnInfo`:
  key, title, and `image` or `qr` for picture and QR code columns) and the
  sample `rows`.

## 0.1.2

- Save renders to your own storage: the new response option
  `"storage": {"connection": …, "folder": …}` also saves the files to an S3
  or R2 bucket, an Azure Blob Storage container or a Google Drive folder.
  `folder` is optional. It works with every response type, with `sizes`,
  with render jobs and with `render_file()`.
- The answer's `storage` says what was saved and where: the connection, the
  provider, `succeeded` or `failed`, and each file's path and link. A failed
  upload never fails the render. You get `status: "failed"`, the reason in
  `error`, and a warning. With `render_file()`, you get only the warning.
- `storage_connections.list()` and `storage_connections.get(connection_id)`
  read your storage connections (`GET /storage-connections`), so you can find
  their ids. Both work on `Client` and `AsyncClient`. You add connections on
  the app's Storage page. The API never returns their secrets.
- New types: `StorageOptions`, `StorageResult`, `StorageResultFile`,
  `StorageProvider`, `StorageConnection` and `StorageGoogleAccount`.

## 0.1.1

- `AiCredits.oneTime` (AI status): true on the Free plan, whose AI credits are
  given once and don't renew at `periodEnd`.
- Data retention: `renders.delete_files(render_id)` deletes a render's stored
  files now (`DELETE /renders/{id}/files`). The render log's items have
  `filesExpireAt` (when the files are deleted, 90 days by default) and
  `filesDeleted`. On paid plans that keep files longer than 8 days, renders
  have `permanentUrls` and log files a `permanentUrl`: links that work for as
  long as the file is kept.
- Workflows: a `notion` source (rows from a Notion database) and a
  `notion_update` step that writes each render back to its Notion row.
- `render_file()`: the rendered file itself, not a link
  (`response.type: "file"`). It returns a `RenderFile` with the bytes
  (`content`), `content_type`, `file_name`, `render_id`, `credits`, `pages`,
  `duration_ms`, `ai_credits` and `warnings`. For one image or a PDF.
  `render()` refuses `response.type: "file"` before sending.
- Render jobs: `render_jobs.list()` and `render_jobs.iter()` (with a
  `status` filter), and `render_jobs.cancel()` for a job that is still
  queued. A job can now be `canceled`.
- `tag` on `render_async()`, `render_and_wait()` and `render()` (render jobs
  only): your own text, such as an order id. It comes back as the job's
  `tag`.
- Waiting for a render job keeps polling only while it is `queued` or
  `running`. A canceled job raises the new `RenderJobCanceledError`. A
  status the SDK doesn't know, or a `succeeded` job without a `result`,
  raises an error instead of waiting until the timeout.
- `translate_note` (with `translate`) tells the AI what the design is about.
  `lang` now works on its own: it sets the design's language and costs
  nothing.
- Videos: the formats `webm` and `gif`; the response options `frameRate`,
  `length`, `from`, `to`, `splitPages` and `transition`; `quality` for
  videos too; `durations` in the answer (with `splitPages`); `words` on
  subtitle cues, for word timing. Automatic subtitles
  (`{"subtitles": "auto"}` in `modifications`) need nothing new.
- Images and PDFs: `response.name` names the files (the answer's
  `data.name` is the cleaned name), and `response.pdf` sets the PDF's
  `title`, `author`, `subject`, `keywords` and paper size (`dpi`).
- The `webhook_url` callback can also be `render.canceled`
  (`RenderJobCallback`).

## 0.1.0

The first release.

- Render templates to PNG, JPEG, WebP, PDF and MP4: carousels, Smart Resize
  (one size or several), translation, link lifetimes (`expires_in`), and the
  experimental PDF options `cmyk` and `compress`.
- Render jobs: `render_async`, `render_and_wait`, `render_jobs.get` and `wait`.
- Templates: list, search and get your own and the template library's;
  design new ones with AI (`designs.generate`, `generate_async`, `design_jobs`).
- The render log, signed render URLs.
- Workflows: list, get, create, update, delete, run (and wait), runs, cancel,
  a new incoming webhook URL.
- Social: accounts, posts (create, list, get, cancel, retry) and analytics
  (overview, daily, insights).
- AI tools: remove a background, transcribe speech into subtitles, AI status.
- Webhook subscriptions, and signature checks for deliveries
  (`construct_event`, `verify_signature`).
- Sync and async clients, typed errors, retries for rate limits and safe calls.
