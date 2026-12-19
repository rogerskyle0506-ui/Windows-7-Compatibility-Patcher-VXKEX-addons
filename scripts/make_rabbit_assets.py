"""
Build-time asset generator for Rabbit's Windows 7 Universal Revival Patcher.
Finds your Rabbit artwork in assets/ (e.g., 6370.jpg or rabbit_banner.jpg) and
automatically creates:
  - assets/rabbit_icon.ico   (multi-size Windows EXE & Desktop shortcut icon)
  - assets/rabbit_banner.png (crisp header/welcome banner for Tkinter)
  - assets/rabbit_badge.png  (64x64 square avatar badge for the top bar)
Falls back to a clean generated emblem if no image is present so builds never fail.
"""
import os
import sys
import shutil
from PIL import Image, ImageDraw, ImageOps


ASSETS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")
GENERATED_NAMES = {"rabbit_icon.ico", "rabbit_banner.png", "rabbit_badge.png"}


def find_source_image():
    if not os.path.isdir(ASSETS_DIR):
        return None
    preferred = [
        "rabbit_banner.jpg",
        "rabbit_banner.jpeg",
        "rabbit_banner.png",
        "6370.jpg",
        "6370.jpeg",
        "6370.png",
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
    """
    For widescreen artwork like 6370.jpg (skull rabbit centered slightly upper-middle),
    crop a tight square focusing cleanly on the skull rabbit head, headphones & ears.
    """
    w, h = img.size
    if w > h * 1.15:
        # Take ~82% of height as square centered horizontally, anchored near the top
        side = int(h * 0.86)
        cx = int(w * 0.49)
        top = int(h * 0.03)
        left = max(0, min(w - side, cx - side // 2))
        top = max(0, min(h - side, top))
        return img.crop((left, top, left + side, top + side))
    # Already square or portrait -> center-top square crop
    side = min(w, h)
    left = (w - side) // 2
    top = max(0, (h - side) // 3)
    return img.crop((left, top, left + side, top + side))


def make_fallback_image():
    """Draw a clean dark cyber cyan/crimson Rabbit emblem if no image was uploaded."""
    img = Image.new("RGBA", (512, 512), (12, 15, 20, 255))
    d = ImageDraw.Draw(img)
    d.ellipse([20, 20, 492, 492], fill=(20, 25, 33, 255), outline=(34, 211, 238, 255), width=14)
    d.ellipse([44, 44, 468, 468], fill=(12, 15, 20, 255), outline=(244, 63, 94, 255), width=8)
    # Rabbit ears
    d.polygon([(185, 250), (145, 75), (225, 115), (235, 250)], fill=(226, 232, 240, 255), outline=(244, 63, 94, 255))
    d.polygon([(327, 250), (367, 75), (287, 115), (277, 250)], fill=(226, 232, 240, 255), outline=(34, 211, 238, 255))
    # Skull-rabbit head + dual crimson/cyan eyes
    d.ellipse([145, 215, 367, 420], fill=(226, 232, 240, 255), outline=(148, 163, 184, 255), width=4)
    d.ellipse([190, 285, 242, 335], fill=(244, 63, 94, 255))
    d.ellipse([270, 285, 322, 335], fill=(34, 211, 238, 255))
    d.polygon([(242, 348), (270, 348), (256, 376)], fill=(20, 25, 33, 255))
    return img


def add_cyber_border(square_rgba):
    """Add a subtle dark-metal & cyan/crimson edge ring so icons stand out on any wallpaper."""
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
    Find any uploaded .mp3 or .wav in assets/ and convert it with ffmpeg into a
    Windows 7 native PCM WAV (22050 Hz mono, volume baked at 35% so vocals are
    crystal clear without startling users — guaranteed playback via winsound).
    """
    import subprocess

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

    # Try ffmpeg conversion -> rock-solid Win7 PCM WAV at 35% volume
    try:
        cmd = [
            "ffmpeg", "-y", "-i", src,
            "-vn", "-map_metadata", "-1",
            "-ar", "22050", "-ac", "1", "-c:a", "pcm_s16le",
            "-filter:a", "volume=0.35",
            wav_out,
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if res.returncode == 0 and os.path.isfile(wav_out) and os.path.getsize(wav_out) > 1000:
            mb = os.path.getsize(wav_out) / (1024.0 * 1024.0)
            print(f"[OK] Converted {os.path.basename(src)} -> assets/menu_music.wav ({mb:.2f} MB, 35% volume, Win7 native PCM)")
            # Remove stale mp3 copy if any so PyInstaller bundles the clean WAV only
            if os.path.isfile(mp3_out) and os.path.abspath(src) != os.path.abspath(mp3_out):
                os.remove(mp3_out)
            return
        print(f"[WARN] ffmpeg returned {res.returncode}: {(res.stderr or '')[-300:]}")
    except Exception as e:
        print(f"[WARN] ffmpeg unavailable ({e}) — using pure-Python ID3 strip fallback.")

    # Fallback if ffmpeg isn't available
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

    # 1. Square subject crop -> Windows multi-size .ico + 64x64 header badge
    sq = crop_subject_square(orig)
    icon_256 = sq.resize((256, 256), Image.LANCZOS)
    icon_256 = add_cyber_border(icon_256)

    ico_path = os.path.join(ASSETS_DIR, "rabbit_icon.ico")
    icon_256.save(
        ico_path,
        format="ICO",
        sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)],
    )
    print(f"[OK] Created {ico_path}")

    badge = icon_256.resize((60, 60), Image.LANCZOS)
    badge_path = os.path.join(ASSETS_DIR, "rabbit_badge.png")
    badge.save(badge_path, format="PNG")
    print(f"[OK] Created {badge_path}")

    # 2. Widescreen Welcome / Setup Banner (440x248)
    banner = ImageOps.fit(orig.convert("RGB"), (440, 248), method=Image.LANCZOS, centering=(0.5, 0.35))
    banner_rgba = banner.convert("RGBA")
    d = ImageDraw.Draw(banner_rgba)
    d.rectangle([0, 0, 439, 247], outline=(34, 211, 238, 255), width=2)
    banner_path = os.path.join(ASSETS_DIR, "rabbit_banner.png")
    banner_rgba.save(banner_path, format="PNG")
    print(f"[OK] Created {banner_path}")
    prepare_menu_music()


if __name__ == "__main__":
    main()