# ESR TP2 — Serviço Over-the-Top sobre uma rede overlay

Engenharia de Serviços em Rede 2026/2027, Universidade do Minho — Grupo PL1-G13

- Francisco Dias (PG63958)
- Rodrigo Rocha (PG65437)
- Rodrigo Fernandes (PG64026)

Protótipo de um serviço OTT que entrega vídeo de dois servidores a vários
clientes através de uma rede overlay aplicacional, testado no emulador CORE.
A descrição completa está no relatório (`ESR-TP2-PL1-G13-Rel.pdf`).

## Requisitos

- Python 3. O overlay só usa a biblioteca padrão.
- Nos clientes, para as janelas de vídeo: Tkinter e Pillow
  (`sudo apt install python3-tk python3-pil python3-pil.imagetk`).
  Sem eles, o cliente corre na mesma, sem janelas, e as estatísticas
  continuam a contar.
- CORE, para os cenários de teste.

## Estrutura

| Pasta | Conteúdo |
|---|---|
| `src/` | Código: `bootstrapper.py`, `ott.py` (nó intermédio), `servidor.py`, `cliente.py`, `no.py` (núcleo comum), `rotas.py`, `protocolo.py`, `ecra.py` (buffer e janelas), `arrancar.py` (arranca um cenário inteiro), `gerar_videos.py` |
| `topologias/` | Para cada cenário, a topologia do CORE (`.xml`) e a configuração do bootstrapper (`.json`) |
| `videos/` | `movie.Mjpeg` (do exemplo do livro) e três variantes com o nome escrito em cada imagem |
| `docs/` | `DECISOES.md` (decisões do grupo, D01–D67, e registo de todos os testes), `PROTOCOLO.md` (mensagens), `CENARIOS.md` (cenários e comandos), `capturas/` (capturas dos testes) |

## Como correr um cenário no CORE

1. Copiar a pasta para a VM do CORE (por exemplo, para `~/tp2`).
2. No CORE: File → Open → `topologias/cenarioN.xml` → ▶.
3. Num terminal da VM (não de um nó):
   ```bash
   cd ~/tp2/src
   sudo -E python3 arrancar.py 3     # 1, 2, 2r (cenário 2 com reservas) ou 3
   ```
   Abre uma janela por nó, já com o programa a correr: bootstrapper,
   servidores, nós intermédios e clientes, por esta ordem.
   `python3 arrancar.py 3 --seco` mostra os comandos sem arrancar nada.
4. Esperar 30–40 s, para as medições de atraso estabilizarem.
5. Num cliente: `l` para listar os fluxos e `ver S1/movie.Mjpeg` para abrir
   o vídeo.

Arranque manual, nó a nó (exemplo do cenário 1, bootstrapper em 10.0.4.20):

```bash
python3 bootstrapper.py ../topologias/cenario1.json
python3 servidor.py S1 10.0.4.20 movie.Mjpeg outro.Mjpeg
python3 servidor.py S2 10.0.4.20 clip.Mjpeg video2.Mjpeg
python3 ott.py O2 10.0.4.20
python3 cliente.py C1 10.0.4.20
```

Os comandos e os IPs de todos os cenários estão em `docs/CENARIOS.md`.

## Comandos nos nós

| Comando | Onde | O que faz |
|---|---|---|
| `t` | todos | Tabela de rotas (Origem, Destinos, candidatas, estado) |
| `v` | todos | Vizinhos e atraso de cada ligação |
| `x` | todos (testes nos intermédios) | Simula uma falha só nos dados (deixa de reencaminhar vídeo) |
| `p` | servidores | Envia um PING de teste de percurso por cada fluxo ativo |
| `l` | clientes | Lista os fluxos disponíveis |
| `ver <fluxo>` / `parar <fluxo>` | clientes | Começa ou deixa de ver um fluxo (fechar a janela também pára) |
| `e` | clientes | Estatísticas: recebidos, perdidos, duplicados, interrupções, buffer |
| `h` | todos | Ajuda |
| Ctrl+C | todos | Saída limpa (envia `LEAVE` aos vizinhos) |
