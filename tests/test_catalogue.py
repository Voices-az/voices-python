from __future__ import annotations

from decimal import Decimal

import pytest

from voices_az.types import Emotion, VoiceTier

from .conftest import LANGUAGES, ok


def voice(i: int) -> dict:
    return {"id": i, "full_name": f"Voice {i}", "gender": {"id": 1, "title": "Woman"},
            "age": 29, "is_public": True, "is_rent": False, "price": None,
            "created_at": "2025-02-11 10:04:21", "image": "https://x/i.png",
            "source": "https://x/s.mp3", "languages": [LANGUAGES[0]], "favorite": False}


def test_languages_are_cached(client, api):
    route = api.get("/languages").mock(return_value=ok({"languages": [*LANGUAGES, "junk"]}))
    first = client.languages.list()
    second = client.languages.list()
    assert [x.code for x in first] == ["az", "en", "ru"]
    assert first == second
    assert route.call_count == 1
    client.languages.list(refresh=True)
    assert route.call_count == 2


def test_voices_list(client, api):
    route = api.get("/get-voices/2").mock(return_value=ok({"voices": [voice(41)]}))
    found = client.voices.list(page=2, language=6, gender="male", title="Ay")
    assert found[0].id == 41 and found[0].gender.id == 1 and found[0].age == 29
    assert found[0].languages[0].code == "az"
    assert found[0].raw["image"] == "https://x/i.png"
    params = route.calls.last.request.url.params
    assert params["language_id"] == "6" and params["gender"] == "2" and params["title"] == "Ay"


def test_voice_emotions(client, api):
    api.get("/get-voices/1").mock(return_value=ok({"voices": [
        {**voice(41), "emotions": ["sad", "happy"]},
        {**voice(58), "emotions": []},
        voice(60),  # a server that does not report emotions
        {**voice(61), "emotions": ["whisper", None, 3, ""]},
    ]}))
    found = client.voices.list()
    assert found[0].emotions == ["sad", "happy"]
    assert Emotion.SAD in found[0].emotions and Emotion.ANGRY not in found[0].emotions
    assert found[1].emotions == [] and found[2].emotions == []
    assert found[3].emotions == ["whisper"]


@pytest.mark.parametrize("gender,expected", [("female", "1"), ("F", "1"), (2, "2"),
                                             (None, None)])
def test_voice_gender_values(client, api, gender, expected):
    route = api.get("/get-voices/1").mock(return_value=ok({"voices": []}))
    client.voices.list(gender=gender)
    assert route.calls.last.request.url.params.get("gender") == expected


def test_voice_bad_gender_and_page(client):
    with pytest.raises(ValueError):
        client.voices.list(gender="other")
    with pytest.raises(ValueError):
        client.voices.list(gender=3)
    with pytest.raises(ValueError):
        client.voices.list(page=0)


def meta(current, last, total):
    return {"current_page": current, "last_page": last, "per_page": 24, "total": total}


def test_voices_iter_walks_pages_by_meta(client, api):
    api.get("/get-voices/1").mock(return_value=ok({"voices": [voice(i) for i in range(24)],
                                                   "meta": meta(1, 2, 29)}))
    api.get("/get-voices/2").mock(return_value=ok({"voices": [voice(i) for i in range(24, 29)],
                                                   "meta": meta(2, 2, 29)}))
    ids = [v.id for v in client.voices.iter()]
    assert ids == list(range(29))


def test_voices_iter_stops_at_last_page_even_when_it_is_full(client, api):
    first = api.get("/get-voices/1").mock(return_value=ok({
        "voices": [voice(i) for i in range(24)], "meta": meta(1, 1, 24)}))
    second = api.get("/get-voices/2").mock(return_value=ok({"voices": []}))
    assert len(list(client.voices.iter())) == 24
    assert first.call_count == 1 and second.call_count == 0


def test_voices_iter_without_meta_falls_back_to_the_page_size(client, api):
    api.get("/get-voices/1").mock(return_value=ok({"voices": [voice(i) for i in range(24)]}))
    api.get("/get-voices/2").mock(return_value=ok({"voices": [voice(i) for i in range(24, 25)]}))
    assert [v.id for v in client.voices.iter()] == list(range(25))


def test_voices_iter_stops_on_empty_page(client, api):
    api.get("/get-voices/1").mock(return_value=ok({"voices": [voice(i) for i in range(24)]}))
    third = api.get("/get-voices/2").mock(return_value=ok({"voices": []}))
    assert len(list(client.voices.iter(max_pages=5))) == 24
    assert third.call_count == 1


def test_voices_iter_stops_when_a_page_repeats(client, api):
    """Servers before 2026-10-15 answered every page number with the first page."""
    def same(_request):
        return ok({"voices": [voice(i) for i in range(24)]})

    first = api.get("/get-voices/1").mock(side_effect=same)
    second = api.get("/get-voices/2").mock(side_effect=same)
    third = api.get("/get-voices/3").mock(side_effect=same)
    assert len(list(client.voices.iter(max_pages=50))) == 24
    assert (first.call_count, second.call_count, third.call_count) == (1, 1, 0)


def test_voices_page_reports_pagination(client, api):
    api.get("/get-voices/2").mock(return_value=ok({"voices": [voice(30)], "meta": meta(2, 3, 61)}))
    page = client.voices.page(page=2)
    assert [v.id for v in page] == [30]
    assert (page.current_page, page.last_page, page.per_page, page.total) == (2, 3, 24, 61)
    assert page.has_more


def test_services(client, api):
    api.get("/services").mock(return_value=ok({"services": [
        {"id": 1, "slug": "text-to-speech", "title": "Text to speech",
         "price": {"amount": "0.30", "currency": "AZN"}},
        {"id": 5, "slug": "dubbing", "price": {"amount": "0.50", "currency": "AZN"},
         "prices": {"auto_emotion_per_min": {"amount": "0.05", "currency": "AZN"}}},
    ]}))
    services = client.services.list()
    assert services[0].price.amount == Decimal("0.30")
    assert services[1].prices["auto_emotion_per_min"].amount == Decimal("0.05")

    api.get("/service/dubbing").mock(return_value=ok({
        "service": {"id": 5, "slug": "dubbing", "price": {"amount": "0.50", "currency": "AZN"},
                    "prices": {"auto_emotion_per_min": None}, "limits": {"max_mb": 100}},
        "filters": {}, "projects": {}}))
    dubbing = client.services.get("dubbing")
    assert dubbing.slug == "dubbing" and dubbing.limits == {"max_mb": 100}
    assert dubbing.prices["auto_emotion_per_min"] is None


def test_balance_and_transactions(client, api):
    api.get("/customer/balance").mock(return_value=ok({"balance": {"amount": 12.4,
                                                                   "currency": "AZN"}}))
    assert client.account.balance().amount == Decimal("12.4")

    route = api.get("/customer/transactions").mock(return_value=ok({
        "data": [{"id": 9182, "amount": "-0.60", "currency": "AZN", "balance_snapshot": "11.80",
                  "description": "Charge for text to speech", "operation_type": "Withdrawal",
                  "balance_type": "Deposit", "status": "Completed",
                  "created_at": "2026-09-10 18:22:07"}],
        "links": {"next": "…"},
        "meta": {"current_page": 1, "from": 1, "last_page": 4, "per_page": 20, "to": 20,
                 "total": 71}}))
    page = client.account.transactions()
    tx = page.items[0]
    assert tx.amount == Decimal("-0.60") and tx.balance_snapshot == Decimal("11.80")
    assert tx.operation_type == "Withdrawal"
    assert page.has_more and page.total == 71 and page.last_page == 4
    assert route.calls.last.request.url.params["page"] == "1"
    with pytest.raises(ValueError):
        client.account.transactions(page=0)


def test_languages_of_one_service(client, api):
    kazakh = {"id": 90, "code": "kk", "title": "Kazakh", "beta": True}
    general = [{**x, "beta": False} for x in LANGUAGES]

    def answer(request):
        service = request.url.params.get("service")
        return ok({"languages": [*general, kazakh] if service else LANGUAGES})

    route = api.get("/languages").mock(side_effect=answer)
    assert [x.code for x in client.languages.list()] == ["az", "en", "ru"]
    assert client.languages.list()[0].beta is None
    beta = {x.code: x.beta for x in client.languages.list(service="speech-to-text")}
    assert beta == {"az": False, "en": False, "ru": False, "kk": True}
    assert route.call_count == 2  # each list is cached on its own

    # A code is looked up among the languages of the service it is used with.
    synth = api.post("/services/text-to-speech/synthesize").mock(
        return_value=ok({"request_id": "r", "project": 3}))
    client.tts.synthesize("Sälem", voice=200, language="kk", wait=False)
    assert b'"language_id":90' in synth.calls.last.request.content.replace(b" ", b"")
    recognize = api.post("/services/speech-to-text/recognize").mock(
        return_value=ok({"project_id": 9}))
    client.stt.recognize(youtube_url="https://youtu.be/x", language="kk", wait=False)
    assert b"language_id=90" in recognize.calls.last.request.read()
    voices = api.get("/get-voices/1").mock(return_value=ok({"voices": []}))
    client.voices.list(language="kk")
    assert voices.calls.last.request.url.params["language_id"] == "90"
    with pytest.raises(ValueError, match="kk"):
        client.dubbing.create(youtube_url="https://youtu.be/x", target_language="kk")


def test_voice_tier_character_and_availability(client, api):
    route = api.get("/get-voices/1").mock(return_value=ok({"voices": [
        {**voice(41), "tier": "standard", "character": False, "available": True,
         "available_at": None},
        {**voice(70), "tier": "premium", "character": True, "available": False,
         "available_at": "2026-12-29T18:00:00+04:00",
         "price": {"amount": "0.10", "currency": "AZN"}},
        voice(60),  # a server that does not report them
    ]}))
    standard, premium, old = client.voices.list()
    assert standard.tier == VoiceTier.STANDARD and standard.available is True
    assert standard.character is False and standard.available_at is None
    assert premium.tier == VoiceTier.PREMIUM and premium.available is False
    assert premium.character is True and premium.available_at.startswith("2026-12-29")
    assert old.tier is None and old.character is None and old.available is None
    params = route.calls.last.request.url.params
    assert "tier" not in params and "character" not in params

    list(client.voices.iter(tier="premium", character=True))
    params = route.calls.last.request.url.params
    assert params["tier"] == "premium" and params["character"] == "1"


def test_service_billing_and_degressive_rule(client, api):
    api.get("/service/dubbing").mock(return_value=ok({"service": {
        "id": 5, "slug": "dubbing", "price": {"amount": "1.00", "currency": "AZN"},
        "customer_price": {"amount": "0.80", "currency": "AZN"},
        "prices": {"auto_emotion_per_min": {"amount": "0.05", "currency": "AZN"},
                   "degressive": {"full_rate_minutes": 2, "rest_rate_factor": "0.5"}},
        "billing": {"per_second": True, "min_charge": "0.50", "regen_min_charge": "0.05"}}}))
    dubbing = client.services.get("dubbing")
    assert dubbing.customer_price.amount == Decimal("0.80")
    assert dubbing.billing.per_second and dubbing.billing.min_charge == Decimal("0.50")
    assert dubbing.billing.regen_min_charge == Decimal("0.05")
    assert dubbing.degressive.full_rate_minutes == 2
    assert dubbing.degressive.rest_rate_factor == Decimal("0.5")
    assert set(dubbing.prices) == {"auto_emotion_per_min"}

    api.get("/service/text-to-speech").mock(return_value=ok({"service": {
        "slug": "text-to-speech", "billing": {"per_second": False, "min_charge": None}}}))
    tts = client.services.get("text-to-speech")
    assert tts.degressive is None and tts.billing.min_charge is None
    assert tts.billing.per_second is False and tts.customer_price is None
