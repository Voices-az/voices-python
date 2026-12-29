"""Subtitles on a video: ``client.video_subtitles``."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Union

from .._base import Call, Download, FileContent
from ..exceptions import JobFailedError, VoicesError
from ..types import SubtitleLine, SubtitleOptions, SubtitleStatus, SubtitleVideo
from ._common import (
    AsyncResource,
    CodeInput,
    DestInput,
    Op,
    PriceInput,
    ProgressCallback,
    SyncResource,
    _items,
    destination,
    enabled_op,
    interval_of,
    language_code_of,
    new_idempotency_key,
    poll_op,
    price_text,
    source_uploads,
)

__all__ = ["VideoSubtitles", "AsyncVideoSubtitles"]

SERVICE = "video-subtitles"
DEFAULT_WAIT_TIMEOUT = 3600.0
DOWNLOAD_FORMATS = ("mp4", "srt", "vtt")

LineInput = Union[SubtitleLine, Mapping[str, Any]]


def _video(data: Any) -> SubtitleVideo:
    data = data if isinstance(data, Mapping) else {}
    video = data.get("video")
    return SubtitleVideo.from_dict(video if isinstance(video, Mapping) else {})


def _get_call(video_id: int, brief: bool = False) -> Call:
    return Call("GET", f"/services/{SERVICE}/{int(video_id)}",
                params={"brief": 1 if brief else None})


def _get_op(video_id: int, brief: bool = False) -> Op[SubtitleVideo]:
    data = yield _get_call(video_id, brief)
    return _video(data)


def _delivered(video: SubtitleVideo, kind: Optional[str],
               revision_before: Optional[int] = None) -> bool:
    """Is the result of this kind of job there, made from the present lines and look?"""
    if kind == "preview":
        return video.preview is not None and video.preview.current
    if kind == "full":
        return video.files is not None and video.files.current
    # A paid video that could not be made yet stays "technical" through later jobs, so the
    # error says nothing about this recognition. New lines raise the revision; the same
    # revision as before the start means that the recognition failed and the old lines stay.
    if not (kind == "recognise" and video.status == SubtitleStatus.READY
            and video.error is not None and video.error.code == "technical"):
        return False
    return (revision_before is None or video.revision is None
            or video.revision > revision_before)


def _raise_if_failed(video: SubtitleVideo, kind: Optional[str],
                     revision_before: Optional[int] = None) -> None:
    if _delivered(video, kind, revision_before):
        return
    if video.error is not None or video.status == SubtitleStatus.FAILED:
        code = video.error.code if video.error is not None else SubtitleStatus.FAILED
        reason = (video.error.message if video.error is not None else None) or code
        raise JobFailedError(f"The work on video {video.id} failed: {reason}", status=code,
                             result=video)


def _wait_op(video_id: int, interval: float, timeout: Optional[float],
             on_progress: Optional[ProgressCallback], kind: Optional[str] = None,
             delay_first: bool = False,
             revision_before: Optional[int] = None) -> Op[SubtitleVideo]:
    last = yield from poll_op(
        lambda: _get_call(video_id, brief=True), _video,
        lambda v: v.job is None, lambda v: False,
        interval=interval, timeout=timeout, on_progress=on_progress,
        what=f"work on video {int(video_id)}", delay_first=delay_first,
    )
    _raise_if_failed(last, kind, revision_before)
    result = yield from _get_op(video_id)
    return result


def _started_op(data: Any, kind: str, video_id: Optional[int], wait: bool, interval: float,
                timeout: Optional[float],
                on_progress: Optional[ProgressCallback],
                again: bool = False) -> Op[SubtitleVideo]:
    """The answer of a call that starts a job, or the video once the job is done."""
    video = _video(data)
    if not wait:
        return video
    if video_id is None:
        video_id = video.id
    if kind != "recognise" and _delivered(video, kind):
        # There already: nothing was started, whatever else is being made meanwhile.
        result = yield from _get_op(video_id)
    else:
        result = yield from _wait_op(video_id, interval, timeout, on_progress, kind,
                                     delay_first=True,
                                     revision_before=video.revision if again else None)
    return result


def _options_op() -> Op[SubtitleOptions]:
    data = yield Call("GET", f"/services/{SERVICE}/options")
    return SubtitleOptions.from_dict(data if isinstance(data, Mapping) else {})


def _list_op() -> Op[List[SubtitleVideo]]:
    data = yield Call("GET", f"/services/{SERVICE}")
    return [SubtitleVideo.from_dict(x) for x in _items(data, "videos")
            if isinstance(x, Mapping)]


def _create_op(file: Optional[FileContent], youtube_url: Optional[str], language: CodeInput,
               title: Optional[str], filename: Optional[str], wait: bool, interval: float,
               timeout: Optional[float], on_progress: Optional[ProgressCallback],
               idempotency_key: Optional[str]) -> Op[SubtitleVideo]:
    code = language_code_of(language)
    if code is None:
        raise ValueError("language is required: the language spoken in the video")
    uploads = source_uploads("file", file, youtube_url, filename)
    data = yield Call("POST", f"/services/{SERVICE}",
                      form={"youtube_url": youtube_url or None, "language": code,
                            "title": title},
                      uploads=uploads, idempotency_key=new_idempotency_key(idempotency_key))
    result = yield from _started_op(data, "recognise", None, wait, interval, timeout,
                                    on_progress)
    return result


def _update_op(video_id: int, title: Optional[str], lines: Optional[Sequence[LineInput]],
               revision: Optional[int],
               style: Optional[Mapping[str, Any]]) -> Op[SubtitleVideo]:
    if title is None and lines is None and style is None:
        raise ValueError("Nothing to update: pass title, lines or style.")
    if lines is not None and revision is None:
        raise ValueError("lines need the revision they were read with: revision=video.revision")
    body: Dict[str, Any] = {"title": title}
    if lines is not None:
        body["lines"] = [x.to_dict() if isinstance(x, SubtitleLine) else dict(x) for x in lines]
        body["revision"] = revision
    if style is not None:
        body["style"] = dict(style)
    data = yield Call("PUT", f"/services/{SERVICE}/{int(video_id)}", json=body)
    return _video(data)


def _delete_op(video_id: int) -> Op[None]:
    yield Call("DELETE", f"/services/{SERVICE}/{int(video_id)}")
    return None


def _recognise_op(video_id: int, language: Optional[CodeInput], wait: bool, interval: float,
                  timeout: Optional[float], on_progress: Optional[ProgressCallback],
                  idempotency_key: Optional[str]) -> Op[SubtitleVideo]:
    data = yield Call("POST", f"/services/{SERVICE}/{int(video_id)}/recognise",
                      json={"language": language_code_of(language)},
                      idempotency_key=new_idempotency_key(idempotency_key))
    result = yield from _started_op(data, "recognise", video_id, wait, interval, timeout,
                                    on_progress, again=True)
    return result


def _preview_op(video_id: int, wait: bool, interval: float, timeout: Optional[float],
                on_progress: Optional[ProgressCallback],
                idempotency_key: Optional[str]) -> Op[SubtitleVideo]:
    data = yield Call("POST", f"/services/{SERVICE}/{int(video_id)}/preview",
                      idempotency_key=new_idempotency_key(idempotency_key))
    result = yield from _started_op(data, "preview", video_id, wait, interval, timeout,
                                    on_progress)
    return result


def _render_op(video_id: int, price: Optional[PriceInput], wait: bool, interval: float,
               timeout: Optional[float], on_progress: Optional[ProgressCallback],
               idempotency_key: Optional[str]) -> Op[SubtitleVideo]:
    data = yield Call("POST", f"/services/{SERVICE}/{int(video_id)}/render",
                      json={"price": price_text(price)},
                      idempotency_key=new_idempotency_key(idempotency_key))
    result = yield from _started_op(data, "full", video_id, wait, interval, timeout,
                                    on_progress)
    return result


def _download_op(video_id: int, path: DestInput, format: str) -> Op[Union[Path, int]]:
    if format not in DOWNLOAD_FORMATS:
        raise ValueError(f"format must be one of {', '.join(DOWNLOAD_FORMATS)}")
    video = yield from _get_op(video_id, brief=True)
    files = video.files
    url = None if files is None else {
        "mp4": files.video_url, "srt": files.srt_url, "vtt": files.vtt_url}[format]
    if not url:
        raise VoicesError(f"Video {int(video_id)} has no files to download: they are there "
                          "after render(), until files_until.")
    written: Union[Path, int] = yield Download(
        url, destination(path, f"voices-subtitles-{int(video_id)}.{format}"))
    return written


# --------------------------------------------------------------------------- sync


class VideoSubtitles(SyncResource):
    """``client.video_subtitles`` - subtitles drawn on a video, and as ``srt`` / ``vtt``.

    The flow: :meth:`create` sends the video and recognises the speech (free) -> correct the
    lines or the look with :meth:`update` -> :meth:`preview` the first 20 seconds (free) ->
    :meth:`render` the whole video (**charges the balance**) -> :meth:`download`.

    While the service is not open the calls raise :class:`~voices_az.NotFoundError`.
    Refusals raise :class:`~voices_az.ValidationError` with ``type == "subtitles"`` and the
    reason in ``data["reason"]`` (``busy``, ``daily_limit``, ``price_changed``, ...).
    """

    def enabled(self) -> bool:
        """Whether the service takes new videos now (``GET .../status``)."""
        return self._run(enabled_op(SERVICE))

    def options(self) -> SubtitleOptions:
        """Languages, looks, prices and limits."""
        return self._run(_options_op())

    def list_videos(self) -> List[SubtitleVideo]:
        """Your videos, newest first (the last 100), without their lines and files."""
        return self._run(_list_op())

    def create(
        self,
        file: Optional[FileContent] = None,
        *,
        youtube_url: Optional[str] = None,
        language: CodeInput,
        title: Optional[str] = None,
        filename: Optional[str] = None,
        wait: bool = True,
        poll_interval: Optional[float] = None,
        wait_timeout: Optional[float] = DEFAULT_WAIT_TIMEOUT,
        on_progress: Optional[ProgressCallback] = None,
        idempotency_key: Optional[str] = None,
    ) -> SubtitleVideo:
        """Send a video and recognise its speech. Free.

        Args:
            file: A path, ``bytes`` or a binary file object (streamed): an mp4 or mov with
                sound. Exactly one of ``file`` and ``youtube_url``.
            youtube_url: A YouTube link that everybody can open.
            language: Code of the language spoken, one of ``options().languages``.
            title: Up to 120 characters; the name of the file or video when omitted.
            filename: Name to send for ``file`` when it is bytes or a nameless stream.
            wait: ``False`` returns right after the upload; call :meth:`wait` later.
            poll_interval: Seconds between polls (at least 2).
            wait_timeout: Give up waiting after this many seconds; ``None`` waits
                indefinitely.
            on_progress: Called with every polled :class:`~voices_az.types.SubtitleVideo`
                (without its lines); ``video.job.percentage`` is the progress.
            idempotency_key: Sent as ``Idempotency-Key`` (generated when omitted), so a
                retried upload does not make a second video.

        Returns:
            The :class:`~voices_az.types.SubtitleVideo` with its ``lines`` and ``price``.

        Raises:
            JobFailedError: Nothing was recognised; ``status`` is the error code.
            TimeoutError: ``wait_timeout`` elapsed (the work continues on the server).
        """
        return self._run(_create_op(file, youtube_url, language, title, filename, wait,
                                    interval_of(poll_interval, self._poll_interval),
                                    wait_timeout, on_progress, idempotency_key))

    def get(self, video_id: int, *, brief: bool = False) -> SubtitleVideo:
        """The video as it is now. ``brief=True`` leaves out the ``lines``."""
        return self._run(_get_op(video_id, brief))

    def wait(
        self,
        video_id: int,
        *,
        poll_interval: Optional[float] = None,
        wait_timeout: Optional[float] = DEFAULT_WAIT_TIMEOUT,
        on_progress: Optional[ProgressCallback] = None,
    ) -> SubtitleVideo:
        """Poll a video until nothing is being made; returns it with its lines.

        Raises :class:`~voices_az.JobFailedError` when the last job failed and
        :class:`voices_az.TimeoutError` after ``wait_timeout`` seconds.
        """
        return self._run(_wait_op(video_id, interval_of(poll_interval, self._poll_interval),
                                  wait_timeout, on_progress))

    def update(
        self,
        video_id: int,
        *,
        title: Optional[str] = None,
        lines: Optional[Sequence[LineInput]] = None,
        revision: Optional[int] = None,
        style: Optional[Mapping[str, Any]] = None,
    ) -> SubtitleVideo:
        """Correct the lines, the look or the title. Returns the video without its lines.

        Args:
            title: Up to 120 characters.
            lines: Always all lines of the video, in order and not overlapping
                (:class:`~voices_az.types.SubtitleLine` or dicts).
            revision: The ``revision`` the lines were read with; required with ``lines``.
                When the lines were changed elsewhere meanwhile, the API refuses with
                ``data["reason"] == "changed_elsewhere"``.
            style: Replaces the whole look: a field that is left out goes back to its
                default. To change one field send ``{**video.style, "preset": "box"}``.
        """
        return self._run(_update_op(video_id, title, lines, revision, style))

    def delete(self, video_id: int) -> None:
        """Delete the video, its lines and all its files, paid ones too."""
        return self._run(_delete_op(video_id))

    def recognise(
        self,
        video_id: int,
        *,
        language: Optional[CodeInput] = None,
        wait: bool = True,
        poll_interval: Optional[float] = None,
        wait_timeout: Optional[float] = DEFAULT_WAIT_TIMEOUT,
        on_progress: Optional[ProgressCallback] = None,
        idempotency_key: Optional[str] = None,
    ) -> SubtitleVideo:
        """Recognise the speech again, after a failure or in another ``language``. Free.

        The new lines replace the present ones; if it fails, those stay and
        :class:`~voices_az.JobFailedError` is raised.
        """
        return self._run(_recognise_op(video_id, language, wait,
                                       interval_of(poll_interval, self._poll_interval),
                                       wait_timeout, on_progress, idempotency_key))

    def preview(
        self,
        video_id: int,
        *,
        wait: bool = True,
        poll_interval: Optional[float] = None,
        wait_timeout: Optional[float] = DEFAULT_WAIT_TIMEOUT,
        on_progress: Optional[ProgressCallback] = None,
        idempotency_key: Optional[str] = None,
    ) -> SubtitleVideo:
        """Make the first 20 seconds in a small size, with a mark. Free.

        The link is in ``video.preview.url``. A preview of the present lines and look is
        not made twice.
        """
        return self._run(_preview_op(video_id, wait,
                                     interval_of(poll_interval, self._poll_interval),
                                     wait_timeout, on_progress, idempotency_key))

    def render(
        self,
        video_id: int,
        *,
        price: Optional[PriceInput] = None,
        wait: bool = True,
        poll_interval: Optional[float] = None,
        wait_timeout: Optional[float] = DEFAULT_WAIT_TIMEOUT,
        on_progress: Optional[ProgressCallback] = None,
        idempotency_key: Optional[str] = None,
    ) -> SubtitleVideo:
        """Make the whole video. **Charges the balance** ``video.price``.

        The first render is paid by the length of the video and includes a few more after
        changes (``renders_left``); each further one has a flat price. Rendering the same
        lines and look again takes nothing, and a render that fails is not used up.

        Args:
            price: The price you have seen (``video.price``). When it is another one by
                now, nothing is taken and the API refuses with
                ``data["reason"] == "price_changed"``.

        Raises:
            InsufficientBalanceError: The balance does not cover the price.
            JobFailedError: The render failed.
        """
        return self._run(_render_op(video_id, price, wait,
                                    interval_of(poll_interval, self._poll_interval),
                                    wait_timeout, on_progress, idempotency_key))

    def download(self, video_id: int, path: DestInput, *,
                 format: str = "mp4") -> Union[Path, int]:
        """Save the finished video (``mp4``) or its subtitles (``srt``, ``vtt``) to ``path``
        (a file path, an existing directory, or a binary file object). Free after
        :meth:`render`; these are the files of the newest render."""
        return self._run(_download_op(video_id, path, format))


# --------------------------------------------------------------------------- async


class AsyncVideoSubtitles(AsyncResource):
    """Async version of :class:`VideoSubtitles`."""

    async def enabled(self) -> bool:
        """See :meth:`VideoSubtitles.enabled`."""
        return await self._run(enabled_op(SERVICE))

    async def options(self) -> SubtitleOptions:
        """See :meth:`VideoSubtitles.options`."""
        return await self._run(_options_op())

    async def list_videos(self) -> List[SubtitleVideo]:
        """See :meth:`VideoSubtitles.list_videos`."""
        return await self._run(_list_op())

    async def create(
        self,
        file: Optional[FileContent] = None,
        *,
        youtube_url: Optional[str] = None,
        language: CodeInput,
        title: Optional[str] = None,
        filename: Optional[str] = None,
        wait: bool = True,
        poll_interval: Optional[float] = None,
        wait_timeout: Optional[float] = DEFAULT_WAIT_TIMEOUT,
        on_progress: Optional[ProgressCallback] = None,
        idempotency_key: Optional[str] = None,
    ) -> SubtitleVideo:
        """See :meth:`VideoSubtitles.create`."""
        return await self._run(_create_op(file, youtube_url, language, title, filename, wait,
                                          interval_of(poll_interval, self._poll_interval),
                                          wait_timeout, on_progress, idempotency_key))

    async def get(self, video_id: int, *, brief: bool = False) -> SubtitleVideo:
        """See :meth:`VideoSubtitles.get`."""
        return await self._run(_get_op(video_id, brief))

    async def wait(
        self,
        video_id: int,
        *,
        poll_interval: Optional[float] = None,
        wait_timeout: Optional[float] = DEFAULT_WAIT_TIMEOUT,
        on_progress: Optional[ProgressCallback] = None,
    ) -> SubtitleVideo:
        """See :meth:`VideoSubtitles.wait`."""
        return await self._run(_wait_op(video_id, interval_of(poll_interval, self._poll_interval),
                                        wait_timeout, on_progress))

    async def update(
        self,
        video_id: int,
        *,
        title: Optional[str] = None,
        lines: Optional[Sequence[LineInput]] = None,
        revision: Optional[int] = None,
        style: Optional[Mapping[str, Any]] = None,
    ) -> SubtitleVideo:
        """See :meth:`VideoSubtitles.update`."""
        return await self._run(_update_op(video_id, title, lines, revision, style))

    async def delete(self, video_id: int) -> None:
        """See :meth:`VideoSubtitles.delete`."""
        return await self._run(_delete_op(video_id))

    async def recognise(
        self,
        video_id: int,
        *,
        language: Optional[CodeInput] = None,
        wait: bool = True,
        poll_interval: Optional[float] = None,
        wait_timeout: Optional[float] = DEFAULT_WAIT_TIMEOUT,
        on_progress: Optional[ProgressCallback] = None,
        idempotency_key: Optional[str] = None,
    ) -> SubtitleVideo:
        """See :meth:`VideoSubtitles.recognise`."""
        return await self._run(_recognise_op(video_id, language, wait,
                                             interval_of(poll_interval, self._poll_interval),
                                             wait_timeout, on_progress, idempotency_key))

    async def preview(
        self,
        video_id: int,
        *,
        wait: bool = True,
        poll_interval: Optional[float] = None,
        wait_timeout: Optional[float] = DEFAULT_WAIT_TIMEOUT,
        on_progress: Optional[ProgressCallback] = None,
        idempotency_key: Optional[str] = None,
    ) -> SubtitleVideo:
        """See :meth:`VideoSubtitles.preview`."""
        return await self._run(_preview_op(video_id, wait,
                                           interval_of(poll_interval, self._poll_interval),
                                           wait_timeout, on_progress, idempotency_key))

    async def render(
        self,
        video_id: int,
        *,
        price: Optional[PriceInput] = None,
        wait: bool = True,
        poll_interval: Optional[float] = None,
        wait_timeout: Optional[float] = DEFAULT_WAIT_TIMEOUT,
        on_progress: Optional[ProgressCallback] = None,
        idempotency_key: Optional[str] = None,
    ) -> SubtitleVideo:
        """**Charges the balance.** See :meth:`VideoSubtitles.render`."""
        return await self._run(_render_op(video_id, price, wait,
                                          interval_of(poll_interval, self._poll_interval),
                                          wait_timeout, on_progress, idempotency_key))

    async def download(self, video_id: int, path: DestInput, *,
                       format: str = "mp4") -> Union[Path, int]:
        """See :meth:`VideoSubtitles.download`."""
        return await self._run(_download_op(video_id, path, format))
