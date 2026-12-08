"""
gerar_videos.py — Gera os vídeos de teste da Etapa 4 (D64).

Uso:
    python3 gerar_videos.py [movie.Mjpeg] [pasta_destino]

Por omissão lê ../ProgEx/Python/movie.Mjpeg e escreve em ../videos/:
    movie.Mjpeg   cópia do original
    outro.Mjpeg   \\
    clip.Mjpeg     > o movie com uma etiqueta colorida com o nome em cada imagem
    video2.Mjpeg  /

Formato MJPEG do ProgEx (VideoStream.py): para cada imagem, 5 dígitos ASCII
com o tamanho em bytes, seguidos dos bytes do JPEG.

Precisa do Pillow (python3 -m pip install pillow).
"""

import io
import os
import shutil
import sys

from PIL import Image, ImageDraw, ImageFont

AQUI = os.path.dirname(os.path.abspath(__file__))
ORIGEM = os.path.join(AQUI, "..", "ProgEx", "Python", "movie.Mjpeg")
DESTINO = os.path.join(AQUI, "..", "videos")

# nome do vídeo -> cor da etiqueta (RGB)
VARIANTES = {
    "outro": (30, 90, 200),     # azul
    "clip": (20, 140, 60),      # verde
    "video2": (210, 110, 0),    # laranja
}


def ler_imagens(caminho):
    imagens = []
    with open(caminho, "rb") as f:
        while True:
            cab = f.read(5)
            if len(cab) < 5:
                break
            imagens.append(f.read(int(cab)))
    return imagens


def escrever(caminho, imagens):
    with open(caminho, "wb") as f:
        for jpeg in imagens:
            if len(jpeg) > 99999:
                raise ValueError("imagem com mais de 99999 bytes")
            f.write(b"%05d" % len(jpeg))
            f.write(jpeg)


def fonte(tamanho):
    for nome in ("DejaVuSans-Bold.ttf", "Arial Bold.ttf", "Arial.ttf"):
        try:
            return ImageFont.truetype(nome, tamanho)
        except OSError:
            pass
    return ImageFont.load_default()


def etiquetar(jpeg, texto, cor):
    img = Image.open(io.BytesIO(jpeg)).convert("RGB")
    d = ImageDraw.Draw(img)
    f = fonte(max(14, img.height // 12))
    x0, y0, x1, y1 = d.textbbox((0, 0), texto, font=f)
    larg, alt = x1 - x0, y1 - y0
    m = 6
    d.rectangle([8, 8, 8 + larg + 2 * m, 8 + alt + 2 * m], fill=cor)
    d.text((8 + m - x0, 8 + m - y0), texto, font=f, fill=(255, 255, 255))
    out = io.BytesIO()
    img.save(out, format="JPEG", quality=75)
    return out.getvalue()


def main():
    origem = sys.argv[1] if len(sys.argv) > 1 else ORIGEM
    destino = sys.argv[2] if len(sys.argv) > 2 else DESTINO
    os.makedirs(destino, exist_ok=True)
    imagens = ler_imagens(origem)
    print("%s: %d imagens" % (origem, len(imagens)))
    shutil.copyfile(origem, os.path.join(destino, "movie.Mjpeg"))
    print("  movie.Mjpeg (cópia)")
    for nome, cor in VARIANTES.items():
        novas = [etiquetar(j, nome, cor) for j in imagens]
        caminho = os.path.join(destino, nome + ".Mjpeg")
        escrever(caminho, novas)
        tam = [len(j) for j in novas]
        print("  %s.Mjpeg: %d imagens, %d–%d bytes (média %d)" % (
            nome, len(novas), min(tam), max(tam), sum(tam) // len(tam)))


if __name__ == "__main__":
    main()
