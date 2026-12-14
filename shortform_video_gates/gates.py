"""FFmpeg/FFprobe quality gates and Meta/Instagram Reels MP4 transcoder."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess


def resolve_binary(name: str, override: str | None = None) -> str:
    """Resolve an executable path via explicit override or PATH lookup."""
    candidate = override or shutil.which(name)
    if not candidate:
        raise FileNotFoundError(f"Required executable '{name}' not found on PATH.")
    return candidate


def _run_checked(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"Command failed ({proc.returncode}): {' '.join(cmd)}\n{proc.stderr.strip()}")
    return proc


def probe_media(
    media_path: str,
    *,
    measure_loudness: bool = True,
    ffmpeg_bin: str | None = None,
    ffprobe_bin: str | None = None,
) -> dict[str, object]:
    """Probe container, video/audio stream metadata, and optional volumedetect loudness."""
    if not os.path.isfile(media_path):
        raise FileNotFoundError(f"Media file not found: {media_path}")
    ffprobe = resolve_binary("ffprobe", ffprobe_bin)
    proc = _run_checked(
        [
            ffprobe,
            "-v",
            "error",
            "-show_format",
            "-show_streams",
            "-of",
            "json",
            media_path,
        ]
    )
    payload = json.loads(proc.stdout or "{}")
    streams = payload.get("streams", [])
    fmt = payload.get("format", {})

    v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    a_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)
    size_bytes = int(fmt.get("size") or os.path.getsize(media_path))
    duration_s = float(fmt.get("duration") or 0.0)

    info: dict[str, object] = {
        "path": media_path,
        "size_bytes": size_bytes,
        "size_mb": round(size_bytes / (1024 * 1024), 3),
        "duration_s": round(duration_s, 3),
        "width": int(v_stream.get("width", 0)) if v_stream else 0,
        "height": int(v_stream.get("height", 0)) if v_stream else 0,
        "video_codec": v_stream.get("codec_name") if v_stream else None,
        "pix_fmt": v_stream.get("pix_fmt") if v_stream else None,
        "has_audio": a_stream is not None,
        "audio_codec": a_stream.get("codec_name") if a_stream else None,
        "sample_rate": int(a_stream.get("sample_rate", 0)) if a_stream and a_stream.get("sample_rate") else 0,
        "channels": int(a_stream.get("channels", 0)) if a_stream else 0,
        "loudness": None,
    }

    if measure_loudness and a_stream is not None:
        ffmpeg = resolve_binary("ffmpeg", ffmpeg_bin)
        vd = _run_checked([ffmpeg, "-i", media_path, "-af", "volumedetect", "-f", "null", "-"])
        mean_m = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", vd.stderr)
        max_m = re.search(r"max_volume:\s*([-\d.]+)\s*dB", vd.stderr)
        info["loudness"] = {
            "mean_volume": float(mean_m.group(1)) if mean_m else -99.0,
            "max_volume": float(max_m.group(1)) if max_m else -99.0,
        }
    return info


def check_plate_resolution(
    asset_paths: list[str],
    *,
    min_width: int = 1080,
    min_height: int = 1920,
    ffprobe_bin: str | None = None,
) -> dict[str, object]:
    """Fail-closed pre-render gate blocking undersized image or video plates."""
    failures: list[dict[str, object]] = []
    results: list[dict[str, object]] = []

    for path in asset_paths:
        if not os.path.isfile(path):
            failures.append({"path": path, "reason": "missing_file"})
            continue
        meta = probe_media(path, measure_loudness=False, ffprobe_bin=ffprobe_bin)
        w = int(meta["width"])
        h = int(meta["height"])
        ok = w >= min_width and h >= min_height
        entry = {"path": path, "width": w, "height": h, "ok": ok}
        results.append(entry)
        if not ok:
            failures.append(
                {
                    "path": path,
                    "reason": "below_min_resolution",
                    "width": w,
                    "height": h,
                    "required": f"{min_width}x{min_height}",
                }
            )

    return {
        "passed": len(failures) == 0,
        "checked": len(asset_paths),
        "results": results,
        "failures": failures,
    }


def verify_av_gate(
    video_path: str,
    *,
    expected_width: int | None = 1080,
    expected_height: int | None = 1920,
    min_duration_s: float = 1.0,
    max_size_mb: float = 30.0,
    min_mean_db: float = -26.0,
    max_peak_db: float = 0.0,
    require_audio: bool = True,
    require_yuv420p: bool = True,
    ffmpeg_bin: str | None = None,
    ffprobe_bin: str | None = None,
) -> dict[str, object]:
    """Verify container dimensions, codec/pixel format, size limit, and audio loudness."""
    meta = probe_media(video_path, measure_loudness=True, ffmpeg_bin=ffmpeg_bin, ffprobe_bin=ffprobe_bin)
    errors: list[str] = []

    if expected_width is not None and int(meta["width"]) != expected_width:
        errors.append(f"width {meta['width']} != expected {expected_width}")
    if expected_height is not None and int(meta["height"]) != expected_height:
        errors.append(f"height {meta['height']} != expected {expected_height}")
    if float(meta["duration_s"]) < min_duration_s:
        errors.append(f"duration {meta['duration_s']}s < {min_duration_s}s")
    if float(meta["size_mb"]) > max_size_mb:
        errors.append(f"size {meta['size_mb']} MB > {max_size_mb} MB")
    if require_yuv420p and meta["pix_fmt"] != "yuv420p":
        errors.append(f"pix_fmt '{meta['pix_fmt']}' != 'yuv420p'")

    if require_audio:
        if not meta["has_audio"]:
            errors.append("missing audio stream")
        else:
            loud = meta["loudness"] or {}
            mean_db = float(loud.get("mean_volume", -99.0))
            peak_db = float(loud.get("max_volume", -99.0))
            if mean_db < min_mean_db:
                errors.append(f"mean_volume {mean_db} dB < {min_mean_db} dB")
            if peak_db > max_peak_db:
                errors.append(f"max_volume {peak_db} dB > {max_peak_db} dB")

    return {"passed": len(errors) == 0, "errors": errors, "probe": meta}


def transcode_reels_compliant(
    input_path: str,
    output_path: str,
    *,
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
    crf: int = 20,
    max_size_mb: float = 30.0,
    audio_bitrate: str = "128k",
    require_audio: bool = False,
    ffmpeg_bin: str | None = None,
    ffprobe_bin: str | None = None,
) -> dict[str, object]:
    """Transcode a video to Meta/Instagram Reels compliant MP4 (H.264 yuv420p + AAC +faststart)."""
    ffmpeg = resolve_binary("ffmpeg", ffmpeg_bin)
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    vf = f"scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2"

    def _encode(target_crf: int) -> None:
        cmd = [
            ffmpeg,
            "-y",
            "-i",
            input_path,
            "-vf",
            vf,
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            str(target_crf),
            "-pix_fmt",
            "yuv420p",
            "-r",
            str(fps),
            "-c:a",
            "aac",
            "-b:a",
            audio_bitrate,
            "-ar",
            "48000",
            "-ac",
            "2",
            "-movflags",
            "+faststart",
            output_path,
        ]
        _run_checked(cmd)

    used_crf = crf
    _encode(used_crf)
    if (os.path.getsize(output_path) / (1024 * 1024)) > max_size_mb:
        used_crf = min(crf + 6, 30)
        _encode(used_crf)

    verification = verify_av_gate(
        output_path,
        expected_width=width,
        expected_height=height,
        max_size_mb=max_size_mb,
        require_audio=require_audio,
        ffmpeg_bin=ffmpeg_bin,
        ffprobe_bin=ffprobe_bin,
    )
    return {"output_path": output_path, "crf_used": used_crf, "verification": verification}
