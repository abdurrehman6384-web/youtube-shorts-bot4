"""
main.py — YouTube Shorts Bot
Pipeline: Gemini → edge-tts → PIL slides → FFmpeg video → YouTube upload (UNLISTED)
"""

import asyncio
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

# ── ENV VARS (set as GitHub Secrets) ─────────────────────────────────────────
GEMINI_API_KEY   = os.environ["GEMINI_API_KEY"]
YT_CLIENT_ID     = os.environ["YT_CLIENT_ID"]
YT_CLIENT_SECRET = os.environ["YT_CLIENT_SECRET"]
YT_REFRESH_TOKEN = os.environ["YT_REFRESH_TOKEN"]
CHANNEL_NAME     = os.environ.get("CHANNEL_NAME", "Daily Facts")

# ── CONFIG ────────────────────────────────────────────────────────────────────
WORK_DIR   = Path("/tmp/shorts_bot")
STATE_FILE = Path("state/latest_video.json")
WIDTH, HEIGHT = 1080, 1920
FPS           = 30
TTS_VOICE     = "en-US-AndrewNeural"

# ── COLORS ────────────────────────────────────────────────────────────────────
BG_TOP   = (8,  8,  24)
BG_BOT   = (18, 10, 40)
ACCENT   = (108, 99, 255)
C_WHITE  = (255, 255, 255)
C_GRAY   = (180, 180, 210)
C_LIGHT  = (200, 195, 255)


# ─────────────────────────────────────────────────────────────────────────────
# STEP 1 — Gemini content generation
# ─────────────────────────────────────────────────────────────────────────────
def generate_content() -> dict:
    from google import genai

    client = genai.Client(api_key=GEMINI_API_KEY)

    prompt = """You are a viral YouTube Shorts content strategist.

Pick ONE high-potential trending topic today from: AI breakthroughs, tech facts,
psychology tricks, money tips, life hacks, science facts, history secrets, space discoveries.
Choose whichever topic has highest virality potential right now.

Rules:
- Hook must trigger curiosity or shock in 3 seconds
- Narration must be 55-70 words (spoken in 40-50 seconds at normal pace)
- No special characters in narration (no em-dash, smart quotes, asterisks)
- All text English only

Return ONLY valid JSON, no markdown code blocks, no explanation:
{
  "topic_category": "AI|tech|psychology|money|lifehack|science|history|space",
  "title": "YouTube title with 1-2 emojis max 90 chars ending with #shorts",
  "description": "SEO description 250-400 chars with hashtags at end",
  "tags": ["tag1","tag2","tag3","tag4","tag5","tag6","tag7","tag8","tag9","tag10","tag11","tag12","tag13","tag14","tag15"],
  "narration": "Full voiceover script here. No special characters. 55-70 words. Natural spoken English.",
  "slides": [
    {"text": "HOOK LINE IN CAPS MAX 7 WORDS", "emoji": "🔥"},
    {"text": "Fascinating fact or point 1 max 12 words", "emoji": "💡"},
    {"text": "Fascinating fact or point 2 max 12 words", "emoji": "🤯"},
    {"text": "Fascinating fact or point 3 max 12 words", "emoji": "⚡"},
    {"text": "Follow for daily mind-blowing facts!", "emoji": "👉"}
  ]
}"""

    print("🤖 Generating content with Gemini...")
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
        config={"response_mime_type": "application/json"},
    )

    raw = response.text.strip()
    if raw.startswith("```"):
        parts = raw.split("```")
        raw = parts[1] if len(parts) > 1 else raw
        if raw.startswith("json"):
            raw = raw[4:]
    raw = raw.strip()

    content = json.loads(raw)
    print(f"✅ Topic: [{content['topic_category']}] {content['title'][:55]}...")
    return content


# ─────────────────────────────────────────────────────────────────────────────
# STEP 2 — edge-tts voiceover
# ─────────────────────────────────────────────────────────────────────────────
async def _tts(text: str, path: Path):
    import edge_tts
    await edge_tts.Communicate(text, TTS_VOICE).save(str(path))


def generate_voiceover(narration: str, path: Path):
    print("🎙️  Generating voiceover...")
    asyncio.run(_tts(narration, path))
    print(f"✅ Audio: {path}")


# ─────────────────────────────────────────────────────────────────────────────
# STEP 3 — PIL slides
# ─────────────────────────────────────────────────────────────────────────────
def _fonts():
    from PIL import ImageFont
    bold = [
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/ubuntu/Ubuntu-B.ttf",
    ]
    reg = [
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/ubuntu/Ubuntu-R.ttf",
    ]

    def pick(paths, size):
        for p in paths:
            if Path(p).exists():
                return ImageFont.truetype(p, size)
        return ImageFont.load_default()

    return {
        "hook":    pick(bold, 66),
        "body":    pick(bold, 50),
        "emoji":   pick(bold, 88),
        "channel": pick(bold, 36),
        "reg":     pick(reg,  34),
    }


def _wrap(text, font, max_w, draw):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        test = f"{cur} {w}".strip()
        if draw.textbbox((0, 0), test, font=font)[2] <= max_w:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def make_slide(slide: dict, idx: int, total: int, fonts: dict) -> "Image":
    from PIL import Image, ImageDraw

    img = Image.new("RGB", (WIDTH, HEIGHT))
    draw = ImageDraw.Draw(img)

    # gradient background
    for y in range(HEIGHT):
        t = y / HEIGHT
        r = int(BG_TOP[0] * (1 - t) + BG_BOT[0] * t)
        g = int(BG_TOP[1] * (1 - t) + BG_BOT[1] * t)
        b = int(BG_TOP[2] * (1 - t) + BG_BOT[2] * t)
        draw.line([(0, y), (WIDTH, y)], fill=(r, g, b))

    # top bar
    draw.rectangle([(0, 0), (WIDTH, 12)], fill=ACCENT)

    # progress dots
    dr, gap = 7, 24
    tw = total * (dr * 2 + gap) - gap
    sx = (WIDTH - tw) // 2
    for i in range(total):
        cx = sx + i * (dr * 2 + gap) + dr
        draw.ellipse([(cx-dr, 40-dr),(cx+dr, 40+dr)], fill=ACCENT if i==idx else (55,55,80))

    # emoji
    em = slide.get("emoji", "✨")
    eb = draw.textbbox((0, 0), em, font=fonts["emoji"])
    draw.text(((WIDTH - (eb[2]-eb[0])) // 2, 180), em, font=fonts["emoji"], fill=C_WHITE)

    # divider
    draw.rectangle([(80, 330), (WIDTH-80, 333)], fill=ACCENT)

    # main text
    txt  = slide["text"]
    font = fonts["hook"] if idx == 0 else fonts["body"]
    col  = C_LIGHT if idx == 0 else C_WHITE
    lines = _wrap(txt, font, WIDTH - 120, draw)
    lh    = 78 if idx == 0 else 62
    y0    = (HEIGHT - len(lines) * lh) // 2 - 60

    for i, line in enumerate(lines):
        bx = draw.textbbox((0, 0), line, font=font)
        draw.text(((WIDTH - (bx[2]-bx[0])) // 2, y0 + i * lh), line, font=font, fill=col)

    # bottom bar + channel name
    draw.rectangle([(0, HEIGHT-88), (WIDTH, HEIGHT)], fill=ACCENT)
    cb = draw.textbbox((0, 0), CHANNEL_NAME, font=fonts["channel"])
    cy = HEIGHT - 88 + (88 - (cb[3]-cb[1])) // 2
    draw.text(((WIDTH - (cb[2]-cb[0])) // 2, cy), CHANNEL_NAME, font=fonts["channel"], fill=C_WHITE)

    return img


def create_slides(slides: list, work_dir: Path) -> list[Path]:
    print("🎨 Creating slides...")
    fonts = _fonts()
    paths = []
    for i, s in enumerate(slides):
        p = work_dir / f"slide_{i:03d}.png"
        make_slide(s, i, len(slides), fonts).save(str(p), "PNG")
        paths.append(p)
        print(f"   {i+1}/{len(slides)} done")
    return paths


# ─────────────────────────────────────────────────────────────────────────────
# STEP 4 — FFmpeg video
# ─────────────────────────────────────────────────────────────────────────────
def audio_duration(path: Path) -> float:
    r = subprocess.run(
        ["ffprobe","-v","quiet","-print_format","json","-show_format", str(path)],
        capture_output=True, text=True, check=True,
    )
    return float(json.loads(r.stdout)["format"]["duration"])


def make_video(slide_paths: list[Path], audio: Path, out: Path):
    print("🎬 Rendering video with FFmpeg...")
    dur = audio_duration(audio)
    per = dur / len(slide_paths)
    print(f"   Duration: {dur:.1f}s | Per slide: {per:.1f}s")

    concat = audio.parent / "concat.txt"
    with open(concat, "w") as f:
        for p in slide_paths:
            f.write(f"file '{p.absolute()}'\nduration {per:.3f}\n")
        f.write(f"file '{slide_paths[-1].absolute()}'\n")

    subprocess.run([
        "ffmpeg", "-y",
        "-f","concat","-safe","0","-i", str(concat),
        "-i", str(audio),
        "-vf", f"scale={WIDTH}:{HEIGHT},fps={FPS}",
        "-c:v","libx264","-preset","fast","-crf","20","-pix_fmt","yuv420p",
        "-c:a","aac","-b:a","128k",
        "-shortest", str(out),
    ], check=True, capture_output=True)
    print(f"✅ Video: {out} ({out.stat().st_size/1024/1024:.1f} MB)")


# ─────────────────────────────────────────────────────────────────────────────
# STEP 5 — YouTube upload (UNLISTED)
# ─────────────────────────────────────────────────────────────────────────────
def yt_service():
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build

    creds = Credentials(
        token=None, refresh_token=YT_REFRESH_TOKEN,
        client_id=YT_CLIENT_ID, client_secret=YT_CLIENT_SECRET,
        token_uri="https://oauth2.googleapis.com/token",
        scopes=["https://www.googleapis.com/auth/youtube"],
    )
    creds.refresh(Request())
    return build("youtube", "v3", credentials=creds)


def upload(video_path: Path, content: dict) -> str:
    from googleapiclient.http import MediaFileUpload

    print("📤 Uploading to YouTube (UNLISTED)...")
    yt = yt_service()

    req = yt.videos().insert(
        part="snippet,status",
        body={
            "snippet": {
                "title": content["title"],
                "description": content["description"],
                "tags": content["tags"],
                "categoryId": "22",
                "defaultLanguage": "en",
            },
            "status": {
                "privacyStatus": "unlisted",
                "selfDeclaredMadeForKids": False,
            },
        },
        media_body=MediaFileUpload(str(video_path), mimetype="video/mp4",
                                   resumable=True, chunksize=5*1024*1024),
    )

    resp = None
    while resp is None:
        status, resp = req.next_chunk()
        if status:
            print(f"   {int(status.progress()*100)}%", end="\r")

    vid = resp["id"]
    print(f"\n✅ Uploaded! ID: {vid} — https://youtube.com/shorts/{vid}")
    return vid


# ─────────────────────────────────────────────────────────────────────────────
# STEP 6 — Save state
# ─────────────────────────────────────────────────────────────────────────────
def save_state(video_id: str, content: dict):
    STATE_FILE.parent.mkdir(exist_ok=True)
    STATE_FILE.write_text(json.dumps({
        "video_id":    video_id,
        "title":       content["title"],
        "description": content["description"],
        "tags":        content["tags"],
        "uploaded_at": datetime.now(timezone.utc).isoformat(),
    }, indent=2, ensure_ascii=False))
    print(f"💾 State saved → {STATE_FILE}")


# ─────────────────────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────────────────────
def main():
    print("\n" + "═"*52)
    print("  🎬 YouTube Shorts Bot — Starting")
    print("═"*52 + "\n")

    WORK_DIR.mkdir(parents=True, exist_ok=True)
    audio = WORK_DIR / "voice.mp3"
    video = WORK_DIR / "final.mp4"

    content    = generate_content()
    generate_voiceover(content["narration"], audio)
    slides     = create_slides(content["slides"], WORK_DIR)
    make_video(slides, audio, video)
    video_id   = upload(video, content)
    save_state(video_id, content)

    print("\n" + "═"*52)
    print("  ✅ Done! Video is UNLISTED.")
    print("  ⏰ make_public.py will PUBLIC it in 6h.")
    print("═"*52 + "\n")


if __name__ == "__main__":
    main()