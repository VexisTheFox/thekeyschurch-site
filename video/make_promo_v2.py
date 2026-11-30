"""The Keys Church promo v2: vertical 1080x1920, narrated, with sound design.

    python video/make_promo_v2.py
    python video/make_promo_v2.py --kies-from clip.mov --kies-start 0.75 --kies-end 9.9

--kies-from replaces the synthesized "Kies, Kies, Kies" chant with audio from a file.
Only use a clip you have the rights or the creator's permission to use.
Set ELEVENLABS_API_KEY in the environment to use ElevenLabs voices (cached in video/.tts-cache);
otherwise the Windows built-in voice is used.
Output: public/media/promo.mp4 and promo-poster.jpg
"""
import argparse, os, random, subprocess, tempfile, wave
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont
import imageio_ffmpeg

ap = argparse.ArgumentParser()
ap.add_argument("--kies-from"); ap.add_argument("--kies-start", type=float, default=0.0)
ap.add_argument("--kies-end", type=float, default=None)
args = ap.parse_args()

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMG = os.path.join(ROOT, "public", "img"); OUT = os.path.join(ROOT, "public", "media")
os.makedirs(OUT, exist_ok=True)
TMP = tempfile.mkdtemp(prefix="kies_")
FF = imageio_ffmpeg.get_ffmpeg_exe()
W, H, FPS, SR = 1080, 1920, 30, 48000
RED, FG, MUT, GOLD = (210, 20, 32), (238, 235, 228), (150, 148, 142), (233, 185, 73)
random.seed(11); np.random.seed(11)

# ---------------------------------------------------------------- voice
def tts(text, name, voice="Microsoft David Desktop", rate=-1):
    raw, out = os.path.join(TMP, name + "_raw.wav"), os.path.join(TMP, name + ".wav")
    ps = (
        "Add-Type -AssemblyName System.Speech;"
        "$s=New-Object System.Speech.Synthesis.SpeechSynthesizer;"
        f"$s.SelectVoice('{voice}');$s.Rate={rate};"
        "$f=New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(22050,"
        "[System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen,[System.Speech.AudioFormat.AudioChannel]::Mono);"
        f"$s.SetOutputToWaveFile('{raw}',$f);$s.Speak(\"{text}\");$s.Dispose()")
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True)
    return raw

XI_KEY = os.environ.get("ELEVENLABS_API_KEY")
XI_NARRATOR = os.environ.get("ELEVENLABS_VOICE", "nPczCjzI2devNBz1zQrb")  # "Brian": deep narrator
XI_SCREAM = os.environ.get("ELEVENLABS_SCREAM_VOICE", "pNInz6obpgDQGcFmaJgB")  # "Adam"
CACHE = os.path.join(ROOT, "video", ".tts-cache"); os.makedirs(CACHE, exist_ok=True)
def xi_tts(text, name, voice, stability=0.45, style=0.35):
    import hashlib, json, urllib.request
    h = hashlib.sha1(f"{voice}|{stability}|{style}|{text}".encode()).hexdigest()[:12]
    path = os.path.join(CACHE, f"{name}_{h}.mp3")
    if not os.path.exists(path):  # cached so re-renders don't spend credits
        req = urllib.request.Request(
            f"https://api.elevenlabs.io/v1/text-to-speech/{voice}?output_format=mp3_44100_128",
            data=json.dumps({"text": text, "model_id": "eleven_multilingual_v2",
                             "voice_settings": {"stability": stability, "similarity_boost": 0.8,
                                                "style": style, "use_speaker_boost": True}}).encode(),
            headers={"User-Agent": "promo-renderer/1.0", "xi-api-key": XI_KEY, "Content-Type": "application/json", "Accept": "audio/mpeg"})
        with urllib.request.urlopen(req, timeout=120) as r, open(path, "wb") as f: f.write(r.read())
    return path

def load_audio(path, af="", start=None, end=None):
    cmd = [FF, "-loglevel", "error"]
    if start is not None: cmd += ["-ss", str(start)]
    if end is not None: cmd += ["-to", str(end)]
    cmd += ["-i", path, "-vn", "-ac", "1", "-ar", str(SR)]
    if af: cmd += ["-af", af]
    cmd += ["-f", "f32le", "-"]
    return np.frombuffer(subprocess.run(cmd, capture_output=True, check=True).stdout, np.float32).copy()

# deep, slightly radio-treated narrator
NARR_FX = ("asetrate=22050*0.86,aresample=48000,atempo=1.06,highpass=f=80,lowpass=f=7500,"
           "acompressor=threshold=0.1:ratio=4:attack=5:release=80,volume=1.6")
LINES = {
    "n1": "July tenth, twenty eleven. Odyssey Nine reached Europa. And then, it went silent.",
    "n2": "They told us it was an electrical failure.",
    "n3": "Four of the crew never came home.",
    "n4": "But one man survived. Thirty years, alone on Europa.",
    "n5": "And he heard them. Calling our names.",
    "n6": "We remember. We believe. Join the Keys Church. The keys church dot site.",
}
if XI_KEY:
    NARR_FX = ("highpass=f=70,lowpass=f=9000,acompressor=threshold=0.12:ratio=3:attack=5:release=100,"
               "silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
               "silenceremove=start_periods=1:start_threshold=-45dB,areverse,volume=1.3")
    VO = {k: load_audio(xi_tts(v, k, XI_NARRATOR), NARR_FX) for k, v in LINES.items()}
else:
    VO = {k: load_audio(tts(v, k), NARR_FX) for k, v in LINES.items()}
dur = {k: len(v) / SR for k, v in VO.items()}

# ---------------------------------------------------------------- dsp helpers
def fftconv(x, ir):
    n = len(x) + len(ir) - 1; nf = 1 << (n - 1).bit_length()
    return np.fft.irfft(np.fft.rfft(x, nf) * np.fft.rfft(ir, nf), nf)[:n]
def reverb(x, secs=1.8, decay=0.5, wet=0.35):
    t = np.arange(int(secs * SR)) / SR
    out = []
    for _ in range(2):
        ir = np.random.randn(len(t)) * np.exp(-t / decay); ir[0] = 0; ir /= np.abs(ir).sum() / 6
        out.append(fftconv(x, ir))
    dry = np.pad(x, (0, len(out[0]) - len(x)))
    return np.stack([dry * (1 - wet) + out[0] * wet, dry * (1 - wet) + out[1] * wet], 1)
def pitch(x, f):  # resample: f<1 lowers pitch and lengthens
    n = int(len(x) / f); return np.interp(np.arange(n) * f, np.arange(len(x)), x).astype(np.float32)
def lowpass(x, a):  # one-pole, a in (0,1); a may be an array
    y = np.empty_like(x); acc = 0.0; a = np.broadcast_to(a, x.shape)
    for i in range(len(x)): acc += a[i] * (x[i] - acc); y[i] = acc
    return y
def env(n, att, rel):
    e = np.ones(n); a, r = int(att * SR), int(rel * SR)
    if a: e[:a] = np.linspace(0, 1, a)
    if r: e[-r:] *= np.linspace(1, 0, r)
    return e
def tarr(d): return np.arange(int(d * SR)) / SR

def sfx_boom(d=2.2):
    t = tarr(d); f = 30 + 70 * np.exp(-t * 6)
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 2.2)
    click = np.random.randn(len(t)) * np.exp(-t * 60) * 0.5
    return np.tanh((s + click) * 1.8) * 0.9
def sfx_whoosh(d=1.2, up=True):
    n = int(d * SR); x = np.random.randn(n).astype(np.float32)
    sweep = np.linspace(0.01, 0.35, n) if up else np.linspace(0.35, 0.01, n)
    return lowpass(x, sweep) * np.sin(np.linspace(0, np.pi, n)) ** 2 * 1.4
def sfx_beep(f=1250, d=0.12):
    t = tarr(d); return np.sign(np.sin(2 * np.pi * f * t)) * env(len(t), .005, .03) * 0.18
def sfx_glitch(d=0.25):
    n = int(d * SR); x = np.random.randn(n)
    hold = np.repeat(x[::120], 120)[:n]; return np.tanh(hold * 2) * env(n, 0, .05) * 0.5
def sfx_static(d):
    x = np.random.randn(int(d * SR)); return np.diff(x, prepend=0) * 0.06
def sfx_thump(d=0.35):
    t = tarr(d); return np.sin(2 * np.pi * (55 + 40 * np.exp(-t * 30)) * t) * np.exp(-t * 14)
def sfx_riser(d):
    n = int(d * SR); t = np.arange(n) / SR
    tone = sum(np.sin(2 * np.pi * f * (1 + t / d) * t) for f in (110, 164.8, 220)) / 3
    return (lowpass(np.random.randn(n), np.linspace(0.01, 0.5, n)) * 0.8 + tone * 0.5) * (t / d) ** 2
def sfx_stamp():
    t = tarr(0.3); return (np.random.randn(len(t)) * np.exp(-t * 40) * 0.6 + np.sin(2 * np.pi * 90 * t) * np.exp(-t * 18))

# ---------------------------------------------------------------- chant
def chant():
    if args.kies_from:
        x = load_audio(args.kies_from, "", args.kies_start, args.kies_end)
        x = x / (np.abs(x).max() + 1e-9)
        # find the spoken "Kies" onsets in the sample
        blk = int(SR * 0.03); rms = np.array([np.sqrt((x[i:i + blk] ** 2).mean()) for i in range(0, len(x), blk)])
        on = rms > rms.max() * 0.35; hits, last = [], -9
        for i in range(1, len(on)):
            if on[i] and not on[i - 1] and i * .03 - last > 0.3: hits.append(i * .03); last = i * .03
        hits = hits[:3] or [0.0]
        # build: sample, then the last "Kies" pitched down and distorted as the final scream
        seg = x[int(hits[-1] * SR):]
        scream = np.tanh(pitch(seg, 0.7) * 4) * 0.9
        at = len(x) / SR + 0.25; out = np.zeros(int((at + len(scream) / SR + 0.3) * SR))
        out[:len(x)] += x; out[int(at * SR):int(at * SR) + len(scream)] += scream
        wet = reverb(out, 2.2, 0.6, 0.3)[:len(out)]
        return wet, hits + [at]
    if XI_KEY:
        word_m = load_audio(xi_tts("KEYS!", "kies_m", XI_SCREAM, 0.25, 0.8))
        word_f = load_audio(xi_tts("Keys...", "kies_f", XI_NARRATOR, 0.3, 0.6))
    else:
        word_m = load_audio(tts("Keys!", "kies_m", rate=0), "aresample=48000", None, None)
        word_f = load_audio(tts("Keys!", "kies_f", "Microsoft Zira Desktop", rate=0), "aresample=48000")
    def trim(x):
        idx = np.where(np.abs(x) > 0.02)[0]; return x[idx[0]:idx[-1]] if len(idx) else x
    word_m, word_f = trim(word_m), trim(word_f)
    def layer(g, deep=0.7):
        a, b, c = pitch(word_m, deep), pitch(word_m, deep * 1.22), pitch(word_f, 0.92)
        n = max(map(len, (a, b, c))) + 2000; out = np.zeros(n)
        out[:len(a)] += a; out[700:700 + len(b)] += b * 0.6; out[300:300 + len(c)] += c * 0.45
        return np.tanh(out * 2.5 * g) * 0.8
    hits = [0.0, 0.8, 1.6, 2.7]; length = 5.0
    dry = np.zeros(int(length * SR))
    for i, h in enumerate(hits[:3]):
        s = layer(0.7 + i * 0.25); dry[int(h * SR):int(h * SR) + len(s)] += s
    scream = layer(1.6, 0.55); scream = pitch(scream, 0.9)
    s0 = int(hits[3] * SR); dry[s0:s0 + len(scream)] += scream
    dry[s0:s0 + int(.6 * SR)] += np.random.randn(int(.6 * SR)) * np.exp(-np.arange(int(.6 * SR)) / SR * 5) * 0.4
    wet = reverb(dry, 2.5, 0.7, 0.45)[:len(dry)]
    return wet, hits

CHANT, HITS = chant()
chant_len = len(CHANT) / SR
if HITS is None:  # external clip: detect loud onsets for the visual slams
    m = np.abs(CHANT[:, 0]); blk = int(SR * 0.05)
    rms = np.array([m[i:i + blk].mean() for i in range(0, len(m), blk)])
    thr = rms.max() * 0.45; HITS, last = [], -9
    for i, v in enumerate(rms):
        if v > thr and i * 0.05 - last > 0.5: HITS.append(i * 0.05); last = i * 0.05
    HITS = HITS[:4] or [0.0]

# ---------------------------------------------------------------- timeline
S = {}; t = 0.0
def scene(name, length): global t; S[name] = (t, t + length); t += length
scene("intro", 3.6)
scene("europa", dur["n1"] + 1.2)
scene("power", dur["n2"] + 2.4)
scene("crew", max(dur["n3"] + 1.0, 6.0))
scene("survivor", dur["n4"] + 1.4)
scene("names", dur["n5"] + 1.6)
scene("chant", chant_len + 0.3)
scene("end", dur["n6"] + 2.8)
TOTAL = t
VO_AT = {"n1": S["europa"][0] + 0.5, "n2": S["power"][0] + 0.9, "n3": S["crew"][0] + 0.3,
         "n4": S["survivor"][0] + 0.3, "n5": S["names"][0] + 0.4, "n6": S["end"][0] + 0.6}

# ---------------------------------------------------------------- mix
mix = np.zeros((int(TOTAL * SR) + SR, 2))
def add(sig, at, gain=1.0, pan=0.0):
    if sig.ndim == 1: sig = np.stack([sig * (1 - max(pan, 0)), sig * (1 + min(pan, 0))], 1)
    i = int(at * SR); j = min(len(mix), i + len(sig)); mix[i:j] += sig[:j - i] * gain

# drone bed (stops for the chant, returns for the end card)
td = tarr(TOTAL + 1)
drone = sum(np.sin(2 * np.pi * f * td + p) for f, p in ((55, 0), (55.3, 1), (82.4, 2), (110.2, 3))) / 4
drone *= 0.5 + 0.5 * np.sin(2 * np.pi * 0.08 * td)
gate = np.ones_like(td); c0, c1 = S["chant"]
gate[int(c0 * SR):int(S["end"][0] * SR)] = 0
gate = lowpass(gate.astype(np.float32), 0.0008)
add(drone * gate * 0.16, 0)
add(sfx_static(S["intro"][1]) * env(int(S["intro"][1] * SR), .2, .6), 0, 1.2)
for k in range(6): add(sfx_beep(1250 if k % 2 else 900), 0.4 + k * 0.42, 0.8)
add(sfx_boom(), S["europa"][0], 1.0)
add(sfx_whoosh(1.4), S["europa"][0] - 0.9, 0.5)
p0 = S["power"][0]
add(sfx_glitch(0.4), p0, 1.0); add(sfx_boom(1.5), p0 + 0.05, 0.7)
for k in range(8): add(sfx_beep(780, 0.22), p0 + 0.6 + k * 0.5, 0.55, pan=0.3)
add(sfx_static(1.5), p0 + dur["n2"] + 0.9, 0.9)
for i in range(4):
    at = S["crew"][0] + i * (S["crew"][1] - S["crew"][0]) / 4
    add(sfx_whoosh(0.5, False), at - 0.25, 0.3); add(sfx_stamp(), at + 0.45, 0.6)
add(sfx_boom(), S["survivor"][0], 0.8)
add(sfx_whoosh(1.0), S["survivor"][0] - 0.6, 0.4)
for k in range(int((S["names"][1] - S["names"][0]) / 0.85) + 1):
    at = S["names"][0] + k * 0.85; add(sfx_thump(), at, 0.9); add(sfx_thump(), at + 0.22, 0.6)
add(sfx_riser(S["names"][1] - S["names"][0]), S["names"][0], 0.55)
add(CHANT, c0, 1.0)
for h in HITS: add(sfx_glitch(0.18), c0 + h, 0.6); add(sfx_boom(1.2), c0 + h, 0.35)
add(sfx_boom(3.0), S["end"][0], 0.9)
for k, at in VO_AT.items(): add(reverb(VO[k], 1.2, 0.25, 0.12), at, 1.0)
mix = mix[:int(TOTAL * SR)]
mix = np.tanh(mix * 1.1); mix /= np.abs(mix).max() / 0.89
wav = os.path.join(TMP, "mix.wav")
with wave.open(wav, "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((mix * 32767).astype(np.int16).tobytes())

# ---------------------------------------------------------------- visuals
F = "C:/Windows/Fonts/"
def font(n, s): return ImageFont.truetype(F + n, s)
IMPACT = lambda s: font("impact.ttf", s)
BOLD = lambda s: font("arialbd.ttf", s)
MONO = lambda s: font("consolab.ttf", s)
REG = lambda s: font("arial.ttf", s)

def load(n):
    im = Image.open(os.path.join(IMG, n)).convert("RGB")
    if n in ("watkins.jpg", "waldron.jpg", "algo.jpg", "bartolozzi.jpg"):  # trim black scan borders
        w, h = im.size; im = im.crop((int(w * .02), int(h * .06), int(w * .95), int(h * .96)))
    return im
P = {k: load(v) for k, v in {"europa": "europa.jpg", "jupiter": "jupiter.jpg", "hatch": "baker-hatch.jpg",
     "tape": "bartolozzi-tape.png", "crew": "crew.gif", "watkins": "watkins.jpg", "waldron": "waldron.jpg",
     "algo": "algo.jpg", "bartolozzi": "bartolozzi.jpg"}.items()}

def cover(img, w=W, h=H, zoom=1.0, cx=.5, cy=.5, rs=Image.BILINEAR):
    s = max(w / img.width, h / img.height) * zoom
    im = img.resize((int(img.width * s) + 2, int(img.height * s) + 2), rs)
    x, y = int((im.width - w) * cx), int((im.height - h) * cy)
    return im.crop((x, y, x + w, y + h))
BLUR = {k: Image.blend(Image.new("RGB", (W, H)), cover(v, rs=Image.LANCZOS).filter(ImageFilter.GaussianBlur(40)), .45)
        for k, v in P.items()}
# pre-upscaled, sharpened foregrounds so per-frame zoom stays crisp
SHARP = {k: v.resize((int(v.width * 1300 / v.width), int(v.height * 1300 / v.width)), Image.LANCZOS)
         .filter(ImageFilter.UnsharpMask(2, 80, 2)) for k, v in P.items()}

vy, vx = np.ogrid[:H, :W]
vig = 1 - 0.75 * np.clip(((vx - W / 2) / (W * .75)) ** 2 + ((vy - H / 2) / (H * .7)) ** 2, 0, 1)
VIG = Image.fromarray((np.dstack([vig] * 3) * 255).astype(np.uint8))
GRAIN = [Image.fromarray(np.random.normal(128, 9, (H // 2, W // 2)).clip(0, 255).astype(np.uint8))
         .resize((W, H)).convert("RGB") for _ in range(6)]

_tc = {}
def timg(s, f, fill=FG, stroke=0, sfill=(0, 0, 0)):
    key = (s, f.path, f.size, fill, stroke)
    if key not in _tc:
        b = f.getbbox(s, stroke_width=stroke); pad = 10 + stroke
        im = Image.new("RGBA", (b[2] - b[0] + pad * 2, b[3] - b[1] + pad * 2))
        ImageDraw.Draw(im).text((pad - b[0], pad - b[1]), s, font=f, fill=fill, stroke_width=stroke, stroke_fill=sfill)
        _tc[key] = im
    return _tc[key]
def put(im, ti, cx, cy, a=1.0, sc=1.0):
    if a <= 0: return
    if sc != 1: ti = ti.resize((max(1, int(ti.width * sc)), max(1, int(ti.height * sc))), Image.BILINEAR)
    m = ti.getchannel("A")
    if a < 1: m = m.point(lambda v: int(v * a))
    im.paste(ti.convert("RGB"), (int(cx - ti.width / 2), int(cy - ti.height / 2)), m)
def ease(x): x = min(max(x, 0), 1); return x * x * (3 - 2 * x)
def eout(x): x = min(max(x, 0), 1); return 1 - (1 - x) ** 3
def fade(im, a): return Image.blend(Image.new("RGB", (W, H)), im, min(max(a, 0), 1))
def rgbsplit(im, d):
    if not d: return im
    r, g, b = im.split(); return Image.merge("RGB", (ImageChops.offset(r, d, 0), g, ImageChops.offset(b, -d, 0)))
def shake(im, amt):
    if amt <= 0: return im
    return ImageChops.offset(im, random.randint(-amt, amt), random.randint(-amt, amt))
def framed(key, lt, zoom0=1.0, zoom1=1.12, top=None, width=980):
    im = BLUR[key].copy(); src = SHARP[key]
    z = zoom0 + (zoom1 - zoom0) * ease(lt); w = int(width * z); h = int(src.height * w / src.width)
    fg = src.resize((w, h), Image.BILINEAR)
    cw, ch = min(w, width), min(h, 1300)
    fg = fg.crop(((w - cw) // 2, (h - ch) // 2, (w - cw) // 2 + cw, (h - ch) // 2 + ch))
    y = top if top is not None else (H - ch) // 2
    im.paste(fg, ((W - cw) // 2, y)); return im
def caption(im, s, y, a=1.0, size=58, fill=FG):
    put(im, timg(s, BOLD(size), fill, 3), W / 2, y, a)
def subtitle(im, t, key):
    at = VO_AT[key]; d = dur[key]
    if at <= t <= at + d + 0.3:
        words = LINES[key].split(); n = int(len(words) * min(1, (t - at) / d * 1.05)) + 1
        shown = words[:n]; lines, cur = [], ""
        for w_ in shown:
            if len(cur) + len(w_) > 24: lines.append(cur); cur = w_
            else: cur = (cur + " " + w_).strip()
        lines.append(cur); lines = lines[-2:]
        for i, ln in enumerate(lines):
            put(im, timg(ln, BOLD(56), FG, 4), W / 2, 1610 + i * 74)
def hud(im, t, label="ODYSSEY 9 // CAM 02"):
    d = ImageDraw.Draw(im)
    if int(t * 2) % 2: d.ellipse([60, 70, 86, 96], fill=RED)
    d.text((100, 64), "REC", font=MONO(34), fill=FG)
    d.text((60, 120), label, font=MONO(28), fill=MUT)
    d.text((W - 60, 64), f"JUL 10 2011  {12 + int(t // 60):02d}:{15 + int(t) % 45:02d}", font=MONO(28), fill=MUT, anchor="ra")

CREW = [("watkins", "DARREN WATKINS JR.", "LOST"), ("waldron", "FORREST WALDRON", "LOST"),
        ("algo", "MATEO O. ALGO", "LOST"), ("bartolozzi", "JOE BARTOLOZZI", "MISSING")]
DUST = [(random.random() * W, random.random() * H, random.uniform(1, 3.5), random.uniform(8, 30)) for _ in range(70)]

def key_icon(im, cx, cy, s, col):
    d = ImageDraw.Draw(im); r = 70 * s; w = int(18 * s)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=col, width=w)
    d.line([(cx + r, cy), (cx + r + 200 * s, cy)], fill=col, width=w)
    for off in (130, 175): d.line([(cx + r + off * s, cy), (cx + r + off * s, cy + 50 * s)], fill=col, width=w)

def frame(t):
    def L(name): a, b = S[name]; return (t - a) / (b - a), t - a, b - a
    im = Image.new("RGB", (W, H)); fx_split = 0; fx_shake = 0; footage = False
    if t < S["intro"][1]:
        lt, el, _ = L("intro")
        if random.random() < 0.25: im = fade(GRAIN[random.randrange(6)], .25)
        msg = ["> INCOMING TRANSMISSION", "> SOURCE: EUROPA", "> ODYSSEY 9", "> SIGNAL DEGRADED"]
        d = ImageDraw.Draw(im); chars = int(el * 32)
        for i, ln in enumerate(msg):
            shown = ln[:max(0, chars - sum(len(m) for m in msg[:i]))]
            d.text((90, 760 + i * 80), shown, font=MONO(52), fill=RED)
        if int(el * 3) % 2: d.text((90, 760 + 4 * 80), "_", font=MONO(52), fill=RED)
        fx_split = random.choice([0, 0, 0, 6]) if el > 2.5 else 0
    elif t < S["europa"][1]:
        lt, el, ln = L("europa")
        bg = cover(P["jupiter"], zoom=1.6 - .2 * ease(lt), cy=.5); im = fade(bg, .55)
        sz = int(700 + 320 * ease(lt)); eu = SHARP["europa"].resize((sz, sz), Image.BILINEAR)
        m = Image.new("L", (sz, sz)); ImageDraw.Draw(m).ellipse([sz * .07, sz * .07, sz * .93, sz * .93], fill=255)
        m = m.filter(ImageFilter.GaussianBlur(6)); im.paste(eu, ((W - sz) // 2, 700 - sz // 2 + int(60 * lt)), m)
        im = fade(im, el / 0.6)
        put(im, timg("JULY 10, 2011", IMPACT(150), FG, 4), W / 2 - 300 * (1 - eout(el - .3)), 1280, ease((el - .3) * 2))
        put(im, timg("EUROPA . MOON OF JUPITER", MONO(40), GOLD), W / 2, 1390, ease(el - .9))
        fx_shake = int(14 * max(0, 1 - el * 2.5))
    elif t < S["power"][1]:
        lt, el, ln = L("power"); footage = True
        if el < 0.9:
            flick = random.random() < 0.5
            im = cover(P["tape"], zoom=1.1) if flick else im
            put(im, timg("12:32  POWER FAILURE", IMPACT(110), RED, 4), W / 2, H / 2, 1 if int(el * 8) % 2 else .2)
            fx_split = 14
        else:
            k = el - 0.9; im = framed("tape", k / (ln - .9), 1.0, 1.15, top=330)
            alarm = 0.5 + 0.5 * np.sin(k * 2 * np.pi * 2)
            im = Image.blend(im, Image.new("RGB", (W, H), RED), 0.12 * alarm)
            put(im, timg("ELECTRICAL FAILURE?", IMPACT(120), FG, 5), W / 2, 230, eout(k * 2))
            if k > dur["n2"] + .2:
                put(im, timg("WE DON'T BELIEVE IT.", IMPACT(96), RED, 5), W / 2, 1460, eout((k - dur["n2"] - .2) * 3),
                    1.6 - .6 * eout((k - dur["n2"] - .2) * 3))
            fx_split = random.choice([0, 0, 0, 0, 10])
    elif t < S["crew"][1]:
        lt, el, ln = L("crew"); seg = ln / 4; i = min(3, int(el // seg)); k = (el - i * seg) / seg
        key, name, st = CREW[i]
        im = framed(key, k, 1.0, 1.08, top=300, width=880)
        im = Image.blend(im, im.convert("L").convert("RGB"), .7)
        im = fade(im, k * 6)
        put(im, timg(name, IMPACT(96), FG, 4), W / 2 + 200 * (1 - eout(k * 3)), 1350, eout(k * 3))
        if k > .3:
            sk = eout((k - .3) * 5); col = RED if st == "LOST" else GOLD
            put(im, timg(st, IMPACT(150), col, 6), W / 2, 1000, sk, 2.2 - 1.2 * sk)
            fx_shake = int(16 * max(0, 1 - (k - .3) * 10))
        put(im, timg(f"CREW MEMBER {i + 1} / 5", MONO(36), MUT), W / 2, 220)
    elif t < S["survivor"][1]:
        lt, el, ln = L("survivor"); footage = True
        im = framed("hatch", lt, 1.0, 1.1, top=360); im = fade(im, el / .3)
        yrs = int(30 * ease((el - 1.0) / max(.1, ln - 2.2)))
        put(im, timg("ONE SURVIVOR", IMPACT(130), FG, 5), W / 2, 260, eout(el * 2))
        put(im, timg(f"{yrs} YEARS", IMPACT(220), GOLD, 6), W / 2, 1300, ease(el - .8))
        put(im, timg("CASE DYLAN BAKER", MONO(44), FG, 3), W / 2, 1160, ease(el - 1.2))
        fx_shake = int(10 * max(0, 1 - el * 3))
    elif t < S["names"][1]:
        lt, el, ln = L("names")
        im = fade(cover(P["crew"], zoom=1.4 - .25 * lt, cy=.3).convert("L").convert("RGB"), .35 * (1 - lt))
        beat = (el % 0.85) < 0.12
        a = ease((el - dur["n5"] * 0.5) * 2)
        put(im, timg("THEY KNOW", IMPACT(170), FG, 5), W / 2, 760, a, 1.06 if beat else 1)
        put(im, timg("YOUR NAME", IMPACT(170), RED, 5), W / 2, 960, ease((el - dur["n5"] * .7) * 2), 1.06 if beat else 1)
        fx_shake = int(lt * 10); fx_split = int(lt * 12) if random.random() < lt else 0
    elif t < S["chant"][1]:
        lt, el, ln = L("chant")
        last = max([h for h in HITS if h <= el], default=None)
        n = sum(1 for h in HITS if h <= el); since = el - last if last is not None else 9
        if n >= len(HITS) and len(HITS) > 1:  # the scream
            im = Image.blend(cover(P["tape"], zoom=1.3), Image.new("RGB", (W, H), RED), .55 + .3 * random.random())
            put(im, timg("KIES!", IMPACT(380), FG, 10), W / 2, H / 2, 1, 1.25 - .25 * eout(since * 4))
            fx_shake, fx_split = 40, 30
        else:
            for j in range(min(n, 3)):
                put(im, timg("KIES.", IMPACT(300), FG if j < n - 1 else RED, 8), W / 2, 560 + j * 400,
                    1, 1.0 if j < n - 1 else 1.5 - .5 * eout(since * 5))
            if since < .15: im = Image.blend(im, Image.new("RGB", (W, H), RED), .5)
            fx_shake = int(30 * max(0, 1 - since * 4)); fx_split = int(24 * max(0, 1 - since * 3))
    else:
        lt, el, ln = L("end")
        im = fade(cover(P["jupiter"], zoom=1.5 - .15 * lt), .3 * ease(el - .4))
        for (x, y, r, sp) in DUST:
            yy = (y - el * sp) % H; ImageDraw.Draw(im).ellipse([x - r, yy - r, x + r, yy + r], fill=(90, 80, 70))
        a = ease((el - .4) * 1.5); col = tuple(int(c * a) for c in RED)
        key_icon(im, W / 2 - 150, 640, 1.0 + .03 * np.sin(el * 3), col)
        put(im, timg("THE KEYS", IMPACT(190), FG, 0), W / 2, 920, a)
        put(im, timg("CHURCH", IMPACT(190), FG, 0), W / 2, 1110, ease((el - .7) * 1.5))
        put(im, timg("WE REMEMBER ODYSSEY 9", MONO(42), MUT), W / 2, 1250, ease(el - 1.4))
        b = ease(el - 2.0); pulse = 1 + .04 * np.sin(el * 5)
        if b > 0:
            btn = Image.new("RGBA", (760, 130), RED + (255,)); ImageDraw.Draw(btn).text((380, 65), "thekeyschurch.site",
                font=BOLD(66), fill=(255, 255, 255), anchor="mm")
            put(im, btn, W / 2, 1440, b, pulse)
    if footage: hud(im, t)
    for key in VO_AT:
        if key != "n6": subtitle(im, t, key)
    im = rgbsplit(shake(im, fx_shake), fx_split)
    im = ImageChops.multiply(im, VIG)
    im = ImageChops.overlay(im, GRAIN[int(t * FPS / 3) % 6]) if footage else Image.blend(im, ImageChops.overlay(im, GRAIN[int(t * FPS / 3) % 6]), .5)
    return im

out = os.path.join(OUT, "promo.mp4")
p = subprocess.Popen([FF, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
    "-r", str(FPS), "-i", "-", "-i", wav, "-map", "0:v", "-map", "1:a",
    "-c:v", "libx264", "-preset", "slow", "-crf", "22", "-pix_fmt", "yuv420p", "-profile:v", "high",
    "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
for i in range(int(TOTAL * FPS)): p.stdin.write(frame(i / FPS).tobytes())
p.stdin.close(); p.wait()
frame(S["end"][1] - 0.5).save(os.path.join(OUT, "promo-poster.jpg"), quality=90)
print(f"wrote {out}  {TOTAL:.1f}s  {os.path.getsize(out) // 1024} KB  chant hits {HITS}")
print("scenes", {k: (round(a, 1), round(b, 1)) for k, (a, b) in S.items()})
