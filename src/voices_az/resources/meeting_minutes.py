"""Minutes of a meeting from its recording: ``client.meeting_minutes``."""

from __future__ import annotations

import datetime
from pathlib import Path
from typing import Any, Dict, Mapping, Optional, Sequence, Union

from .._base import Call, Download
from ..exceptions import JobFailedError
from ..types import (
    Meeting,
    MeetingItem,
    MeetingOptions,
    MeetingState,
    MeetingTask,
    MeetingTopic,
)
from ._common import (
    _UNSET,
    AsyncResource,
    CodeInput,
    DestInput,
    Op,
    PriceInput,
    ProgressCallback,
    SyncResource,
    destination,
    enabled_op,
    interval_of,
    language_code_of,
    new_idempotency_key,
    poll_op,
    price_text,
)

__all__ = ["MeetingMinutes", "AsyncMeetingMinutes"]

SERVICE = "meeting-minutes"
DEFAULT_WAIT_TIMEOUT = 1800.0
FILE_FORMATS = ("docx", "txt")

DateInput = Union[str, datetime.date]
TopicInput = Union[MeetingTopic, Mapping[str, Any]]
ItemInput = Union[MeetingItem, Mapping[str, Any]]
TaskInput = Union[MeetingTask, Mapping[str, Any]]


def _meeting(data: Any) -> Meeting:
    data = data if isinstance(data, Mapping) else {}
    meeting = data.get("meeting")
    return Meeting.from_dict(meeting if isinstance(meeting, Mapping) else {})


def _path(project_id: int) -> str:
    return f"/services/{SERVICE}/{int(project_id)}"


def _day(date: Any) -> Optional[str]:
    """The day only: the API refuses a date that carries a time."""
    if date is None:
        return None
    if isinstance(date, datetime.datetime):
        date = date.date()
    return str(date)


def _names(names: Mapping[int, Optional[str]]) -> Dict[str, Optional[str]]:
    return {str(speaker): name for speaker, name in names.items()}


def _options_op() -> Op[MeetingOptions]:
    data = yield Call("GET", f"/services/{SERVICE}/options")
    return MeetingOptions.from_dict(data if isinstance(data, Mapping) else {})


def _get_op(project_id: int) -> Op[Meeting]:
    data = yield Call("GET", _path(project_id))
    return _meeting(data)


def _wait_op(project_id: int, interval: float, timeout: Optional[float],
             on_progress: Optional[ProgressCallback],
             delay_first: bool = False, started: bool = False) -> Op[Meeting]:
    result = yield from poll_op(
        lambda: Call("GET", _path(project_id)), _meeting,
        lambda m: m.state != MeetingState.PROCESSING, lambda m: False,
        interval=interval, timeout=timeout, on_progress=on_progress, what="meeting minutes run",
        project_id=int(project_id), delay_first=delay_first,
    )
    if result.state in (MeetingState.FAILED, MeetingState.UNPAID):
        why = "failed" if result.state == MeetingState.FAILED else \
            "were not made: the balance no longer covered them when they were ready"
        raise JobFailedError(f"The minutes of project {int(project_id)} {why}. "
                             "Nothing was charged.", project_id=int(project_id),
                             status=result.state, result=result)
    if started and result.state == MeetingState.NONE:
        # The run that was started is gone: the recording was recognised again meanwhile.
        raise JobFailedError(f"The minutes of project {int(project_id)} were not made: its "
                             "recording was recognised again meanwhile. Nothing was charged; "
                             "start them again.", project_id=int(project_id),
                             status=result.state, result=result)
    return result


def _create_op(project_id: int, rights: bool, language: Optional[CodeInput],
               title: Optional[str], date: Optional[DateInput],
               names: Optional[Mapping[int, Optional[str]]], price: Optional[PriceInput],
               wait: bool, interval: float, timeout: Optional[float],
               on_progress: Optional[ProgressCallback],
               idempotency_key: Optional[str]) -> Op[Meeting]:
    if rights is not True:
        raise ValueError("Pass rights=True to confirm that you may use the recording and that "
                         "its participants know it is processed.")
    data = yield Call("POST", _path(project_id), json={
        "language": language_code_of(language), "title": title,
        "date": _day(date),
        "names": _names(names) if names else None, "price": price_text(price), "rights": True,
    }, idempotency_key=new_idempotency_key(idempotency_key))
    if not wait:
        return _meeting(data)
    result = yield from _wait_op(project_id, interval, timeout, on_progress, delay_first=True,
                                 started=True)
    return result


def _item(value: Any) -> Dict[str, Any]:
    return dict(value) if isinstance(value, Mapping) else value.to_dict()


def _update_op(project_id: int, title: Optional[str], date: Any,
               names: Optional[Mapping[int, Optional[str]]],
               participants: Optional[Sequence[str]], summary: Optional[str],
               topics: Optional[Sequence[TopicInput]],
               decisions: Optional[Sequence[ItemInput]],
               tasks: Optional[Sequence[TaskInput]],
               questions: Optional[Sequence[ItemInput]]) -> Op[Meeting]:
    fields: Dict[str, Any] = {}
    if title is not None:
        fields["title"] = title
    if date is not _UNSET:
        fields["date"] = _day(date)
    if names is not None:
        fields["names"] = _names(names)
    if participants is not None:
        fields["participants"] = list(participants)
    if summary is not None:
        fields["summary"] = summary
    for key, items in (("topics", topics), ("decisions", decisions), ("tasks", tasks),
                       ("questions", questions)):
        if items is not None:
            fields[key] = [_item(x) for x in items]
    if not fields:
        raise ValueError("Nothing to update: pass at least one field.")
    data = yield Call("PATCH", _path(project_id), json=fields, keep_none=True)
    return _meeting(data)


def _download_op(project_id: int, path: DestInput, format: str, transcript: Optional[bool],
                 brand: Optional[bool]) -> Op[Union[Path, int]]:
    if format not in FILE_FORMATS:
        raise ValueError(f"format must be one of {', '.join(FILE_FORMATS)}")
    # This endpoint answers with the file itself, not with a link.
    call = Call("GET", _path(project_id) + "/file",
                params={"format": format, "transcript": transcript, "brand": brand})
    written: Union[Path, int] = yield Download(
        call, destination(path, f"voices-minutes-{int(project_id)}.{format}"))
    return written


# --------------------------------------------------------------------------- sync


class MeetingMinutes(SyncResource):
    """``client.meeting_minutes`` - a summary, topics, decisions, tasks and open questions
    from a finished speech-to-text project.

    The flow: ``client.stt.recognize(..., speakers=N)`` -> :meth:`get` the price and the
    speakers -> :meth:`create` the minutes (**charges the balance** when they are ready) ->
    correct them with :meth:`update` -> :meth:`download`.

    While the service is not open the calls raise :class:`~voices_az.NotFoundError`.
    Refusals raise :class:`~voices_az.ValidationError` with ``type == "meeting_minutes"``
    and the reason in ``data["reason"]`` (``not_recognised``, ``too_short``,
    ``price_changed``, ...).
    """

    def enabled(self) -> bool:
        """Whether the service is open (``GET .../status``)."""
        return self._run(enabled_op(SERVICE))

    def options(self) -> MeetingOptions:
        """Languages, prices and file formats."""
        return self._run(_options_op())

    def get(self, project_id: int) -> Meeting:
        """The price, the state, the speakers and the minutes of a speech-to-text project."""
        return self._run(_get_op(project_id))

    def create(
        self,
        project_id: int,
        *,
        rights: bool,
        language: Optional[CodeInput] = None,
        title: Optional[str] = None,
        date: Optional[DateInput] = None,
        names: Optional[Mapping[int, Optional[str]]] = None,
        price: Optional[PriceInput] = None,
        wait: bool = True,
        poll_interval: Optional[float] = None,
        wait_timeout: Optional[float] = DEFAULT_WAIT_TIMEOUT,
        on_progress: Optional[ProgressCallback] = None,
        idempotency_key: Optional[str] = None,
    ) -> Meeting:
        """Make the minutes and (by default) wait for them. **Charges the balance.**

        The balance has to cover the price at the start; it is charged when the minutes are
        ready. A run that fails costs nothing. For the same recording a few repeats are
        free (``quote.repeats_left``). Making minutes again replaces the old ones together
        with your corrections.

        Args:
            project_id: A finished speech-to-text project.
            rights: Must be ``True``: you confirm that you may use the recording and that
                its participants know it is processed.
            language: Code of the language to write in, one of ``Meeting.languages``; the
                language of the recording when omitted.
            title: Up to 160 characters; found from the talk when omitted.
            date: The day of the meeting, ``"2026-12-25"`` or a :class:`datetime.date`.
            names: Name by speaker number, e.g. ``{1: "Leyla", 2: "Orkhan"}``.
            price: The price you have seen (``meeting.quote.price``). When it is another
                one by now, nothing is started and the API refuses with
                ``data["reason"] == "price_changed"``.
            wait: ``False`` returns right after the start; call :meth:`wait` later.
            poll_interval: Seconds between polls (at least 2).
            wait_timeout: Give up waiting after this many seconds; ``None`` waits
                indefinitely.
            on_progress: Called with every polled :class:`~voices_az.types.Meeting`.
            idempotency_key: Sent as ``Idempotency-Key`` (generated when omitted).

        Raises:
            InsufficientBalanceError: The balance does not cover the price.
            JobFailedError: The run failed, the balance no longer covered the minutes
                when they were ready (``status == "unpaid"``), or the recording was
                recognised again meanwhile (``status == "none"``). Nothing was charged.
            TimeoutError: ``wait_timeout`` elapsed (the run continues on the server).
        """
        return self._run(_create_op(project_id, rights, language, title, date, names, price,
                                    wait, interval_of(poll_interval, self._poll_interval),
                                    wait_timeout, on_progress, idempotency_key))

    def wait(
        self,
        project_id: int,
        *,
        poll_interval: Optional[float] = None,
        wait_timeout: Optional[float] = DEFAULT_WAIT_TIMEOUT,
        on_progress: Optional[ProgressCallback] = None,
    ) -> Meeting:
        """Poll until the minutes are no longer being made.

        Raises :class:`~voices_az.JobFailedError` when the last run failed or was not paid
        for and :class:`voices_az.TimeoutError` after ``wait_timeout`` seconds.
        """
        return self._run(_wait_op(project_id, interval_of(poll_interval, self._poll_interval),
                                  wait_timeout, on_progress))

    def update(
        self,
        project_id: int,
        *,
        title: Optional[str] = None,
        date: Union[DateInput, None] = _UNSET,
        names: Optional[Mapping[int, Optional[str]]] = None,
        participants: Optional[Sequence[str]] = None,
        summary: Optional[str] = None,
        topics: Optional[Sequence[TopicInput]] = None,
        decisions: Optional[Sequence[ItemInput]] = None,
        tasks: Optional[Sequence[TaskInput]] = None,
        questions: Optional[Sequence[ItemInput]] = None,
    ) -> Meeting:
        """Correct the minutes. Only what you pass changes.

        A list replaces the whole old one. An item with its ``id`` keeps its place in the
        recording; one without is your own. ``date=None`` removes the date. In ``names`` a
        new name is put into every text where the speaker is mentioned, and ``None`` takes
        the name away.
        """
        return self._run(_update_op(project_id, title, date, names, participants, summary,
                                    topics, decisions, tasks, questions))

    def download(self, project_id: int, path: DestInput, *, format: str = "docx",
                 transcript: Optional[bool] = None,
                 brand: Optional[bool] = None) -> Union[Path, int]:
        """Save the minutes as ``docx`` or ``txt`` to ``path`` (a file path, an existing
        directory, or a binary file object). Free.

        ``transcript=True`` adds the full text of the recording; ``brand=False`` leaves out
        the small "Voices.az" line at the end.
        """
        return self._run(_download_op(project_id, path, format, transcript, brand))


# --------------------------------------------------------------------------- async


class AsyncMeetingMinutes(AsyncResource):
    """Async version of :class:`MeetingMinutes`."""

    async def enabled(self) -> bool:
        """See :meth:`MeetingMinutes.enabled`."""
        return await self._run(enabled_op(SERVICE))

    async def options(self) -> MeetingOptions:
        """See :meth:`MeetingMinutes.options`."""
        return await self._run(_options_op())

    async def get(self, project_id: int) -> Meeting:
        """See :meth:`MeetingMinutes.get`."""
        return await self._run(_get_op(project_id))

    async def create(
        self,
        project_id: int,
        *,
        rights: bool,
        language: Optional[CodeInput] = None,
        title: Optional[str] = None,
        date: Optional[DateInput] = None,
        names: Optional[Mapping[int, Optional[str]]] = None,
        price: Optional[PriceInput] = None,
        wait: bool = True,
        poll_interval: Optional[float] = None,
        wait_timeout: Optional[float] = DEFAULT_WAIT_TIMEOUT,
        on_progress: Optional[ProgressCallback] = None,
        idempotency_key: Optional[str] = None,
    ) -> Meeting:
        """**Charges the balance.** See :meth:`MeetingMinutes.create`."""
        return await self._run(_create_op(project_id, rights, language, title, date, names, price,
                                          wait, interval_of(poll_interval, self._poll_interval),
                                          wait_timeout, on_progress, idempotency_key))

    async def wait(
        self,
        project_id: int,
        *,
        poll_interval: Optional[float] = None,
        wait_timeout: Optional[float] = DEFAULT_WAIT_TIMEOUT,
        on_progress: Optional[ProgressCallback] = None,
    ) -> Meeting:
        """See :meth:`MeetingMinutes.wait`."""
        return await self._run(_wait_op(project_id, interval_of(poll_interval, self._poll_interval),
                                        wait_timeout, on_progress))

    async def update(
        self,
        project_id: int,
        *,
        title: Optional[str] = None,
        date: Union[DateInput, None] = _UNSET,
        names: Optional[Mapping[int, Optional[str]]] = None,
        participants: Optional[Sequence[str]] = None,
        summary: Optional[str] = None,
        topics: Optional[Sequence[TopicInput]] = None,
        decisions: Optional[Sequence[ItemInput]] = None,
        tasks: Optional[Sequence[TaskInput]] = None,
        questions: Optional[Sequence[ItemInput]] = None,
    ) -> Meeting:
        """See :meth:`MeetingMinutes.update`."""
        return await self._run(_update_op(project_id, title, date, names, participants, summary,
                                          topics, decisions, tasks, questions))

    async def download(self, project_id: int, path: DestInput, *, format: str = "docx",
                       transcript: Optional[bool] = None,
                       brand: Optional[bool] = None) -> Union[Path, int]:
        """See :meth:`MeetingMinutes.download`."""
        return await self._run(_download_op(project_id, path, format, transcript, brand))
