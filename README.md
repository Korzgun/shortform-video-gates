# shortform-video-gates

**[English](README.md) · [Türkçe](README.tr.md)**

Zero-dependency Python + FFmpeg/FFprobe quality gates for vertical short-form video pipelines and Meta/Instagram Reels publishing.

## Gates Included

- **Pre-render plate resolution guard (`check_plate_resolution`)**: Blocks blurred upscales before rendering by verifying every still plate or clip meets minimum pixel dimensions (`1080x1920` default).
- **A/V loudness & container verification (`verify_av_gate`)**: Inspects resolution, `h264`/`yuv420p`, audio stream presence, file size limit (`<= 30 MB` default), and `volumedetect` mean/peak dB bounds.
- **Reels-compliant transcoder (`transcode_reels_compliant`)**: Normalizes arbitrary aspect ratios into padded `1080x1920` H.264 `yuv420p` + 48 kHz stereo AAC with `+faststart` moov atom placement and automatic CRF bump if file size exceeds `max_size_mb`.

## Requirements

- Python 3.10+
- `ffmpeg` and `ffprobe` available on `PATH`.

## Quick Start

```python
from shortform_video_gates import (
    check_plate_resolution,
    transcode_reels_compliant,
    verify_av_gate,
)

plates = check_plate_resolution(["scene_01.png", "scene_02.png"], min_width=1080, min_height=1920)
assert plates["passed"], plates["failures"]

transcoded = transcode_reels_compliant("raw_cut.mp4", "reels_master.mp4")
assert transcoded["verification"]["passed"]
```

## CLI

```bash
shortform-video-gates check-plates scene_01.png scene_02.png --min-width 1080 --min-height 1920
shortform-video-gates verify reels_master.mp4
shortform-video-gates transcode raw_cut.mp4 reels_master.mp4 --fps 30
```

## Running Tests

```bash
python3 -m unittest discover -s tests -v
```
