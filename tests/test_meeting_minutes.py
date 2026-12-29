from __future__ import annotations

import datetime
import io
import json
from decimal import Decimal

import httpx
import pytest

import voices_az
from voices_az.types import Meeting, MeetingItem, MeetingTask, MeetingTopic

from .conftest import API_KEY, fail, ok

ROOT = "/services/meeting-minutes"
ONE = ROOT + "/5830"
MINUTES = {
    "language": "en", "title": "Opening of the new website", "date": "2026-12-25",
    "speakers": [{"id": 1, "name": "Leyla"}, {"id": 2, "name": None}],
    "participants": ["Leyla", "Orkhan"], "summary": "The opening was moved.",
    "topics": [{"id": "t1", "title": "Readiness", "points": ["The design is ready."],
                "time": 0.4}],
    "decisions": [{"id": "d1", "text": "The website opens in February.", "time": 14.9}],
    "tasks": [{"id": "k1", "what": "Write the texts", "who": "Orkhan", "due": "by Friday",
               "time": 31.8}, {"id": "k2", "what": "Send the pictures", "who": None,
                               "due": None, "time": 31.8}],
    "questions": [{"id": "q1", "text": "Who asks about the price?", "time": 41}],
    "paid_at": "2026-12-25T10:00:00+04:00", "outdated": False,
}


def meeting(state: str = "ready", minutes=MINUTES, **extra) -> dict:
    data = {
        "project_id": 5830, "state": state, "progress": None, "refused": None, "language": "en",
        "languages": ["en", "az"], "seconds": 600,
        "speakers": [{"id": 1, "name": None, "sample": "Hello, everybody.", "time": 0.4}],
        "quote": {"price": {"amount": "1.00", "currency": "AZN"}, "repeat": False,
                  "repeats_left": 0},
        "last": None, "minutes": minutes,
    }
    data.update(extra)
    return {"meeting": data}


def test_enabled_and_options(client, api):
    api.get(ROOT + "/status").mock(side_effect=[ok({"enabled": True}), fail(404, "not_found")])
    assert client.meeting_minutes.enabled() is True
    assert client.meeting_minutes.enabled() is False
    api.get(ROOT + "/options").mock(return_value=ok({
        "languages": [{"code": "az", "title": "Azerbaijani"}],
        "price": {"per_minute": {"amount": "0.10", "currency": "AZN"},
                  "minimum": {"amount": "0.50", "currency": "AZN"}},
        "free_repeats": 3, "formats": ["docx", "txt"], "email_verified": True}))
    options = client.meeting_minutes.options()
    assert options.languages[0].title == "Azerbaijani" and options.languages[0].beta is None
    assert options.per_minute.amount == Decimal("0.10") and options.free_repeats == 3
    assert options.formats == ["docx", "txt"] and options.email_verified


def test_get_before_the_minutes(client, api):
    api.get(ONE).mock(return_value=ok(meeting("none", None, refused="too_short")))
    found = client.meeting_minutes.get(5830)
    assert isinstance(found, Meeting) and found.state == "none" and found.minutes is None
    assert found.refused == "too_short" and found.quote.price.amount == Decimal("1.00")
    assert found.speakers[0].sample == "Hello, everybody." and found.seconds == 600


def test_create_waits(client, api, fake_time):
    running = meeting("processing", None, progress={"elapsed": 3, "expected": 40})
    start = api.post(ONE).mock(return_value=ok(running))
    api.get(ONE).mock(side_effect=[ok(running), ok(meeting())])
    seen = []
    found = client.meeting_minutes.get(5830)
    api.get(ONE).mock(side_effect=[ok(running), ok(meeting())])
    done = client.meeting_minutes.create(
        5830, rights=True, language="EN", date=datetime.date(2026, 12, 25),
        names={1: "Leyla", 2: "Orkhan"}, price=found.quote.price, on_progress=seen.append)
    assert json.loads(start.calls.last.request.content) == {
        "language": "en", "date": "2026-12-25", "names": {"1": "Leyla", "2": "Orkhan"},
        "price": "1.00", "rights": True}
    assert start.calls.last.request.headers["Idempotency-Key"]
    assert fake_time.sleeps == [2.0, 2.0]
    assert seen[0].progress.elapsed == 3 and seen[0].progress.expected == 40
    minutes = done.minutes
    assert minutes.summary == "The opening was moved." and not minutes.outdated
    assert minutes.topics[0].points == ["The design is ready."]
    assert minutes.decisions[0].time == 14.9 and minutes.questions[0].time == 41
    assert minutes.tasks[0].due == "by Friday" and minutes.tasks[1].who is None
    assert minutes.speakers[1].name is None


def test_create_without_waiting(client, api):
    api.post(ONE).mock(return_value=ok(meeting("processing", None)))
    assert client.meeting_minutes.create(5830, rights=True, wait=False).state == "processing"


def test_rights_have_to_be_confirmed(client, api):
    route = api.post(ONE).mock(return_value=ok(meeting()))
    with pytest.raises(ValueError, match="rights"):
        client.meeting_minutes.create(5830, rights=False)
    with pytest.raises(TypeError):
        client.meeting_minutes.create(5830)
    assert route.call_count == 0


@pytest.mark.parametrize("state", ["failed", "unpaid"])
def test_a_run_without_minutes(client, api, state):
    api.post(ONE).mock(return_value=ok(meeting("processing", None)))
    api.get(ONE).mock(return_value=ok(meeting(state, None)))
    with pytest.raises(voices_az.JobFailedError, match="Nothing was charged") as exc:
        client.meeting_minutes.create(5830, rights=True)
    assert exc.value.status == state and exc.value.project_id == 5830
    assert exc.value.result.state == state


def test_a_run_replaced_by_a_new_recognition(client, api):
    api.post(ONE).mock(return_value=ok(meeting("processing", None)))
    get = api.get(ONE).mock(return_value=ok(meeting("none", None)))
    with pytest.raises(voices_az.JobFailedError, match="recognised again") as exc:
        client.meeting_minutes.create(5830, rights=True)
    assert exc.value.status == "none" and exc.value.result.minutes is None
    # A bare wait() on a project that has no minutes is not a failure.
    assert client.meeting_minutes.wait(5830).state == "none"
    assert get.call_count == 2


def test_a_datetime_is_sent_as_its_day(client, api):
    moment = datetime.datetime(2026, 12, 25, 14, 30)
    start = api.post(ONE).mock(return_value=ok(meeting()))
    client.meeting_minutes.create(5830, rights=True, date=moment, wait=False)
    assert json.loads(start.calls.last.request.content)["date"] == "2026-12-25"
    change = api.route("PATCH", ONE).mock(return_value=ok(meeting()))
    client.meeting_minutes.update(5830, date=moment)
    assert json.loads(change.calls.last.request.content) == {"date": "2026-12-25"}
    client.meeting_minutes.update(5830, date=None)
    assert json.loads(change.calls.last.request.content) == {"date": None}


def test_wait_timeout(client, api):
    api.get(ONE).mock(return_value=ok(meeting("processing", None)))
    with pytest.raises(voices_az.TimeoutError) as exc:
        client.meeting_minutes.wait(5830, wait_timeout=3)
    assert exc.value.project_id == 5830


def test_refusal(client, api):
    api.post(ONE).mock(return_value=fail(422, "meeting_minutes", data={
        "reason": "price_changed", "price": "1.20"}))
    with pytest.raises(voices_az.ValidationError) as exc:
        client.meeting_minutes.create(5830, rights=True, price="1.00")
    assert exc.value.type == "meeting_minutes" and exc.value.data["price"] == "1.20"


def test_update(client, api):
    route = api.route("PATCH", ONE).mock(return_value=ok(meeting()))
    minutes = Meeting.from_dict(meeting()["meeting"]).minutes
    client.meeting_minutes.update(
        5830, title="T", date=None, names={2: "Orkhan", 1: None}, participants=["Leyla"],
        summary="", topics=[*minutes.topics, MeetingTopic("Money", ["None yet."])],
        decisions=[], tasks=[*minutes.tasks, MeetingTask("Call back")],
        questions=[MeetingItem("Why?"), {"id": "q1", "text": "Who?"}])
    assert json.loads(route.calls.last.request.content) == {
        "title": "T", "date": None, "names": {"2": "Orkhan", "1": None},
        "participants": ["Leyla"], "summary": "",
        "topics": [{"id": "t1", "title": "Readiness", "points": ["The design is ready."]},
                   {"title": "Money", "points": ["None yet."]}],
        "decisions": [],
        "tasks": [{"id": "k1", "what": "Write the texts", "who": "Orkhan", "due": "by Friday"},
                  {"id": "k2", "what": "Send the pictures", "who": None, "due": None},
                  {"what": "Call back", "who": None, "due": None}],
        "questions": [{"text": "Why?"}, {"id": "q1", "text": "Who?"}]}
    client.meeting_minutes.update(5830, decisions=minutes.decisions)
    assert json.loads(route.calls.last.request.content) == {
        "decisions": [{"id": "d1", "text": "The website opens in February."}]}
    client.meeting_minutes.update(5830, date="2026-12-26")
    assert json.loads(route.calls.last.request.content) == {"date": "2026-12-26"}
    with pytest.raises(ValueError):
        client.meeting_minutes.update(5830)


def test_download_is_authenticated_and_retried(client, api, tmp_path, fake_time):
    route = api.get(ONE + "/file").mock(side_effect=[
        httpx.Response(503), fail(429, "rate_limited", headers={"Retry-After": "3"}),
        httpx.ReadError("cut"), httpx.Response(200, content=b"PK")])
    client.max_retries = 3
    path = client.meeting_minutes.download(5830, tmp_path)
    assert path.name == "voices-minutes-5830.docx" and path.read_bytes() == b"PK"
    assert fake_time.sleeps[1] == 3.0
    request = route.calls.last.request
    assert request.headers["X-API-KEY"] == API_KEY
    assert dict(request.url.params) == {"format": "docx"}


def test_download_options_and_errors(client, api, tmp_path):
    route = api.get(ONE + "/file").mock(side_effect=[
        httpx.Response(200, content=b"text"),
        fail(422, "meeting_minutes", data={"reason": "not_ready"}),
        httpx.Response(302, headers={"Location": "https://elsewhere.test/x"}),
        fail(429, "rate_limited", headers={"Retry-After": "600"})])
    buffer = io.BytesIO()
    assert client.meeting_minutes.download(5830, buffer, format="txt", transcript=True,
                                           brand=False) == 4
    assert buffer.getvalue() == b"text"
    assert dict(route.calls.last.request.url.params) == {
        "format": "txt", "transcript": "true", "brand": "false"}
    target = tmp_path / "m.docx"
    with pytest.raises(voices_az.ValidationError) as exc:
        client.meeting_minutes.download(5830, target)
    assert exc.value.data["reason"] == "not_ready" and not target.exists()
    # The key must never follow a redirect to another host.
    with pytest.raises(voices_az.APIStatusError) as redirect:
        client.meeting_minutes.download(5830, target)
    assert redirect.value.status_code == 302 and not target.exists()
    with pytest.raises(voices_az.RateLimitError):
        client.meeting_minutes.download(5830, target)
    with pytest.raises(ValueError):
        client.meeting_minutes.download(5830, target, format="pdf")
    assert route.call_count == 4


async def test_async_flow(aclient, api, tmp_path):
    api.post(ONE).mock(return_value=ok(meeting("processing", None)))
    api.get(ONE).mock(return_value=ok(meeting()))
    file = api.get(ONE + "/file").mock(side_effect=[
        httpx.Response(503), httpx.Response(200, content=b"PK"), fail(404, "not_found")])
    done = await aclient.meeting_minutes.create(5830, rights=True)
    assert done.minutes.title == "Opening of the new website"
    path = await aclient.meeting_minutes.download(5830, tmp_path / "m.docx")
    assert path.read_bytes() == b"PK"
    assert file.calls.last.request.headers["X-API-KEY"] == API_KEY
    with pytest.raises(voices_az.NotFoundError):
        await aclient.meeting_minutes.download(5830, tmp_path / "n.docx")
