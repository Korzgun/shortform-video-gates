# shortform-video-gates

**[English](README.md) · [Türkçe](README.tr.md)**

Dikey kısa video üretim hatları ve Meta/Instagram Reels yayını için sıfır bağımlılıklı Python + FFmpeg/FFprobe kalite kapıları.

## Dahil Edilen Kapılar

- **Render öncesi görsel çözünürlük koruması (`check_plate_resolution`)**: Her görsel veya video katmanının minimum piksel boyutunu (varsayılan `1080x1920`) doğrulayarak bulanık ölçeklemeyi render başlamadan engeller.
- **Ses/Görüntü (A/V) yüksekliği ve konteyner doğrulaması (`verify_av_gate`)**: Çözünürlük, `h264`/`yuv420p`, ses akışı varlığı, dosya boyutu sınırı (varsayılan `<= 30 MB`) ve `volumedetect` ortalama/tepe dB eşiklerini denetler.
- **Reels uyumlu dönüştürücü (`transcode_reels_compliant`)**: Farklı en-boy oranlarını `1080x1920` H.264 `yuv420p` + 48 kHz stereo AAC biçimine dönüştürür, `+faststart` bayrağını uygular ve boyut `max_size_mb` sınırını aşarsa CRF değerini otomatik yükseltir.

## Gereksinimler

- Python 3.10+
- `PATH` üzerinde `ffmpeg` ve `ffprobe`.

## Hızlı Başlangıç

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

## Testleri Çalıştırma

```bash
python3 -m unittest discover -s tests -v
```
