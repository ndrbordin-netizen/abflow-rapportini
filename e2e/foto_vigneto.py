"""Genera foto verosimili di un vigneto in collina (per le schermate del sito)."""
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 1600, 1200


def rumore(rng, h, w, scala):
    piccolo = rng.random((max(2, h // scala), max(2, w // scala)))
    return np.asarray(Image.fromarray((piccolo * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)) / 255.0


def foto(seme, orizzonte_frac, fuga_x_frac, luce, inverno):
    rng = np.random.default_rng(seme)
    img = np.zeros((H, W, 3))
    oriz = int(H * orizzonte_frac)
    # cielo
    y = np.linspace(0, 1, oriz)[:, None, None]
    alto, basso = np.array([92, 140, 200]), np.array([196, 214, 228])
    cielo = alto + (basso - alto) * y
    nuvole = rumore(rng, oriz, W, 90) * 0.6 + rumore(rng, oriz, W, 30) * 0.4
    nuvole = np.clip((nuvole - 0.55) * 2.2, 0, 1)[..., None]
    img[:oriz] = cielo * (1 - nuvole * 0.8) + np.array([245, 245, 245]) * nuvole * 0.8
    # colline lontane
    xs = np.arange(W)
    for k, (col, amp, off) in enumerate([((120, 140, 150), 60, 40), ((88, 112, 84), 45, 10)]):
        profilo = oriz - off - amp * (0.5 + 0.5 * np.sin(xs / (260 + 90 * k) + seme + k)) - 15 * rumore(rng, 1, W, 40)[0]
        for x in range(W):
            y0 = int(profilo[x])
            img[y0:oriz + 5, x] = col
    # terreno: filari in prospettiva verso il punto di fuga
    fx = W * fuga_x_frac
    yy, xx = np.mgrid[oriz:H, 0:W]
    prof = (yy - oriz + 1) / (H - oriz)  # 0 lontano, 1 vicino
    u = (xx - fx) / (prof * W * 0.9 + 1e-6)  # coordinata trasversale
    filare = np.abs(((u * 7) % 1) - 0.5) * 2  # 0 al centro del filare
    texture = rumore(rng, H - oriz, W, 6) * 0.5 + rumore(rng, H - oriz, W, 2) * 0.5
    erba = np.array([112, 138, 70]) if not inverno else np.array([128, 132, 82])
    terra = np.array([122, 96, 70])
    if inverno:
        chioma = np.array([92, 72, 52])  # tralci spogli
    else:
        chioma = np.array([62, 104, 44])
    larghezza = 0.28 + 0.1 * texture
    in_filare = (filare < larghezza)[..., None]
    base = erba * (0.8 + 0.4 * texture[..., None])
    solco = (np.abs(filare - 0.55) < 0.08)[..., None]
    base = np.where(solco, terra * (0.85 + 0.3 * texture[..., None]), base)
    vite = chioma * (0.7 + 0.6 * texture[..., None])
    img[oriz:] = np.where(in_filare, vite, base)
    # foschia in lontananza
    foschia = np.clip(1 - prof * 3, 0, 1)[..., None] * 0.55
    img[oriz:] = img[oriz:] * (1 - foschia) + np.array([180, 196, 205]) * foschia
    # pali dei filari in primo piano
    out = Image.fromarray(np.clip(img * luce, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(out)
    for k in range(-6, 7):
        for p in np.linspace(0.12, 1.0, 9):
            x = fx + (k / 7 + 0.5 / 7) * p * W * 0.9
            ytop = oriz + p * (H - oriz) - p * 160
            if 0 < x < W:
                d.line([(x, ytop), (x, oriz + p * (H - oriz))], fill=(84, 70, 58), width=max(1, int(p * 7)))
    # grana e lieve sfocatura da fotocamera
    out = out.filter(ImageFilter.GaussianBlur(0.7))
    grana = (rng.normal(0, 5, (H, W, 1))).astype(np.int16)
    arr = np.clip(np.asarray(out).astype(np.int16) + grana, 0, 255).astype(np.uint8)
    # vignettatura
    vy, vx = np.mgrid[0:H, 0:W]
    v = 1 - 0.25 * (((vx - W / 2) / (W / 2)) ** 2 + ((vy - H / 2) / (H / 2)) ** 2)
    arr = np.clip(arr * v[..., None], 0, 255).astype(np.uint8)
    return Image.fromarray(arr)


if __name__ == "__main__":
    cartella = sys.argv[1]
    foto(11, 0.36, 0.55, 1.02, True).save(f"{cartella}/vigneto-1.jpg", quality=86)
    foto(23, 0.30, 0.38, 1.08, True).save(f"{cartella}/vigneto-2.jpg", quality=86)
    foto(37, 0.42, 0.62, 0.98, True).save(f"{cartella}/vigneto-3.jpg", quality=86)
