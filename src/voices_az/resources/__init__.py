"""API resources (``client.tts``, ``client.stt``, ``client.dubbing``, ...)."""

from .account import Account, AsyncAccount
from .catalogue import AsyncLanguages, AsyncServices, AsyncVoices, Languages, Services, Voices
from .dubbing import AsyncDubbing, Dubbing
from .meeting_minutes import AsyncMeetingMinutes, MeetingMinutes
from .stt import STT, AsyncSTT
from .tts import TTS, AsyncTTS
from .video_subtitles import AsyncVideoSubtitles, VideoSubtitles

__all__ = [
    "TTS",
    "AsyncTTS",
    "STT",
    "AsyncSTT",
    "Dubbing",
    "AsyncDubbing",
    "VideoSubtitles",
    "AsyncVideoSubtitles",
    "MeetingMinutes",
    "AsyncMeetingMinutes",
    "Voices",
    "AsyncVoices",
    "Languages",
    "AsyncLanguages",
    "Services",
    "AsyncServices",
    "Account",
    "AsyncAccount",
]
