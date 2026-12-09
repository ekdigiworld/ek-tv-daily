"""2D animated scenes drawn in code (Pillow): Papa Pig and Baby Pig telling the story, with lip-sync,
emoji stickers that pop/drop/slide/spin, moving sunburst backgrounds, punch-in cuts."""
import array, math, random, subprocess
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps

EMOJI_FONT = "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
PALETTES = [((255, 196, 92), (255, 120, 70), (255, 255, 255)),
            ((92, 200, 255), (60, 110, 230), (255, 255, 255)),
            ((150, 100, 235), (70, 35, 150), (255, 225, 130)),
            ((110, 220, 150), (30, 150, 110), (255, 255, 255)),
            ((255, 150, 190), (220, 70, 140), (255, 255, 255)),
            ((70, 80, 130), (22, 22, 55), (255, 210, 90))]
TYPES = ["prop", "two", "mascot", "two"]
SKIN, OUTLINE = (255, 210, 168, 255), (59, 42, 32, 255)


# ---------- easing ----------
def clamp(x):
    return min(max(x, 0.0), 1.0)


def ease_out(x):
    return 1 - (1 - clamp(x)) ** 3


def back(x):
    x = clamp(x)
    c1 = 1.70158
    return 1 + (c1 + 1) * (x - 1) ** 3 + c1 * (x - 1) ** 2


def bounce(x):
    x = clamp(x)
    n, d = 7.5625, 2.75
    if x < 1 / d:
        return n * x * x
    if x < 2 / d:
        x -= 1.5 / d
        return n * x * x + .75
    if x < 2.5 / d:
        x -= 2.25 / d
        return n * x * x + .9375
    x -= 2.625 / d
    return n * x * x + .984375


# ---------- characters: Papa Pig and Baby Pig (original designs) ----------
def pig(size, kind, t, mouth, mood, blink, look, talk):
    S = size * 2
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    lw = max(3, int(S * 0.012))
    baby = kind == "baby"
    skin = (255, 207, 220, 255) if baby else (255, 170, 190, 255)
    snout = (245, 128, 160, 255)
    bob = (0.012 if talk else 0.02) * math.sin(t * (6 if talk else 3.5) + (1 if baby else 0))

    def el(cx, cy, rx, ry, fill, outline=True, b=bob):
        d.ellipse([(cx - rx) * S, (cy - ry + b) * S, (cx + rx) * S, (cy + ry + b) * S],
                  fill=fill, outline=OUTLINE if outline else None, width=lw)

    def poly(pts, fill):
        d.polygon([(x * S, (y + bob) * S) for x, y in pts], fill=fill, outline=OUTLINE, width=lw)

    def limb(p0, p1):
        w = int(S * 0.055)
        a, b = (p0[0] * S, (p0[1] + bob) * S), (p1[0] * S, p1[1] * S)
        d.line([a, b], fill=OUTLINE, width=w + 2 * lw)
        d.line([a, b], fill=skin, width=w)
        r = S * 0.038
        d.ellipse([b[0] - r, b[1] - r, b[0] + r, b[1] + r], fill=skin, outline=OUTLINE, width=lw)

    d.ellipse([.22 * S, .93 * S, .78 * S, .99 * S], fill=(0, 0, 0, 60))
    el(.4, .945, .08, .03, (95, 60, 50, 255), b=0)
    el(.6, .945, .08, .03, (95, 60, 50, 255), b=0)
    wave = math.sin(t * 9)
    limb((.29, .7), (.17, .8))                                   # resting arm
    cloth = (255, 214, 70, 255) if baby else (70, 115, 205, 255)
    el(.5, .78, .23, .18, cloth)                                 # body
    if baby:
        el(.5, .78, .04, .04, (255, 150, 60, 255))
    else:
        for bx in (.43, .57):
            el(bx, .69, .016, .016, (255, 215, 60, 255))
        d.rounded_rectangle([.44 * S, (.76 + bob) * S, .56 * S, (.84 + bob) * S], radius=int(.015 * S),
                            fill=(95, 140, 225, 255), outline=OUTLINE, width=lw)
    amp = 0.4 + mouth
    if mood == "shock":
        limb((.71, .7), (.86, .46 + .03 * wave))
    elif mood == "think":
        limb((.71, .7), (.6, .62))
    elif talk:
        limb((.71, .7), (.85, .6 + .06 * wave * amp))
    else:
        limb((.71, .7), (.83, .82))
    for sx in (-1, 1):                                           # ears
        ax = .5 + sx * .22
        poly([(ax + sx * .02, .34), (.5 + sx * .25, .12), (.5 + sx * .09, .22)], skin)
        poly([(ax + sx * .015, .3), (.5 + sx * .235, .16), (.5 + sx * .12, .23)], snout)
    el(.5, .4, .26, .22, skin)                                   # head
    el(.32, .47, .035, .022, (255, 120, 140, 255), False)
    el(.68, .47, .035, .022, (255, 120, 140, 255), False)
    rx, ry = (.052, .062) if baby else (.04, .05)
    if mood == "shock":
        ry += .012
    if blink:
        ry = .008
    for ex in (.4, .6):
        el(ex, .365, rx, ry, (255, 255, 255, 255))
        if not blink:
            el(ex + look * .012, .37, rx * .45, rx * .45, (30, 25, 40, 255), False)
            if baby:
                el(ex + look * .012 + .01, .35, .008, .008, (255, 255, 255, 255), False)
    by = {"happy": .295, "shock": .255, "think": .305}.get(mood, .295)
    for ex, tilt in ((.4, -1), (.6, 1)):
        yy = by + (.015 if (mood == "think" and tilt == 1) else 0)
        d.line([(ex - .05) * S, (yy + bob - .01 * tilt) * S, (ex + .05) * S, (yy + bob + .01 * tilt) * S],
               fill=OUTLINE, width=int(lw * (1.4 if baby else 2.4)))
    m = clamp(mouth + (.4 if mood == "shock" else 0))
    el(.5, .585, .05 + .02 * m, .008 + .042 * m, (150, 40, 50, 255))
    el(.5, .475, .115, .08, snout)                               # snout
    el(.465, .475, .014, .024, (150, 60, 90, 255), False)
    el(.535, .475, .014, .024, (150, 60, 90, 255), False)
    if baby:                                                     # bow
        poly([(.66, .17), (.56, .11), (.56, .23)], (90, 200, 220, 255))
        poly([(.66, .17), (.76, .11), (.76, .23)], (90, 200, 220, 255))
        el(.66, .17, .026, .026, (60, 160, 190, 255))
    else:                                                        # flat cap
        el(.5, .205, .19, .075, (140, 90, 50, 255))
        d.rounded_rectangle([.44 * S, (.225 + bob) * S, .78 * S, (.262 + bob) * S], radius=int(.015 * S),
                            fill=(120, 75, 40, 255), outline=OUTLINE, width=lw)
    return im.resize((size, size), Image.LANCZOS)


# ---------- emoji stickers ----------
_stickers = {}


def sticker(e):
    if e in _stickers:
        return _stickers[e]
    f = ImageFont.truetype(EMOJI_FONT, 109)
    base = (e or "").replace("\ufe0f", "")[:1]
    for ch in (base, "⭐"):
        im = Image.new("RGBA", (136, 128), (0, 0, 0, 0))
        if ch:
            ImageDraw.Draw(im).text((0, 0), ch, font=f, embedded_color=True)
        if im.getbbox():
            break
    im = im.resize((136 * 4, 128 * 4), Image.LANCZOS)
    pad = 40
    big = Image.new("RGBA", (im.width + 2 * pad, im.height + 2 * pad), (0, 0, 0, 0))
    big.paste(im, (pad, pad), im)
    ol = big.getchannel("A").filter(ImageFilter.MaxFilter(25))
    white = Image.new("RGBA", big.size, (255, 255, 255, 255))
    white.putalpha(ol)
    sh = Image.new("RGBA", big.size, (0, 0, 0, 255))
    sh.putalpha(ol.filter(ImageFilter.GaussianBlur(10)).point(lambda v: int(v * 0.4)))
    out = Image.new("RGBA", big.size, (0, 0, 0, 0))
    out.paste(sh, (0, 12), sh)
    out.alpha_composite(white)
    out.alpha_composite(big)
    _stickers[e] = out
    return out


# ---------- background ----------
_bg = {}


def ground_y(W, H):
    return int(H * (0.74 if H > W else 0.82))


def background(W, H, pi, t, seed):
    key = (W, H, pi)
    if key not in _bg:
        top, bot, _ = PALETTES[pi]
        im = Image.new("RGB", (W, H))
        px = ImageDraw.Draw(im)
        for y in range(H):
            r = y / H
            px.line([(0, y), (W, y)], fill=tuple(int(top[i] + (bot[i] - top[i]) * r) for i in range(3)))
        _bg[key] = im
    img = _bg[key].copy()
    rc = PALETTES[pi][2]
    mask = Image.new("L", (W, H), 0)
    md = ImageDraw.Draw(mask)
    cx, cy, R, n = W / 2, H * 0.42, math.hypot(W, H), 12
    step = 2 * math.pi / n
    for i in range(n):
        a0 = t * 0.3 + i * step
        a1 = a0 + step / 2
        md.polygon([(cx, cy), (cx + R * math.cos(a0), cy + R * math.sin(a0)),
                    (cx + R * math.cos(a1), cy + R * math.sin(a1))], fill=34)
    rnd = random.Random(seed)
    for _ in range(9):
        x0, sp, r0 = rnd.random() * W, 0.05 + rnd.random() * 0.1, min(W, H) * (0.015 + rnd.random() * 0.03)
        yy = (H * (1 - ((t * sp + rnd.random()) % 1)))
        xx = x0 + 18 * math.sin(t * 1.3 + x0)
        md.ellipse([xx - r0, yy - r0, xx + r0, yy + r0], fill=70)
    img.paste(rc, mask=mask)
    gy = ground_y(W, H)
    bot = PALETTES[pi][1]
    d = ImageDraw.Draw(img)
    d.rectangle([0, gy, W, H], fill=tuple(int(c * 0.55) for c in bot))
    d.line([(0, gy), (W, gy)], fill=tuple(int(c * 0.35) for c in bot), width=max(3, H // 180))
    return img


# ---------- objects ----------
_fonts = {}


def font(sz):
    if sz not in _fonts:
        _fonts[sz] = ImageFont.truetype(BOLD, sz)
    return _fonts[sz]


def draw_text(img, text, W, H, seg_t):
    if not text:
        return
    s = back(seg_t / 0.35)
    if s <= 0.05:
        return
    P = H > W
    base = int(W * 0.15) if P else int(H * 0.16)
    d = ImageDraw.Draw(img)
    while base > 20 and d.textlength(text, font=font(base)) > W * 0.9:
        base -= 4
    fs = max(10, int(base * s))
    d.text((W / 2, H * (0.1 if P else 0.13)), text, font=font(fs), fill=(255, 235, 80),
           stroke_width=max(3, fs // 8), stroke_fill=(40, 25, 50), anchor="mm")


def draw_prop(img, spec, cx, cy, size, seg_t, t, W, cam):
    st = sticker(spec.get("emoji", "⭐"))
    anim, e = spec.get("anim", "pop"), seg_t / 0.5
    s, dx, dy, rot = 1.0, 0.0, 0.0, 0.0
    if anim == "drop":
        dy = -(1 - bounce(e)) * img.height * 0.5
    elif anim == "slide_l":
        dx = -(1 - ease_out(e)) * W * 0.8
    elif anim == "slide_r":
        dx = (1 - ease_out(e)) * W * 0.8
    elif anim == "spin":
        s, rot = back(e), (1 - ease_out(e)) * 360
    else:
        s = back(e)
    if s <= 0.03:
        return
    rot += 4 * math.sin(t * 2.2)
    dy += 10 * math.sin(t * 3) * (size / 400)
    px = max(4, int(size * s * cam))
    im = st.resize((px, max(4, int(px * st.height / st.width))), Image.LANCZOS)
    if abs(rot) > 0.5:
        im = im.rotate(rot, resample=Image.BICUBIC, expand=True)
    x = int(W / 2 + (cx - W / 2) * cam + dx - im.width / 2)
    y = int(cy + dy - im.height / 2)
    img.paste(im, (x, y), im)


def draw_pig(img, kind, cx, size, t, mouth, mood, W, H, cam, talk, look):
    size = int(size * cam * (1 + 0.03 * mouth if talk else 1))
    blink = ((t + (0.7 if kind == "baby" else 0)) % 3.4) < 0.12
    m = pig(size, kind, t, mouth, mood, blink, look, talk)
    x = int(W / 2 + (cx - W / 2) * cam - size / 2)
    y = int(ground_y(W, H) + 0.02 * H - size * 0.95 - (size * 0.02 * mouth if talk else 0))
    img.paste(m, (x, y), m)


def frame(W, H, sp, t, k, seg_t, seg_len, speaker, mouth, scene_idx):
    P = H > W
    pi = int(sp.get("bg", 0)) % len(PALETTES)
    img = background(W, H, pi, t + scene_idx * 7, scene_idx)
    props = sp.get("props") or []
    stype = TYPES[(k + scene_idx) % 4]
    prop = props[k % len(props)] if props else None
    if prop is None and stype == "prop":
        stype = "two"
    cam = 1 + 0.13 * max(0.0, 1 - seg_t / 0.22) + 0.05 * clamp(seg_t / max(seg_len, 0.1))
    mood = sp.get("mood", "happy")
    other = "baby" if speaker == "papa" else "papa"
    lmood = "shock" if mood == "shock" else "happy"

    def put(who, x, size, pos):
        sx = pos[who]
        ox = pos["baby" if who == "papa" else "papa"]
        draw_pig(img, who, x, size, t, mouth if who == speaker else 0.0, mood if who == speaker else lmood,
                 W, H, cam, who == speaker, 1 if ox > sx else -1)

    if stype == "two":
        pos = {"papa": W * (0.3 if P else 0.27), "baby": W * (0.74 if P else 0.7)}
        if prop:
            draw_prop(img, prop, W / 2, H * (0.3 if P else 0.27), 0.5 * W if P else 0.3 * H, seg_t, t, W, cam)
        sizes = {"papa": 0.52 * W if P else 0.6 * H, "baby": 0.36 * W if P else 0.44 * H}
        for who in (other, speaker):
            put(who, pos[who], sizes[who], pos)
    elif stype == "mascot":      # close-up on whoever is talking
        sx = W * 0.5 if P else W * (0.36 if speaker == "papa" else 0.64)
        ox = W * (0.84 if speaker == "papa" else 0.16) if P else W * (0.8 if speaker == "papa" else 0.2)
        pos = {speaker: sx, other: ox}
        if prop:
            draw_prop(img, prop, W * (0.2 if P else 0.82), H * 0.3 if P else H * 0.28, 0.26 * W if P else 0.26 * H,
                      seg_t, t, W, cam)
        put(other, ox, 0.3 * W if P else 0.42 * H, pos)
        put(speaker, sx, 0.95 * W if P else 0.88 * H, pos)
    else:                        # prop hero, both pigs small at the bottom
        pos = {"papa": W * (0.22 if P else 0.2), "baby": W * (0.78 if P else 0.8)}
        draw_prop(img, prop, W / 2, H * (0.38 if P else 0.44), 0.62 * W if P else 0.55 * H, seg_t, t, W, cam)
        sizes = {"papa": 0.34 * W if P else 0.34 * H, "baby": 0.26 * W if P else 0.26 * H}
        for who in (other, speaker):
            put(who, pos[who], sizes[who], pos)
    if k == 0:
        draw_text(img, sp.get("big_text", ""), W, H, seg_t)
    if seg_t < 0.12:
        img = Image.blend(img, Image.new("RGB", img.size, (255, 255, 255)), 0.35 * (1 - seg_t / 0.12))
    return img


# ---------- lip-sync + scene loop ----------
def mouth_env(path, frames, fps):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "s16le", "-ac", "1", "-ar", "8000", "-"],
                         capture_output=True).stdout
    s = array.array("h")
    s.frombytes(raw[:len(raw) // 2 * 2])
    per = 8000 // fps
    vals = []
    for i in range(frames):
        seg = s[i * per:(i + 1) * per]
        vals.append(math.sqrt(sum(x * x for x in seg) / len(seg)) if len(seg) else 0.0)
    peak = sorted(vals)[int(len(vals) * 0.9)] if vals else 1
    peak = peak or 1
    out, prev = [], 0.0
    for v in vals:
        prev = prev * 0.5 + min(1.0, v / peak) * 0.5
        out.append(prev)
    return out


def render_scene(stdin, W, H, spec, lines, shot_sec, fps, scene_idx):
    """lines = [(speaker 'papa'|'baby', audio_path, frames), ...] played one after another."""
    segs, mouths = [], []
    for who, path, frames in lines:
        base = len(mouths)
        mouths += mouth_env(path, frames, fps)
        n = max(1, round(frames / fps / shot_sec))       # fast cuts inside long lines; a cut at every new speaker
        for j in range(n):
            segs.append((base + frames * j // n, base + frames * (j + 1) // n, who))
    for k, (a, b, who) in enumerate(segs):
        for f in range(a, b):
            img = frame(W, H, spec, f / fps + scene_idx * 3.1, k, (f - a) / fps, (b - a) / fps, who,
                        mouths[f], scene_idx)
            stdin.write(img.tobytes())

