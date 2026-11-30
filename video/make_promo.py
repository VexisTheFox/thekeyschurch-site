"""Render the promo video: python video/make_promo.py  ->  public/media/promo.mp4"""
import random, subprocess, os
from PIL import Image, ImageDraw, ImageFont, ImageChops
import imageio_ffmpeg

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMG = os.path.join(ROOT, "public", "img")
OUT = os.path.join(ROOT, "public", "media"); os.makedirs(OUT, exist_ok=True)
W = H = 1080; FPS = 30; DUR = 32
RED = (193, 18, 31); FG = (233, 230, 223); MUT = (139, 138, 134)
F = "C:/Windows/Fonts/"
def font(name, size): return ImageFont.truetype(F + name, size)
BIG, MID, SM, MONO = font("arialbd.ttf", 150), font("arialbd.ttf", 64), font("arial.ttf", 40), font("consola.ttf", 34)
random.seed(7)

def load(name):
    return Image.open(os.path.join(IMG, name)).convert("RGB")
PICS = {k: load(v) for k, v in {
    "europa": "europa.jpg", "jupiter": "jupiter.jpg", "crew": "crew.gif", "hatch": "baker-hatch.jpg",
    "tape": "bartolozzi-tape.png", "watkins": "watkins.jpg", "waldron": "waldron.jpg",
    "algo": "algo.jpg", "bartolozzi": "bartolozzi.jpg"}.items()}
NOISE = [Image.effect_noise((W // 2, H // 2), 90).resize((W, H)).convert("RGB") for _ in range(8)]
SCAN = Image.new("RGB", (W, H), (0, 0, 0)); d = ImageDraw.Draw(SCAN)
for y in range(0, H, 4): d.line([(0, y), (W, y)], fill=(40, 40, 40))

def ease(t): return t * t * (3 - 2 * t)
def cover(img, zoom=1.0, cx=.5, cy=.5):
    s = max(W / img.width, H / img.height) * zoom
    im = img.resize((int(img.width * s) + 1, int(img.height * s) + 1), Image.LANCZOS)
    x = int((im.width - W) * cx); y = int((im.height - H) * cy)
    return im.crop((x, y, x + W, y + H))
def text(d, xy, s, f, fill=FG, anchor="mm"): d.text(xy, s, font=f, fill=fill, anchor=anchor)
def fade(im, a): return Image.blend(Image.new("RGB", (W, H)), im, max(0, min(1, a)))
def glitch(im, amt):
    r, g, b = im.split()
    return Image.merge("RGB", (ImageChops.offset(r, amt, 0), g, ImageChops.offset(b, -amt, 0)))

CREW = [("watkins", "DARREN WATKINS JR.", "LOST"), ("waldron", "FORREST WALDRON", "LOST"),
        ("algo", "MATEO O. ALGO", "LOST"), ("bartolozzi", "JOE BARTOLOZZI", "MISSING")]

def frame(t):
    im = Image.new("RGB", (W, H)); d = ImageDraw.Draw(im)
    if t < 4:  # typed transmission
        msg = "> LAST TRANSMISSION . ODYSSEY 9\n> 10 JUL 2011 . 13:24 MT\n> SIGNAL DEGRADED"
        n = int(len(msg) * min(1, t / 3)); cur = "_" if int(t * 3) % 2 else " "
        d.multiline_text((90, 420), msg[:n] + cur, font=MONO, fill=RED, spacing=18)
    elif t < 8:  # KIES
        lt = t - 4; words = ["KIES.", "KIES.", "KIES."]
        for i, w in enumerate(words):
            if lt > i * .8: text(d, (W // 2, 330 + i * 200), w, BIG)
        im = glitch(im, random.choice([0, 0, 0, 8, -14, 20]))
    elif t < 12:  # Europa
        lt = (t - 8) / 4
        im = fade(cover(PICS["europa"], 1 + .25 * ease(lt)), min(1, lt * 3)); d = ImageDraw.Draw(im)
        text(d, (W // 2, 880), "JULY 10, 2011", MID); text(d, (W // 2, 960), "Odyssey 9 fell to Europa.", SM)
    elif t < 20:  # crew
        i = int((t - 12) // 2); lt = ((t - 12) % 2) / 2; key, name, st = CREW[i]
        p = PICS[key]; im = cover(p, 1.05 + .1 * lt, .5, .3).convert("L").convert("RGB")
        im = fade(im, min(1, lt * 4)); d = ImageDraw.Draw(im)
        d.rectangle([0, 860, W, H], fill=(7, 8, 10)); text(d, (W // 2, 925), name, MID)
        text(d, (W // 2, 1000), st, MONO, RED if st == "LOST" else (233, 185, 73))
    elif t < 24:  # hatch footage
        lt = (t - 20) / 4; im = cover(PICS["hatch"], 1 + .08 * ease(lt), .5, 1.0)
        if random.random() < .15: im = glitch(im, random.choice([12, -18]))
    elif t < 28:  # the claim
        lt = t - 24
        text(d, (W // 2, 440), "They said it was", SM, MUT); text(d, (W // 2, 510), "an electrical failure.", SM, MUT)
        if lt > 1.6: text(d, (W // 2, 640), "WE KNOW THE TRUTH.", MID, RED)
    else:  # end card
        lt = t - 28; im = fade(cover(PICS["jupiter"], 1.3), .35); d = ImageDraw.Draw(im)
        a = min(1, lt * 2); c = tuple(int(v * a) for v in FG)
        text(d, (W // 2, 440), "THE KEYS CHURCH", font("arialbd.ttf", 96), c)
        text(d, (W // 2, 540), "Remember Odyssey 9.", SM, tuple(int(v * a) for v in MUT))
        d.rectangle([W // 2 - 300, 640, W // 2 + 300, 730], fill=RED)
        text(d, (W // 2, 685), "thekeyschurch.site", font("arialbd.ttf", 48), (255, 255, 255))
    # film treatment: static, scanlines, timestamp
    im = Image.blend(im, NOISE[int(t * FPS) % 8], .08 if 4 <= t < 28 else .05)
    im = ImageChops.subtract(im, SCAN)
    if t < 28: ImageDraw.Draw(im).text((40, 40), f"REC  00:{int(t):02d}", font=MONO, fill=RED)
    return im

ff = imageio_ffmpeg.get_ffmpeg_exe()
out = os.path.join(OUT, "promo.mp4")
audio = ("sine=f=55:d={d}[a];sine=f=82.4:d={d}[b];anoisesrc=d={d}:c=pink:a=0.04[n];"
         "[a][b][n]amix=inputs=3,volume=2,afade=t=in:d=2,afade=t=out:st={o}:d=3[out]").format(d=DUR, o=DUR - 3)
p = subprocess.Popen([ff, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
    "-r", str(FPS), "-i", "-", "-f", "lavfi", "-i", "anullsrc", "-filter_complex", audio,
    "-map", "0:v", "-map", "[out]", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "28",
    "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
for i in range(DUR * FPS): p.stdin.write(frame(i / FPS).tobytes())
p.stdin.close(); p.wait()
ImageDraw.Draw(poster := frame(29.5)); poster.save(os.path.join(OUT, "promo-poster.jpg"), quality=88)
print("wrote", out, os.path.getsize(out) // 1024, "KB")
