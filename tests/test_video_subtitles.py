from __future__ import annotations

import json
from decimal import Decimal

import httpx
import pytest

import voices_az
from voices_az.types import SubtitleLine, SubtitleVideo

from .conftest import fail, ok

ROOT = "/services/video-subtitles"
ONE = ROOT + "/214"
LINES = [{"id": "l-0001", "start_ms": 240, "end_ms": 1900, "text": "Good morning, everyone.",
          "words": [{"start_ms": 240, "end_ms": 560, "text": "Good"}]},
         {"id": "l-0002", "start_ms": 2000, "end_ms": 3000, "text": "Hello.", "words": None}]
STYLE = {"preset": "word", "font": "modern", "position": "bottom", "size": "M",
         "color": "#FFFFFF", "accent": "#FFD60A", "back": "#000000"}


def video(**extra) -> dict:
    data = {
        "id": 214, "title": "Morning news", "status": "ready", "language": "en", "beta": False,
        "job": None, "error": None, "source_url": "https://s/source.mp4", "duration_ms": 180000,
        "width": 1280, "height": 720, "vertical": False, "revision": 4,
        "limits": {"lines": 550, "characters": 4700}, "style": STYLE, "preview": None,
        "paid": False, "has_files": False, "files": None,
        "price": {"amount": "0.60", "currency": "AZN"}, "renders_left": 0,
        "files_until": "2026-12-27T10:00:00+04:00", "created_at": "2026-12-25T10:00:00+04:00",
    }
    data.update(extra)
    return {"video": data}


def job(kind: str, percentage: int = 0, **extra) -> dict:
    return video(job={"kind": kind, "percentage": percentage}, **extra)


FILES = {"video_url": "https://storage.voices.test/v.mp4",
         "srt_url": "https://storage.voices.test/v.srt",
         "vtt_url": "https://storage.voices.test/v.vtt", "current": True}


def test_enabled(client, api):
    route = api.get(ROOT + "/status").mock(side_effect=[
        ok({"enabled": True}), ok({"enabled": False}), fail(404, "not_found"),
        fail(401, "unauthenticated")])
    assert client.video_subtitles.enabled() is True
    assert client.video_subtitles.enabled() is False
    assert client.video_subtitles.enabled() is False
    with pytest.raises(voices_az.AuthenticationError):
        client.video_subtitles.enabled()
    assert route.call_count == 4


def test_options(client, api):
    api.get(ROOT + "/options").mock(return_value=ok({
        "enabled": True, "languages": [{"code": "az", "title": "Azerbaijani", "beta": False}],
        "look": {"defaults": {"wide": STYLE}},
        "price": {"per_minute": {"amount": "0.20", "currency": "AZN"},
                  "minimum": {"amount": "0.50", "currency": "AZN"},
                  "extra_render": {"amount": "0.50", "currency": "AZN"}, "included_renders": 3},
        "limits": {"formats": ["mp4", "mov"], "max_seconds": 900},
        "videos": {"per_day": 3, "left": 2}, "keep_days": {"unpaid": 2, "paid": 7},
        "email_verified": True}))
    options = client.video_subtitles.options()
    assert options.enabled and options.languages[0].code == "az"
    assert options.languages[0].beta is False
    assert options.per_minute.amount == Decimal("0.20")
    assert options.extra_render.currency == "AZN" and options.included_renders == 3
    assert options.videos_left == 2 and options.keep_days["paid"] == 7
    assert options.look["defaults"]["wide"]["font"] == "modern"


def test_create_waits_and_returns_the_lines(client, api, tmp_path, fake_time):
    source = tmp_path / "clip.mp4"
    source.write_bytes(b"mp4")
    start = api.post(ROOT).mock(return_value=ok(job("recognise", status="recognising")))
    poll = api.get(ONE).mock(side_effect=[
        ok(job("recognise", 40, status="recognising")), ok(video()), ok(video(lines=LINES))])
    seen = []
    result = client.video_subtitles.create(source, language="EN", title="News",
                                           on_progress=lambda v: seen.append(v.job))
    assert isinstance(result, SubtitleVideo) and result.job is None
    assert result.text == "Good morning, everyone.\nHello."
    assert result.lines[0].words[0].text == "Good" and result.lines[1].words is None
    assert result.price.amount == Decimal("0.60") and result.revision == 4
    assert seen[0].kind == "recognise" and seen[0].percentage == 40 and seen[1] is None
    assert fake_time.sleeps == [2.0, 2.0]
    assert [c.request.url.params.get("brief") for c in poll.calls] == ["1", "1", None]

    request = start.calls.last.request
    body = request.read().decode("utf-8", "replace")
    assert request.headers["Idempotency-Key"]
    assert 'name="file"; filename="clip.mp4"' in body
    assert 'name="language"\r\n\r\nen' in body and 'name="title"\r\n\r\nNews' in body


def test_create_from_a_link_without_waiting(client, api):
    start = api.post(ROOT).mock(return_value=ok(job("recognise", status="recognising")))
    result = client.video_subtitles.create(youtube_url="https://youtu.be/x", language="az",
                                           wait=False)
    assert result.id == 214 and result.status == "recognising" and result.lines is None
    assert result.text == ""
    assert b"language=az" in start.calls.last.request.read()


@pytest.mark.parametrize("kwargs,error", [
    ({"language": "az"}, ValueError),
    ({"file": b"x", "language": None}, ValueError),
    ({"file": b"x", "language": 6}, TypeError),
    ({"file": b"x", "youtube_url": "https://youtu.be/x", "language": "az"}, ValueError),
])
def test_create_rejects_bad_input_before_any_request(client, api, kwargs, error):
    route = api.post(ROOT).mock(return_value=ok(video()))
    with pytest.raises(error):
        client.video_subtitles.create(**kwargs)
    assert route.call_count == 0


def test_failed_recognition(client, api):
    api.post(ROOT).mock(return_value=ok(job("recognise", status="recognising")))
    api.get(ONE).mock(return_value=ok(video(
        status="failed", error={"code": "too_long", "message": "The video is too long."})))
    with pytest.raises(voices_az.JobFailedError, match="too long") as exc:
        client.video_subtitles.create(b"x", language="az")
    assert exc.value.status == "too_long" and exc.value.result.id == 214


def test_failure_without_a_reason(client, api):
    api.get(ONE).mock(return_value=ok(video(status="failed")))
    with pytest.raises(voices_az.JobFailedError) as exc:
        client.video_subtitles.wait(214)
    assert exc.value.status == "failed"


def test_wait_timeout(client, api):
    api.get(ONE).mock(return_value=ok(job("full", 10)))
    with pytest.raises(voices_az.TimeoutError) as exc:
        client.video_subtitles.wait(214, wait_timeout=5)
    assert exc.value.last.job.kind == "full"


def test_list_videos(client, api):
    api.get(ROOT).mock(return_value=ok({"videos": [
        {"id": 214, "title": "Morning news", "status": "ready", "language": "en", "job": None,
         "duration_ms": 180000, "paid": True, "has_files": True}]}))
    found = client.video_subtitles.list_videos()
    assert found[0].paid and found[0].has_files and found[0].files is None
    assert found[0].lines is None and found[0].limits is None


def test_update_lines_style_and_title(client, api):
    route = api.put(ONE).mock(return_value=ok(video(revision=5)))
    lines = SubtitleVideo.from_dict(video(lines=LINES)["video"]).lines
    lines[1].text = "Hello!"
    lines.append(SubtitleLine(start_ms=3100, end_ms=4000, text="New"))
    updated = client.video_subtitles.update(214, lines=lines, revision=4)
    assert updated.revision == 5 and updated.lines is None
    sent = json.loads(route.calls.last.request.content)
    assert sent["revision"] == 4 and set(sent) == {"lines", "revision"}
    assert sent["lines"][0] == LINES[0]
    assert sent["lines"][1]["text"] == "Hello!" and sent["lines"][1]["words"] is None
    assert sent["lines"][2] == {"start_ms": 3100, "end_ms": 4000, "text": "New", "words": None}

    # Plain dicts travel as they are: without "words" a line keeps those it had.
    client.video_subtitles.update(214, lines=[{"id": "a", "start_ms": 0, "end_ms": 300}],
                                  revision=5, style={}, title="T")
    assert json.loads(route.calls.last.request.content) == {
        "title": "T", "revision": 5, "style": {},
        "lines": [{"id": "a", "start_ms": 0, "end_ms": 300}]}
    with pytest.raises(ValueError, match="revision"):
        client.video_subtitles.update(214, lines=[])
    with pytest.raises(ValueError, match="Nothing"):
        client.video_subtitles.update(214)


def test_changed_elsewhere(client, api):
    api.put(ONE).mock(return_value=fail(422, "subtitles", data={
        "reason": "changed_elsewhere", "revision": 6}))
    with pytest.raises(voices_az.ValidationError) as exc:
        client.video_subtitles.update(214, lines=[], revision=4)
    assert exc.value.type == "subtitles" and exc.value.data["revision"] == 6


def test_delete_and_recognise_again(client, api):
    api.delete(ONE).mock(return_value=ok(None))
    assert client.video_subtitles.delete(214) is None
    route = api.post(ONE + "/recognise").mock(return_value=ok(job("recognise")))
    api.get(ONE).mock(return_value=ok(video(lines=LINES)))
    assert len(client.video_subtitles.recognise(214, language="ru").lines) == 2
    assert json.loads(route.calls.last.request.content) == {"language": "ru"}
    assert route.calls.last.request.headers["Idempotency-Key"]


def test_preview(client, api, fake_time):
    drawn = {"url": "https://s/p.mp4", "current": True}
    api.post(ONE + "/preview").mock(side_effect=[ok(job("preview")), ok(video(preview=drawn)),
                                                 ok(job("full", preview=drawn))])
    get = api.get(ONE).mock(return_value=ok(video(preview=drawn, lines=LINES)))
    assert client.video_subtitles.preview(214).preview.url == "https://s/p.mp4"
    assert get.call_count == 2 and len(fake_time.sleeps) == 1
    # The same lines and look: nothing is made, nothing is waited for - not even a render
    # of the whole video that is running at the same time.
    for _ in range(2):
        assert client.video_subtitles.preview(214).preview.current
    assert get.call_count == 4 and len(fake_time.sleeps) == 1


def test_an_old_error_does_not_spoil_a_new_result(client, api):
    technical = {"code": "technical", "message": "We are looking into it."}
    drawn = {"url": "https://s/p.mp4", "current": True}
    api.post(ONE + "/preview").mock(return_value=ok(job("preview", error=technical)))
    api.post(ONE + "/recognise").mock(return_value=ok(job("recognise", error=technical)))
    # New lines raise the revision: the recognition worked, the old error is not about it.
    api.get(ONE).mock(return_value=ok(video(error=technical, preview=drawn, paid=True,
                                            revision=5)))
    assert client.video_subtitles.preview(214).preview.current
    assert client.video_subtitles.recognise(214).error.code == "technical"
    with pytest.raises(voices_az.JobFailedError) as exc:
        client.video_subtitles.wait(214)
    assert exc.value.status == "technical"


def test_a_failed_recognition_of_a_paid_video_without_files_is_reported(client, api):
    technical = {"code": "technical", "message": "We are looking into it."}
    api.post(ONE + "/recognise").mock(return_value=ok(job("recognise", error=technical)))
    # The same revision as before the start: the old lines stayed, nothing new was made.
    api.get(ONE).mock(return_value=ok(video(error=technical, paid=True)))
    with pytest.raises(voices_az.JobFailedError) as exc:
        client.video_subtitles.recognise(214)
    assert exc.value.status == "technical" and exc.value.result.revision == 4
    # An answer without a revision cannot be told apart: as before, it is returned.
    api.post(ONE + "/recognise").mock(
        return_value=ok(job("recognise", error=technical, revision=None)))
    assert client.video_subtitles.recognise(214).error.code == "technical"


def test_render_sends_the_price_and_waits(client, api):
    route = api.post(ONE + "/render").mock(return_value=ok(job("full", paid=True)))
    api.get(ONE).mock(return_value=ok(video(paid=True, has_files=True, files=FILES,
                                            renders_left=3)))
    price = voices_az.types.Price(Decimal("0.60"), "AZN")
    done = client.video_subtitles.render(214, price=price)
    assert done.files.srt_url.endswith("v.srt") and done.renders_left == 3
    assert json.loads(route.calls.last.request.content) == {"price": "0.60"}
    assert route.calls.last.request.headers["Idempotency-Key"]
    for given, sent in (("0.60", "0.60"), (Decimal("1.00"), "1.00"), (0.5, "0.5"), (2, "2")):
        client.video_subtitles.render(214, price=given, wait=False)
        assert json.loads(route.calls.last.request.content) == {"price": sent}
    client.video_subtitles.render(214, wait=False)
    assert json.loads(route.calls.last.request.content) == {}


def test_render_of_the_same_video_is_there_already(client, api, fake_time):
    api.post(ONE + "/render").mock(return_value=ok(video(paid=True, files=FILES)))
    api.get(ONE).mock(return_value=ok(video(paid=True, files=FILES, lines=LINES)))
    assert client.video_subtitles.render(214).lines
    assert fake_time.sleeps == []


def test_failed_render_and_refusals(client, api):
    api.post(ONE + "/render").mock(side_effect=[
        ok(job("full", paid=True)),
        fail(422, "subtitles", data={"reason": "price_changed",
                                     "price": {"amount": "0.80", "currency": "AZN"}}),
        httpx.Response(422, json={"status": "error", "message": "m", "errors": {"balance": ["m"]},
                                  "data": {"reason": "insufficient_balance", "missing": "0.40",
                                           "currency": "AZN"}})])
    api.get(ONE).mock(return_value=ok(video(paid=True, files={**FILES, "current": False},
                                            error={"code": "failed", "message": None})))
    with pytest.raises(voices_az.JobFailedError, match="failed"):
        client.video_subtitles.render(214)
    with pytest.raises(voices_az.ValidationError) as exc:
        client.video_subtitles.render(214, price="0.60")
    assert exc.value.data["reason"] == "price_changed"
    with pytest.raises(voices_az.InsufficientBalanceError) as low:
        client.video_subtitles.render(214)
    assert low.value.missing == Decimal("0.40")


def test_download(client, api, tmp_path):
    api.get(ONE).mock(side_effect=[ok(video(files=FILES)), ok(video(files=FILES)), ok(video())])
    mp4 = api.get(FILES["video_url"]).mock(return_value=httpx.Response(200, content=b"mp4"))
    api.get(FILES["srt_url"]).mock(return_value=httpx.Response(200, content=b"1\n"))
    path = client.video_subtitles.download(214, tmp_path)
    assert path.name == "voices-subtitles-214.mp4" and path.read_bytes() == b"mp4"
    assert "X-API-KEY" not in mp4.calls.last.request.headers
    srt = client.video_subtitles.download(214, tmp_path / "a.srt", format="srt")
    assert srt.read_bytes() == b"1\n"
    with pytest.raises(voices_az.VoicesError, match="render"):
        client.video_subtitles.download(214, tmp_path)
    with pytest.raises(ValueError):
        client.video_subtitles.download(214, tmp_path, format="ass")


async def test_async_flow(aclient, api, tmp_path):
    api.post(ROOT).mock(return_value=ok(job("recognise", status="recognising")))
    api.post(ONE + "/render").mock(return_value=ok(job("full", paid=True)))
    api.get(ONE).mock(return_value=ok(video(paid=True, files=FILES, lines=LINES)))
    api.get(FILES["vtt_url"]).mock(return_value=httpx.Response(200, content=b"WEBVTT"))
    made = await aclient.video_subtitles.create(b"x", language="az")
    done = await aclient.video_subtitles.render(made.id, price=made.price)
    path = await aclient.video_subtitles.download(done.id, tmp_path / "a.vtt", format="vtt")
    assert path.read_bytes() == b"WEBVTT"
