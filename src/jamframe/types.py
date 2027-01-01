"""Typed shapes of the v1 API, transcribed from the OpenAPI spec
(``spec/openapi.yaml``; ``tests/test_spec.py`` checks them against it).

Every SDK method returns the JSON the API sends, as plain ``dict`` and
``list`` objects; these ``TypedDict`` classes only describe them for type
checkers and editors. Keys keep the API's camelCase spelling.

Fields that the API may omit are declared on a ``total=False`` class;
fields that are always present (possibly ``None``) are required.

One class here is not JSON: :class:`RenderFile`, what
:meth:`Client.render_file` returns (the file's bytes and its headers).
"""

import dataclasses
from typing import Any, Dict, List, Literal, Optional, TypedDict, Union

# ---------------------------------------------------------------- enums

WebhookEventType = Literal[
    "design.created",
    "design.updated",
    "design.deleted",
    "render.completed",
    "render.failed",
    "social.post.published",
    "social.post.failed",
    "workflow.run.completed",
    "workflow.run.failed",
]
"""An event a webhook subscription can listen to (also the ``X-Webhook-Event`` header)."""

ApiErrorCode = Literal[
    "MISSING_API_KEY",
    "INVALID_API_KEY",
    "EXPIRED_API_KEY",
    "ORG_ON_HOLD",
    "ORG_SUSPENDED",
    "RATE_LIMITED",
    "VALIDATION_ERROR",
    "INVALID_REQUEST",
    "BODY_TOO_LARGE",
    "UNSUPPORTED_MEDIA_TYPE",
    "NOT_FOUND",
    "CONFLICT",
    "QUOTA_EXCEEDED",
    "WORKSPACE_QUOTA_EXCEEDED",
    "PLAN_LIMIT_EXCEEDED",
    "WEBHOOK_URL_INVALID",
    "WEBHOOK_LIMIT_REACHED",
    "VIDEO_UNAVAILABLE",
    "AI_UNAVAILABLE",
    "AI_CONTENT_REFUSED",
    "AI_TIMEOUT",
    "AI_RATE_LIMITED",
    "AI_BAD_OUTPUT",
    "AI_BAD_REQUEST",
    "AI_UPSTREAM_ERROR",
    "AI_CREDITS_EXCEEDED",
    "INTERNAL",
]
"""Stable codes of the error envelope's ``error`` field. Other strings may appear.

``INVALID_REQUEST`` (400) is a body that isn't JSON, ``BODY_TOO_LARGE`` (413)
a body over 5 MB, ``UNSUPPORTED_MEDIA_TYPE`` (415) a charset or encoding the
API can't read; the ``AI_*`` codes come from the AI calls and AI layers.
"""

OutputFormat = Literal["png", "jpeg", "jpg", "webp", "avif", "pdf", "mp4", "mov", "mkv", "webm", "gif"]
"""``response.format`` values. ``jpg`` is an alias of ``jpeg``. ``avif``: the
smallest images at the same quality, for web pages (at most 20 megapixels;
social platforms don't take them). ``mp4``, ``mov``, ``mkv``, ``webm`` and
``gif`` are videos; ``mov`` and ``mkv`` hold the same video as ``mp4``."""

ResultFormat = Literal["png", "jpeg", "webp", "avif", "pdf", "mp4", "mov", "mkv", "webm", "gif"]
"""The format a render reports (``jpg`` requests report ``jpeg``)."""

DesignSource = Literal["workspace", "library"]
Orientation = Literal["landscape", "portrait", "square"]
ParameterType = Literal["text", "image", "qr", "shape", "video", "table", "audio", "subtitles", "variable", "voiceover"]
RenderJobStatus = Literal["queued", "running", "succeeded", "failed", "canceled"]
"""``succeeded``, ``failed`` and ``canceled`` are final. ``canceled``: canceled before it
started (:meth:`RenderJobs.cancel`); nothing was rendered or charged."""
RenderSource = Literal["api", "editor", "signed-url", "dynamic-url", "form", "workflow", "shopify", "webflow"]
SocialPlatform = Literal[
    "instagram", "facebook", "linkedin", "linkedin_page", "x", "tiktok", "youtube", "pinterest", "bluesky", "threads", "buffer"
]
"""``linkedin`` is a profile, ``linkedin_page`` a company page, ``facebook`` a Page,
``pinterest`` posts Pins to a board, ``threads`` is a Threads profile, ``buffer`` is a
channel of a connected Buffer account (the post goes into its Buffer queue)."""
CmykProfile = Literal[
    "fogra39",
    "fogra51",
    "fogra52",
    "fogra47",
    "fogra29",
    "fogra40",
    "fogra45",
    "ifra26",
    "gracol2013",
    "gracol2013-uncoated",
    "swop2013",
    "japan2011",
    "gracol2006",
]
"""A printing condition for ``response["cmyk"]``. Ask your print shop which one to use."""
CompressPreset = Literal["ebook", "screen", "printer", "prepress"]
TransitionType = Literal[
    "none",
    "fade",
    "fadeBlack",
    "fadeWhite",
    "blur",
    "slideLeft",
    "slideRight",
    "slideUp",
    "slideDown",
    "whip",
    "stack",
    "wipe",
    "wipeLeft",
    "wipeUp",
    "diagonal",
    "split",
    "circle",
    "zoom",
    "zoomOut",
    "spin",
    "flip",
]
"""A transition between a video's pages for ``response["transition"]``; ``none`` is a hard cut."""
StorageProvider = Literal["s3", "r2", "azure", "google_drive"]
"""Where a storage connection saves files: an S3 or R2 bucket, an Azure Blob Storage container or a Google Drive folder."""
WorkflowRunStatus = Literal["queued", "running", "succeeded", "partial", "failed", "canceled"]
"""``succeeded``, ``partial``, ``failed`` and ``canceled`` are final."""
SocialMetricName = Literal["impressions", "reach", "likes", "comments", "shares", "saves", "clicks", "engagement"]
SocialPostStatus = Literal[
    "draft", "scheduled", "queued", "rendering", "publishing", "published", "partial", "failed", "canceled"
]
SocialTargetStatus = Literal["draft", "queued", "rendering", "publishing", "published", "failed", "canceled"]

# ---------------------------------------------------------------- errors and paging


class _ApiErrorBodyRequired(TypedDict):
    error: str
    message: str


class ApiErrorBody(_ApiErrorBodyRequired, total=False):
    """The envelope of every non-2xx answer: ``{ error, message, detail? }``."""

    detail: Dict[str, Any]


class Pagination(TypedDict):
    nextCursor: Optional[str]
    hasMore: bool


class _AuthResultRequired(TypedDict):
    username: str


class AuthResult(_AuthResultRequired, total=False):
    """``POST /auth``: the key's workspace and a label for it."""

    workspaceId: str


# ---------------------------------------------------------------- designs


class DesignFolder(TypedDict):
    """A folder on the app's Templates page."""

    id: str
    name: str


class _DesignRequired(TypedDict):
    id: str
    name: str
    orientation: Orientation
    pages: int
    animated: bool
    createdAt: str
    updatedAt: str


class Design(_DesignRequired, total=False):
    """A template summary. Also the ``data`` of ``design.*`` webhook events.

    ``pages`` is the page count (0 only for an unreadable template).
    ``animated`` marks a video template (animated layers, a video layer, a
    soundtrack, set page durations or transitions): render it as ``mp4``.

    ``folder`` is the folder it is in on the app's Templates page; ``None`` for
    none, and for library templates. The answers of ``designs.list``, ``iter``,
    ``get``, ``update`` and ``duplicate`` have it: webhook events and other
    answers leave it out, so read it with
    ``design.get("folder")``. Moving a template to another folder doesn't
    change ``updatedAt`` or send an event.
    """

    folder: Optional[DesignFolder]


class _TemplateParameterRequired(TypedDict):
    key: str
    type: ParameterType
    pages: List[int]
    example: str


class _TableColumnInfoRequired(TypedDict):
    key: str
    title: str


class TableColumnInfo(_TableColumnInfoRequired, total=False):
    """A table parameter's column: its ``key`` is what the table's rows take.
    ``type``: ``image`` (cells take an image URL) or ``qr`` (the value of a QR
    code). Absent: text."""

    type: Literal["image", "qr"]


class TemplateParameter(_TemplateParameterRequired, total=False):
    """One key a render's ``modifications`` can set.

    ``prompt``: layers filled by AI at render time. Send ``<key>.prompt`` to
    change it, or a plain value to skip the AI.

    Tables: ``columns`` in order, and the sample ``rows`` as a request sends
    them (``_row`` and ``_indent`` where set).

    ``repeat``: ``True`` for a repeating group, listed as a ``table``: it draws its
    layers once per item of the list (``columns`` are its fields, ``rows`` its
    sample items). Absent for a table.
    """

    prompt: str
    columns: List[TableColumnInfo]
    rows: List[Dict[str, Union[str, int]]]
    repeat: bool


class TemplateSize(TypedDict):
    id: str
    name: str
    width: int
    height: int


class DesignDetail(Design):
    """``GET /designs/{id}``: the template with what a render can set."""

    parameters: List[TemplateParameter]
    sizes: List[TemplateSize]


class DesignPage(TypedDict):
    designs: List[Design]
    pagination: Pagination


class BrandValues(TypedDict, total=False):
    """Explicit brand values for an AI design: hex colours (primary first), fonts (heading first), a logo URL."""

    colors: List[str]
    fonts: List[str]
    logo: str


# ``async`` is a Python keyword, so the optional half uses the functional syntax.
_DesignGenerateRequestOptional = TypedDict(
    "_DesignGenerateRequestOptional",
    {
        "size": str,
        "width": int,
        "height": int,
        "pages": int,
        "video": bool,
        "brand": Union[bool, BrandValues],
        "referenceImageUrl": str,
        "name": str,
        "async": bool,
        "webhookUrl": str,
    },
    total=False,
)


class DesignGenerateRequest(_DesignGenerateRequestOptional):
    """The body of ``POST /designs/generate``."""

    prompt: str


class GeneratedDesign(DesignDetail, total=False):
    """A design made by ``POST /designs/generate``, with a link to the editor."""

    editorUrl: str


class _DesignGenerateJobRequired(TypedDict):
    jobId: str
    status: Literal["running", "succeeded", "failed"]
    createdAt: str


class DesignGenerateJob(_DesignGenerateJobRequired, total=False):
    """A design generation: ``running``, then ``succeeded`` (``design``) or ``failed`` (``error``).

    ``creditsCharged`` AI credits are refunded when the generation fails.
    """

    design: GeneratedDesign
    message: str
    changes: List[str]
    creditsCharged: int
    mock: bool
    error: ApiErrorBody
    finishedAt: Optional[str]


class DesignGenerateAccepted(TypedDict):
    """The answer of :meth:`Designs.generate_async`."""

    jobId: str
    status: Literal["running"]


class DesignGenerateCallback(TypedDict):
    """The body POSTed to a generation's ``webhookUrl`` (unsigned)."""

    event: Literal["design.generate.completed", "design.generate.failed"]
    job: DesignGenerateJob


# ---------------------------------------------------------------- render


class SubtitleCueWord(TypedDict):
    """When one word of a cue's text is spoken, in seconds on the video's timeline."""

    start: float
    end: float


class _SubtitleCueRequired(TypedDict):
    start: float
    end: float
    text: str


class SubtitleCue(_SubtitleCueRequired, total=False):
    """One subtitle. ``words``: one ``{ start, end }`` per word of ``text``, in order
    (transcribed cues have them). Without them the cue's time is shared out by word length."""

    words: List[SubtitleCueWord]


TableCellValue = Union[str, int, float, bool, None]
"""A table cell: numbers and true/false become text as sent; a missing key is an empty cell."""
TableRow = Union[Dict[str, TableCellValue], List[TableCellValue]]
"""One row of a table: a dict keyed by column, or its cells in column order.
``"_row": "group"`` makes a heading across the table (its first cell's text),
``"_row": "subtotal"`` a bold row with a line above, and ``"_indent"`` (1 to 3)
moves its first cell in."""

ModificationValue = Union[str, int, float, bool, None, List[SubtitleCue], List[TableRow]]
Modifications = Dict[str, ModificationValue]
"""Keys: ``title``, ``page2@title``, ``title.color``, ``page2@title.color``, ``audio``, ``subtitles`` …
(``"subtitles": "auto"`` makes a video's subtitles from its own sound.) A table's key
(``items``) takes its rows: a list of :data:`TableRow`, or text with one row per line and
cells split by ``|``. A repeating group's key takes its items, a dict per item keyed by
field. ``"photo.autoCrop": True`` crops this render's picture around its faces and main
subject."""


class CmykOptions(TypedDict, total=False):
    profile: CmykProfile


class CompressOptions(TypedDict, total=False):
    preset: CompressPreset
    dpi: int


class PdfOptions(TypedDict, total=False):
    """``response["pdf"]``, PDF only: the document information PDF readers show, the paper size,
    and what a print shop asks for: bleed, crop marks, text as outlines.

    ``keywords`` are written as one list. ``dpi``: how many of the design's
    pixels make one inch (48 to 960, default 96), so a 2480×3508 design at
    ``300`` prints as A4. ``bleed``: paper past the cut on every side, filled
    with the design's mirrored edges, as a length (``"3mm"``, ``"0.125in"``,
    ``"9pt"``) or a number of the design's pixels, up to 1 inch.
    ``cropMarks``: thin lines at the corners that show where to cut.
    ``outlineText``: draw the text as shapes, so that the file has no fonts;
    it looks the same, but can't be selected, searched or read aloud any more.
    """

    title: str
    author: str
    subject: str
    keywords: List[str]
    dpi: int
    bleed: Union[str, float]
    cropMarks: bool
    outlineText: bool


class _TransitionOptionsRequired(TypedDict):
    type: TransitionType


class TransitionOptions(_TransitionOptionsRequired, total=False):
    """A transition with its length: ``duration`` seconds the two pages overlap (0.1 to 2, default 0.5)."""

    duration: float


class _StorageOptionsRequired(TypedDict):
    connection: str


class StorageOptions(_StorageOptionsRequired, total=False):
    """``response["storage"]``: also save the files to your own storage.

    ``connection``: a storage connection's id (up to 64 characters; see
    :meth:`StorageConnections.list`). ``folder`` (up to 200 characters): a
    path in the bucket or container (``invoices/2026``; ``""`` for the top), or
    a Drive folder name or link; without it, the connection's own folder.
    Each file is saved as ``<folder>/<file name>`` (``response.name``, or the
    render's file id). An unknown connection is a ``400`` before anything
    renders; a failed upload never fails the render.
    """

    folder: str


# ``from`` is a Python keyword, so it is declared with the functional syntax.
_RenderOptionsKeywords = TypedDict("_RenderOptionsKeywords", {"from": float}, total=False)


class _RenderOptionsShared(_RenderOptionsKeywords, total=False):
    """The fields of :class:`RenderOptions` that :class:`RenderFileOptions` has too."""

    format: OutputFormat
    scale: int
    quality: int
    includePages: List[int]
    size: str
    subtitles: Literal["srt", "vtt"]
    frameRate: int
    length: float
    to: float
    splitPages: bool
    transition: Union[TransitionType, TransitionOptions]
    name: str
    pdf: PdfOptions
    storage: StorageOptions
    cmyk: Union[bool, CmykOptions]
    compress: Union[bool, CompressOptions]


class RenderOptions(_RenderOptionsShared, total=False):
    """``response`` of a render request. Every field is optional.

    ``type``: ``url`` (default) or ``base64``; for ``file`` use
    :meth:`Client.render_file`. ``name``: a name for the files. ``quality``
    is for ``jpeg``, ``webp``, ``avif`` (default 60) and videos. ``sizes``
    (Smart Resize): 1 to 50 sizes in one call, at most 50 pages in all
    (pages × sizes). ``subtitles``: videos except ``gif``.

    Videos only: ``frameRate`` (1 to 30), ``length`` (seconds: the pages are
    stretched or shortened to fit), ``from`` and ``to`` (render only that part),
    ``splitPages`` (one video per page) and ``transition`` (one transition
    between every page, or ``none``).

    ``storage`` also saves the files to your own storage (a storage
    connection from the app's Storage page); the answer's ``storage`` says
    what was saved where. It works with every ``type``, ``sizes`` and render jobs.

    ``cmyk`` and ``compress`` are **experimental** and PDF only: CMYK colours
    for print (``True`` uses ``fogra39``) and a smaller file (``True`` uses the
    ``ebook`` preset). Their options and output may still change.
    """

    type: Literal["url", "base64", "file"]
    sizes: List[str]


class RenderFileOptions(_RenderOptionsShared, total=False):
    """``response`` of :meth:`Client.render_file`: :class:`RenderOptions` without
    ``type`` (always ``file``) and ``sizes`` (one file only)."""


class RenderAiOptions(TypedDict, total=False):
    """How a render's AI layers and translation behave: ``fail`` (default) or ``fallback``."""

    onError: Literal["fail", "fallback"]


# ``async`` is a Python keyword, so the optional half uses the functional syntax.
_RenderRequestOptional = TypedDict(
    "_RenderRequestOptional",
    {
        "modifications": Modifications,
        "response": RenderOptions,
        "async": bool,
        "webhookUrl": str,
        "tag": str,
        "expiresIn": int,
        "translate": bool,
        "lang": str,
        "translateNote": str,
        "ai": RenderAiOptions,
    },
    total=False,
)


class RenderRequest(_RenderRequestOptional):
    """The body of ``POST /render``.

    ``templateId`` is a workspace template's id, a template-library
    template's id, or a library template's slug (``tool-quote-card-paper``).
    ``tag`` (render jobs only) comes back as the job's ``tag``.
    """

    templateId: str


class _SizedContentRequired(TypedDict):
    size: str
    name: str
    width: int
    height: int
    pages: List[int]


class SizedContent(_SizedContentRequired, total=False):
    """One size of a ``response.sizes`` render: ``url`` for one file, ``urls`` for a carousel."""

    url: str
    urls: List[str]


class StorageResultFile(TypedDict):
    """One saved file: its path in the bucket or container (or the Drive folder and
    name), and a link to see it (the AWS console, the Cloudflare dashboard, the
    blob's address in Azure, or the file in Drive)."""

    path: str
    url: Optional[str]


class _StorageResultRequired(TypedDict):
    connection: str
    provider: Optional[StorageProvider]
    status: Literal["succeeded", "failed"]
    files: List[StorageResultFile]


class StorageResult(_StorageResultRequired, total=False):
    """With ``response.storage``: what was saved to your own storage, or why not.

    ``provider`` is ``None`` when the connection was deleted. When ``status``
    is ``failed``, ``error`` says what went wrong and ``files`` lists the files
    saved before it did. The render itself succeeded, and its answer has a warning.
    """

    error: str


class _RenderResultRequired(TypedDict):
    content: Union[str, List[str], List[SizedContent]]
    type: Literal["url", "base64"]
    format: ResultFormat
    pages: List[int]
    credits: int
    renderId: str
    responseTime: int


class RenderResult(_RenderResultRequired, total=False):
    """The ``data`` of a render, and a succeeded render job's ``result``.

    ``url`` renders also carry ``urls`` (every file's link in one list) and
    ``expiresAt`` (when the links stop working). ``permanentUrls``: on paid
    plans that keep files longer than 8 days, one link per file (in the order
    of ``urls``) that works for as long as the file is kept. ``aiCredits``: AI
    credits for AI layers, ``translate`` or automatic subtitles (0 when cached).
    ``durations``: each video's length with ``splitPages``. ``name``: the
    files' cleaned name (with ``response.name``), without the extension.
    ``storage``: with ``response.storage``, what was saved to your own storage.
    """

    urls: List[str]
    expiresAt: str
    permanentUrls: List[str]
    duration: float
    durations: List[float]
    name: str
    subtitles: str
    aiCredits: int
    storage: StorageResult


class RenderResponse(TypedDict):
    """What :meth:`Client.render` returns. ``warnings`` is always a list (empty when none).

    ``warnings``: non-fatal problems, such as modification keys that matched
    nothing or a value too long for its text box (with about how many characters fit).
    """

    data: RenderResult
    warnings: List[str]


@dataclasses.dataclass
class RenderFile:
    """What :meth:`Client.render_file` returns: the file itself, and the render's
    facts from the answer's ``X-Render-*`` headers.

    ``file_name`` comes from ``Content-Disposition`` (``response.name`` or the
    render id, with the extension), ``None`` if the answer has none.
    ``ai_credits`` is set only when the render used AI.
    """

    content: bytes = dataclasses.field(repr=False)
    content_type: str
    file_name: Optional[str]
    render_id: str
    credits: int
    pages: List[int]
    duration_ms: int
    ai_credits: Optional[int] = None
    warnings: List[str] = dataclasses.field(default_factory=list)


class RenderJobAccepted(TypedDict):
    """The ``data`` of a ``202`` render answer."""

    jobId: str
    status: Literal["queued", "running"]


class _RenderJobRequired(TypedDict):
    id: str
    status: RenderJobStatus
    progress: float
    format: ResultFormat
    templateId: Optional[str]
    tag: Optional[str]
    createdAt: str
    startedAt: Optional[str]
    finishedAt: Optional[str]
    result: Optional[RenderResult]
    error: Optional[ApiErrorBody]


class RenderJob(_RenderJobRequired, total=False):
    """A render job: a video render or an ``async`` render. Also the ``data`` of ``render.*`` events.

    ``tag``: the ``tag`` sent with the render request, or ``None``.
    """

    warnings: List[str]


class RenderJobPage(TypedDict):
    jobs: List[RenderJob]
    pagination: Pagination


class RenderJobCallback(TypedDict):
    """The body POSTed to a render request's ``webhookUrl`` (unsigned)."""

    event: Literal["render.completed", "render.failed", "render.canceled"]
    job: RenderJob


class _RenderOutputFileRequired(TypedDict):
    url: str
    page: Optional[int]


class RenderOutputFile(_RenderOutputFileRequired, total=False):
    """A stored file of the render log. ``url`` works until ``expiresAt`` (5 minutes).

    ``permanentUrl``: on paid plans that keep files longer than 8 days, a link
    that works for as long as the file is kept. ``size``: only for a render
    made with ``response.sizes``, the size this file was made at, as the
    request named it.
    """

    size: str
    expiresAt: str
    permanentUrl: str


class RenderItem(TypedDict):
    """One row of the render log (``GET /renders``).

    ``filesExpireAt``: when the stored files are deleted (the Data retention
    setting), ``None`` when they are kept until you delete them.
    ``filesDeleted``: the files are gone, and ``outputs`` is empty.
    """

    id: str
    createdAt: str
    designId: Optional[str]
    designName: Optional[str]
    source: RenderSource
    format: ResultFormat
    pages: int
    credits: int
    status: Literal["succeeded", "failed"]
    durationMs: int
    outputs: List[RenderOutputFile]
    error: Optional[str]
    cached: bool
    filesExpireAt: Optional[str]
    filesDeleted: bool


class RenderTotals(TypedDict):
    periodStart: str
    periodEnd: str
    creditsUsed: int
    creditsQuota: Optional[int]
    creditsRemaining: Optional[int]
    workspaceCreditsUsed: int


class RenderPage(TypedDict):
    renders: List[RenderItem]
    pagination: Pagination
    totals: RenderTotals


# ---------------------------------------------------------------- storage connections


class StorageGoogleAccount(TypedDict):
    """The Google account a Google Drive connection saves with."""

    id: str
    email: str
    status: str


class _StorageConnectionRequired(TypedDict):
    id: str
    name: str
    provider: StorageProvider
    folder: str
    createdAt: str
    lastUsedAt: Optional[str]


class StorageConnection(_StorageConnectionRequired, total=False):
    """A place of your own where renders can also be saved (``response["storage"]``).

    Added, tested and deleted on the app's Storage page; the secret access
    key (or SAS token) is never returned. ``folder``: where files go when a
    render names no folder. Which other fields are set depends on
    ``provider``: ``bucket`` and ``accessKeyId`` (S3 and R2), ``region``
    (S3), ``accountId`` and ``jurisdiction`` (R2), ``accountName``,
    ``container`` and ``sasExpiresAt`` (Azure: when the SAS token stops
    working), ``googleAccount`` (Google Drive; ``None`` when that account was
    removed). ``secretTail``: the secret's last 4 characters.
    """

    bucket: str
    region: str
    accountId: str
    jurisdiction: Literal["default", "eu"]
    accessKeyId: str
    secretTail: str
    accountName: str
    container: str
    sasExpiresAt: Optional[str]
    googleAccount: Optional[StorageGoogleAccount]


# ---------------------------------------------------------------- signed URLs


class SignedUrlOptions(TypedDict, total=False):
    format: Literal["png", "jpeg", "jpg", "webp", "avif", "pdf"]
    scale: int
    quality: int
    includePages: List[int]
    size: str


class _SignedUrlRequestRequired(TypedDict):
    templateId: str


class SignedUrlRequest(_SignedUrlRequestRequired, total=False):
    modifications: Dict[str, Union[str, int, float, bool, None]]
    response: SignedUrlOptions
    expiresIn: int
    cacheSeconds: int


class SignedUrl(TypedDict):
    url: str
    templateId: str
    format: Literal["png", "jpeg", "webp", "avif", "pdf"]
    expiresAt: str


class _SignedUrlResponseRequired(TypedDict):
    data: SignedUrl


class SignedUrlResponse(_SignedUrlResponseRequired, total=False):
    warnings: List[str]


class SignedUrlKeyRotation(TypedDict):
    rotatedAt: str


# ---------------------------------------------------------------- social


class _SocialAccountRequired(TypedDict):
    id: str
    platform: SocialPlatform
    platformName: str
    name: str
    status: Literal["active", "needs_reconnect"]
    sandbox: bool
    createdAt: str


class SocialAccount(_SocialAccountRequired, total=False):
    """A connected account.

    ``firstComment``: posts to it can have a first comment
    (``options.<platform>.firstComment``). Always ``True`` for LinkedIn; for a
    Facebook Page, ``True`` when it was connected with permission to comment.
    """

    username: Optional[str]
    avatarUrl: Optional[str]
    statusReason: Optional[str]
    reconnectBy: Optional[str]
    firstComment: bool
    lastPostedAt: Optional[str]


class _SocialPostAccountRequired(TypedDict):
    id: str


class SocialPostAccount(_SocialPostAccountRequired, total=False):
    """An account of a post that overrides the caption or options."""

    caption: str
    options: Dict[str, Any]


class InstagramPostOptions(TypedDict, total=False):
    shareToFeed: bool


class FacebookPostOptions(TypedDict, total=False):
    """``title``: video title (255 characters).

    ``firstComment``: posted as the Page's comment right after the post (1,250
    characters). Only for Pages whose account has ``firstComment`` ``True``. If it
    can't be posted, the post still goes out, with a warning.
    """

    title: str
    firstComment: str


class LinkedInPostOptions(TypedDict, total=False):
    """``firstComment``: posted as a comment right after the post (1,250 characters)."""

    firstComment: str
    documentTitle: str
    visibility: Literal["PUBLIC", "CONNECTIONS"]


class XPostOptions(TypedDict, total=False):
    pass


class TikTokPostOptions(TypedDict, total=False):
    """``draft``: send to the creator's TikTok inbox instead of posting (no ``privacyLevel`` needed)."""

    draft: bool
    privacyLevel: Literal["PUBLIC_TO_EVERYONE", "MUTUAL_FOLLOW_FRIENDS", "FOLLOWER_OF_CREATOR", "SELF_ONLY"]
    allowComment: bool
    allowDuet: bool
    allowStitch: bool
    commercialContent: bool
    yourBrand: bool
    brandedContent: bool
    aiGenerated: bool
    title: str
    autoAddMusic: bool
    videoCoverTimestampMs: int


class YouTubePostOptions(TypedDict, total=False):
    title: str
    privacy: Literal["public", "unlisted", "private"]
    madeForKids: bool
    tags: List[str]
    categoryId: str
    aiGenerated: bool


class PinterestPostOptions(TypedDict, total=False):
    """The caption is the Pin's description. Set ``boardId`` per account to pick a board."""

    boardId: str
    title: str
    link: str
    altText: str


class BlueskyPostOptions(TypedDict, total=False):
    altText: str


class ThreadsPostOptions(TypedDict, total=False):
    """Captions are limited to 500 characters and 5 different links; one image or video,
    or a carousel of 2 to 20 (images and videos mixed).

    ``replyControl``: who can reply (default ``everyone``). ``topicTag``: the post's one
    topic, without ``#`` (no ``.`` or ``&``; default: the caption's first #tag).
    ``aiGenerated``: labels the post as made with AI.
    """

    altText: str
    replyControl: Literal["everyone", "accounts_you_follow", "followers_only", "mentioned_only"]
    topicTag: str
    aiGenerated: bool


class BufferPostOptions(TypedDict, total=False):
    """``mode``: ``queue`` (default, the next free slot), ``next``, ``now`` or ``draft``."""

    mode: Literal["queue", "next", "now", "draft"]
    instagramType: Literal["post", "story", "reel"]
    facebookType: Literal["post", "story", "reel"]
    pinterestBoardId: str
    title: str
    link: str
    youtubeCategoryId: str


class SocialPostOptions(TypedDict, total=False):
    """Per-platform options of a post."""

    instagram: InstagramPostOptions
    facebook: FacebookPostOptions
    linkedin: LinkedInPostOptions
    linkedin_page: LinkedInPostOptions
    x: XPostOptions
    tiktok: TikTokPostOptions
    youtube: YouTubePostOptions
    pinterest: PinterestPostOptions
    bluesky: BlueskyPostOptions
    threads: ThreadsPostOptions
    buffer: BufferPostOptions


class SocialPostRenderOptions(TypedDict, total=False):
    format: Literal["png", "jpeg", "jpg", "webp", "pdf", "mp4"]
    scale: int
    quality: int
    includePages: List[int]


class SocialPostInput(TypedDict, total=False):
    """The body of ``POST /social/posts``: one media source, the accounts, the caption and when.

    Also what ``social.posts.update`` changes: there, leaving ``scheduledAt``
    out keeps the post's time, and ``None`` takes the time off.
    """

    templateId: str
    modifications: Modifications
    response: SocialPostRenderOptions
    renderId: str
    mediaUrls: List[str]
    accounts: List[Union[str, SocialPostAccount]]
    caption: str
    captions: Dict[str, str]
    options: SocialPostOptions
    scheduledAt: Optional[str]
    timezone: str
    draft: bool


class _SocialMediaRequired(TypedDict):
    kind: Literal["image", "video", "pdf"]
    contentType: str
    url: str


class SocialMedia(_SocialMediaRequired, total=False):
    """A rendered file's ``url`` is a fresh link on every read that works for an hour (``expiresAt``)."""

    expiresAt: str
    bytes: int
    width: int
    height: int
    durationSec: float
    pages: int


class SocialTargetError(TypedDict):
    kind: Literal["auth", "transient", "permanent", "validation"]
    code: str
    message: str


class _SocialPostTargetRequired(TypedDict):
    id: str
    platform: SocialPlatform
    accountName: str
    status: SocialTargetStatus
    caption: str
    warnings: List[str]
    attempts: int


class SocialPostTarget(_SocialPostTargetRequired, total=False):
    """One account of a post."""

    accountId: Optional[str]
    permalink: Optional[str]
    externalId: Optional[str]
    error: Optional[SocialTargetError]
    nextAttemptAt: Optional[str]
    publishedAt: Optional[str]
    #: Posting credits this account's post spent; None before it goes out, or when they were given back (it failed or was canceled).
    credits: Optional[int]


class _SocialPostRequired(TypedDict):
    id: str
    status: SocialPostStatus
    caption: str
    targets: List[SocialPostTarget]
    createdAt: str


class SocialPost(_SocialPostRequired, total=False):
    captions: Dict[str, str]
    options: Dict[str, Any]
    media: Optional[List[SocialMedia]]
    mediaSource: Dict[str, Any]
    renderJobId: Optional[str]
    renderId: Optional[str]
    scheduledAt: Optional[str]
    timezone: Optional[str]
    source: Literal["app", "api", "mcp"]
    error: Optional[ApiErrorBody]
    updatedAt: str
    finishedAt: Optional[str]


class SocialIssue(TypedDict):
    level: Literal["error", "warning"]
    code: str
    message: str


class SocialTargetIssues(TypedDict):
    accountId: str
    platform: SocialPlatform
    accountName: str
    #: Posting credits this account's post will spend.
    credits: int
    errors: List[SocialIssue]
    warnings: List[SocialIssue]


class SocialPostCreated(TypedDict):
    """``POST /social/posts`` (201) and ``PATCH /social/posts/{id}``: the post and per-account warnings."""

    post: SocialPost
    checks: List[SocialTargetIssues]


class SocialPostPage(TypedDict):
    posts: List[SocialPost]
    pagination: Pagination


class SocialPostEvent(TypedDict):
    """The ``data`` of ``social.post.*`` events: the post and the account that finished."""

    post: SocialPost
    target: SocialPostTarget


# ---------------------------------------------------------------- social analytics


class SocialMetricValues(TypedDict):
    """Metrics; ``None`` when the platform doesn't report one.

    ``impressions`` holds impressions or views; ``engagement`` is likes +
    comments + shares + saves.
    """

    impressions: Optional[float]
    reach: Optional[float]
    likes: Optional[float]
    comments: Optional[float]
    shares: Optional[float]
    saves: Optional[float]
    clicks: Optional[float]
    engagement: Optional[float]


# ``from`` is a Python keyword, so these use the functional syntax.
SocialAnalyticsRange = TypedDict(
    "SocialAnalyticsRange",
    {"from": str, "to": str, "days": int, "timezone": str, "historyDays": int, "limited": bool},
)
"""The days asked for, in the organization's analytics time zone. ``limited``:
the range started before the plan's history (``historyDays``) and ``from`` was moved up."""

DayRange = TypedDict("DayRange", {"from": str, "to": str})


class SocialAnalyticsOverview(TypedDict):
    range: SocialAnalyticsRange
    previousRange: DayRange
    available: List[SocialMetricName]
    totals: SocialMetricValues
    previous: SocialMetricValues
    change: SocialMetricValues
    """Percent change from ``previous`` to ``totals``."""
    engagementRate: Optional[float]
    """Engagement ÷ impressions, in percent."""
    postsPublished: int
    previousPostsPublished: int


class SocialAnalyticsDay(SocialMetricValues):
    day: str
    postsPublished: int


class SocialAnalyticsDaily(TypedDict):
    range: SocialAnalyticsRange
    available: List[SocialMetricName]
    days: List[SocialAnalyticsDay]


class _SocialPostMetricsRequired(TypedDict):
    id: str
    accountId: str
    accountName: str
    platform: SocialPlatform
    externalId: str
    origin: Literal["app", "imported"]
    caption: str
    publishedAt: str
    metrics: SocialMetricValues
    status: Literal["active", "done", "unavailable", "gone"]


class SocialPostMetrics(_SocialPostMetricsRequired, total=False):
    """One post on one account and its lifetime numbers so far.

    ``status``: ``done`` past 90 days, ``unavailable`` when the platform gives
    no numbers, ``gone`` when deleted there.
    """

    platformName: str
    postId: Optional[str]
    permalink: Optional[str]
    mediaType: Optional[str]
    thumbnailUrl: Optional[str]
    engagementRate: Optional[float]
    statusReason: Optional[str]
    lastFetchedAt: Optional[str]


class BestTimeWeekday(TypedDict):
    weekday: int
    name: str
    posts: int
    average: Optional[float]


class BestTimeHour(TypedDict):
    hour: int
    posts: int
    average: Optional[float]


class Weekday(TypedDict):
    weekday: int
    name: str


class BestTimes(TypedDict):
    """``weekdays`` run Sunday (0) to Saturday (6), ``hours`` 0 to 23."""

    basedOnPosts: int
    enoughData: bool
    metric: Literal["engagement", "impressions"]
    timezone: str
    weekdays: List[BestTimeWeekday]
    hours: List[BestTimeHour]
    bestWeekday: Optional[Weekday]
    bestHour: Optional[int]


class PlatformSummary(TypedDict):
    platform: SocialPlatform
    platformName: str
    posts: int
    totals: SocialMetricValues
    averages: SocialMetricValues
    engagementRate: Optional[float]


class SocialAnalyticsInsights(TypedDict):
    range: SocialAnalyticsRange
    topPosts: List[SocialPostMetrics]
    bestTimes: BestTimes
    platforms: List[PlatformSummary]


# ---------------------------------------------------------------- AI


class AiPrice(TypedDict):
    """An operation costs ``credits`` per started block of ``per`` units."""

    operation: Literal[
        "text",
        "design",
        "vision",
        "image",
        "image_hd",
        "background_local",
        "background_model",
        "tts",
        "stt",
        "video",
        "embedding",
    ]
    credits: int
    per: int
    unit: Literal["word", "call", "image", "character", "second", "input"]
    label: str


class AiCredits(TypedDict):
    """The organization's AI credits this billing period (``None``: unlimited).

    ``oneTime`` is true on the Free plan: its credits are given once and don't
    renew at ``periodEnd``.
    """

    planCode: str
    used: int
    reserved: int
    limit: Optional[int]
    remaining: Optional[int]
    periodStart: str
    periodEnd: str
    active: bool
    oneTime: bool


class AiStatus(TypedDict):
    """``status``: ``live`` (AI runs), ``mock`` (placeholder output) or ``off`` (``503 AI_UNAVAILABLE``)."""

    status: Literal["live", "mock", "off"]
    models: Dict[str, str]
    prices: List[AiPrice]
    credits: AiCredits


BrandAssetKind = Literal["image", "video", "audio", "font", "color"]


class _BrandAssetRequired(TypedDict):
    id: str
    kind: BrandAssetKind
    name: str
    url: str
    tags: List[str]


class BrandAsset(_BrandAssetRequired, total=False):
    """A file or a color in the workspace's brand library.

    ``url`` is ready for an image, video or audio parameter in
    ``modifications``; for a color it is the hex value. ``hex`` is only on
    colors. ``family``, ``weight`` and ``style`` (``"italic"``, or ``None`` for
    upright) are only on fonts, and ``family`` works with ``<key>.fontFamily``.
    """

    mimeType: Optional[str]
    size: Optional[int]
    createdAt: str
    meta: Optional[Dict[str, Any]]
    hex: str
    family: Optional[str]
    weight: Optional[int]
    style: Optional[str]


class BrandAssetPage(TypedDict):
    assets: List[BrandAsset]
    pagination: Pagination


class _BackgroundRemovalRequired(TypedDict):
    url: str
    method: Literal["local", "model"]
    model: str
    scaled: bool
    creditsCharged: int
    asset: BrandAsset


class BackgroundRemoval(_BackgroundRemovalRequired, total=False):
    """The cut-out, a transparent PNG in the brand library; ``url`` is ready for ``modifications``."""

    width: Optional[int]
    height: Optional[int]


class TranscriptWord(TypedDict):
    word: str
    start: float
    end: float


class _TranscriptionRequired(TypedDict):
    duration: float
    text: str
    cues: List[SubtitleCue]
    srt: str
    vtt: str
    creditsCharged: int


class Transcription(_TranscriptionRequired, total=False):
    """Subtitle cues (pass ``cues`` as ``modifications["subtitles"]``), SRT and WebVTT."""

    language: Optional[str]
    words: List[TranscriptWord]
    model: str
    mock: bool


# ---------------------------------------------------------------- workflows


class _WorkflowTriggerRequired(TypedDict):
    kind: Literal["manual", "schedule", "webhook", "new_rows"]


class WorkflowTrigger(_WorkflowTriggerRequired, total=False):
    frequency: Literal["hourly", "daily", "weekly", "monthly", "custom"]
    minute: int
    time: str
    dayOfWeek: int
    dayOfMonth: int
    cron: str
    timezone: str
    intervalMinutes: int


class _WorkflowActionRequired(TypedDict):
    kind: Literal["render"]
    templateId: str


class WorkflowAction(_WorkflowActionRequired, total=False):
    """The render: ``mapping`` is template parameter → value with ``{{Column}}`` placeholders."""

    mapping: Dict[str, str]
    format: Literal["png", "jpeg", "webp", "pdf", "mp4"]
    scale: int
    quality: int
    includePages: List[int]


class _WorkflowDefinitionRequired(TypedDict):
    version: Literal[1]
    trigger: WorkflowTrigger
    source: Dict[str, Any]
    action: WorkflowAction


class WorkflowDefinition(_WorkflowDefinitionRequired, total=False):
    """A workflow's steps (version 1).

    ``source``, ``transforms`` and ``deliver`` steps are dicts with a ``kind``;
    their fields are in the API reference ("WorkflowDefinition").
    """

    transforms: List[Dict[str, Any]]
    deliver: List[Dict[str, Any]]


class WorkflowSecret(TypedDict, total=False):
    """A stored secret, shown masked. Send it back to keep the value, or ``""`` to clear it."""

    set: Literal[True]
    tail: str


class WorkflowCreateInput(TypedDict, total=False):
    """``POST /workflows``: a ``definition``, an Explore ``starter``, or neither (a blank draft)."""

    name: str
    description: Optional[str]
    definition: WorkflowDefinition
    starter: str


class WorkflowUpdateInput(TypedDict, total=False):
    """``PATCH /workflows/{id}``. ``status: "active"`` needs a complete definition."""

    name: str
    description: Optional[str]
    definition: WorkflowDefinition
    status: Literal["draft", "active"]


class WorkflowRunRequest(TypedDict, total=False):
    payload: Any
    maxRows: int


class WorkflowRunError(TypedDict):
    code: str
    message: str


class _WorkflowRunRequired(TypedDict):
    id: str
    workflowId: str
    trigger: Literal["manual", "schedule", "webhook", "new_rows", "api", "mcp"]
    status: WorkflowRunStatus
    rowsTotal: int
    rowsSucceeded: int
    rowsFailed: int
    rowsSkipped: int
    credits: int
    warnings: List[str]
    createdAt: str


class WorkflowRun(_WorkflowRunRequired, total=False):
    """A run of a workflow. ``credits``: render credits its renders cost."""

    error: Optional[WorkflowRunError]
    startedAt: Optional[str]
    finishedAt: Optional[str]


class _WorkflowRowDeliveryRequired(TypedDict):
    stepId: str
    kind: str
    status: Literal["succeeded", "failed", "sandbox"]


class WorkflowRowDelivery(_WorkflowRowDeliveryRequired, total=False):
    message: str
    url: str


class _WorkflowRunRowRequired(TypedDict):
    index: int
    status: Literal["pending", "running", "succeeded", "partial", "failed", "skipped"]
    values: Dict[str, str]
    urls: List[str]
    credits: int
    deliveries: List[WorkflowRowDelivery]


class WorkflowRunRow(_WorkflowRunRowRequired, total=False):
    """One row of a run. ``urls`` are fresh links on every read that work for an hour."""

    rowNumber: Optional[int]
    modifications: Optional[Dict[str, str]]
    renderId: Optional[str]
    error: Optional[WorkflowRunError]


class WorkflowRunWithRows(WorkflowRun):
    """A run with each row's result (at most 1,000 rows)."""

    rows: List[WorkflowRunRow]


class WorkflowRunPage(TypedDict):
    runs: List[WorkflowRun]
    pagination: Pagination


class WorkflowRunEvent(WorkflowRun):
    """The ``data`` of ``workflow.run.*`` webhook events."""

    workflowName: str


class WorkflowProblem(TypedDict):
    stepId: str
    message: str


class WorkflowTriggerSummary(TypedDict):
    kind: str
    summary: str


class _WorkflowRequired(TypedDict):
    id: str
    name: str
    status: Literal["draft", "active"]
    definition: WorkflowDefinition
    steps: int
    problems: List[WorkflowProblem]
    trigger: WorkflowTriggerSummary
    createdAt: str
    updatedAt: str


class Workflow(_WorkflowRequired, total=False):
    """A workflow. ``problems`` lists what stops it from running (empty when ready).

    ``webhookUrl`` (webhook trigger only) starts runs for anyone who has it.
    """

    description: Optional[str]
    nextRunAt: Optional[str]
    lastRunAt: Optional[str]
    lastRun: Optional[WorkflowRun]
    webhookUrl: Optional[str]


# ---------------------------------------------------------------- webhooks


class WebhookSubscription(TypedDict):
    """``status``: ``suspended`` after 20 failed deliveries in a row; ``revoked``
    once its creator lost access (create a new one)."""

    id: str
    url: str
    events: List[WebhookEventType]
    status: Literal["active", "suspended", "revoked"]
    secretTail: str
    failureCount: int
    lastFiredAt: Optional[str]
    createdAt: str
    updatedAt: str


class WebhookSubscriptionPage(TypedDict):
    subscriptions: List[WebhookSubscription]
    pagination: Pagination


class WebhookSubscriptionWithSecret(TypedDict):
    """Create and rotate-secret answers. ``signingSecret`` is shown once: store it."""

    subscription: WebhookSubscription
    signingSecret: str


class WebhookEvent(TypedDict):
    """The body of every signed webhook delivery."""

    id: str
    type: WebhookEventType
    createdAt: str
    data: Union[Design, RenderJob, SocialPostEvent, WorkflowRunEvent]


class WebhookDelivery(TypedDict):
    id: str
    eventType: WebhookEventType
    createdAt: str


class WebhookTestResult(TypedDict):
    delivery: WebhookDelivery
    sample: WebhookEvent


__all__ = [
    "AiCredits",
    "AiPrice",
    "AiStatus",
    "ApiErrorBody",
    "ApiErrorCode",
    "AuthResult",
    "BackgroundRemoval",
    "BestTimeHour",
    "BestTimeWeekday",
    "BestTimes",
    "BlueskyPostOptions",
    "BrandAsset",
    "BrandAssetKind",
    "BrandAssetPage",
    "BrandValues",
    "BufferPostOptions",
    "CmykOptions",
    "CmykProfile",
    "CompressOptions",
    "CompressPreset",
    "DayRange",
    "Design",
    "DesignDetail",
    "DesignFolder",
    "DesignGenerateAccepted",
    "DesignGenerateCallback",
    "DesignGenerateJob",
    "DesignGenerateRequest",
    "DesignPage",
    "DesignSource",
    "FacebookPostOptions",
    "GeneratedDesign",
    "InstagramPostOptions",
    "LinkedInPostOptions",
    "ModificationValue",
    "Modifications",
    "Orientation",
    "OutputFormat",
    "Pagination",
    "ParameterType",
    "PdfOptions",
    "PinterestPostOptions",
    "PlatformSummary",
    "RenderAiOptions",
    "RenderFile",
    "RenderFileOptions",
    "RenderItem",
    "RenderJob",
    "RenderJobAccepted",
    "RenderJobCallback",
    "RenderJobPage",
    "RenderJobStatus",
    "RenderOptions",
    "RenderOutputFile",
    "RenderPage",
    "RenderRequest",
    "RenderResponse",
    "RenderResult",
    "RenderSource",
    "RenderTotals",
    "ResultFormat",
    "SignedUrl",
    "SignedUrlKeyRotation",
    "SignedUrlOptions",
    "SignedUrlRequest",
    "SignedUrlResponse",
    "SizedContent",
    "SocialAccount",
    "SocialAnalyticsDaily",
    "SocialAnalyticsDay",
    "SocialAnalyticsInsights",
    "SocialAnalyticsOverview",
    "SocialAnalyticsRange",
    "SocialIssue",
    "SocialMedia",
    "SocialMetricName",
    "SocialMetricValues",
    "SocialPlatform",
    "SocialPost",
    "SocialPostAccount",
    "SocialPostCreated",
    "SocialPostEvent",
    "SocialPostInput",
    "SocialPostMetrics",
    "SocialPostOptions",
    "SocialPostPage",
    "SocialPostRenderOptions",
    "SocialPostStatus",
    "SocialPostTarget",
    "SocialTargetError",
    "SocialTargetIssues",
    "SocialTargetStatus",
    "SubtitleCue",
    "SubtitleCueWord",
    "TableCellValue",
    "TableColumnInfo",
    "TableRow",
    "TemplateParameter",
    "TemplateSize",
    "ThreadsPostOptions",
    "TikTokPostOptions",
    "TranscriptWord",
    "Transcription",
    "TransitionOptions",
    "TransitionType",
    "WebhookDelivery",
    "WebhookEvent",
    "WebhookEventType",
    "WebhookSubscription",
    "WebhookSubscriptionPage",
    "WebhookSubscriptionWithSecret",
    "WebhookTestResult",
    "Weekday",
    "Workflow",
    "WorkflowAction",
    "WorkflowCreateInput",
    "WorkflowDefinition",
    "WorkflowProblem",
    "WorkflowRowDelivery",
    "WorkflowRun",
    "WorkflowRunError",
    "WorkflowRunEvent",
    "WorkflowRunPage",
    "WorkflowRunRequest",
    "WorkflowRunRow",
    "WorkflowRunStatus",
    "WorkflowRunWithRows",
    "WorkflowSecret",
    "WorkflowTrigger",
    "WorkflowTriggerSummary",
    "WorkflowUpdateInput",
    "XPostOptions",
    "YouTubePostOptions",
]
