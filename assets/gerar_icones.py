"""Gera os ícones e logotipos do Tunelito a partir das imagens-fonte.

Fontes (PNG RGBA, fundo transparente):
  assets/icon-source.png      -> tatu-bola de óculos no arco do túnel (2048x2048)
  assets/logotype-source.png  -> palavra "Tunelito" marrom com pingo laranja (2048x2048)

Saídas:
  assets/icon.png             -> 512x512, arte recortada no arco, fundo transparente
  assets/icon.ico             -> 256, 128, 96, 72, 64, 60, 54, 48, 44, 42, 40, 36, 32, 30, 28, 24, 20 e 16 px
                                 (PNGs RGBA embutidos, maiores primeiro)
  assets/logotype.png         -> logotipo recortado para o tema claro
  assets/logotype-dark.png    -> logotipo recolorido (creme #F3EEE7, pingo laranja) para o tema escuro

O ícone não tem fundo (transparente): a arte é recortada na largura do arco (a linha do chão
sobrando dos lados é removida, o tatu e a mãozinha abaixo da linha ficam) e ocupa 100% da
largura do quadrado, para ficar o maior possível no slot da barra de tarefas. Cada frame do
.ico é gerado direto do original 2048 px para o seu tamanho, com redimensionamento em alfa
pré-multiplicado (sem halos escuros nas bordas), máscara de nitidez (unsharp) e um leve
ajuste de saturação/contraste nos tamanhos pequenos.

Requer Pillow (pip install --user pillow).
Uso: python assets/gerar_icones.py
"""
from __future__ import annotations

import io
import struct
from pathlib import Path

from PIL import Image, ImageChops, ImageEnhance, ImageFilter, ImageMath

ASSETS = Path(__file__).resolve().parent
ICON_SRC = ASSETS / "icon-source.png"
LOGO_SRC = ASSETS / "logotype-source.png"
PNG_OUT = ASSETS / "icon.png"
ICO_OUT = ASSETS / "icon.ico"
LOGO_OUT = ASSETS / "logotype.png"
LOGO_DARK_OUT = ASSETS / "logotype-dark.png"
ICO_SIZES = [256, 128, 96, 72, 64, 60, 54, 48, 44, 42, 40, 36, 32, 30, 28, 24, 20, 16]
PNG_SIZE = 512
LOGO_WIDTH = 1024
DARK_TEXT = (243, 238, 231)  # #F3EEE7
ALPHA_FLOOR = 8
GROUND_TRIM = 0.10  # fração inferior ignorada ao medir a largura do arco (linha do chão + mão)
SATURATION = 1.06
CONTRAST = 1.02


def load_clean(path: Path) -> Image.Image:
    im = Image.open(path).convert("RGBA")
    alpha = im.getchannel("A").point(lambda v: 0 if v < ALPHA_FLOOR else v)
    im.putalpha(alpha)
    return im


def crop_content(im: Image.Image, pad_ratio: float) -> Image.Image:
    bbox = im.getbbox()
    if not bbox:
        raise SystemExit("Imagem vazia (sem pixels visíveis).")
    x0, y0, x1, y1 = bbox
    w, h = x1 - x0, y1 - y0
    pad = int(round(max(w, h) * pad_ratio))
    out = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    out.paste(im.crop(bbox), (pad, pad))
    return out


def crop_icon_art(im: Image.Image) -> Image.Image:
    """Recorta a arte na largura do arco: tira a sobra horizontal da linha do chão."""
    bbox = im.getbbox()
    if not bbox:
        raise SystemExit("Imagem vazia (sem pixels visíveis).")
    x0, y0, x1, y1 = bbox
    h = y1 - y0
    body_bottom = max(y0 + 1, y1 - int(round(h * GROUND_TRIM)))
    body = im.crop((x0, y0, x1, body_bottom))
    bb = body.getbbox()
    if bb:
        x0, x1 = x0 + bb[0], x0 + bb[2]
    return im.crop((x0, y0, x1, y1))


def resize_premultiplied(im: Image.Image, width: int, height: int) -> Image.Image:
    """Redimensiona RGBA em alfa pré-multiplicado (evita halos escuros nas bordas)."""
    r, g, b, a = im.split()
    pm = Image.merge(
        "RGBA",
        (ImageChops.multiply(r, a), ImageChops.multiply(g, a), ImageChops.multiply(b, a), a),
    ).resize((width, height), Image.LANCZOS)
    pr, pg, pb, a = pm.split()

    def unpremultiply(ch: Image.Image) -> Image.Image:
        return ImageMath.lambda_eval(
            lambda args: args["convert"](
                args["min"](args["c"] * 255.0 / args["max"](args["a"], 1.0), 255.0), "L"
            ),
            c=ch,
            a=a,
        )

    return Image.merge("RGBA", (unpremultiply(pr), unpremultiply(pg), unpremultiply(pb), a))


def sharpen(im: Image.Image, radius: float, percent: int, threshold: int = 1) -> Image.Image:
    r, g, b, a = im.split()
    rgb = Image.merge("RGB", (r, g, b)).filter(
        ImageFilter.UnsharpMask(radius=radius, percent=percent, threshold=threshold)
    )
    r2, g2, b2 = rgb.split()
    return Image.merge("RGBA", (r2, g2, b2, a))


def adjust(im: Image.Image, saturation: float, contrast: float) -> Image.Image:
    r, g, b, a = im.split()
    rgb = Image.merge("RGB", (r, g, b))
    if saturation != 1.0:
        rgb = ImageEnhance.Color(rgb).enhance(saturation)
    if contrast != 1.0:
        rgb = ImageEnhance.Contrast(rgb).enhance(contrast)
    r2, g2, b2 = rgb.split()
    return Image.merge("RGBA", (r2, g2, b2, a))


def make_icon(art: Image.Image, size: int) -> Image.Image:
    """Quadrado transparente com a arte ocupando 100% da largura, nítida no tamanho final."""
    height = max(1, int(round(art.height * size / art.width)))
    im = resize_premultiplied(art, size, height)
    if size <= 20:
        im = sharpen(im, 0.6, 100)
    elif size <= 28:
        im = sharpen(im, 0.75, 140)
    elif size <= 48:
        im = sharpen(im, 0.8, 150)
    else:
        im = sharpen(im, 0.8, 120)
    im = adjust(im, SATURATION, CONTRAST)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.alpha_composite(im, (0, (size - height) // 2))
    return out


def recolor_dark(im: Image.Image) -> Image.Image:
    """Troca o marrom do texto por creme, mantendo o pingo laranja."""
    out = im.copy()
    px = out.load()
    w, h = out.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a == 0:
                continue
            orange = r > 140 and g > 70 and b < 110 and r > g > b
            if not orange:
                px[x, y] = (DARK_TEXT[0], DARK_TEXT[1], DARK_TEXT[2], a)
    return out


def write_ico(path: Path, images: list[tuple[int, Image.Image]]) -> None:
    entries, blobs = [], []
    offset = 6 + 16 * len(images)
    for size, im in images:
        buf = io.BytesIO()
        im.save(buf, format="PNG")
        data = buf.getvalue()
        dim = 0 if size >= 256 else size
        entries.append(struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(data), offset))
        blobs.append(data)
        offset += len(data)
    with open(path, "wb") as f:
        f.write(struct.pack("<HHH", 0, 1, len(images)))
        for e in entries:
            f.write(e)
        for b in blobs:
            f.write(b)


def main() -> None:
    icon_src = load_clean(ICON_SRC)
    art = crop_icon_art(icon_src)
    make_icon(art, PNG_SIZE).save(PNG_OUT)
    frames = [(size, make_icon(art, size)) for size in ICO_SIZES]
    write_ico(ICO_OUT, frames)

    logo_src = load_clean(LOGO_SRC)
    logo = crop_content(logo_src, 0.01)
    if logo.width > LOGO_WIDTH:
        logo = logo.resize((LOGO_WIDTH, round(logo.height * LOGO_WIDTH / logo.width)), Image.LANCZOS)
    logo.save(LOGO_OUT)
    recolor_dark(logo).save(LOGO_DARK_OUT)

    print(
        f"OK: {PNG_OUT.name} ({PNG_SIZE}x{PNG_SIZE}), {ICO_OUT.name} ({', '.join(str(s) for s in ICO_SIZES)} px), "
        f"{LOGO_OUT.name} ({logo.width}x{logo.height}), {LOGO_DARK_OUT.name}"
    )


if __name__ == "__main__":
    main()
