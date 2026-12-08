"""
cliente.py — Cliente de streaming (é também um nó do overlay, D14, D17).

Uso:
    python3 cliente.py <nome> <ip_bootstrapper> [--ver <fluxo>] [-v]

Exemplo:
    python3 cliente.py O3 10.0.4.20 --ver O1/movie.Mjpeg

O cliente recebe os anúncios como qualquer nó: a sua tabela de rotas é a
lista de fluxos disponíveis (D34). Só pede fluxos dessa lista.

Comandos no terminal:
    l               lista os fluxos disponíveis
    ver <fluxo>     começa a ver um fluxo (envia ATIVAR, D31)
    parar <fluxo>   deixa de ver (DESATIVAR / poda, D33)
    e               estatísticas dos fluxos que está a ver
    t, v, h         tabela de rotas, vizinhos, ajuda (D41)

Na Etapa 2 os dados são pacotes de teste (D42): o cliente conta recebidos,
perdidos e duplicados e mostra um resumo a cada 5 s. Na Etapa 4 passa a
mostrar o vídeo.

Etapa 4: cada fluxo que está a ver abre uma janela com o vídeo (D63), mostrado
a ritmo fixo a partir de um buffer de 5 imagens (D62). Fechar a janela é o
mesmo que `parar`. Sem ecrã (sem DISPLAY/Tkinter) só conta as imagens.

Retoma automática (D59): se um fluxo que está a ver falha (ATIVAR_ERRO ou
"deixou de ser anunciado"), o cliente fica "à espera" e, de 1 em 1 s, volta a
pedi-lo assim que ele reaparecer na lista — até fazerem `parar`.
"""

import time
from collections import namedtuple

import protocolo as P
from ecra import BUFFER_IMAGENS, Ecra

from no import No
from ott import argumentos_base, configurar_logs, correr


# estado de um fluxo que falhou e que o cliente vai retomar (D59)
Pendente = namedtuple("Pendente", "desde rota recebidos perdidos duplicados ultimo_seq")


class Cliente(No):

    TIPO = "cliente"         # enviado no REGISTER (D58b)
    PERIODO_RESUMO = 5.0
    PERIODO_RETOMA = 1.0     # D59: verifica de 1 em 1 s se o fluxo voltou

    def __init__(self, nome, ip_bootstrapper, ver=None, **kw):
        super().__init__(nome, ip_bootstrapper, **kw)
        self.ver_ao_arrancar = ver
        self.a_ver = set()
        self.ultimo_ping = {}                # fluxo -> resumo do último PING (Etapa 3)
        self.pendentes = {}                  # fluxo -> Pendente, à espera de retomar (D59)
        self._rota_de = {}                   # fluxo -> Rota que está a ver (a rota pode
                                             # ser apagada da tabela quando falha, D59)
        self.ecra = Ecra(nome, self.texto_estado, self._janela_fechada)   # D62, D63

    def arrancar(self):
        super().arrancar()
        self._thread(self._ciclo_resumo, "resumo")
        self._thread(self._ciclo_retoma, "retoma")
        if self.ver_ao_arrancar:
            self._thread(self._esperar_e_ver, "ver", self.ver_ao_arrancar)

    def ciclo_principal(self, parar):
        self.ecra.correr(parar)                 # janelas de vídeo na thread principal (D63)

    def _janela_fechada(self, fluxo):
        """O utilizador fechou a janela de um fluxo: é o mesmo que `parar` (D63)."""
        self._thread(self.parar, "parar", fluxo)

    def ao_receber_dados(self, rota, seq, rtp):
        if P.rtp_pt(rtp) == P.RTP_PT_MJPEG:
            self.ecra.receber(rota.fluxo, seq, P.rtp_conteudo(rtp))

    def _esperar_e_ver(self, fluxo, limite=15.0):
        """--ver: espera que o fluxo apareça nos anúncios e pede-o."""
        fim = time.monotonic() + limite
        while self.a_correr.is_set() and time.monotonic() < fim:
            if fluxo in self.fluxos_disponiveis():
                self.ver(fluxo)
                return
            time.sleep(0.2)
        self.log.warning("fluxo %s não apareceu nos anúncios em %.0f s", fluxo, limite)

    # -- ver / parar ------------------------------------------------------------
    def ver(self, fluxo):
        if fluxo not in self.fluxos_disponiveis():
            # D34: só pede fluxos que conhece -> nenhuma mensagem na rede
            print("fluxo desconhecido: %s. Disponíveis: %s" %
                  (fluxo, ", ".join(self.fluxos_disponiveis()) or "nenhum"), flush=True)
            return
        ok, motivo = self.pedir_fluxo(fluxo)
        if ok:
            with self.lock:
                self.pendentes.pop(fluxo, None)
                self._rota_de[fluxo] = self.rotas.get(fluxo)
            self.a_ver.add(fluxo)
            self.ecra.abrir(fluxo)
            self.log.info("a ver %s", fluxo)
        else:
            print("não foi possível ver %s: %s" % (fluxo, motivo), flush=True)

    def parar(self, fluxo):
        with self.lock:
            if self.pendentes.pop(fluxo, None) is not None:
                self.log.info("deixou de esperar por %s", fluxo)
        self.a_ver.discard(fluxo)
        self.largar_fluxo(fluxo)
        self.ecra.fechar(fluxo)
        self.log.info("deixou de ver %s", fluxo)

    def ao_receber_ping(self, fluxo, info):
        texto = self.texto_ping(fluxo, info)
        self.log.info(texto)
        self.ultimo_ping[fluxo] = texto

    def ao_erro_fluxo(self, fluxo, motivo):
        estava_a_ver = fluxo in self.a_ver
        self.a_ver.discard(fluxo)
        self.log.warning("fluxo %s indisponível de momento (%s)", fluxo, motivo)
        if not estava_a_ver:
            return
        # D59: fica à espera e retoma sozinho; guarda as estatísticas para as
        # continuar depois (a rota pode ser apagada e criada de novo)
        with self.lock:
            r = self._rota_de.get(fluxo) or self.rotas.get(fluxo)
            self.pendentes[fluxo] = Pendente(
                time.monotonic(), r,
                r.recebidos if r else 0, r.perdidos if r else 0,
                r.duplicados if r else 0, r.ultimo_seq if r else None)
        self.log.info("%s: à espera de que volte; retoma automaticamente (D59)", fluxo)

    def _ciclo_retoma(self):
        """D59: pede de novo os fluxos à espera, mal reapareçam nos anúncios."""
        while self.a_correr.is_set():
            time.sleep(self.PERIODO_RETOMA)
            with self.lock:
                fluxos = list(self.pendentes)
            disponiveis = set(self.fluxos_disponiveis())
            for fluxo in fluxos:
                if fluxo not in disponiveis:
                    continue
                ok, motivo = self.pedir_fluxo(fluxo)
                if not ok:
                    self.log.debug("retoma de %s ainda não foi possível: %s", fluxo, motivo)
                    continue
                with self.lock:
                    p = self.pendentes.pop(fluxo, None)
                    r = self.rotas.get(fluxo)
                    if p is not None and r is not None:
                        if r is not p.rota:          # rota nova: soma o que já tinha
                            r.recebidos += p.recebidos
                            r.perdidos += p.perdidos
                            r.duplicados += p.duplicados
                        # os pacotes que faltarem até ao 1.º novo contam como perdidos
                        r.ultimo_seq = p.ultimo_seq
                    self._rota_de[fluxo] = r
                self.a_ver.add(fluxo)
                rep = self.ecra.reprodutor(fluxo)
                if rep is not None:
                    rep.recomecar()                 # volta a encher o buffer (D62)
                self.log.info("%s retomado automaticamente após %.0f s (D59)", fluxo,
                              time.monotonic() - p.desde if p else 0)

    # -- estatísticas -------------------------------------------------------------
    def _ciclo_resumo(self):
        while self.a_correr.is_set():
            time.sleep(self.PERIODO_RESUMO)
            for linha in self._linhas_estatisticas():
                self.log.info(linha)

    def _linhas_estatisticas(self, com_ping=False):
        with self.lock:
            linhas = []
            for fluxo in sorted(self.a_ver):
                r = self.rotas.get(fluxo)
                if r is None or not r.sou_cliente:
                    continue
                linhas.append("%s via %s: %d recebidos, %d perdidos, %d duplicados "
                              "descartados, último nº %s%s" % (
                                  fluxo, r.origem or "—", r.recebidos, r.perdidos,
                                  r.duplicados, r.ultimo_seq, self._texto_buffer(fluxo)))
                if com_ping and fluxo in self.ultimo_ping:
                    linhas.append("último " + self.ultimo_ping[fluxo])
            agora = time.monotonic()
            for fluxo, p in sorted(self.pendentes.items()):
                linhas.append("%s: à espera de que volte (há %.0f s; %d recebidos, "
                              "%d perdidos até à falha) (D59)" % (
                                  fluxo, agora - p.desde, p.recebidos, p.perdidos))
        return linhas

    def _texto_buffer(self, fluxo):
        rep = self.ecra.reprodutor(fluxo)
        if rep is None:
            return ""
        return "; vídeo: %d mostradas, %d interrupções, buffer %d/%d" % (
            rep.mostradas, rep.interrupcoes, rep.nivel(), BUFFER_IMAGENS)

    def texto_estado(self, fluxo):
        """Linha de estado da janela de vídeo (D63)."""
        with self.lock:
            r = self._rota_de.get(fluxo) or self.rotas.get(fluxo)
            pendente = fluxo in self.pendentes
            base = ("via %s · %d recebidos · %d perdidos" % (
                r.origem or "—", r.recebidos, r.perdidos) if r else "")
        rep = self.ecra.reprodutor(fluxo)
        extra = ""
        if rep is not None:
            extra = " · buffer %d/%d · %d mostradas · %d interrupções" % (
                rep.nivel(), BUFFER_IMAGENS, rep.mostradas, rep.interrupcoes)
            if rep.a_encher:
                extra += " · a encher o buffer"
        if pendente:
            extra += " · à espera de que volte (D59)"
        return base + extra

    # -- comandos -----------------------------------------------------------------
    def comando(self, cmd, args):
        if cmd == "l":
            print("Fluxos disponíveis: %s" % (", ".join(self.fluxos_disponiveis()) or "nenhum"),
                  flush=True)
        elif cmd == "ver" and args:
            self.ver(args[0])
        elif cmd == "parar" and args:
            self.parar(args[0])
        elif cmd == "e":
            print("\n".join(self._linhas_estatisticas(com_ping=True)) or "não está a ver nenhum fluxo",
                  flush=True)
        else:
            super().comando(cmd, args)

    def texto_ajuda(self):
        return ("Comandos: l = lista fluxos | ver <fluxo> | parar <fluxo> | "
                "e = estatísticas\n" + super().texto_ajuda())


def main():
    ap = argumentos_base("Cliente de streaming do overlay OTT")
    ap.add_argument("--ver", metavar="FLUXO", help="fluxo a ver logo ao arrancar")
    args = ap.parse_args()
    configurar_logs(args.verboso)
    correr(Cliente(args.nome, args.bootstrapper, ver=args.ver))


if __name__ == "__main__":
    main()
