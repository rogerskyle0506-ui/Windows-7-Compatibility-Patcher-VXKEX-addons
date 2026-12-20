"""
Build-time asset generator for Rabbit's Windows 7 Universal Revival Patcher v5.3.
Finds your artwork in assets/ (prioritizing backgroundoption7.jpg) and creates:
  - assets/rabbit_icon.ico      (multi-size Windows EXE & Desktop shortcut icon)
  - assets/rabbit_badge.png     (60x60 taskbar icon & fallback badge)
  - assets/rabbit_bg_setup.png  (1120x630 full-color untouched Setup background, no overlay)
  - assets/rabbit_header_bg.png (1120x132 full-color Main Patcher hero header backdrop)
  - assets/menu_music.wav       (native Win7 22050Hz PCM WAV baked at 50% volume)
"""
import os
import sys
import shutil
import subprocess
from PIL import Image, ImageDraw, ImageOps


ASSETS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")
GENERATED_NAMES = {
    "rabbit_icon.ico",
    "rabbit_badge.png",
    "rabbit_banner.png",
    "rabbit_bg_setup.png",
    "rabbit_header_bg.png",
}


def find_source_image():
    if not os.path.isdir(ASSETS_DIR):
        return None
    preferred = [
        "backgroundoption7.jpg",
        "backgroundoption7.jpeg",
        "backgroundoption7.png",
        "rabbit_background.jpg",
        "rabbit_background.png",
        "6370.jpg",
        "6370.png",
        "rabbit_banner.jpg",
        "rabbit_banner.png",
        "rabbit_logo.jpg",
        "rabbit_logo.png",
    ]
    for name in preferred:
        p = os.path.join(ASSETS_DIR, name)
        if os.path.isfile(p):
            return p
    for fn in sorted(os.listdir(ASSETS_DIR)):
        low = fn.lower()
        if low in GENERATED_NAMES:
            continue
        if low.endswith((".jpg", ".jpeg", ".png", ".bmp", ".webp")):
            return os.path.join(ASSETS_DIR, fn)
    return None


def crop_subject_square(img):
    """Tight square crop around the Skull-Rabbit head, headphones & ears for EXE icon."""
    w, h = img.size
    if w > h * 1.15:
        side = int(h * 0.84)
        cx = int(w * 0.49)
        top = int(h * 0.03)
        left = max(0, min(w - side, cx - side // 2))
        top = max(0, min(h - side, top))
        return img.crop((left, top, left + side, top + side))
    side = min(w, h)
    left = (w - side) // 2
    top = max(0, (h - side) // 3)
    return img.crop((left, top, left + side, top + side))


def make_header_hero(orig_rgb, target_w=1120, target_h=132):
    """
    Build a seamless 1120x132 hero header that keeps the Skull-Rabbit's face, ears,
    headphones, red/cyan glowing eyes & waveforms crisp and centered, while keeping
    the left & right edges naturally matched to the artwork's outer dark studio color
    (ZERO dark overlay or transparency wash over the artwork!).
    """
    w, h = orig_rgb.size
    # Sample average outer-edge color of the artwork so side wings blend naturally
    edge_px = orig_rgb.getpixel((min(12, w - 1), h // 2))
    canvas = Image.new("RGB", (target_w, target_h), edge_px)

    # Crop the upper-to-mid portion of the artwork (y: 4%..58%) so ears, skull face,
    # red/cyan waveforms & hologram fit cleanly in full untouched color!
    crop_top = int(h * 0.04)
    crop_bot = int(h * 0.58)
    crop_left = int(w * 0.14)
    crop_right = int(w * 0.86)
    mid_strip = orig_rgb.crop((crop_left, crop_top, crop_right, crop_bot))

    # Scale proportionally to match target_h without stretching
    scale = target_h / float(mid_strip.height)
    new_w = min(target_w, int(round(mid_strip.width * scale)))
    resized = mid_strip.resize((new_w, target_h), Image.LANCZOS)

    # Paste centered so left & right title/control zones stay cleanly in the dark wings
    paste_x = (target_w - new_w) // 2
    canvas.paste(resized, (paste_x, 0))
    return canvas


def make_fallback_image():
    """Fallback dark cyber Rabbit emblem only if no artwork exists in assets/."""
    img = Image.new("RGBA", (1120, 630), (15, 18, 21, 255))
    d = ImageDraw.Draw(img)
    cx, cy = 560, 315
    d.ellipse([cx - 190, cy - 190, cx + 190, cy + 190], fill=(22, 27, 34, 255), outline=(34, 211, 238, 255), width=8)
    d.ellipse([cx - 170, cy - 170, cx + 170, cy + 170], fill=(15, 18, 21, 255), outline=(244, 63, 94, 255), width=5)
    d.polygon([(cx - 65, cy - 5), (cx - 105, cy - 155), (cx - 30, cy - 115), (cx - 20, cy - 5)], fill=(226, 232, 240, 255))
    d.polygon([(cx + 65, cy - 5), (cx + 105, cy - 155), (cx + 30, cy - 115), (cx + 20, cy - 5)], fill=(226, 232, 240, 255))
    d.ellipse([cx - 95, cy - 35, cx + 95, cy + 135], fill=(226, 232, 240, 255))
    d.ellipse([cx - 55, cy + 20, cx - 12, cy + 62], fill=(244, 63, 94, 255))
    d.ellipse([cx + 12, cy + 20, cx + 55, cy + 62], fill=(34, 211, 238, 255))
    return img


def add_cyber_border(square_rgba):
    img = square_rgba.copy()
    w, h = img.size
    d = ImageDraw.Draw(img)
    bw = max(2, w // 32)
    d.rectangle([0, 0, w - 1, h - 1], outline=(34, 211, 238, 255), width=bw)
    d.rectangle([bw, bw, w - 1 - bw, h - 1 - bw], outline=(244, 63, 94, 200), width=max(1, bw // 2))
    return img


def _strip_id3v2_copy(src_mp3, dst_mp3):
    """Pure-Python fallback: strip ID3v2.4 header that breaks Windows 7 MCI."""
    with open(src_mp3, "rb") as f:
        head = f.read(10)
        if len(head) == 10 and head[:3] == b"ID3":
            tag_size = (
                ((head[6] & 0x7F) << 21)
                | ((head[7] & 0x7F) << 14)
                | ((head[8] & 0x7F) << 7)
                | (head[9] & 0x7F)
            )
            offset = 10 + tag_size + (10 if (head[5] & 0x10) else 0)
            f.seek(offset)
            data = f.read()
        else:
            f.seek(0)
            data = f.read()
    with open(dst_mp3, "wb") as out_f:
        out_f.write(data)


def prepare_menu_music():
    """
    Find any uploaded .mp3/.wav in assets/ and convert it with FFmpeg into a
    Windows 7 native PCM WAV (22050 Hz mono, volume baked at 50% for clear punchy
    vocals — guaranteed playback via built-in winsound).
    """
    if not os.path.isdir(ASSETS_DIR):
        return

    src = None
    for fn in sorted(os.listdir(ASSETS_DIR)):
        low = fn.lower()
        if low in ("menu_music.wav", "menu_music.mp3"):
            continue
        if low.endswith((".mp3", ".wav", ".ogg", ".m4a", ".flac")):
            src = os.path.join(ASSETS_DIR, fn)
            break

    if not src:
        for std in ("menu_music.wav", "menu_music.mp3"):
            cand = os.path.join(ASSETS_DIR, std)
            if os.path.isfile(cand):
                src = cand
                break

    if not src:
        print("[MUSIC] No audio file found in assets/ — EXE will build cleanly without music.")
        return

    wav_out = os.path.join(ASSETS_DIR, "menu_music.wav")
    mp3_out = os.path.join(ASSETS_DIR, "menu_music.mp3")

    try:
        cmd = [
            "ffmpeg", "-y", "-i", src,
            "-vn", "-map_metadata", "-1",
            "-ar", "22050", "-ac", "1", "-c:a", "pcm_s16le",
            "-filter:a", "volume=0.50",
            wav_out,
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if res.returncode == 0 and os.path.isfile(wav_out) and os.path.getsize(wav_out) > 1000:
            mb = os.path.getsize(wav_out) / (1024.0 * 1024.0)
            print(f"[OK] Converted {os.path.basename(src)} -> assets/menu_music.wav ({mb:.2f} MB, 50% volume, Win7 native PCM)")
            if os.path.isfile(mp3_out) and os.path.abspath(src) != os.path.abspath(mp3_out):
                os.remove(mp3_out)
            return
        print(f"[WARN] ffmpeg returned {res.returncode}: {(res.stderr or '')[-300:]}")
    except Exception as e:
        print(f"[WARN] ffmpeg unavailable ({e}) — using pure-Python ID3 strip fallback.")

    if src.lower().endswith(".wav"):
        if os.path.abspath(src) != os.path.abspath(wav_out):
            shutil.copy2(src, wav_out)
        print(f"[OK] Prepared assets/menu_music.wav from {os.path.basename(src)}")
    else:
        _strip_id3v2_copy(src, mp3_out)
        print(f"[OK] Stripped ID3v2 tags: {os.path.basename(src)} -> assets/menu_music.mp3")


def main():
    os.makedirs(ASSETS_DIR, exist_ok=True)
    src = find_source_image()
    if src:
        print(f"[ASSETS] Using source artwork: {src}")
        orig = Image.open(src).convert("RGBA")
    else:
        print("[ASSETS] No artwork found in assets/ — generating fallback Rabbit emblem.")
        orig = make_fallback_image()

    orig_rgb = orig.convert("RGB")

    # 1. Multi-size Windows EXE & Desktop shortcut icon + 60x60 badge
    sq = crop_subject_square(orig)
    icon_256 = add_cyber_border(sq.resize((256, 256), Image.LANCZOS))

    ico_path = os.path.join(ASSETS_DIR, "rabbit_icon.ico")
    icon_256.save(
        ico_path,
        format="ICO",
        sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)],
    )
    print(f"[OK] Created {ico_path}")

    badge_path = os.path.join(ASSETS_DIR, "rabbit_badge.png")
    icon_256.resize((60, 60), Image.LANCZOS).save(badge_path, format="PNG")
    print(f"[OK] Created {badge_path}")

    # 2. Full-color untouched 16:9 Setup Background (1120x630 — NO dark overlay!)
    bg_setup = ImageOps.fit(orig_rgb, (1120, 630), method=Image.LANCZOS, centering=(0.5, 0.5))
    bg_setup_path = os.path.join(ASSETS_DIR, "rabbit_bg_setup.png")
    bg_setup.save(bg_setup_path, format="PNG")
    print(f"[OK] Created {bg_setup_path} (1120x630 untouched full-color)")

    # 3. Seamless Main Patcher Hero Header Backdrop (1120x132 — untouched full-color center!)
    header_bg = make_header_hero(orig_rgb, target_w=1120, target_h=132)
    header_bg_path = os.path.join(ASSETS_DIR, "rabbit_header_bg.png")
    header_bg.save(header_bg_path, format="PNG")
    print(f"[OK] Created {header_bg_path} (1120x132 untouched full-color hero)")

    # 4. Backward-compatible small banner (440x248)
    banner = ImageOps.fit(orig_rgb, (440, 248), method=Image.LANCZOS, centering=(0.5, 0.45))
    banner_path = os.path.join(ASSETS_DIR, "rabbit_banner.png")
    banner.save(banner_path, format="PNG")
    print(f"[OK] Created {banner_path}")

    prepare_menu_music()


if __name__ == "__main__":
    main()