"""Desenha o ícone em pixel art e grava assets/icon.ico e o ícone da janela. Precisa de pillow.

Dois cartões de conta desencontrados, cada um com uma seta de troca.
"""
from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent.parent / "assets"
EDGE = "#1d1524"
CREAM = ("#fffaf0", "#e9dcc4", "#b3a28f")
ORANGE = ("#ffb088", "#e8794f", "#ab4931")

# Grade: (lado, desencontro, altura da seta, margem da seta, luz)
SMALL = (16, 1, 5, 3, 1)
LARGE = (24, 2, 7, 4, 1)


def card(d, x0, y0, x1, y1, colors, light):
    lit, base, dark = colors
    d.rectangle((x0, y0, x1, y1), fill=EDGE)
    x0, y0, x1, y1 = x0 + 1, y0 + 1, x1 - 1, y1 - 1
    d.rectangle((x0, y0, x1, y1), fill=base)
    d.rectangle((x0, y1 - light, x1, y1), fill=dark)
    d.rectangle((x0, y0, x1, y0 + light - 1), fill=lit)


def arrow(d, tip, middle, height, step):
    """Triângulo com a ponta em tip; step +1 abre para a direita, -1 para a esquerda."""
    for i in range(height // 2 + 1):
        x = tip + i * step
        d.line((x, middle - i, x, middle + i), fill=EDGE)


def draw(grid):
    n, shift, height, margin, light = grid
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    mid = n // 2
    top, bottom = 0, n - 1
    card(d, 0, top, mid, bottom - shift * 2, CREAM, light)
    card(d, mid - 1, top + shift * 2, n - 1, bottom, ORANGE, light)
    center = (n - 1 - shift * 2) // 2
    arrow(d, margin - 1, center, height, 1)
    arrow(d, n - margin, center + shift * 2, height, -1)
    return im


if __name__ == "__main__":
    (OUT / "app_settings").mkdir(parents=True, exist_ok=True)
    small, large = draw(SMALL), draw(LARGE)
    images = []
    for size in (16, 20, 24, 30, 32, 36, 40, 48, 64, 72, 96, 128, 256):
        art = large if size % 24 == 0 else small
        if size % art.width == 0:
            images.append(art.resize((size, size), Image.NEAREST))
        else:  # não é múltiplo: amplia seco e reduz pela média, para não falhar linha
            big = large.resize((size * 24, size * 24), Image.NEAREST)
            images.append(big.resize((size, size), Image.BOX))
    images[-1].save(OUT / "icon.ico", sizes=[i.size for i in images], append_images=images[:-1])
    images[-1].save(OUT / "app_settings" / "icon.png")
