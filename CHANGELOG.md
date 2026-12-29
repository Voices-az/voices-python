# Changelog

## 0.5.3 - 2026-12-29

Fixed:

- `tts.generate()` on a project that was not changed since its last run now describes the
  audio made before: `preview_url`, `duration` and `blocks` are filled (one more request, to
  read the project). A project without blocks raises `VoicesError` and no longer reads as
  `COMPLETED`.

## 0.5.2 - 2026-12-29

Fixed:

- `tts.generate()` on a project that was not changed since its last run: the API starts no
  new run, and the result is now `COMPLETED` at once with an empty `request_id`. Before,
  `wait=True` raised `ValueError` and `wait=False` reported `IN_PROGRESS`.
- `video_subtitles.recognise()` on a paid video whose files are not there yet now raises
  `JobFailedError` when the new recognition fails. Before, it returned the video with its old
  lines as if it had worked.
- `meeting_minutes.create()` raises `JobFailedError` (`status == "none"`) when the recording
  was recognised again while the minutes were being made. Before, it returned a `Meeting`
  without minutes. Nothing is charged in that case.
- `date=` of `meeting_minutes.create()` and `update()` takes a `datetime.datetime` as well:
  its day is sent.

## 0.5.1 - 2026-12-29

Fixed:

- An API call no longer follows a redirect, also when you pass your own `http_client` with
  `follow_redirects=True`. The API key is sent to the API host only. The default client
  already behaved this way. Downloads of finished files are unchanged.

## 0.5.0 - 2026-12-29

Two new services, and the already covered ones follow the Voices.az API of December 2026.

Added:

- `client.video_subtitles`: subtitles drawn on a video, and as `srt` / `vtt`. `create()`,
  `update()`, `preview()`, `render()` (**charges the balance**), `download()`, `wait()`,
  `recognise()`, `get()`, `list_videos()`, `delete()`, `options()`, `enabled()`.
- `client.meeting_minutes`: a summary, topics, decisions, tasks and questions from a finished
  speech-to-text project. `get()`, `create()` (**charges the balance** when the minutes are
  ready), `update()`, `download()` (`docx`, `txt`), `wait()`, `options()`, `enabled()`.
- Kazakh, Georgian and Tatar, for the services that have them:
  `languages.list(service="text-to-speech")` and `languages.list(service="speech-to-text")`.
  Their codes work in `client.tts`, `client.voices` and (Kazakh and Georgian) `client.stt`.
  `Language.beta`.
- `Voice.tier` (`standard` / `premium`, see `types.VoiceTier`), `Voice.character`,
  `Voice.available` and `Voice.available_at`; `voices.list()`, `voices.page()` and
  `voices.iter()` take `tier` and `character`.
- `Service.customer_price`, `Service.billing` and `Service.degressive`.
- `Transcript.no_speech`, `Transcript.unpaid` and `Segment.needs_check`.
- `Synthesis.preview_seconds`; `DubbingStatus.error_code` and `DubbingStatus.message`.
- `Client(language=...)` takes `kk` and `ka`.
- Examples `subtitle_video.py` and `meeting_minutes.py`.

Changed:

- A language code is looked up in the list of the service it is used with, so a client that
  uses several services may request `GET /languages` once for each of them.
- `Service.prices` holds prices only: the new `degressive` rule of dubbing is in
  `Service.degressive`.
- Documentation: speech-to-text is charged when the text is ready, not when recognition
  starts. The balance still has to cover it at the start.

API notes, no SDK change needed:

- Audio is billed by the second with a minimum for each paid action (`Service.billing`), no
  longer by whole minutes.
- While a premium voice cannot be offered, synthesis with it raises `ValidationError` with
  `type == "premium_voice_unavailable"`; nothing is charged.

Coming soon: audio advert, audiobook, phone voice (IVR), voice by description and website
reader. They are available in the web panel today and are not in the SDK yet.

## 0.4.0 - 2026-12-09

Follows the Voices.az API update of 2026-12-09: the audio of a text-to-speech run can be
exported the moment it is ready. The new flag is sent only when you pass it, so calls
without it work against any API version.

- `tts.synthesize(export=True)`: the finished result carries the downloadable file, and no
  separate `tts.export()` call is needed. **This charges the balance**, by the same rules
  as `tts.export()`; polling the same run again returns the same file and does not charge
  twice.
- `Synthesis.file`, `Synthesis.free` and `Synthesis.outdated` - what `tts.export()`
  returns, filled for a run started with `export=True`. When the export is refused (for
  example the balance is too low) the run is still `COMPLETED`, `file` is `None` and
  `Synthesis.export_error` holds the reason. All four are `None` for a run started without
  the flag.

- Text-to-speech and speech-to-text waits poll once a second during their first 15
  seconds (the API now allows it), then every `poll_interval` seconds as before - a short
  text comes back sooner. A `poll_interval` above 2 is used from the start. Dubbing waits
  are unchanged.

API notes, no SDK change needed:

- While the files of a text-to-speech run are being put together `percentage` stops at
  95; a run is finished when its status is `COMPLETED`, which is what the `wait` helpers
  have always checked.
- Every started minute of audio is charged as a whole minute.

## 0.3.0 - 2026-11-25

Follows the Voices.az API update of 2026-11-25: emotions on text-to-speech blocks. The new
fields are sent only when you pass them, so calls without them work against any API
version.

- `Voice.emotions`: the emotion codes a voice can read with (`sad`, `happy`, `angry`,
  `whisper`); empty when the voice has none or the server does not report it.
- `TTSBlock.emotion` and `TTSBlock.emotion_strength` (`None` when the block has no
  emotion).
- `tts.add_block()`, `tts.synthesize()` and `tts.update_block()` take `emotion` and
  `emotion_strength` (1 weak, the default; 2 medium; 3 strong). In `update_block()` a left
  out `emotion` keeps the block's emotion, `emotion=None` removes it, and
  `emotion_strength` alone changes the strength of the current one.
- New `types.Emotion` (code constants) and `types.EmotionStrength` (`IntEnum`).
- An emotion the voice does not have, or a strength outside 1-3, is refused by the API
  with `ValidationError` (`errors["emotion"]` / `errors["emotion_strength"]`).

API note, no SDK change needed: from the Voices.az server update planned for October 2026,
paginated lists in the standard `links` / `meta` shape (`GET /customer/transactions`)
carry a new integer field `page` in every `meta.links[]` entry (`null` for a previous /
next link that leads nowhere). The SDK builds `Page` from `current_page`, `last_page`,
`per_page` and `total` only, so its behaviour does not change; the new field is visible
in `Page.raw`.

## 0.2.0 - 2026-10-15

Follows the Voices.az API update of 2026-10-15. Deploy order: the API first - this version
sends the new field names below, which older API versions do not know.

- `tts.add_block()` takes `voice`, `language` and `speed`, so a multi-block project can
  mix voices; `tts.update_block()` takes `voice`.
- New `tts.sort_blocks()` and `tts.duplicate_block()`.
- New `voices.page()`: a voice page with its pagination figures (`total`, `last_page`,
  `has_more`). `voices.iter()` follows them, uses the real page size (24), and stops
  instead of looping when a server answers every page with the same voices.
- Dubbing: `DubbingExport.audio_only`; `download()` saves the dubbed mp3 of a project made
  from an audio file (as `.mp3`).
- Wire names: `background_mode="separate"` and the speech-to-text `remove_background`
  field are sent under their public names. The former spelling of `separate` is still
  accepted as input and sent as `separate`.

## 0.1.0 - 2026-10-14

First release.

- `Client` and `AsyncClient` covering every operation of the public Voices.az API:
  text-to-speech, speech-to-text, dubbing, voices, languages, services and the account
  balance.
- Helpers that wait for results: `tts.synthesize()`, `stt.recognize()`,
  `dubbing.wait()`, `dubbing.download()`.
- Typed results and errors, automatic `Idempotency-Key` on paid calls, safe retries,
  streamed uploads and downloads.
