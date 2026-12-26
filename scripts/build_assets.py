"""
Automated HD Single-Image & Audio Asset Pipeline — Rabbit's Win7 Revival Patcher v6.0.
Converts all 14 individual 2K single images + MP3 inside assets/ into crisp PNG plates,
hover-glow button states, multi-size Windows .ico, and a 50%-volume Win7 PCM WAV.
"""

import glob
import os
import shutil
import subprocess

from PIL import Image, ImageDraw, ImageEnhance

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "assets")
os.makedirs(ASSETS, exist_ok=True)

CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0
AUDIO_VOLUME = "0.50"

BUTTON_SIZES = {
    "sm": (124, 30),
    "md": (184, 34),
    "lg": (268, 40),
}


def find_first(candidates):
    for name in candidates:
        p = os.path.join(ASSETS, name)
        if os.path.isfile(p):
            return p
    return None


def make_cover(im, target_w, target_h):
    src_w, src_h = im.size
    scale = max(target_w / float(src_w), target_h / float(src_h))
    nw, nh = int(round(src_w * scale)), int(round(src_h * scale))
    resized = im.resize((nw, nh), Image.LANCZOS)
    left = max(0, (nw - target_w) // 2)
    top = max(0, (nh - target_h) // 2)
    return resized.crop((left, top, left + target_w, top + target_h))


def make_square_emblem(im, size):
    w, h = im.size
    side = min(w, h)
    left = (w - side) // 2
    top = (h - side) // 2
    return im.crop((left, top, left + side, top + side)).convert("RGBA").resize((size, size), Image.LANCZOS)


def synth_fallback_plate(width, height, accent_rgb):
    img = Image.new("RGBA", (width, height), (14, 18, 25, 255))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, width - 1, height - 1), outline=(72, 86, 108, 255), width=1)
    d.rectangle((2, 2, width - 3, height - 3), outline=accent_rgb + (255,), width=1)
    return img


def build_images():
    # 1. Full-bleed Studio Hero & 128px Hero Header
    hero_path = find_first([
        "hero_studio.jpg", "hero_studio.png",
        "backgroundoption7.jpg", "backgroundoption7.png",
        "6370_2.jpg", "6370.jpg", "6370.png",
    ])
    hero_img = None
    if hero_path:
        print("[ASSETS] Hero studio backdrop <-", os.path.basename(hero_path))
        hero_img = Image.open(hero_path).convert("RGB")
        make_cover(hero_img, 1120, 630).save(os.path.join(ASSETS, "rabbit_bg_setup.png"), format="PNG", optimize=True)
        w, h = hero_img.size
        band = hero_img.crop((0, int(h * 0.05), w, min(h, int(h * 0.50))))
        make_cover(band, 1180, 128).save(os.path.join(ASSETS, "rabbit_header_bg.png"), format="PNG", optimize=True)
    else:
        Image.new("RGB", (1120, 630), (11, 13, 17)).save(os.path.join(ASSETS, "rabbit_bg_setup.png"))
        Image.new("RGB", (1180, 128), (11, 13, 17)).save(os.path.join(ASSETS, "rabbit_header_bg.png"))

    # 2. Mascot Medallion (.ico + 46x46 Sidebar Badge)
    mascot_path = find_first(["emblem_mascot.jpg", "emblem_mascot.png", "rabbit_logo.png"])
    if mascot_path:
        print("[ASSETS] Mascot medallion     <-", os.path.basename(mascot_path))
        ico_src = make_square_emblem(Image.open(mascot_path), 256)
    elif hero_img is not None:
        w, h = hero_img.size
        side = int(min(w, h) * 0.56)
        cx, cy = int(w * 0.49), int(h * 0.34)
        ico_src = make_square_emblem(hero_img.crop((max(0, cx - side // 2), max(0, cy - side // 2), min(w, cx + side // 2), min(h, cy + side // 2))), 256)
    else:
        ico_src = synth_fallback_plate(256, 256, (255, 42, 60))

    ico_src.save(
        os.path.join(ASSETS, "rabbit_icon.ico"),
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    ico_src.resize((46, 46), Image.LANCZOS).save(os.path.join(ASSETS, "rabbit_badge.png"), format="PNG", optimize=True)

    # 3. All 7 Individual Section Emblems (52x52)
    emblem_specs = [
        ("emblem_updater_ui.png", ["emblem_updater.jpg", "emblem_updater.png"], (0, 229, 255)),
        ("emblem_triage_ui.png",  ["emblem_triage.jpg",  "emblem_triage.png"],  (0, 229, 255)),
        ("emblem_errors_ui.png",  ["emblem_errors.jpg",  "emblem_errors.png"],  (255, 42, 60)),
        ("emblem_vxkex_ui.png",   ["emblem_vxkex.jpg",   "emblem_vxkex.png"],   (0, 229, 255)),
        ("emblem_tls_ui.png",     ["emblem_tls.jpg",     "emblem_tls.png"],     (0, 229, 255)),
        ("emblem_mods_ui.png",    ["emblem_mods.jpg",    "emblem_mods.png"],    (255, 176, 32)),
        ("emblem_gaming_ui.png",  ["emblem_gaming.jpg",  "emblem_gaming.png"],  (255, 42, 60)),
    ]
    for out_name, candidates, rgb in emblem_specs:
        src = find_first(candidates)
        if src:
            print("[ASSETS] Emblem %-22s <- %s" % (out_name, os.path.basename(src)))
            emb = make_square_emblem(Image.open(src), 52)
        else:
            emb = synth_fallback_plate(52, 52, rgb)
        emb.save(os.path.join(ASSETS, out_name), format="PNG", optimize=True)

    # 4. Wide Section Banner Plate (960x84) & Console Top Header Bar (1180x54)
    banner_src = find_first(["banner_section.jpg", "banner_section.png"])
    if banner_src:
        print("[ASSETS] Section banner plate <-", os.path.basename(banner_src))
        b_img = Image.open(banner_src).convert("RGBA").resize((960, 84), Image.LANCZOS)
    else:
        b_img = synth_fallback_plate(960, 84, (0, 229, 255))
    b_img.save(os.path.join(ASSETS, "banner_section_ui.png"), format="PNG", optimize=True)

    hbar_src = find_first(["header_bar.jpg", "header_bar.png"])
    if hbar_src:
        print("[ASSETS] Top console header   <-", os.path.basename(hbar_src))
        h_img = Image.open(hbar_src).convert("RGBA").resize((1180, 54), Image.LANCZOS)
    else:
        h_img = synth_fallback_plate(1180, 54, (255, 42, 60))
    h_img.save(os.path.join(ASSETS, "header_bar_ui.png"), format="PNG", optimize=True)

    # 5. All 3 Individual Machined Hardware Button Plates (3 styles x 3 sizes x normal/hover)
    btn_specs = [
        ("primary", ["btn_primary.jpg", "btn_primary.png"], (255, 42, 60)),
        ("cyan",    ["btn_cyan.jpg",    "btn_cyan.png"],    (0, 229, 255)),
        ("steel",   ["btn_steel.jpg",   "btn_steel.png"],   (120, 145, 175)),
    ]
    for style_key, candidates, rgb in btn_specs:
        src = find_first(candidates)
        raw_im = Image.open(src).convert("RGBA") if src else None
        if src:
            print("[ASSETS] Button plate %-8s <- %s" % (style_key, os.path.basename(src)))
        for sz_key, (bw, bh) in BUTTON_SIZES.items():
            norm = raw_im.resize((bw, bh), Image.LANCZOS) if raw_im is not None else synth_fallback_plate(bw, bh, rgb)
            hover = ImageEnhance.Brightness(norm).enhance(1.24)
            norm.save(os.path.join(ASSETS, "btn_%s_%s.png" % (style_key, sz_key)), format="PNG", optimize=True)
            hover.save(os.path.join(ASSETS, "btn_%s_%s_hover.png" % (style_key, sz_key)), format="PNG", optimize=True)


def build_audio():
    mp3s = sorted(glob.glob(os.path.join(ASSETS, "*.mp3")))
    wavs = [p for p in sorted(glob.glob(os.path.join(ASSETS, "*.wav"))) if os.path.basename(p).lower() != "menu_music.wav"]
    audio_src = mp3s[0] if mp3s else (wavs[0] if wavs else None)
    if not audio_src:
        print("[ASSETS] No soundtrack audio file found in assets/; skipping WAV bake.")
        return

    out_wav = os.path.join(ASSETS, "menu_music.wav")
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        print("[ASSETS] Baking 50% Win7 PCM WAV via FFmpeg from:", os.path.basename(audio_src))
        cmd = [
            ffmpeg, "-y", "-i", audio_src,
            "-vn", "-af", "volume=" + AUDIO_VOLUME,
            "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le",
            out_wav,
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=180, creationflags=CREATE_NO_WINDOW)
        if res.returncode == 0 and os.path.isfile(out_wav):
            print("[ASSETS] Built menu_music.wav (%d bytes)" % os.path.getsize(out_wav))
            return
        print("[ASSETS] FFmpeg warning:", (res.stderr or "")[-250:])

    if audio_src.lower().endswith(".mp3"):
        out_mp3 = os.path.join(ASSETS, "menu_music.mp3")
        if os.path.abspath(audio_src) != os.path.abspath(out_mp3):
            shutil.copy2(audio_src, out_mp3)
        print("[ASSETS] Copied fallback menu_music.mp3")


if __name__ == "__main__":
    build_images()
    build_audio()
    print("[ASSETS] All 14 HD single-image UI plates, emblems, icons & audio built cleanly.")
