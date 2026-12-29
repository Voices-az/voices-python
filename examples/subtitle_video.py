"""Put subtitles on a video and save it, together with an SRT file.

    export VOICES_API_KEY=vz_live_...
    python examples/subtitle_video.py clip.mp4 --language az -o subtitled.mp4 --srt clip.srt

Recognition and the preview are free; rendering the whole video charges your balance (the
price is printed before you confirm). Downloading a rendered video is free.
"""

from __future__ import annotations

import argparse
import sys

import voices_az


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("source", help="mp4 or mov file, or a YouTube link")
    parser.add_argument("--language", default="az", help="language spoken (default: az)")
    parser.add_argument("--preset", help="look of the subtitles, for example box or plate")
    parser.add_argument("-o", "--output", default="subtitled.mp4", help="where to save the mp4")
    parser.add_argument("--srt", help="also save SRT subtitles to this path")
    parser.add_argument("--yes", action="store_true", help="do not ask before charging")
    args = parser.parse_args()

    def progress(video: voices_az.types.SubtitleVideo) -> None:
        if video.job:
            print(f"  {video.job.kind} {video.job.percentage or 0}%", file=sys.stderr)

    is_link = args.source.startswith(("http://", "https://"))
    with voices_az.Client() as client:
        video = client.video_subtitles.create(
            None if is_link else args.source,
            youtube_url=args.source if is_link else None,
            language=args.language,
            on_progress=progress,
        )
        print(video.text)

        if args.preset:
            client.video_subtitles.update(video.id,
                                          style={**video.style, "preset": args.preset})
        video = client.video_subtitles.preview(video.id, on_progress=progress)
        if video.preview:
            print(f"Preview: {video.preview.url}")

        price = f"{video.price.amount} {video.price.currency}" if video.price else "unknown"
        if not args.yes and input(f"Render the whole video for {price}? [y/N] ") != "y":
            print(f"Stopped. Video {video.id} stays in your list.")
            return 0

        try:
            client.video_subtitles.render(video.id, price=video.price,  # charges the balance
                                          on_progress=progress)
        except voices_az.InsufficientBalanceError as exc:
            print(f"Not enough balance: {exc.missing} {exc.currency} missing.", file=sys.stderr)
            return 1

        print(f"Saved {client.video_subtitles.download(video.id, args.output)}")
        if args.srt:
            print(f"Saved {client.video_subtitles.download(video.id, args.srt, format='srt')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
