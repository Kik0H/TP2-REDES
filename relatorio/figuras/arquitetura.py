import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Circle, FancyArrowPatch, Rectangle
from matplotlib import font_manager as fm
for f in ["/usr/share/texmf/fonts/opentype/public/tex-gyre/texgyretermes-regular.otf",
          "/usr/share/texmf/fonts/opentype/public/tex-gyre/texgyretermes-bold.otf",
          "/usr/share/texmf/fonts/opentype/public/tex-gyre/texgyretermes-italic.otf"]:
    fm.fontManager.addfont(f)
plt.rcParams.update({"font.family": "TeX Gyre Termes", "font.size": 9, "svg.fonttype": "path"})

AZ="#2f4b7c"; CL="#d9e2f0"; CI="#f4f4f4"; DADOS="#c0392b"
fig, ax = plt.subplots(figsize=(4.8, 2.75))
ax.set_xlim(0, 12); ax.set_ylim(-0.2, 7.0); ax.axis("off")

# faixa da underlay
ax.add_patch(Rectangle((0.1, -0.1), 11.8, 1.55, facecolor="#eeeeee", edgecolor="none", zorder=-3))
ax.text(5.05, 1.3, "Underlay IP (CORE, OSPF)", fontsize=7.5, color="#555555", va="top", ha="center")
# faixa da overlay
ax.add_patch(Rectangle((0.1, 1.75), 11.8, 3.75, facecolor="#fbfbfb", edgecolor="#dddddd", lw=0.6, zorder=-3))
ax.text(0.25, 5.38, "Overlay aplicacional", fontsize=7.5, color="#555555", va="top")

nos = {"S1": (1.2, 3.6, "s"), "O2": (3.7, 3.6, "o"), "O3": (6.4, 3.6, "o"),
       "C1": (9.3, 4.5, "c"), "C2": (9.3, 2.6, "c"), "S2": (3.7, 2.2, "s")}
def no(n, x, y, t):
    if t == "o":
        ax.add_patch(Circle((x, y), 0.42, facecolor=CL, edgecolor="black", lw=0.7, zorder=3))
        ax.text(x, y, n, ha="center", va="center", zorder=4)
    else:
        fc, tc = (AZ, "white") if t == "s" else (CI, "black")
        ax.add_patch(FancyBboxPatch((x-0.45, y-0.3), 0.9, 0.6, boxstyle="round,pad=0.02,rounding_size=0.12",
                                    facecolor=fc, edgecolor="black", lw=0.7, zorder=3))
        ax.text(x, y, n, ha="center", va="center", color=tc, zorder=4)
for n, (x, y, t) in nos.items(): no(n, x, y, t)

def linha(a, b, **kw):
    (x1, y1, _), (x2, y2, _) = nos[a], nos[b]
    ax.plot([x1, x2], [y1, y2], color="#555555", lw=0.8, zorder=1, **kw)
for a, b in [("S1","O2"),("O2","O3"),("O3","C1"),("O3","C2"),("S2","O2")]: linha(a, b)

def seta(a, b, off=0.17, rad=0.0):
    (x1, y1, _), (x2, y2, _) = nos[a], nos[b]
    import math
    dx, dy = x2-x1, y2-y1; L = math.hypot(dx, dy); nx, ny = -dy/L*off, dx/L*off
    ax.add_patch(FancyArrowPatch((x1+nx+dx/L*0.5, y1+ny+dy/L*0.5), (x2+nx-dx/L*0.5, y2+ny-dy/L*0.5),
        arrowstyle="-|>", mutation_scale=7, color=DADOS, lw=1.6, zorder=2, connectionstyle="arc3,rad=%f"%rad))
seta("S1","O2"); seta("O2","O3"); seta("O3","C1"); seta("O3","C2", off=-0.17)
ax.text(5.05, 3.95, "1 cópia", fontsize=7, color=DADOS, ha="center")
ax.text(6.4, 2.85, "replicação", fontsize=7, color=DADOS, ha="center", va="top")

# bootstrapper
bx, by = 6.4, 6.3
ax.add_patch(FancyBboxPatch((bx-1.1, by-0.32), 2.2, 0.64, boxstyle="round,pad=0.02,rounding_size=0.1",
                            facecolor="white", edgecolor="black", lw=0.7, zorder=3))
ax.text(bx, by, "Bootstrapper", ha="center", va="center", zorder=4)
for n in ["S1","O2","O3","C1","C2","S2"]:
    x, y, _ = nos[n]
    ax.plot([bx, x], [by-0.32, y+0.42], color="#888888", lw=0.6, ls=(0,(1,2)), zorder=0)

# underlay: hosts e routers
und = {"S1": (1.2,0.6), "O2": (3.7,0.65), "O3": (6.4,0.65), "C1": (9.3,0.6), "C2": (10.6,0.3), "S2": (2.4,0.3)}
for n, (x, yy) in und.items():
    ax.plot([nos[n][0], x], [nos[n][1]-0.45, yy], color="#aaaaaa", lw=0.5, ls="--", zorder=0)
for x in [3.7, 6.4]:
    ax.add_patch(Circle((x, 0.45), 0.2, facecolor="white", edgecolor="#555555", lw=0.7))
    ax.plot([x-0.12, x+0.12], [0.33, 0.57], color="#555555", lw=0.6); ax.plot([x-0.12, x+0.12], [0.57, 0.33], color="#555555", lw=0.6)
for x, yy in [(1.2,0.45), (2.4,0.15), (9.3,0.45), (10.6,0.15)]:
    ax.add_patch(Rectangle((x-0.2, yy-0.15), 0.4, 0.3, facecolor="white", edgecolor="#555555", lw=0.7, zorder=2))
ax.plot([1.4, 3.5], [0.45, 0.45], color="#555555", lw=0.8); ax.plot([2.6, 3.55], [0.15, 0.36], color="#555555", lw=0.8)
ax.plot([3.9, 6.2], [0.45, 0.45], color="#555555", lw=0.8)
ax.plot([6.6, 9.1], [0.45, 0.45], color="#555555", lw=0.8); ax.plot([6.58, 10.4], [0.37, 0.15], color="#555555", lw=0.8)

# legenda
ax.plot([0.3, 0.9], [6.55, 6.55], color="#555555", lw=0.8); ax.text(1.0, 6.55, "vizinhança (TCP 6000)", va="center", fontsize=7)
ax.add_patch(FancyArrowPatch((0.3, 6.15), (0.9, 6.15), arrowstyle="-|>", mutation_scale=7, color=DADOS, lw=1.6))
ax.text(1.0, 6.15, "vídeo (UDP 6001, RTP)", va="center", fontsize=7)
ax.plot([0.3, 0.9], [5.75, 5.75], color="#888888", lw=0.6, ls=(0,(1,2))); ax.text(1.0, 5.75, "registo (TCP 5000)", va="center", fontsize=7)
fig.savefig("arquitetura.svg", bbox_inches="tight", pad_inches=0.02)
fig.savefig("/tmp/arquitetura.png", dpi=200, bbox_inches="tight", pad_inches=0.02)
