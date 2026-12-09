
#!/usr/bin/env python3
"""EK TV daily bot: new food-origin topic -> scripts -> 3D-cartoon images ->
cinematic fast-cut videos (vertical Short + long horizontal) -> Telegram."""
import asyncio, datetime, difflib, json, os, pathlib, random, re, subprocess, sys, time, urllib.parse
import requests, edge_tts

# ---------- settings (edit freely) ----------
CHANNEL = "EK TV"
MASCOT = ("Papa Pig (a big friendly pink cartoon pig in blue overalls and a brown flat cap) and Baby Pig "
          "(a small light-pink cartoon piglet in a yellow shirt with a teal bow)")
STYLE = ("3D animated movie style, Pixar-like cartoon render, soft cinematic lighting, "
         "vibrant colors, shallow depth of field, highly detailed, no text, no watermark")
ANGLES = ["low-angle hero shot", "extreme close-up", "bird's-eye view", "over-the-shoulder shot",
          "dutch angle", "wide establishing shot", "macro close-up", "dramatic side profile"]
VOICE = os.getenv("VOICE", "en-US-AndrewNeural")            # narrator voice (3d mode)
PAPA_VOICE = os.getenv("PAPA_VOICE", "en-US-GuyNeural")      # Papa Pig (2d mode)
BABY_VOICE = os.getenv("BABY_VOICE", "en-US-AnaNeural")      # Baby Pig, a child voice (2d mode)
MODEL = os.getenv("GEMINI_MODEL", "gemini-flash-latest")
LONG_SCENES = int(os.getenv("LONG_SCENES", "18"))    # ~18 scenes ≈ 6-7 min. Use 24 for ~9 min
SHORT_SCENES = int(os.getenv("SHORT_SCENES", "7"))   # ≈ 50 sec
FPS = 24
VIDEO_STYLE = os.getenv("VIDEO_STYLE", "2d")        # "2d" = animated cartoon drawn in code, "3d" = AI pictures + camera moves
OUT = pathlib.Path("out"); OUT.mkdir(exist_ok=True)
LOG = pathlib.Path("topics_log.json")
MOVES = ["in", "right", "out", "up", "diag_in", "left", "down", "diag_out"]

TG_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
TG_CHAT = os.environ["TELEGRAM_CHAT_ID"]


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"Command failed: {' '.join(cmd[:4])}\n{r.stderr[-1500:]}")


# ---------- Gemini (free tier) ----------
def gemini(prompt):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
    body = {"contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 1.0}}
    last = ""
    for i in range(4):
        try:
            r = requests.post(url, headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]},
                              json=body, timeout=180)
            if r.status_code == 200:
                return json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])
            last = f"{r.status_code} {r.text[:300]}"
        except (requests.RequestException, ValueError, KeyError) as e:
            last = str(e)
        time.sleep(20 * (i + 1))
    sys.exit(f"Gemini failed: {last}")


# ---------- topic log (no repeats) ----------
def load_log():
    return json.loads(LOG.read_text()) if LOG.exists() else []


def save_log(log):
    LOG.write_text(json.dumps(log, indent=2, ensure_ascii=False))


def norm(s):
    return re.sub(r"[^a-z0-9 ]", "", s.lower())


def is_dup(topic, log):
    n = norm(topic)
    return any(difflib.SequenceMatcher(None, n, norm(e["topic"])).ratio() > 0.75 for e in log)


def pick_topic(log):
    past = "; ".join(e["topic"] for e in log[-400:]) or "none yet"
    for _ in range(5):
        d = gemini(f"""You run the faceless YouTube channel "{CHANNEL}": 'Did you know?' food origin stories.
Pick ONE fresh, surprising, TRUE food origin or accidental food discovery.
Never repeat or closely overlap any of these past topics: {past}.
Use only well-documented facts. If a popular story is a myth, make the topic about debunking it.
Return JSON: {{"topic":"short name","hook":"one-sentence surprising angle","long_title":"max 70 chars, curiosity-driven","short_title":"max 60 chars","description":"2-3 sentences then 3 hashtags","tags":["tag1","tag2"]}}""")
        if not is_dup(d["topic"], log):
            return d
        time.sleep(5)
    sys.exit("Could not find a new topic")


def write_script(t, scenes, words, visuals, short):
    kind = "vertical YouTube Short (about 50 seconds)" if short else "long YouTube video (about 7 minutes)"
    time.sleep(5)
    return gemini(f"""Write the voice-over for a {kind} about: {t['topic']} ({t['hook']}).
Rules: fast, punchy, curiosity-driven; open with a hook; use only well-documented facts and skip anything uncertain;
finish with one short line inviting viewers to follow {CHANNEL}.
Exactly {scenes} scenes. Each narration is about {words} words of plain spoken English, no stage directions.
For each scene give {visuals} 'visuals': short English descriptions of distinct pictures (what is shown),
featuring {MASCOT} when a character helps.
Return JSON: {{"scenes":[{{"narration":"...","visuals":["...","..."]}}]}}""")["scenes"]


def write_script2d(t, scenes, words, short):
    kind = "vertical YouTube Short (about 50 seconds)" if short else "long YouTube video (about 7 minutes)"
    time.sleep(5)
    return gemini(f"""Write a {kind} as a story told as a conversation between two cartoon pigs about: {t['topic']} ({t['hook']}).
Papa Pig is the warm, wise storyteller who explains the true story. Baby Pig is curious, asks the questions
viewers would ask, reacts with wonder and jokes. The very first line is Baby Pig asking a hook question.
Rules: fast, punchy, curiosity-driven; use only well-documented facts and skip anything uncertain;
the final line is Baby Pig cheering and inviting viewers to follow {CHANNEL}.
Exactly {scenes} scenes. Each scene has 2 to 4 short lines that alternate speakers, about {words} words per scene in total,
each line at most 22 words, plain spoken English, no stage directions or speaker names inside the text.
Each scene is animated 2D, so also give: "bg": number 0-5 (background color), "big_text": 1-3 words ALL CAPS punch label (can be empty),
"mood": one of happy, shock, think, and "props": list of 1-3 items {{"emoji": ONE common food or object emoji
(no flags, no skin tones, no multi-part emoji), "anim": one of pop, drop, slide_l, slide_r, spin}}.
Return JSON: {{"scenes":[{{"bg":0,"big_text":"...","mood":"happy","props":[{{"emoji":"X","anim":"pop"}}],
"lines":[{{"who":"baby","text":"..."}},{{"who":"papa","text":"..."}}]}}]}}""")["scenes"]


# ---------- images (Pollinations, free) ----------
def make_image(prompt, w, h, path, k):
    full = f"{prompt}, {ANGLES[k % len(ANGLES)]}, {STYLE}"
    url = ("https://image.pollinations.ai/prompt/" + urllib.parse.quote(full) +
           f"?width={w}&height={h}&nologo=true&model=flux&seed={random.randint(1, 10**6)}")
    headers = {}
    if os.getenv("POLLINATIONS_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["POLLINATIONS_TOKEN"]
    ok = False
    for i in range(4):
        try:
            r = requests.get(url, headers=headers, timeout=120)
            if r.ok and r.headers.get("content-type", "").startswith("image") and len(r.content) > 10000:
                pathlib.Path(path).write_bytes(r.content)
                ok = True
                break
        except requests.RequestException:
            pass
        time.sleep(16 * (i + 1))
    if not ok:
        run(["ffmpeg", "-y", "-f", "lavfi", "-i", f"color=c=0x2b2d6e:s={w}x{h}", "-frames:v", "1", path])
    time.sleep(16)  # free anonymous tier allows ~1 image per 15 sec
    return ok


# ---------- camera moves (ffmpeg zoompan) ----------
def move(kind, n):
    p, z = f"on/{n}", 0.3
    c = {"in": (f"1+{z}*{p}", "iw/2-iw/zoom/2", "ih/2-ih/zoom/2"),
         "out": (f"1+{z}-{z}*{p}", "iw/2-iw/zoom/2", "ih/2-ih/zoom/2"),
         "left": ("1.25", f"(iw-iw/zoom)*(1-{p})", "ih/2-ih/zoom/2"),
         "right": ("1.25", f"(iw-iw/zoom)*{p}", "ih/2-ih/zoom/2"),
         "up": ("1.25", "iw/2-iw/zoom/2", f"(ih-ih/zoom)*(1-{p})"),
         "down": ("1.25", "iw/2-iw/zoom/2", f"(ih-ih/zoom)*{p}"),
         "diag_in": (f"1+{z}*{p}", f"(iw-iw/zoom)*{p}", f"(ih-ih/zoom)*(1-{p})"),
         "diag_out": (f"1+{z}-{z}*{p}", f"(iw-iw/zoom)*(1-{p})", f"(ih-ih/zoom)*{p}")}
    return c[kind]


def shot(img, frames, kind, W, H, out):
    z, x, y = move(kind, frames)
    bw, bh = int(W * 1.5), int(H * 1.5)
    vf = (f"scale={bw}:{bh}:force_original_aspect_ratio=increase,crop={bw}:{bh},"
          f"zoompan=z='{z}':x='{x}':y='{y}':d={frames}:s={W}x{H}:fps={FPS},format=yuv420p")
    run(["ffmpeg", "-y", "-i", img, "-vf", vf, "-frames:v", str(frames),
         "-c:v", "libx264", "-preset", "ultrafast", "-crf", "20", out])


# ---------- voice + captions ----------
async def tts(text, path, voice=None, rate="+6%"):
    await edge_tts.Communicate(text, voice or VOICE, rate=rate).save(path)


def duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "csv=p=0", path], capture_output=True, text=True)
    return float(r.stdout.strip())


def stamp(s):
    ms = int(s * 1000)
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


def add_caps(text, t0, d, caps, color=None):
    words = text.split()
    chunks = [" ".join(words[i:i + 3]) for i in range(0, len(words), 3)]
    total = sum(len(c) for c in chunks) or 1
    t = t0
    for c in chunks:
        dd = d * len(c) / total
        caps.append((t, t + dd, f'<font color="{color}">{c.upper()}</font>' if color else c.upper()))
        t += dd


# ---------- build one video ----------
def build(name, scenes, W, H, shot_sec, img_wh):
    d = OUT / name
    d.mkdir(exist_ok=True)
    vlist, alist, caps, t, k, bad, total = [], [], [], 0.0, 0, 0, 0
    for si, sc in enumerate(scenes):
        a = str(d / f"a{si}.mp3")
        asyncio.run(tts(sc["narration"], a))
        sd = duration(a)
        imgs = []
        for vi, v in enumerate(sc["visuals"]):
            p = str(d / f"i{si}_{vi}.jpg")
            bad += not make_image(v, *img_wh, p, k)
            total += 1
            k += 1
            imgs.append(p)
        n = max(1, round(sd / shot_sec))
        frames_total = max(n, round(sd * FPS))
        for j in range(n):
            fr = frames_total // n + (1 if j < frames_total % n else 0)
            c = str(d / f"c{si}_{j}.mp4")
            shot(imgs[j % len(imgs)], fr, MOVES[(si * 3 + j) % len(MOVES)], W, H, c)
            vlist.append(os.path.abspath(c))
        add_caps(sc["narration"], t, sd, caps)
        t += sd
        alist.append(os.path.abspath(a))
    if total and bad / total > 0.3:
        sys.exit(f"Image service failing ({bad}/{total} images missing). Stopping instead of sending a bad video.")

    (d / "v.txt").write_text("".join(f"file '{p}'\n" for p in vlist))
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(d / "v.txt"), "-c", "copy", str(d / "video.mp4")])
    return finalize(name, d, t, caps, alist, W, H, False)


def build2d(name, scenes, W, H, shot_sec):
    import anim2d
    d = OUT / name
    d.mkdir(exist_ok=True)
    RW, RH = (720, 1280) if H > W else (1280, 720)   # drawn small, upscaled to HD at the end
    proc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{RW}x{RH}",
                             "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18",
                             "-pix_fmt", "yuv420p", str(d / "video.mp4")], stdin=subprocess.PIPE)
    caps, alist, t = [], [], 0.0
    for si, sc in enumerate(scenes):
        lines = []
        for li, ln in enumerate(sc["lines"]):
            who = "baby" if str(ln.get("who", "")).lower().startswith("b") else "papa"
            text = ln["text"].strip()
            if not text:
                continue
            a = str(d / f"a{si}_{li}.mp3")
            if who == "baby":
                asyncio.run(tts(text, a, BABY_VOICE, "+8%"))
            else:
                asyncio.run(tts(text, a, PAPA_VOICE, "-4%"))
            sd = duration(a)
            lines.append((who, a, max(1, round(sd * FPS))))
            add_caps(text, t, sd, caps, "#8FE3FF" if who == "baby" else None)
            t += sd
            alist.append(os.path.abspath(a))
        if lines:
            anim2d.render_scene(proc.stdin, RW, RH, sc, lines, shot_sec, FPS, si)
    proc.stdin.close()
    if proc.wait():
        sys.exit("2D render failed")
    return finalize(name, d, t, caps, alist, W, H, True)


def finalize(name, d, t, caps, alist, W, H, upscale):
    (d / "a.txt").write_text("".join(f"file '{p}'\n" for p in alist))
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(d / "a.txt"),
         "-c:a", "aac", "-b:a", "128k", str(d / "audio.m4a")])
    srt = d / "caps.srt"
    srt.write_text("".join(f"{i + 1}\n{stamp(a)} --> {stamp(b)}\n{s}\n\n" for i, (a, b, s) in enumerate(caps)))

    size = 14 if H > W else 16
    margin = 40 if H > W else 14
    style = (f"FontName=DejaVu Sans,Bold=1,FontSize={size},PrimaryColour=&H0000FFFF,"
             f"OutlineColour=&H00000000,BorderStyle=1,Outline=3,Shadow=0,Alignment=2,MarginV={margin}")
    vf = (f"scale={W}:{H}:flags=lanczos," if upscale else "") + f"subtitles={srt.as_posix()}:force_style='{style}'"
    vb = int(max(300, min(2500, 44e6 * 8 / t / 1000 - 140)))  # keep file under Telegram's 50 MB bot limit
    final = OUT / f"{name}.mp4"
    cmd = ["ffmpeg", "-y", "-i", str(d / "video.mp4"), "-i", str(d / "audio.m4a")]
    music = pathlib.Path("assets/music.mp3")
    if music.exists():
        cmd += ["-stream_loop", "-1", "-i", str(music), "-filter_complex",
                "[2:a]volume=0.07[m];[1:a][m]amix=inputs=2:duration=first:normalize=0[a]",
                "-map", "0:v", "-map", "[a]"]
    else:
        cmd += ["-map", "0:v", "-map", "1:a"]
    cmd += ["-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-b:v", f"{vb}k",
            "-maxrate", f"{vb}k", "-bufsize", f"{vb * 2}k", "-c:a", "aac", "-b:a", "128k",
            "-shortest", "-movflags", "+faststart", str(final)]
    run(cmd)
    return final


# ---------- Telegram ----------
def send_video(path, caption, W, H):
    with open(path, "rb") as f:
        r = requests.post(f"https://api.telegram.org/bot{TG_TOKEN}/sendVideo",
                          data={"chat_id": TG_CHAT, "caption": caption[:1000], "supports_streaming": "true",
                                "width": W, "height": H},
                          files={"video": f}, timeout=900)
    if not r.ok:
        sys.exit(f"Telegram failed: {r.text[:300]}")


def send_text(text):
    r = requests.post(f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage",
                      data={"chat_id": TG_CHAT, "text": text[:4000]}, timeout=60)
    if not r.ok:
        sys.exit(f"Telegram failed: {r.text[:300]}")


# ---------- main ----------
def main():
    log = load_log()
    t = pick_topic(log)
    entry = {"date": str(datetime.date.today()), "topic": t["topic"], "hook": t["hook"],
             "long_title": t["long_title"], "short_title": t["short_title"], "status": "generated"}
    log.append(entry)
    save_log(log)  # idea is logged immediately, so it is never reused

    if VIDEO_STYLE == "3d":
        short_scenes = write_script(t, SHORT_SCENES, 18, 2, True)
        long_scenes = write_script(t, LONG_SCENES, 55, 3, False)
        short = build("short", short_scenes, 1080, 1920, 2.5, (576, 1024))
        long_ = build("long", long_scenes, 1920, 1080, 3.5, (1024, 576))
    else:
        short = build2d("short", write_script2d(t, SHORT_SCENES, 18, True), 1080, 1920, 2.5)
        long_ = build2d("long", write_script2d(t, LONG_SCENES, 55, False), 1920, 1080, 3.5)

    send_video(short, f"SHORT: {t['short_title']} #Shorts", 1080, 1920)
    send_video(long_, f"LONG: {t['long_title']}", 1920, 1080)
    send_text(f"Topic: {t['topic']}\n\nLONG TITLE:\n{t['long_title']}\n\nSHORT TITLE:\n{t['short_title']} #Shorts\n\n"
              f"DESCRIPTION:\n{t['description']}\n\nTAGS:\n{', '.join(t['tags'])}")
    entry["status"] = "sent"
    save_log(log)


if __name__ == "__main__":
    main()
