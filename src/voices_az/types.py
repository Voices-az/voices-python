"""Typed objects returned by the client.

Every object keeps the decoded JSON it was built from in ``raw`` (excluded from
``repr``), so a field the API adds later is never out of reach. Field names follow the
API's own names. Money amounts are :class:`decimal.Decimal`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from enum import IntEnum
from typing import Any, Dict, Generic, List, Mapping, Optional, TypeVar

__all__ = [
    "JobStatus",
    "ProjectStatusCode",
    "Emotion",
    "EmotionStrength",
    "VoiceTier",
    "Gender",
    "Language",
    "LanguageOption",
    "Price",
    "Balance",
    "Transaction",
    "Page",
    "Voice",
    "Billing",
    "DegressiveRule",
    "Service",
    "ProjectStatus",
    "Project",
    "TTSBlock",
    "SynthesisBlock",
    "Synthesis",
    "ExportedFile",
    "STTUpload",
    "Recognition",
    "Segment",
    "Transcript",
    "DubbingDraft",
    "DubbingRun",
    "DubbingStatus",
    "DubbingExport",
    "DubbingFormats",
    "SubtitleStatus",
    "SubtitleOptions",
    "SubtitleWord",
    "SubtitleLine",
    "SubtitleJob",
    "SubtitleError",
    "SubtitlePreview",
    "SubtitleFiles",
    "SubtitleVideo",
    "MeetingState",
    "MeetingOptions",
    "MeetingSpeaker",
    "MeetingProgress",
    "MeetingQuote",
    "MeetingTopic",
    "MeetingItem",
    "MeetingTask",
    "Minutes",
    "Meeting",
]

T = TypeVar("T")


class JobStatus:
    """Status strings of a queued run (``get-response``)."""

    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class ProjectStatusCode(IntEnum):
    """``status.id`` of a project."""

    DRAFT = 1
    IN_PROGRESS = 2
    COMPLETED = 3
    ORDERED = 4
    REJECTED = 5
    WAITING_FOR_ORDERING = 6


class Emotion:
    """Emotion codes a text-to-speech block can be read with.

    A voice lists the ones it supports in :attr:`Voice.emotions`; the API may add codes
    later, so treat this list as the known ones, not a closed set.
    """

    SAD = "sad"
    HAPPY = "happy"
    ANGRY = "angry"
    WHISPER = "whisper"


class EmotionStrength(IntEnum):
    """``emotion_strength`` of a text-to-speech block."""

    WEAK = 1
    MEDIUM = 2
    STRONG = 3


class VoiceTier:
    """``tier`` of a voice. The own ``price`` of a premium voice is added to the
    text-to-speech rate."""

    STANDARD = "standard"
    PREMIUM = "premium"


def _dec(value: Any) -> Optional[Decimal]:
    if value is None or value == "":
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None


def _int(value: Any) -> Optional[int]:
    if value is None or value == "" or isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _float(value: Any) -> Optional[float]:
    if value is None or value == "" or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _map(value: Any) -> Dict[str, Any]:
    return dict(value) if isinstance(value, Mapping) else {}


def _list(value: Any) -> List[Any]:
    if isinstance(value, list):
        return value
    if isinstance(value, Mapping):
        return list(value.values())
    return []


@dataclass
class Gender:
    id: Optional[int]
    title: Optional[str]
    raw: Dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, data: Any) -> Optional[Gender]:
        if not isinstance(data, Mapping):
            return None
        return cls(id=_int(data.get("id")), title=data.get("title"), raw=dict(data))


@dataclass
class Language:
    """A language from ``GET /languages``. ``id`` is what ``language_id`` expects.

    ``beta`` is filled only in ``client.languages.list(service="speech-to-text")``.
    """

    id: int
    code: Optional[str]
    title: Optional[str]
    beta: Optional[bool] = None
    raw: Dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Language:
        return cls(id=int(data.get("id") or 0), code=data.get("code"), title=data.get("title"),
                   beta=data.get("beta"), raw=dict(data))

    @classmethod
    def maybe(cls, data: Any) -> Optional[Language]:
        return cls.from_dict(data) if isinstance(data, Mapping) else None


@dataclass
class LanguageOption:
    """A language offered by a service that takes languages by ``code``."""

    code: str
    title: Optional[str]
    beta: Optional[bool] = None
    raw: Dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> LanguageOption:
        return cls(code=str(data.get("code") or ""), title=data.get("title"),
                   beta=data.get("beta"), raw=dict(data))


@dataclass
class Price:
    amount: Decimal
    currency: str
    raw: Dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def maybe(cls, data: Any) -> Optional[Price]:
        if not isinstance(data, Mapping):
            return None
        amount = _dec(data.get("amount"))
        if amount is None:
            return None
        return cls(amount=amount, currency=str(data.get("currency") or "AZN"), raw=dict(data))


@dataclass
class Balance:
    amount: Decimal
    currency: str
    raw: Dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Balance:
        inner = data.get("balance", data)
        inner = inner if isinstance(inner, Mapping) else {"amount": inner}
        return cls(amount=_dec(inner.get("amount")) or Decimal("0"),
                   currency=str(inner.get("currency") or "AZN"), raw=dict(data))


@dataclass
class Transaction:
    id: Optional[int]
    amount: Optional[Decimal]
    currency: Optional[str]
    balance_snapshot: Optional[Decimal]
    description: Optional[str]
    operation_type: Optional[str]
    balance_type: Optional[str]
    status: Optional[str]
    created_at: Optional[str]
    raw: Dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Transaction:
        return cls(
            id=_int(data.get("id")),
            amount=_dec(data.get("amount")),
            currency=data.get("currency"),
            balance_snapshot=_dec(data.get("balance_snapshot")),
            description=data.get("description"),
            operation_type=data.get("operation_type"),
            balance_type=data.get("balance_type"),
            status=data.get("status"),
            created_at=data.get("created_at"),
            raw=dict(data),
        )


@dataclass
class Page(Generic[T]):
    """One page of a paginated list."""

    items: List[T]
    current_page: Optional[int] = None
    last_page: Optional[int] = None
    per_page: Optional[int] = None
    total: Optional[int] = None
    raw: Dict[str, Any] = field(default_factory=dict, repr=False)

    def __iter__(self):  # type: ignore[no-untyped-def]
        return iter(self.items)

    def __len__(self) -> int:
        return len(self.items)

    @property
    def has_more(self) -> bool:
        if self.current_page is None or self.last_page is None:
            return False
        return self.current_page < self.last_page


def _emotions(value: Any) -> List[str]:
    return [x for x in _list(value) if isinstance(x, str) and x]


@dataclass
class Voice:
    """A voice from ``GET /get-voices`` or ``GET /services/dubbing/get-voices``.

    ``emotions`` lists the :class:`Emotion` codes a text-to-speech block read by this voice
    may use; it is empty when the voice has none (and on servers that do not report it).

    ``tier`` is ``"standard"`` or ``"premium"`` (:class:`VoiceTier`). ``price`` is the
    voice's own per-minute price, added to the text-to-speech rate. A premium voice can be
    unavailable for a while: ``available`` is then ``False`` and ``available_at``, when
    known, tells when it is expected back. ``character`` marks a voice that plays a part
    instead of reading like an announcer.
    """

    id: int
    full_name: Optional[str]
    gender: Optional[Gender]
    languages: List[Language]
    age: Optional[int] = None
    is_public: Optional[bool] = None
    is_rent: Optional[bool] = None
    price: Any = None
    created_at: Optional[str] = None
    image: Optional[str] = None
    source: Optional[str] = None
    favorite: Optional[bool] = None
    emotions: List[str] = field(default_factory=list)
    tier: Optional[str] = None
    character: Optional[bool] = None
    available: Optional[bool] = None
    available_at: Optional[str] = None
    raw: Dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Voice:
        return cls(
            id=int(data.get("id") or 0),
            full_name=data.get("full_name"),
            gender=Gender.from_dict(data.get("gender")),
            languages=[Language.from_dict(x) for x in _list(data.get("languages"))
                       if isinstance(x, Mapping)],
            age=_int(data.get("age")),
            is_public=data.get("is_public"),
            is_rent=data.get("is_rent"),
            price=data.get("price"),
            created_at=data.get("created_at"),
            image=data.get("image"),
            source=data.get("source"),
            favorite=data.get("favorite"),
            emotions=_emotions(data.get("emotions")),
            tier=data.get("tier"),
            character=data.get("character"),
            available=data.get("available"),
            available_at=data.get("available_at"),
            raw=dict(data),
        )


@dataclass
class Billing:
    """How the minutes of a service are counted.

    With ``per_second`` the per-minute rate is charged by the second and every paid action
    costs at least ``min_charge``; without it every started minute counts as a whole one.
    ``regen_min_charge`` (dubbing) is the minimum of a paid ``regenerate_chunk()``.
    """

    per_second: bool
    min_charge: Optional[Decimal] = None
    regen_min_charge: Optional[Decimal] = None
    raw: Dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def maybe(cls, data: Any) -> Optional[Billing]:
        if not isinstance(data, Mapping):
            return None
        return cls(per_second=bool(data.get("per_second")),
                   min_charge=_dec(data.get("min_charge")),
                   regen_min_charge=_dec(data.get("regen_min_charge")), raw=dict(data))


@dataclass
class DegressiveRule:
    """The first ``full_rate_minutes`` minutes of speech of a dubbing project cost the full
    rate, every further minute ``rest_rate_factor`` x the rate."""

    full_rate_minutes: Optional[float]
    rest_rate_factor: Optional[Decimal]
    raw: Dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def maybe(cls, data: Any) -> Optional[DegressiveRule]:
        if not isinstance(data, Mapping):
            return None
        return cls(full_rate_minutes=_float(data.get("full_rate_minutes")),
                   rest_rate_factor=_dec(data.get("rest_rate_factor")), raw=dict(data))


@dataclass
class Service:
    """A service and its current tariff, from ``GET /services`` or ``GET /service/{slug}``.

    ``price.amount`` is per minute of produced audio or video; ``customer_price`` is the
    rate this account pays (``GET /service/{slug}`` only). ``prices`` holds the rates
    charged beside the tariff (for dubbing: ``auto_emotion_per_min``; ``None`` there means
    the feature is not on offer). ``billing`` tells how minutes are counted and
    ``degressive`` (dubbing) is the rule that makes the further minutes of a project
    cheaper; ``None`` when there is no such rule.
    """

    id: Optional[int]
    slug: str
    title: Optional[str]
    price: Optional[Price]
    prices: Dict[str, Optional[Price]] = field(default_factory=dict)
    description: Optional[str] = None
    instruction: Optional[str] = None
    icon: Optional[str] = None
    color: Optional[str] = None
    created_at: Optional[str] = None
    limits: Optional[Dict[str, Any]] = None
    customer_price: Optional[Price] = None
    billing: Optional[Billing] = None
    degressive: Optional[DegressiveRule] = None
    raw: Dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Service:
        prices = _map(data.get("prices"))
        degressive = prices.pop("degressive", None)  # a rule, not a price
        return cls(
            id=_int(data.get("id")),
            slug=str(data.get("slug") or ""),
            title=data.get("title"),
            price=Price.maybe(data.get("price")),
            prices={k: Price.maybe(v) for k, v in prices.items()},
            description=data.get("description"),
            instruction=data.get("instruction"),
            icon=data.get("icon"),
            color=data.get("color"),
            created_at=data.get("created_at"),
            limits=data.get("limits") if isinstance(data.get("limits"), Mapping) else None,
            customer_price=Price.maybe(data.get("customer_price")),
            billing=Billing.maybe(data.get("billing")),
            degressive=DegressiveRule.maybe(degressive),
            raw=dict(data),
        )


@dataclass
class ProjectStatus:
    id: Optional[int]
    title: Optional[str]

    @classmethod
    def from_any(cls, data: Any) -> ProjectStatus:
        if isinstance(data, Mapping):
            return cls(id=_int(data.get("id")), title=data.get("title"))
        return cls(id=_int(data), title=None)

    @property
    def code(self) -> Optional[ProjectStatusCode]:
        try:
            return ProjectStatusCode(self.id) if self.id is not None else None
        except ValueError:
            return None


@dataclass
class Project:
    """A project of any service.

    ``body`` is the service-specific payload as a plain dict (for dubbing: ``speakers``,
    ``chunks``, ``audio_url``, ``export_status``, ...). On an expired project
    (``is_expired``) every url in it is ``None``.

    ``request_id`` (the latest run) and ``words_count`` (speech-to-text) are filled when
    the project was read with ``get_project``.
    """

    id: int
    title: Optional[str]
    status: ProjectStatus
    is_favorite: Optional[bool] = None
    is_expired: bool = False
    expired_at: Optional[str] = None
    is_paid: Optional[bool] = None
    language: Optional[Language] = None
    duration: Optional[float] = None
    price: Optional[Price] = None
    body: Dict[str, Any] = field(default_factory=dict, repr=False)
    request_id: Optional[str] = None
    words_count: Optional[int] = None
    raw: Dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any], *, request_id: Optional[str] = None,
                  words_count: Any = None) -> Project:
        if words_count is None:
            words_count = data.get("words_count")
        return cls(
            id=int(data.get("id") or 0),
            title=data.get("title"),
            status=ProjectStatus.from_any(data.get("status")),
            is_favorite=data.get("is_favorite"),
            is_expired=bool(data.get("is_expired") or False),
            expired_at=data.get("expired_at"),
            is_paid=data.get("is_paid"),
            language=Language.maybe(data.get("language")),
            duration=_float(data.get("duration")),
            price=Price.maybe(data.get("price")),
            body=_map(data.get("body")),
            request_id=request_id,
            words_count=_int(words_count),
            raw=dict(data),
        )

    @property
    def status_code(self) -> Optional[ProjectStatusCode]:
        return self.status.code


@dataclass
class TTSBlock:
    """A text block of a multi-block text-to-speech project (``add-block``).

    ``emotion`` is the block's :class:`Emotion` code and ``emotion_strength`` its
    :class:`EmotionStrength` (``1``-``3``); both are ``None`` when the block is read
    without an emotion. ``voice["emotions"]`` lists what the block's voice supports.
    """

    id: str
    project_id: int
    text: Optional[str]
    sort_order: Optional[int] = None
    speed: Optional[float] = None
    language: Optional[Language] = None
    voice: Optional[Dict[str, Any]] = None
    emotion: Optional[str] = None
    emotion_strength: Optional[int] = None
    raw: Dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> TTSBlock:
        return cls(
            id=str(data.get("id") or ""),
            project_id=int(data.get("project_id") or 0),
            text=data.get("text"),
            sort_order=_int(data.get("sort_order")),
            speed=_float(data.get("speed")),
            language=Language.maybe(data.get("language")),
            voice=dict(data["voice"]) if isinstance(data.get("voice"), Mapping) else None,
            emotion=data.get("emotion") or None,
            emotion_strength=_int(data.get("emotion_strength")),
            raw=dict(data),
        )


@dataclass
class SynthesisBlock:
    """Timing of one block inside a finished synthesis (seconds)."""

    block_id: str
    start: Optional[float]
    end: Optional[float]
    duration: Optional[float]
    preview_url: Optional[str] = None
    raw: Dict[str, Any] = field(default_factory=dict, repr=False)


@dataclass
class Synthesis:
    """State of a text-to-speech run.

    ``preview_url`` is set once ``status`` is ``COMPLETED``. It is the listening copy: the
    first 60 seconds of the audio, ``preview_seconds`` long. ``duration`` is the length of
    the full audio. The downloadable file is obtained with ``client.tts.export()`` /
    ``client.tts.download()``, which charge the balance.

    A run started with ``synthesize(export=True)`` is exported as soon as it completes:
    ``file`` is then the downloadable MP3, ``free`` tells whether the account's one-time
    free download paid for it, and ``outdated`` whether the project was edited after this
    audio was made. A refused export leaves ``file`` ``None`` and puts the reason in
    ``export_error``. All four stay ``None`` for a run started without the flag.
    """

    request_id: str
    status: str
    project_id: Optional[int] = None
    percentage: Optional[int] = None
    preview_url: Optional[str] = None
    duration: Optional[float] = None
    blocks: List[SynthesisBlock] = field(default_factory=list)
    file: Optional[str] = None
    free: Optional[bool] = None
    outdated: Optional[bool] = None
    export_error: Optional[str] = None
    preview_seconds: Optional[float] = None
    raw: Dict[str, Any] = field(default_factory=dict, repr=False)

    @property
    def is_completed(self) -> bool:
        return self.status == JobStatus.COMPLETED

    @property
    def is_failed(self) -> bool:
        return self.status == JobStatus.FAILED

    @classmethod
    def from_response(cls, request_id: str, data: Mapping[str, Any],
                      project_id: Optional[int] = None) -> Synthesis:
        blocks: List[SynthesisBlock] = []
        raw_blocks = data.get("blocks")
        if isinstance(raw_blocks, Mapping):
            # The API keys finished blocks by their id.
            items = [(str(k), v) for k, v in raw_blocks.items()]
        else:
            items = [(str(b.get("block_id") or b.get("id") or ""), b)
                     for b in _list(raw_blocks) if isinstance(b, Mapping)]
        for block_id, b in items:
            if not isinstance(b, Mapping):
                continue
            blocks.append(SynthesisBlock(
                block_id=block_id,
                start=_float(b.get("start")),
                end=_float(b.get("end")),
                duration=_float(b.get("duration")),
                preview_url=b.get("preview_url"),
                raw=dict(b),
            ))
        return cls(
            request_id=request_id,
            status=str(data.get("status") or JobStatus.IN_PROGRESS),
            project_id=project_id if project_id is not None else _int(data.get("project_id")),
            percentage=_int(data.get("percentage")),
            preview_url=data.get("preview_url"),
            duration=_float(data.get("duration")),
            blocks=blocks,
            file=data.get("file"),
            free=data.get("free"),
            outdated=data.get("outdated"),
            export_error=data.get("export_error"),
            preview_seconds=_float(data.get("preview_seconds")),
            raw=dict(data),
        )


@dataclass
class ExportedFile:
    """A file handed out by an ``export`` call.

    ``free`` is ``True`` when a text-to-speech export used the account's one-time free
    download instead of charging the balance.
    """

    title: Optional[str]
    file: Optional[str]
    free: Optional[bool] = None
    raw: Dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> ExportedFile:
        return cls(title=data.get("title"), file=data.get("file"), free=data.get("free"),
                   raw=dict(data))


@dataclass
class STTUpload:
    """Result of ``client.stt.upload()``: the source is stored and quoted, not yet run."""

    project_id: int
    duration: Optional[float]
    preview_url: Optional[str]
    price: Optional[Price]
    raw: Dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> STTUpload:
        return cls(project_id=int(data.get("project_id") or 0),
                   duration=_float(data.get("duration")), preview_url=data.get("preview_url"),
                   price=Price.maybe(data.get("price")), raw=dict(data))


@dataclass
class Recognition:
    """A queued speech-to-text run (``recognize`` with ``wait=False``)."""

    project_id: int
    request_id: Optional[str]
    duration: Optional[float]
    price: Optional[Price]
    raw: Dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Recognition:
        return cls(project_id=int(data.get("project_id") or 0), request_id=data.get("request_id"),
                   duration=_float(data.get("duration")), price=Price.maybe(data.get("price")),
                   raw=dict(data))


@dataclass
class Segment:
    """One recognised block of a transcript. Times are in seconds.

    ``needs_check`` (Kazakh and Georgian) means that speech was heard there but part of the
    text may be missing; it goes away when the block's text is updated.
    """

    id: Any
    text: str
    start: Optional[float]
    end: Optional[float]
    duration: Optional[float] = None
    original_text: Optional[str] = None
    speaker: Optional[str] = None
    gender: Optional[Gender] = None
    needs_check: bool = False
    raw: Dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Segment:
        speaker = data.get("speaker")
        return cls(
            id=data.get("id"),
            text=str(data.get("text") or ""),
            start=_float(data.get("start")),
            end=_float(data.get("end")),
            duration=_float(data.get("duration")),
            original_text=data.get("original_text"),
            speaker=str(speaker) if speaker is not None else None,
            gender=Gender.from_dict(data.get("gender")),
            needs_check=bool(data.get("needs_check")),
            raw=dict(data),
        )


@dataclass
class Transcript:
    """A speech-to-text result.

    ``no_speech`` is true when no speech was found: the text is empty and nothing was
    charged. ``unpaid`` is true when the balance no longer covered the text once it was
    ready: nothing was charged, the project is rejected and has no text.
    """

    project_id: int
    status: ProjectStatus
    segments: List[Segment]
    percentage: Optional[int] = None
    duration: Optional[float] = None
    language: Optional[Language] = None
    words_count: Optional[int] = None
    price: Optional[Price] = None
    project: Optional[Project] = field(default=None, repr=False)
    no_speech: bool = False
    unpaid: bool = False

    @property
    def text(self) -> str:
        """The whole transcript, one segment per line."""
        return "\n".join(s.text.strip() for s in self.segments if s.text and s.text.strip())

    @property
    def is_completed(self) -> bool:
        return self.status.id in (ProjectStatusCode.COMPLETED, ProjectStatusCode.ORDERED)

    @property
    def is_failed(self) -> bool:
        return self.status.id == ProjectStatusCode.REJECTED

    @classmethod
    def from_project(cls, project: Project) -> Transcript:
        return cls(
            project_id=project.id,
            status=project.status,
            segments=[Segment.from_dict(b) for b in _list(project.body.get("blocks"))
                      if isinstance(b, Mapping)],
            percentage=_int(project.body.get("percentage")),
            duration=project.duration,
            language=project.language,
            words_count=project.words_count,
            price=project.price,
            project=project,
            no_speech=bool(project.body.get("no_speech")),
            unpaid=bool(project.body.get("unpaid")),
        )


@dataclass
class DubbingDraft:
    """A new dubbing project (``client.dubbing.create()``). Nothing has been charged."""

    project_id: int
    price: Optional[Price]
    project: Optional[Project]
    raw: Dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> DubbingDraft:
        project = data.get("project")
        return cls(project_id=int(data.get("project_id") or 0),
                   price=Price.maybe(data.get("price")),
                   project=Project.from_dict(project) if isinstance(project, Mapping) else None,
                   raw=dict(data))


@dataclass
class DubbingRun:
    """A queued dubbing run (preview, full dub, render or one re-recorded line).

    ``price`` is what this run costs (``None`` when it is free); the counters tell how
    many free previews/renders the project has used.
    """

    request_id: str
    price: Optional[Price] = None
    previews_used: Optional[int] = None
    free_previews: Optional[int] = None
    renders_used: Optional[int] = None
    free_renders: Optional[int] = None
    chunk: Optional[Dict[str, Any]] = None
    raw: Dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> DubbingRun:
        return cls(
            request_id=str(data.get("request_id") or ""),
            price=Price.maybe(data.get("price")),
            previews_used=_int(data.get("previews_used")),
            free_previews=_int(data.get("free_previews")),
            renders_used=_int(data.get("renders_used")),
            free_renders=_int(data.get("free_renders")),
            chunk=dict(data["chunk"]) if isinstance(data.get("chunk"), Mapping) else None,
            raw=dict(data),
        )


@dataclass
class DubbingStatus:
    """State of a dubbing run (``GET /services/dubbing/get-response/{requestId}``).

    ``audio_url`` is the watermarked listening copy of the soundtrack. Use
    ``client.dubbing.download()`` for the clean files.

    ``error_code`` says why a ``FAILED`` run failed: ``no_audio_stream``, ``no_speech``,
    ``same_language`` (the source is already in the target language),
    ``source_language_unclear`` (send ``source_language``) or ``processing_failed``.
    ``message`` is a sentence for the user when the reason is in the source itself.
    """

    request_id: str
    status: str
    stage: Optional[str] = None
    percentage: Optional[int] = None
    audio_url: Optional[str] = None
    video_url: Optional[str] = None
    preview_audio_url: Optional[str] = None
    duration_ms: Optional[int] = None
    source_lang: Optional[str] = None
    speakers: Optional[List[Dict[str, Any]]] = None
    error_code: Optional[str] = None
    message: Optional[str] = None
    raw: Dict[str, Any] = field(default_factory=dict, repr=False)

    @property
    def is_completed(self) -> bool:
        return self.status == JobStatus.COMPLETED

    @property
    def is_failed(self) -> bool:
        return self.status == JobStatus.FAILED

    @classmethod
    def from_response(cls, request_id: str, data: Mapping[str, Any]) -> DubbingStatus:
        speakers = data.get("speakers")
        return cls(
            request_id=request_id,
            status=str(data.get("status") or JobStatus.IN_PROGRESS),
            stage=data.get("stage"),
            percentage=_int(data.get("percentage")),
            audio_url=data.get("audio_url"),
            video_url=data.get("video_url"),
            preview_audio_url=data.get("preview_audio_url"),
            duration_ms=_int(data.get("duration_ms")),
            source_lang=data.get("source_lang"),
            speakers=list(speakers) if isinstance(speakers, list) else None,
            error_code=data.get("error_code"),
            message=data.get("message"),
            raw=dict(data),
        )


@dataclass
class DubbingExport:
    """Result of ``POST /services/dubbing/export/{projectId}``.

    When ``pending`` is ``True`` the mp4 is still being assembled (HTTP ``202``):
    ``request_id`` identifies the assembly and ``file``/``audio`` are ``None``. Otherwise
    ``file`` is the clean mp4 and ``audio`` the clean soundtrack - or, when
    ``audio_only`` is ``True`` (a project made from an audio file), both are the dubbed
    mp3. Use the urls exactly as given (they carry a ``?v=`` cache-buster).
    """

    pending: bool
    title: Optional[str] = None
    file: Optional[str] = None
    audio: Optional[str] = None
    request_id: Optional[str] = None
    audio_only: bool = False
    raw: Dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any], status_code: int = 200) -> DubbingExport:
        pending = bool(data.get("pending")) or status_code == 202
        return cls(pending=pending, title=data.get("title"), file=data.get("file"),
                   audio=data.get("audio"), request_id=data.get("request_id"),
                   audio_only=bool(data.get("audio_only")), raw=dict(data))


@dataclass
class DubbingFormats:
    """Accepted source formats and background modes for dubbing."""

    formats: List[str]
    background_modes: Dict[str, str]
    raw: Dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> DubbingFormats:
        return cls(formats=[str(x) for x in _list(data.get("formats"))],
                   background_modes={str(k): str(v)
                                     for k, v in _map(data.get("background_modes")).items()},
                   raw=dict(data))


# --------------------------------------------------------------------------- video subtitles


def _maps(value: Any) -> List[Mapping[str, Any]]:
    return [x for x in _list(value) if isinstance(x, Mapping)]


class SubtitleStatus:
    """``status`` of a video with subtitles."""

    RECOGNISING = "recognising"
    READY = "ready"
    FAILED = "failed"
    EXPIRED = "expired"


@dataclass
class SubtitleOptions:
    """What the video subtitles offer (``client.video_subtitles.options()``).

    ``per_minute`` and ``minimum`` price the first render of a video, ``included_renders``
    more renders after changes come with it, and each further one costs ``extra_render``.
    ``look`` has everything a ``style`` may hold and its ``defaults``. ``videos_left`` is
    how many videos can still be sent today without paying for one; ``keep_days`` how long
    files are kept (``unpaid``, ``paid``).
    """

    enabled: bool
    languages: List[LanguageOption]
    look: Dict[str, Any] = field(default_factory=dict, repr=False)
    per_minute: Optional[Price] = None
    minimum: Optional[Price] = None
    extra_render: Optional[Price] = None
    included_renders: Optional[int] = None
    limits: Dict[str, Any] = field(default_factory=dict)
    videos_per_day: Optional[int] = None
    videos_left: Optional[int] = None
    keep_days: Dict[str, Any] = field(default_factory=dict)
    email_verified: Optional[bool] = None
    raw: Dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> SubtitleOptions:
        price, videos = _map(data.get("price")), _map(data.get("videos"))
        return cls(
            enabled=bool(data.get("enabled")),
            languages=[LanguageOption.from_dict(x) for x in _maps(data.get("languages"))],
            look=_map(data.get("look")),
            per_minute=Price.maybe(price.get("per_minute")),
            minimum=Price.maybe(price.get("minimum")),
            extra_render=Price.maybe(price.get("extra_render")),
            included_renders=_int(price.get("included_renders")),
            limits=_map(data.get("limits")),
            videos_per_day=_int(videos.get("per_day")),
            videos_left=_int(videos.get("left")),
            keep_days=_map(data.get("keep_days")),
            email_verified=data.get("email_verified"),
            raw=dict(data),
        )


@dataclass
class SubtitleWord:
    """When a word of a line is spoken (milliseconds from the start of the video)."""

    start_ms: int
    end_ms: int
    text: str

    def to_dict(self) -> Dict[str, Any]:
        return {"start_ms": self.start_ms, "end_ms": self.end_ms, "text": self.text}


@dataclass
class SubtitleLine:
    """One line of subtitles. Times are in milliseconds from the start of the video.

    ``words`` light up the words as they are spoken; with ``None`` the time of the line is
    divided by the length of the words. A line without ``id`` is a new one.
    """

    start_ms: int
    end_ms: int
    text: str
    id: Optional[str] = None
    words: Optional[List[SubtitleWord]] = None
    raw: Dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> SubtitleLine:
        words = data.get("words")
        return cls(
            start_ms=_int(data.get("start_ms")) or 0,
            end_ms=_int(data.get("end_ms")) or 0,
            text=str(data.get("text") or ""),
            id=data.get("id"),
            words=[SubtitleWord(_int(w.get("start_ms")) or 0, _int(w.get("end_ms")) or 0,
                                str(w.get("text") or "")) for w in _maps(words)]
            if words is not None else None,
            raw=dict(data),
        )

    def to_dict(self) -> Dict[str, Any]:
        """The line as ``client.video_subtitles.update()`` sends it."""
        line: Dict[str, Any] = {
            "start_ms": self.start_ms, "end_ms": self.end_ms, "text": self.text,
            "words": [w.to_dict() for w in self.words] if self.words is not None else None,
        }
        if self.id is not None:
            line["id"] = self.id
        return line


@dataclass
class SubtitleJob:
    """What is being made now: ``kind`` is ``recognise``, ``preview`` or ``full``."""

    kind: str
    percentage: Optional[int] = None


@dataclass
class SubtitleError:
    """Why the last job failed.

    ``code`` is ``too_long``, ``too_large``, ``unsupported_format``, ``no_video``,
    ``link_unavailable``, ``failed``, or ``technical``: the video is paid for and could not
    be made yet, and ``render()`` starts it again for nothing.
    """

    code: str
    message: Optional[str] = None


@dataclass
class SubtitlePreview:
    """The free preview. ``current`` is false when the lines or the look changed since."""

    url: Optional[str]
    current: bool


@dataclass
class SubtitleFiles:
    """The finished video and its subtitles as files. ``current`` is false when the lines
    or the look changed since."""

    video_url: Optional[str]
    srt_url: Optional[str]
    vtt_url: Optional[str]
    current: bool


@dataclass
class SubtitleVideo:
    """A video with its subtitles.

    ``status`` is one of :class:`SubtitleStatus`; ``job`` is ``None`` when nothing is being
    made, and ``error`` belongs to the last job. ``price`` is what ``render()`` takes now.
    ``files`` is ``None`` until the video is paid for and made. ``lines`` is ``None`` in the
    answers that come without them (``list_videos()``, ``update()``, ``get(brief=True)``).
    ``list_videos()`` fills only the main fields.
    """

    id: int
    title: Optional[str]
    status: Optional[str]
    language: Optional[str] = None
    beta: Optional[bool] = None
    job: Optional[SubtitleJob] = None
    error: Optional[SubtitleError] = None
    source_url: Optional[str] = None
    duration_ms: Optional[int] = None
    width: Optional[int] = None
    height: Optional[int] = None
    vertical: Optional[bool] = None
    revision: Optional[int] = None
    limits: Optional[Dict[str, Any]] = None
    style: Dict[str, Any] = field(default_factory=dict)
    preview: Optional[SubtitlePreview] = None
    paid: bool = False
    has_files: bool = False
    files: Optional[SubtitleFiles] = None
    price: Optional[Price] = None
    renders_left: Optional[int] = None
    files_until: Optional[str] = None
    created_at: Optional[str] = None
    lines: Optional[List[SubtitleLine]] = field(default=None, repr=False)
    raw: Dict[str, Any] = field(default_factory=dict, repr=False)

    @property
    def text(self) -> str:
        """The text of all lines, one per line."""
        return "\n".join(x.text for x in self.lines or [] if x.text)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> SubtitleVideo:
        job, error = data.get("job"), data.get("error")
        preview, files, lines = data.get("preview"), data.get("files"), data.get("lines")
        return cls(
            id=int(data.get("id") or 0),
            title=data.get("title"),
            status=data.get("status"),
            language=data.get("language"),
            beta=data.get("beta"),
            job=SubtitleJob(kind=str(job.get("kind") or ""),
                            percentage=_int(job.get("percentage")))
            if isinstance(job, Mapping) else None,
            error=SubtitleError(code=str(error.get("code") or ""), message=error.get("message"))
            if isinstance(error, Mapping) else None,
            source_url=data.get("source_url"),
            duration_ms=_int(data.get("duration_ms")),
            width=_int(data.get("width")),
            height=_int(data.get("height")),
            vertical=data.get("vertical"),
            revision=_int(data.get("revision")),
            limits=_map(data.get("limits")) if data.get("limits") is not None else None,
            style=_map(data.get("style")),
            preview=SubtitlePreview(url=preview.get("url"),
                                    current=bool(preview.get("current")))
            if isinstance(preview, Mapping) else None,
            paid=bool(data.get("paid")),
            has_files=bool(data.get("has_files")),
            files=SubtitleFiles(video_url=files.get("video_url"), srt_url=files.get("srt_url"),
                                vtt_url=files.get("vtt_url"),
                                current=bool(files.get("current")))
            if isinstance(files, Mapping) else None,
            price=Price.maybe(data.get("price")),
            renders_left=_int(data.get("renders_left")),
            files_until=data.get("files_until"),
            created_at=data.get("created_at"),
            lines=[SubtitleLine.from_dict(x) for x in _maps(lines)]
            if lines is not None else None,
            raw=dict(data),
        )


# --------------------------------------------------------------------------- meeting minutes


class MeetingState:
    """``state`` of the minutes of a recording."""

    NONE = "none"
    PROCESSING = "processing"
    READY = "ready"
    FAILED = "failed"
    UNPAID = "unpaid"


@dataclass
class MeetingOptions:
    """What the meeting minutes offer (``client.meeting_minutes.options()``).

    ``languages`` are those the minutes can be written in besides the language of the
    recording. ``per_minute`` is the price of a minute of the recording, ``minimum`` the
    smallest charge; ``free_repeats`` more runs for the same recording are free.
    """

    languages: List[LanguageOption]
    per_minute: Optional[Price] = None
    minimum: Optional[Price] = None
    free_repeats: Optional[int] = None
    formats: List[str] = field(default_factory=list)
    email_verified: Optional[bool] = None
    raw: Dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> MeetingOptions:
        price = _map(data.get("price"))
        return cls(
            languages=[LanguageOption.from_dict(x) for x in _maps(data.get("languages"))],
            per_minute=Price.maybe(price.get("per_minute")),
            minimum=Price.maybe(price.get("minimum")),
            free_repeats=_int(data.get("free_repeats")),
            formats=[str(x) for x in _list(data.get("formats"))],
            email_verified=data.get("email_verified"),
            raw=dict(data),
        )


@dataclass
class MeetingSpeaker:
    """A speaker of the recording. ``sample`` (their words) and ``time`` (seconds) help to
    recognise them; both are ``None`` in ``Minutes.speakers``."""

    id: int
    name: Optional[str] = None
    sample: Optional[str] = None
    time: Optional[float] = None

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> MeetingSpeaker:
        return cls(id=_int(data.get("id")) or 0, name=data.get("name"),
                   sample=data.get("sample"), time=_float(data.get("time")))


@dataclass
class MeetingProgress:
    """Seconds passed since the start, and how many it usually takes."""

    elapsed: Optional[int]
    expected: Optional[int]


@dataclass
class MeetingQuote:
    """What the next start costs. ``repeat`` is true for a free repeat."""

    price: Optional[Price]
    repeat: bool = False
    repeats_left: Optional[int] = None


@dataclass
class MeetingTopic:
    """A topic of the meeting. ``time`` is in seconds from the start of the recording,
    ``None`` for an item of your own; it is not sent back."""

    title: str
    points: List[str] = field(default_factory=list)
    id: Optional[str] = None
    time: Optional[float] = None

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> MeetingTopic:
        return cls(title=str(data.get("title") or ""),
                   points=[str(x) for x in _list(data.get("points"))],
                   id=data.get("id"), time=_float(data.get("time")))

    def to_dict(self) -> Dict[str, Any]:
        item: Dict[str, Any] = {"title": self.title, "points": list(self.points)}
        return {"id": self.id, **item} if self.id is not None else item


@dataclass
class MeetingItem:
    """A decision or an open question. ``time`` as in :class:`MeetingTopic`."""

    text: str
    id: Optional[str] = None
    time: Optional[float] = None

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> MeetingItem:
        return cls(text=str(data.get("text") or ""), id=data.get("id"),
                   time=_float(data.get("time")))

    def to_dict(self) -> Dict[str, Any]:
        return {"id": self.id, "text": self.text} if self.id is not None \
            else {"text": self.text}


@dataclass
class MeetingTask:
    """A task. ``who`` and ``due`` are ``None`` when nobody named them. ``time`` as in
    :class:`MeetingTopic`."""

    what: str
    who: Optional[str] = None
    due: Optional[str] = None
    id: Optional[str] = None
    time: Optional[float] = None

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> MeetingTask:
        return cls(what=str(data.get("what") or ""), who=data.get("who"), due=data.get("due"),
                   id=data.get("id"), time=_float(data.get("time")))

    def to_dict(self) -> Dict[str, Any]:
        item: Dict[str, Any] = {"what": self.what, "who": self.who, "due": self.due}
        return {"id": self.id, **item} if self.id is not None else item


@dataclass
class Minutes:
    """The minutes themselves. ``outdated`` means that the transcript changed since."""

    language: Optional[str]
    title: Optional[str]
    date: Optional[str] = None
    speakers: List[MeetingSpeaker] = field(default_factory=list)
    participants: List[str] = field(default_factory=list)
    summary: str = ""
    topics: List[MeetingTopic] = field(default_factory=list)
    decisions: List[MeetingItem] = field(default_factory=list)
    tasks: List[MeetingTask] = field(default_factory=list)
    questions: List[MeetingItem] = field(default_factory=list)
    paid_at: Optional[str] = None
    outdated: bool = False
    raw: Dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Minutes:
        return cls(
            language=data.get("language"),
            title=data.get("title"),
            date=data.get("date"),
            speakers=[MeetingSpeaker.from_dict(x) for x in _maps(data.get("speakers"))],
            participants=[str(x) for x in _list(data.get("participants"))],
            summary=str(data.get("summary") or ""),
            topics=[MeetingTopic.from_dict(x) for x in _maps(data.get("topics"))],
            decisions=[MeetingItem.from_dict(x) for x in _maps(data.get("decisions"))],
            tasks=[MeetingTask.from_dict(x) for x in _maps(data.get("tasks"))],
            questions=[MeetingItem.from_dict(x) for x in _maps(data.get("questions"))],
            paid_at=data.get("paid_at"),
            outdated=bool(data.get("outdated")),
            raw=dict(data),
        )


@dataclass
class Meeting:
    """A speech-to-text project as the source of minutes, and its minutes.

    ``state`` is one of :class:`MeetingState`. ``refused`` says why minutes cannot be made
    now (for example ``not_recognised``, ``no_speech``, ``too_short``, ``expired``) and is
    ``None`` when they can. ``languages`` are the codes the minutes can be written in.
    ``speakers`` is empty when the recognition did not tell them apart. ``minutes`` is there
    after the first paid run and stays while they are being made again. ``last`` is what the
    last run was asked for.
    """

    project_id: int
    state: str
    quote: Optional[MeetingQuote] = None
    refused: Optional[str] = None
    progress: Optional[MeetingProgress] = None
    language: Optional[str] = None
    languages: List[str] = field(default_factory=list)
    seconds: Optional[float] = None
    speakers: List[MeetingSpeaker] = field(default_factory=list)
    last: Optional[Dict[str, Any]] = None
    minutes: Optional[Minutes] = field(default=None, repr=False)
    raw: Dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Meeting:
        quote, progress = data.get("quote"), data.get("progress")
        minutes, last = data.get("minutes"), data.get("last")
        return cls(
            project_id=int(data.get("project_id") or 0),
            state=str(data.get("state") or MeetingState.NONE),
            quote=MeetingQuote(price=Price.maybe(quote.get("price")),
                               repeat=bool(quote.get("repeat")),
                               repeats_left=_int(quote.get("repeats_left")))
            if isinstance(quote, Mapping) else None,
            refused=data.get("refused"),
            progress=MeetingProgress(elapsed=_int(progress.get("elapsed")),
                                     expected=_int(progress.get("expected")))
            if isinstance(progress, Mapping) else None,
            language=data.get("language"),
            languages=[str(x) for x in _list(data.get("languages"))],
            seconds=_float(data.get("seconds")),
            speakers=[MeetingSpeaker.from_dict(x) for x in _maps(data.get("speakers"))],
            last=dict(last) if isinstance(last, Mapping) else None,
            minutes=Minutes.from_dict(minutes) if isinstance(minutes, Mapping) else None,
            raw=dict(data),
        )
