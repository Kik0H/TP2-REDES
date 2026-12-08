import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch
from matplotlib import font_manager as fm
for f in ["/usr/share/texmf/fonts/opentype/public/tex-gyre/texgyretermes-regular.otf",
          "/usr/share/texmf/fonts/opentype/public/tex-gyre/texgyretermes-bold.otf",
          "/usr/share/texmf/fonts/opentype/public/tex-gyre/texgyretermes-italic.otf"]:
    fm.fontManager.addfont(f)
plt.rcParams.update({"font.family": "TeX Gyre Termes", "font.size": 8, "svg.fonttype": "path"})
DADOS = "#c0392b"
fig, (a1, a2) = plt.subplots(1, 2, figsize=(4.8, 2.3), gridspec_kw={"wspace": 0.12})

def base(ax, nomes, titulo, ymin):
    ax.set_xlim(-0.6, len(nomes)-0.4); ax.set_ylim(ymin, 1.05); ax.axis("off")
    for i, n in enumerate(nomes):
        ax.text(i, 0.98, n, ha="center", va="center", fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.25", fc="#d9e2f0", ec="black", lw=0.6))
        ax.plot([i, i], [0.92, ymin+0.02], color="#999999", lw=0.6, ls="--", zorder=0)
    ax.set_title(titulo, fontsize=8.5, pad=2)

def msg(ax, i, j, y, txt, cor="black", lw=0.8, ls="-", dy=0.03, size=7.2):
    ax.add_patch(FancyArrowPatch((i, y), (j, y), arrowstyle="-|>", mutation_scale=7, color=cor, lw=lw, ls=ls))
    ax.text((i+j)/2, y+dy, txt, ha="center", va="bottom", fontsize=size, color=cor, bbox=dict(fc="white", ec="none", pad=0.4) if txt else None)

# (a) ativação: C1 O3 O2 S1 (O2 já ativo para outro cliente)
base(a1, ["C1", "O3", "O2", "S1"], "(a) ativação de um fluxo", -0.05)
msg(a1, 0, 1, 0.80, "ATIVAR F")
msg(a1, 1, 2, 0.66, "ATIVAR F")
a1.text(2.08, 0.58, "já recebe F:\njunta O3 aos\nDestinos e pára", fontsize=6.6, va="top", bbox=dict(fc="white", ec="none", pad=0.4))
for y in [0.28, 0.16]:
    msg(a1, 3, 2, y, "", cor=DADOS, lw=1.3); msg(a1, 2, 1, y, "", cor=DADOS, lw=1.3); msg(a1, 1, 0, y, "", cor=DADOS, lw=1.3)
a1.text(1.5, 0.33, "dados de F (RTP/UDP)", ha="center", fontsize=7, color=DADOS, bbox=dict(fc="white", ec="none", pad=0.4))
a1.text(1.5, 0.03, "C1 sai: DESATIVAR → poda até ao\n1.º nó com outros Destinos", ha="center", fontsize=6.6, va="center", bbox=dict(fc="white", ec="none", pad=0.4))

# (b) troca sem corte no O3: antiga O2, nova O4
base(a2, ["O2", "O3", "O4"], "(b) troca de Origem sem corte", -0.05)
msg(a2, 0, 1, 0.84, "dados (Origem)", cor=DADOS, lw=1.3)
a2.text(1.5, 0.735, "O4 melhor há 3 anúncios", fontsize=6.4, ha="center", va="center", bbox=dict(fc="white", ec="none", pad=0.4))
msg(a2, 1, 2, 0.60, "ATIVAR F")
msg(a2, 0, 1, 0.47, "dados n", cor=DADOS, lw=1.3)
msg(a2, 2, 1, 0.47, "dados n", cor=DADOS, lw=1.3)
a2.text(1.0, 0.395, "repetido (nº seq.): descarta", fontsize=6.4, ha="center", va="center", bbox=dict(fc="white", ec="none", pad=0.4))
msg(a2, 1, 0, 0.25, "DESATIVAR F")
a2.text(1.0, 0.165, "(ao 1.º pacote pela nova Origem)", fontsize=6.4, ha="center", va="center", bbox=dict(fc="white", ec="none", pad=0.4))
msg(a2, 2, 1, 0.02, "dados (nova Origem)", cor=DADOS, lw=1.3)
fig.savefig("sequencias.svg", bbox_inches="tight", pad_inches=0.02)
fig.savefig("/tmp/sequencias.png", dpi=200, bbox_inches="tight", pad_inches=0.02)
