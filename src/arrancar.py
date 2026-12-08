"""
arrancar.py — Arranca todos os nós de um cenário no CORE, cada um no seu
terminal (D52). Corre na VM (fora dos nós), com a emulação já a correr (▶).

Uso:
    sudo -E python3 arrancar.py <cenario> [--seco]

    <cenario>:  1 | 2 | 2r (cenário 2 com reservas) | 3
    --seco:     só mostra o que faria, sem abrir nada

Para cada nó abre uma janela de terminal (como o duplo clique no CORE) com o
programa já a correr, por esta ordem: bootstrapper, servidores, nós
intermédios, clientes. Os comandos t, v, ver, p, ... funcionam em cada janela.
Se a rede do CORE ainda não estiver pronta, cada nó tenta registar-se de novo
durante até 30 s (D53).

Usa o `vcmd` do CORE, que executa um comando dentro de um nó:
    vcmd -c /tmp/pycore.<sessão>/<nome do nó> -- <comando>
"""

import glob
import os
import shlex
import shutil
import subprocess
import sys
import time

SRC = os.path.dirname(os.path.abspath(__file__))

S1 = "movie.Mjpeg outro.Mjpeg"
S2 = "clip.Mjpeg video2.Mjpeg"

# (nome do nó no CORE, papel, comando) — pela ordem de arranque.
# Igual às tabelas de docs/CENARIOS.md.
def _cenario(boot_ip, json, boot, servidores, intermedios, clientes):
    """Nome da máquina no CORE = nome do nó no overlay (D54)."""
    linhas = [(boot, "bootstrapper", "python3 bootstrapper.py ../topologias/%s" % json)]
    for nome, videos in servidores:
        linhas.append((nome, "servidor", "python3 servidor.py %s %s %s" % (nome, boot_ip, videos)))
    for nome in intermedios:
        linhas.append((nome, "intermédio", "python3 ott.py %s %s" % (nome, boot_ip)))
    for nome in clientes:
        linhas.append((nome, "cliente", "python3 cliente.py %s %s" % (nome, boot_ip)))
    return linhas


# Pela ordem de arranque. Igual às tabelas de docs/CENARIOS.md.
CENARIOS = {
    "1": _cenario("10.0.4.20", "cenario1.json", "n2-bootstrapper",
                  [("S1", S1), ("S2", S2)], ["O2"], ["C1", "C2"]),
    "2": _cenario("10.0.4.20", "cenario2.json", "n2-bootstrapper",
                  [("S1", S1), ("S2", S2)], ["O2", "O3", "O4"], ["C1", "C2"]),
    "3": _cenario("10.0.19.21", "cenario3.json", "n24-bootstrapper",
                  [("S1", S1), ("S2", S2)], ["O2", "O3", "O5", "O6", "O7"],
                  ["C1", "C2", "C3", "C4", "C5"]),
}
CENARIOS["2r"] = [(n, p, c.replace("cenario2.json", "cenario2-reservas.json"))
                  for n, p, c in CENARIOS["2"]]

ESPERA = {"bootstrapper": 1.5, "servidor": 1.0}   # segundos após cada tipo de nó
ESPERA_OUTROS = 0.5


def sessao_core():
    dirs = sorted(glob.glob("/tmp/pycore.*"), key=os.path.getmtime)
    if not dirs:
        sys.exit("Não encontrei nenhuma emulação do CORE a correr (/tmp/pycore.*). "
                 "Abra o cenário no CORE e carregue em ▶ primeiro.")
    return dirs[-1]


def terminal(titulo, argv):
    """Comando para abrir uma janela de terminal a correr argv."""
    if shutil.which("xterm"):
        return ["xterm", "-T", titulo, "-geometry", "110x30", "-e"] + argv
    if shutil.which("xfce4-terminal"):
        return ["xfce4-terminal", "-T", titulo, "-x"] + argv
    if shutil.which("gnome-terminal"):
        return ["gnome-terminal", "--title", titulo, "--"] + argv
    sys.exit("Não encontrei nenhum terminal (xterm, xfce4-terminal ou gnome-terminal).")


def variaveis_ecra():
    """
    Etapa 4 (D63): os clientes abrem janelas de vídeo, por isso passam para
    dentro do nó o DISPLAY e o XAUTHORITY da sessão gráfica (o vcmd pode não
    os passar; com sudo, o XAUTHORITY do utilizador está na sua pasta).
    """
    partes = []
    display = os.environ.get("DISPLAY")
    if display:
        partes.append("export DISPLAY=%s" % shlex.quote(display))
    xauth = os.environ.get("XAUTHORITY")
    if not xauth and os.environ.get("SUDO_USER"):
        candidato = os.path.expanduser("~%s/.Xauthority" % os.environ["SUDO_USER"])
        if os.path.exists(candidato):
            xauth = candidato
    if xauth:
        partes.append("export XAUTHORITY=%s" % shlex.quote(xauth))
    return "".join(p + " && " for p in partes)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    seco = "--seco" in sys.argv
    if len(args) != 1 or args[0] not in CENARIOS:
        sys.exit(__doc__)
    if not seco and os.geteuid() != 0:
        sys.exit("O vcmd precisa de root: corra com  sudo -E python3 arrancar.py %s" % args[0])
    if not seco and not shutil.which("vcmd"):
        sys.exit("Não encontrei o comando vcmd do CORE nesta máquina.")
    sessao = "/tmp/pycore.SESSAO" if seco else sessao_core()
    print("Sessão do CORE: %s" % sessao)
    for nome, papel, cmd in CENARIOS[args[0]]:
        canal = os.path.join(sessao, nome)
        if not seco and not os.path.exists(canal):
            print("  !! nó %s não existe nesta emulação (cenário errado?) — ignorado" % nome)
            continue
        dentro = "%scd %s && echo '### %s — %s' && %s; exec bash" % (
            variaveis_ecra(), shlex.quote(SRC), nome, papel, cmd)
        print("  %-18s %-13s %s" % (nome, papel, cmd))
        if not seco:
            argv = terminal("%s — %s" % (nome, papel),
                            ["vcmd", "-c", canal, "--", "bash", "-c", dentro])
            subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
            espera = ESPERA.get(papel, ESPERA_OUTROS)
            time.sleep(espera)
    print("Pronto. Para parar um nó: Ctrl+C na sua janela.")


if __name__ == "__main__":
    main()
