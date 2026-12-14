"""Command-line interface for shortform-video-gates."""

from __future__ import annotations

import argparse
import json
import sys

from .gates import check_plate_resolution, transcode_reels_compliant, verify_av_gate


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="shortform-video-gates")
    sub = parser.add_subparsers(dest="command", required=True)

    p_plates = sub.add_parser("check-plates", help="Check image/video plates against minimum resolution")
    p_plates.add_argument("paths", nargs="+")
    p_plates.add_argument("--min-width", type=int, default=1080)
    p_plates.add_argument("--min-height", type=int, default=1920)

    p_verify = sub.add_parser("verify", help="Verify video dimensions, codec, file size, and audio loudness")
    p_verify.add_argument("video_path")
    p_verify.add_argument("--width", type=int, default=1080)
    p_verify.add_argument("--height", type=int, default=1920)
    p_verify.add_argument("--max-size-mb", type=float, default=30.0)
    p_verify.add_argument("--min-mean-db", type=float, default=-26.0)
    p_verify.add_argument("--no-audio", action="store_true")

    p_tx = sub.add_parser("transcode", help="Transcode video to Meta/Instagram Reels compliant MP4")
    p_tx.add_argument("input_path")
    p_tx.add_argument("output_path")
    p_tx.add_argument("--width", type=int, default=1080)
    p_tx.add_argument("--height", type=int, default=1920)
    p_tx.add_argument("--fps", type=int, default=30)
    p_tx.add_argument("--crf", type=int, default=20)
    p_tx.add_argument("--max-size-mb", type=float, default=30.0)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "check-plates":
        report = check_plate_resolution(args.paths, min_width=args.min_width, min_height=args.min_height)
        print(json.dumps(report, indent=2))
        return 0 if report["passed"] else 2

    if args.command == "verify":
        report = verify_av_gate(
            args.video_path,
            expected_width=args.width,
            expected_height=args.height,
            max_size_mb=args.max_size_mb,
            min_mean_db=args.min_mean_db,
            require_audio=not args.no_audio,
        )
        print(json.dumps(report, indent=2))
        return 0 if report["passed"] else 2

    if args.command == "transcode":
        report = transcode_reels_compliant(
            args.input_path,
            args.output_path,
            width=args.width,
            height=args.height,
            fps=args.fps,
            crf=args.crf,
            max_size_mb=args.max_size_mb,
        )
        print(json.dumps(report, indent=2))
        return 0 if report["verification"]["passed"] else 2

    return 1


if __name__ == "__main__":
    sys.exit(main())
