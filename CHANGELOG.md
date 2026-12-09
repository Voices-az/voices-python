# Changelog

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
