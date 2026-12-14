"""Real FFmpeg lavfi integration tests for shortform_video_gates."""

from __future__ import annotations

import io
import json
import os
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout

from shortform_video_gates import (
    check_plate_resolution,
    transcode_reels_compliant,
    verify_av_gate,
)
from shortform_video_gates.cli import main as cli_main


def _make_png(path: str, width: int, height: int) -> None:
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"color=c=navy:s={width}x{height}",
            "-frames:v",
            "1",
            path,
        ],
        check=True,
        capture_output=True,
    )


def _make_av_mp4(
    path: str,
    *,
    width: int = 1080,
    height: int = 1920,
    duration_s: float = 1.5,
    with_audio: bool = True,
    silent_audio: bool = False,
) -> None:
    cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "lavfi",
        "-t",
        f"{duration_s:.2f}",
        "-i",
        f"color=c=teal:s={width}x{height}:r=30",
    ]
    if with_audio:
        a_src = "anullsrc=r=48000:cl=stereo" if silent_audio else "sine=frequency=440:sample_rate=48000"
        cmd.extend(["-f", "lavfi", "-t", f"{duration_s:.2f}", "-i", a_src])
        if not silent_audio:
            cmd.extend(["-af", "aformat=sample_rates=48000:channel_layouts=stereo,volume=4.0"])
        cmd.extend(["-c:a", "aac", "-b:a", "128k"])
    cmd.extend(["-c:v", "libx264", "-pix_fmt", "yuv420p", path])
    subprocess.run(cmd, check=True, capture_output=True)


class ShortformVideoGatesTests(unittest.TestCase):
    def test_check_plate_resolution_passes_hd_and_blocks_low_res(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ok_png = os.path.join(tmp, "plate_hd.png")
            bad_png = os.path.join(tmp, "plate_small.png")
            _make_png(ok_png, 1080, 1920)
            _make_png(bad_png, 400, 400)

            res_ok = check_plate_resolution([ok_png], min_width=1080, min_height=1920)
            self.assertTrue(res_ok["passed"])
            self.assertEqual(res_ok["checked"], 1)

            res_bad = check_plate_resolution([ok_png, bad_png], min_width=1080, min_height=1920)
            self.assertFalse(res_bad["passed"])
            self.assertEqual(len(res_bad["failures"]), 1)
            self.assertEqual(res_bad["failures"][0]["reason"], "below_min_resolution")
            self.assertEqual(res_bad["failures"][0]["width"], 400)

    def test_verify_av_gate_passes_valid_and_rejects_broken_streams(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            good = os.path.join(tmp, "good.mp4")
            no_audio = os.path.join(tmp, "silent_stream.mp4")
            dead_audio = os.path.join(tmp, "dead_audio.mp4")
            wrong_res = os.path.join(tmp, "wrong_res.mp4")

            _make_av_mp4(good, width=1080, height=1920, duration_s=1.5, with_audio=True)
            _make_av_mp4(no_audio, width=1080, height=1920, duration_s=1.5, with_audio=False)
            _make_av_mp4(dead_audio, width=1080, height=1920, duration_s=1.5, with_audio=True, silent_audio=True)
            _make_av_mp4(wrong_res, width=640, height=360, duration_s=1.5, with_audio=True)

            good_res = verify_av_gate(good)
            self.assertTrue(good_res["passed"], good_res["errors"])

            self.assertFalse(verify_av_gate(no_audio, require_audio=True)["passed"])
            self.assertFalse(verify_av_gate(dead_audio, require_audio=True)["passed"])
            self.assertFalse(verify_av_gate(wrong_res)["passed"])

    def test_transcode_reels_compliant_normalizes_landscape_source(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "landscape.mp4")
            out = os.path.join(tmp, "reels.mp4")
            _make_av_mp4(src, width=640, height=360, duration_s=1.4, with_audio=True)

            tx = transcode_reels_compliant(src, out, require_audio=True)
            self.assertTrue(tx["verification"]["passed"], tx["verification"]["errors"])
            probe = tx["verification"]["probe"]
            self.assertEqual(probe["width"], 1080)
            self.assertEqual(probe["height"], 1920)
            self.assertEqual(probe["video_codec"], "h264")
            self.assertEqual(probe["pix_fmt"], "yuv420p")
            self.assertEqual(probe["audio_codec"], "aac")
            self.assertEqual(probe["sample_rate"], 48000)

    def test_cli_exit_codes_and_json_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ok_png = os.path.join(tmp, "ok.png")
            bad_png = os.path.join(tmp, "bad.png")
            _make_png(ok_png, 1080, 1920)
            _make_png(bad_png, 320, 240)

            buf_ok = io.StringIO()
            with redirect_stdout(buf_ok):
                rc_ok = cli_main(["check-plates", ok_png])
            self.assertEqual(rc_ok, 0)
            self.assertTrue(json.loads(buf_ok.getvalue())["passed"])

            buf_fail = io.StringIO()
            with redirect_stdout(buf_fail):
                rc_fail = cli_main(["check-plates", bad_png])
            self.assertEqual(rc_fail, 2)
            self.assertFalse(json.loads(buf_fail.getvalue())["passed"])


if __name__ == "__main__":
    unittest.main()
