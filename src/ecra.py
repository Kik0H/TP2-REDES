"""
ecra.py — Reprodução do vídeo no cliente (Etapa 4).

  * Reprodutor (D62): buffer de reprodução de um fluxo. Guarda as imagens por
    ordem de nº de sequência, só começa a mostrar quando tem BUFFER_IMAGENS e
    depois entrega uma a cada 50 ms. Se esvaziar, pára e volta a encher
    ("interrupção"). Imagens mais antigas do que a última mostrada são
    descartadas. Se ficar com imagens a mais (ex.: o ecrã atrasou-se), mostra
    ~10% mais depressa (45 ms) até voltar ao alvo (D66). Não depende do
    Tkinter (dá para testar sem ecrã).

  * Ecra (D63): uma janela Tkinter por fluxo, com a imagem e uma linha de
    estado. O Tkinter tem de correr na thread principal: o cliente chama
    Ecra.correr() no lugar do ciclo de espera normal (ott.correr), e as
    outras threads só falam com o ecrã por uma fila (abrir/fechar janelas).
    Sem Tkinter/Pillow ou sem DISPLAY, corre "sem janelas": o buffer funciona
    na mesma (as estatísticas contam) e as imagens são deitadas fora.
"""

import io
import logging
import os
import queue
import threading
import time

import protocolo as P

BUFFER_IMAGENS = 5          # D62: começa a mostrar com 5 imagens (250 ms a 20/s)
BUFFER_MAXIMO = 60          # nunca guarda mais do que isto (3 s): descarta as mais antigas
PERIODO = 1.0 / P.TAXA_DADOS   # 50 ms entre imagens (20/s)
ACELERACAO = 0.9               # D66: com imagens a mais, 45 ms entre imagens (1,1x)
TIQUE = 0.01                   # o ecrã verifica de 10 em 10 ms se há imagem a mostrar

log = logging.getLogger("ecra")


class Reprodutor:
    """Buffer de reprodução de um fluxo (D62). Thread-safe."""

    def __init__(self):
        self._lock = threading.Lock()
        self._fila = []                 # [(seq, jpeg)] por ordem de seq
        self._ultimo = None             # seq da última imagem mostrada
        self.a_encher = True
        self.mostradas = 0
        self.interrupcoes = 0           # vezes que o buffer esvaziou a meio
        self.descartadas = 0            # atrasadas (mais antigas do que a mostrada)
        self.aceleradas = 0             # imagens mostradas a 1,1x para recuperar (D66)
        self._proximo = None            # quando mostrar a próxima imagem

    def receber(self, seq, jpeg):
        with self._lock:
            if self._ultimo is not None and not P.seq_mais_recente(seq, self._ultimo):
                self.descartadas += 1
                return
            i = len(self._fila)         # insere por ordem (quase sempre no fim)
            while i > 0 and P.seq_mais_recente(self._fila[i - 1][0], seq):
                i -= 1
            if i > 0 and self._fila[i - 1][0] == seq:
                return                  # repetida
            self._fila.insert(i, (seq, jpeg))
            while len(self._fila) > BUFFER_MAXIMO:
                self._fila.pop(0)
                self.descartadas += 1

    def proxima(self, agora):
        """
        Chamada com frequência (de 10 em 10 ms): devolve a imagem a mostrar
        agora, ou None. Ritmo normal: uma a cada 50 ms (D62); com imagens a
        mais no buffer, uma a cada 45 ms até voltar ao alvo (D66).
        """
        with self._lock:
            if self.a_encher:
                if len(self._fila) < BUFFER_IMAGENS:
                    return None
                self.a_encher = False
                self._proximo = agora
            if self._proximo is not None and agora < self._proximo:
                return None
            if not self._fila:
                self.a_encher = True
                self.interrupcoes += 1
                self._proximo = None
                return None
            seq, jpeg = self._fila.pop(0)
            self._ultimo = seq
            self.mostradas += 1
            # depois de tirar uma, o normal é ficarem BUFFER_IMAGENS-1 à espera;
            # se ficarem mais, há excesso -> acelera (D66)
            passo = PERIODO
            if len(self._fila) >= BUFFER_IMAGENS:
                passo *= ACELERACAO
                self.aceleradas += 1
            base = self._proximo if agora - self._proximo < PERIODO else agora
            self._proximo = base + passo
            return jpeg

    def nivel(self):
        with self._lock:
            return len(self._fila)

    def recomecar(self):
        """Depois de uma falha (D59): esvazia e volta a encher; mantém os contadores."""
        with self._lock:
            self._fila.clear()
            self._ultimo = None
            self.a_encher = True
            self._proximo = None


def ecra_disponivel():
    """(True, "") se dá para abrir janelas; senão (False, motivo)."""
    if not os.environ.get("DISPLAY"):
        return False, "sem DISPLAY"
    try:
        import tkinter  # noqa: F401
        from PIL import Image, ImageTk  # noqa: F401
    except ImportError as e:
        return False, "falta %s (python3-tk / python3-pil.imagetk)" % e.name
    return True, ""


class Ecra:
    """
    Janelas de vídeo do cliente (D63). `estado(fluxo)` devolve o texto da
    linha de estado; `ao_fechar(fluxo)` é chamado quando o utilizador fecha
    uma janela (equivale a `parar`).
    """

    def __init__(self, nome, estado, ao_fechar):
        self.nome = nome
        self.estado = estado
        self.ao_fechar = ao_fechar
        self.reprodutores = {}          # fluxo -> Reprodutor
        self._lock = threading.Lock()
        self._pedidos = queue.Queue()   # ("abrir"|"fechar", fluxo)
        self.com_janelas, self.motivo = ecra_disponivel()

    # -- chamadas a partir de qualquer thread --------------------------------
    def abrir(self, fluxo):
        with self._lock:
            if fluxo not in self.reprodutores:
                self.reprodutores[fluxo] = Reprodutor()
        self._pedidos.put(("abrir", fluxo))

    def fechar(self, fluxo):
        with self._lock:
            self.reprodutores.pop(fluxo, None)
        self._pedidos.put(("fechar", fluxo))

    def receber(self, fluxo, seq, jpeg):
        with self._lock:
            r = self.reprodutores.get(fluxo)
        if r is not None:
            r.receber(seq, jpeg)

    def reprodutor(self, fluxo):
        with self._lock:
            return self.reprodutores.get(fluxo)

    # -- ciclo principal (thread principal) -----------------------------------
    def correr(self, parar):
        """Corre até `parar` (threading.Event) ficar ativo."""
        if self.com_janelas:
            try:
                return self._correr_tk(parar)
            except Exception as e:                  # ex.: o X recusou a ligação
                self.com_janelas, self.motivo = False, "erro no Tkinter: %s" % e
        log.warning("vídeo sem janelas (%s): o buffer funciona, as imagens não "
                    "são mostradas", self.motivo)
        self._correr_sem_janelas(parar)

    def _correr_sem_janelas(self, parar):
        while not parar.is_set():
            while True:                             # esvazia pedidos (não há janelas)
                try:
                    self._pedidos.get_nowait()
                except queue.Empty:
                    break
            with self._lock:
                reps = list(self.reprodutores.values())
            agora = time.monotonic()
            for r in reps:
                r.proxima(agora)
            time.sleep(TIQUE)

    def _correr_tk(self, parar):
        import tkinter as tk
        from PIL import Image, ImageTk

        raiz = tk.Tk()
        raiz.withdraw()                             # só as janelas dos fluxos aparecem
        janelas = {}                                # fluxo -> (Toplevel, imagem, estado)
        contador = [0]

        def criar(fluxo):
            if fluxo in janelas:
                return
            j = tk.Toplevel(raiz)
            j.title("%s — %s" % (self.nome, fluxo))
            imagem = tk.Label(j, text="à espera do vídeo…", width=48, height=18,
                              bg="black", fg="white")
            imagem.pack()
            estado = tk.Label(j, anchor="w", justify="left", font=("TkFixedFont", 9))
            estado.pack(fill="x")
            j.protocol("WM_DELETE_WINDOW", lambda f=fluxo: self.ao_fechar(f))
            janelas[fluxo] = (j, imagem, estado)

        def destruir(fluxo):
            if fluxo in janelas:
                janelas.pop(fluxo)[0].destroy()

        def tique():
            if parar.is_set():
                raiz.quit()
                return
            while True:
                try:
                    acao, fluxo = self._pedidos.get_nowait()
                except queue.Empty:
                    break
                (criar if acao == "abrir" else destruir)(fluxo)
            contador[0] += 1
            agora = time.monotonic()
            for fluxo, (_j, imagem, estado) in list(janelas.items()):
                r = self.reprodutor(fluxo)
                jpeg = r.proxima(agora) if r is not None else None
                if jpeg is not None:
                    try:
                        foto = ImageTk.PhotoImage(Image.open(io.BytesIO(jpeg)))
                        imagem.configure(image=foto, width=foto.width(),
                                         height=foto.height(), text="")
                        imagem.foto = foto          # manter a referência
                    except Exception as e:          # imagem estragada: salta
                        log.debug("imagem inválida em %s: %s", fluxo, e)
                if contador[0] % 25 == 0:           # estado 4x por segundo
                    estado.configure(text=self.estado(fluxo))
            raiz.after(int(TIQUE * 1000), tique)    # o ritmo é decidido no Reprodutor

        raiz.after(int(TIQUE * 1000), tique)
        raiz.mainloop()
        try:
            raiz.destroy()
        except tk.TclError:
            pass
