"""Transcribe the recording of a meeting and save its minutes as a document.

    export VOICES_API_KEY=vz_live_...
    python examples/meeting_minutes.py meeting.mp3 --language az --speakers 3 -o minutes.docx

Both steps charge your balance: the recognition at the speech-to-text rate, then the minutes
(their price is printed before you confirm). Run it only on recordings you may use and whose
participants know they are processed.
"""

from __future__ import annotations

import argparse
import sys

import voices_az


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("file", help="audio or video file")
    parser.add_argument("--language", default="az", help="language spoken (default: az)")
    parser.add_argument("--speakers", type=int, default=2, help="number of speakers (1-10)")
    parser.add_argument("--to", help="language of the minutes (default: as spoken)")
    parser.add_argument("-o", "--output", default="minutes.docx",
                        help="where to save the minutes (.docx or .txt)")
    parser.add_argument("--yes", action="store_true", help="do not ask before charging")
    args = parser.parse_args()

    with voices_az.Client() as client:
        try:
            transcript = client.stt.recognize(args.file, language=args.language,
                                              speakers=args.speakers)
            project_id = transcript.project_id

            meeting = client.meeting_minutes.get(project_id)
            if meeting.refused:
                print(f"No minutes for this recording: {meeting.refused}", file=sys.stderr)
                return 1
            for speaker in meeting.speakers:
                print(f"Speaker {speaker.id}: {speaker.sample}")

            quote = meeting.quote.price if meeting.quote else None
            price = f"{quote.amount} {quote.currency}" if quote else "unknown"
            question = (f"Make the minutes for {price}? You confirm that you may use the "
                        "recording and that its participants know it is processed. [y/N] ")
            if not args.yes and input(question) != "y":
                print(f"Stopped. The transcript is project {project_id}.")
                return 0

            meeting = client.meeting_minutes.create(project_id, rights=True, language=args.to,
                                                    price=quote)
        except voices_az.InsufficientBalanceError as exc:
            print(f"Not enough balance: {exc.missing} {exc.currency} missing.", file=sys.stderr)
            return 1

        if meeting.minutes:
            print(meeting.minutes.summary)
            for task in meeting.minutes.tasks:
                print(f"- {task.what} ({task.who or 'nobody named'}, {task.due or 'no date'})")
        file_format = "txt" if args.output.lower().endswith(".txt") else "docx"
        path = client.meeting_minutes.download(project_id, args.output, format=file_format)
        print(f"Saved {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
