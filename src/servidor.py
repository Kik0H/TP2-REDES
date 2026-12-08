"""
servidor.py — Servidor de conteúdos (é também um nó do overlay, D14, D17).

Uso:
    python3 servidor.py <nome> <ip_bootstrapper> <video> [<video> ...] [-v]

Cada <video> é um ficheiro MJPEG (formato do ProgEx); se o caminho dado não
existir, procura-o em ../videos/ (D64).

Exemplo:
    python3 servidor.py O1 10.0.4.20 movie.Mjpeg outro.Mjpeg

Cada vídeo é um fluxo, identificado por "<nome>/<video>" (D23).
  * A cada 2 s anuncia todos os seus fluxos num só anúncio (D22, D27, D28),
    com um identificador (hora de arranque, nº de sequência) (D29).
  * Etapa 4: cada fluxo é um vídeo que "passa" a 20 imagens/s, como um canal
    em direto; para cada fluxo com Destinos envia cada imagem num pacote RTP
    (PT 26, MJPEG) numerado (D61, D65). No fim do vídeo volta ao início, sem
    reiniciar o nº de sequência (D60, requisito da D36).

Comandos no terminal (D41): t, v, h.
"""

import os
import time

VIDEOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "videos")

import protocolo as P
from no import No
from ott import argumentos_base, configurar_logs, correr
from rotas import Rota


class Servidor(No):

    TIPO = "servidor"        # enviado no REGISTER (D58b)
    def __init__(self, nome, ip_bootstrapper, videos, **kw):
        super().__init__(nome, ip_bootstrapper, **kw)
        self.caminhos = list(videos)
        self.videos = [os.path.basename(v) for v in videos]
        self.imagens = {}                           # fluxo -> [jpeg, ...] (D64)
        self.arranque = int(time.time() * 1000)     # identifica esta execução (D29)
        self.seq_anuncio = 0
        self.n_ping = 0
        for v in self.videos:
            fluxo = "%s/%s" % (nome, v)
            self.rotas[fluxo] = Rota(fluxo, nome, fonte=True)

    def arrancar(self):
        for caminho, video in zip(self.caminhos, self.videos):
            fluxo = "%s/%s" % (self.nome, video)
            self.imagens[fluxo] = ler_mjpeg(caminho)
            tam = [len(j) for j in self.imagens[fluxo]]
            self.log.info("%s: %d imagens (%.1f s a %d/s), %d–%d bytes por imagem",
                          fluxo, len(tam), len(tam) / P.TAXA_DADOS, P.TAXA_DADOS,
                          min(tam), max(tam))
        super().arrancar()
        self.log.info("servidor com os fluxos: %s", sorted(self.rotas_fonte()))
        self._thread(self._ciclo_anuncios, "anuncios")
        self._thread(self._ciclo_envio, "envio")

    def rotas_fonte(self):
        with self.lock:
            return [f for f, r in self.rotas.items() if r.fonte]

    # -- anúncios (D22, D27, D28, D29) ---------------------------------------
    def _ciclo_anuncios(self):
        while self.a_correr.is_set():
            self.seq_anuncio += 1
            msg = P.mensagem(P.ANUNCIO, servidor=self.nome, arranque=self.arranque,
                             seq=self.seq_anuncio, fluxos=self.videos,
                             custo=0.0, saltos=0, caminho=[self.nome])
            for nome in self.nomes_vizinhos():
                self.enviar_a(nome, msg)
            time.sleep(P.ANUNCIO_PERIODO)

    # -- vídeo (Etapa 4: D60, D61, D65) ---------------------------------------
    def _ciclo_envio(self):
        """
        A cada 50 ms avança uma imagem em todos os vídeos ("em direto", D60) e
        envia-a pelos fluxos com Destinos: 1 imagem = 1 pacote RTP (D61). No
        fim do vídeo volta à 1.ª imagem; o nº de sequência continua a subir.
        """
        intervalo = 1.0 / P.TAXA_DADOS
        seq = {f: 0 for f in self.imagens}
        proximo = time.monotonic()
        while self.a_correr.is_set():
            proximo += intervalo
            for fluxo, imagens in self.imagens.items():
                seq[fluxo] = (seq[fluxo] + 1) & 0xFFFF
                with self.lock:
                    ativo = self.rotas[fluxo].ativa()
                if not ativo:
                    continue
                n = seq[fluxo]
                jpeg = imagens[n % len(imagens)]
                ts = int(time.monotonic() * 1000)
                self.reencaminhar(fluxo, None, P.rtp_codificar(n, ts, jpeg, pt=P.RTP_PT_MJPEG))
            atraso = proximo - time.monotonic()
            if atraso > 0:
                time.sleep(atraso)
            else:
                proximo = time.monotonic()          # atrasado: não tenta recuperar

    # -- PING de teste de percurso (Etapa 3, D51) -----------------------------
    def comando(self, cmd, args):
        if cmd == "p":
            fluxos = args or [f for f in self.rotas_fonte() if self.rotas[f].ativa()]
            if not fluxos:
                print("nenhum fluxo ativo (ninguém está a ver): nada a testar", flush=True)
            for f in fluxos:
                if "/" not in f:
                    f = "%s/%s" % (self.nome, f)
                with self.lock:
                    r = self.rotas.get(f)
                    ativo = r is not None and r.fonte and r.ativa()
                if not ativo:
                    print("%s: não é um fluxo ativo deste servidor" % f, flush=True)
                    continue
                self.n_ping += 1
                self.log.info("PING %s #%d enviado", f, self.n_ping)
                self.enviar_ping(f, self.n_ping)
        else:
            super().comando(cmd, args)

    def texto_ajuda(self):
        return (super().texto_ajuda() + "\nServidor: p [fluxo] = enviar PING (todos os fluxos ativos, se omitido)"
                "\nServidor dos fluxos: " + ", ".join(sorted(self.rotas_fonte())))


def resolver_video(caminho):
    """O caminho dado, ou ../videos/<nome> se não existir (D64)."""
    if os.path.isfile(caminho):
        return caminho
    alternativa = os.path.join(VIDEOS, os.path.basename(caminho))
    if os.path.isfile(alternativa):
        return alternativa
    raise RuntimeError("vídeo não encontrado: %s (nem em %s) — gerar com "
                       "python3 gerar_videos.py" % (caminho, os.path.normpath(VIDEOS)))


def ler_mjpeg(caminho):
    """Lê um MJPEG do ProgEx: [5 dígitos com o tamanho][JPEG] por imagem."""
    imagens = []
    with open(resolver_video(caminho), "rb") as f:
        while True:
            cab = f.read(5)
            if len(cab) < 5:
                break
            jpeg = f.read(int(cab))
            if len(jpeg) < int(cab):
                break
            imagens.append(jpeg)
    if not imagens:
        raise RuntimeError("vídeo sem imagens: %s" % caminho)
    return imagens


def main():
    ap = argumentos_base("Servidor de conteúdos do overlay OTT")
    ap.add_argument("videos", nargs="+", help="vídeos que este servidor disponibiliza")
    args = ap.parse_args()
    configurar_logs(args.verboso)
    correr(Servidor(args.nome, args.bootstrapper, args.videos))


if __name__ == "__main__":
    main()
