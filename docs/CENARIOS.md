# Cenários de teste no CORE

Três cenários, todos com **2 servidores com 2 fluxos cada** (requisito da pág. 3
do enunciado, confirmado pelo professor a 2026-11-28). Ver D19/D20 (cenário 1),
D48 (cenário 2), D50 (servidores e cenário 3) e D54 (nomes) em
[DECISOES.md](DECISOES.md).

**Nomes (D54):** cada máquina do CORE que faz parte do overlay tem o nome do
seu nó no overlay — servidores `S1`, `S2`; clientes `C1`…; intermédios `O2`,
`O3`… (numeração da figura 1). As restantes (routers/switches sem programa,
PCs livres, bootstrapper) mantêm o nome `nX`. Os fluxos chamam-se
`S1/movie.Mjpeg`, `S1/outro.Mjpeg`, `S2/clip.Mjpeg` e `S2/video2.Mjpeg` (na
Etapa 4 estes ficheiros de vídeo têm de existir em `videos/`, D64).

| Cenário | CORE | Bootstrapper |
|---|---|---|
| 1 · 4 nós do enunciado + S2 | `topologias/cenario1.xml` | `topologias/cenario1.json` |
| 2 · 6 nós do enunciado + S2 | `topologias/cenario2.xml` | `topologias/cenario2.json` (igual à figura) ou `topologias/cenario2-reservas.json` (clientes com 2 vizinhos) |
| 3 · figura 1 do enunciado + S2 | `topologias/cenario3.xml` | `topologias/cenario3.json` |

## Como correr

1. **Copiar para a VM** (Terminal do Mac, dentro de `tp2`), com os vídeos
   (Etapa 4, D64 — se ainda não existirem, gerar antes com
   `cd src && python3 gerar_videos.py`, que precisa do Pillow):
   ```bash
   tar --exclude='__pycache__' -czf - src topologias videos | ssh core@192.168.58.202 "mkdir -p ~/tp2 && tar -xzf - -C ~/tp2 && ls ~/tp2/src ~/tp2/topologias ~/tp2/videos"
   ```
   Para as janelas de vídeo (D63), a VM precisa do Tkinter e do Pillow:
   `python3 -c "import tkinter; from PIL import Image, ImageTk; print('ok')"`
   (se faltar: `sudo apt install python3-tk python3-pil python3-pil.imagetk`).
2. **No CORE:** File → Open → `/home/core/tp2/topologias/cenarioN.xml` → ▶.
3. **Arrancar tudo** (terminal da VM, não de um nó) (D52):
   ```bash
   cd ~/tp2/src
   sudo -E python3 arrancar.py 3      # ou 1, 2, 2r (cenário 2 com reservas)
   python3 arrancar.py 3 --seco       # só mostra o que vai arrancar
   ```
   Abre uma janela por nó com o programa já a correr. Se a rede do CORE ainda
   não estiver pronta, cada nó tenta registar-se de novo durante até 30 s (D53).
   Os clientes arrancam sem ver nada: `l` lista os fluxos, `ver <fluxo>`
   começa a ver e abre uma janela com o vídeo (fechar a janela = `parar`).
   **Esperar ~30–40 s antes de pedir fluxos:** no arranque as primeiras
   medições de atraso saem altas (13 programas a arrancar na mesma VM, OSPF a
   convergir) e a mediana (D55) demora umas medições a assentar; um `ver` cedo
   demais pode escolher uma Origem pior (é corrigida depois pela troca D37/D38).
   Confirmar com `v` que os links estão abaixo de ~1–2 ms.
   **Voltar a arrancar um nó** (depois de um Ctrl+C), na janela dele (já está
   em `src/`). A seta para cima não serve: as janelas partilham o histórico do
   root e aparece o comando de outro nó. `python3 arrancar.py 3 --seco`
   mostra os comandos de todos os nós; no cenário 3 (bootstrapper
   10.0.19.21):

   | Nó | Comando |
   |---|---|
   | O2, O3, O5, O6, O7 | `python3 ott.py <nome> 10.0.19.21` |
   | C1 … C5 | `python3 cliente.py <nome> 10.0.19.21` |
   | S1 | `python3 servidor.py S1 10.0.19.21 movie.Mjpeg outro.Mjpeg` |
   | S2 | `python3 servidor.py S2 10.0.19.21 clip.Mjpeg video2.Mjpeg` |
4. **PING (Etapa 3, D51):** com clientes a ver, `p` na janela de um servidor
   envia um PING por cada fluxo ativo; cada nó regista a passagem e o cliente
   mostra o caminho com o atraso de cada salto.

Arranque manual (alternativa): duplo clique em cada máquina,
`cd /home/core/tp2/src` e os comandos das tabelas — primeiro o bootstrapper,
depois os servidores, os intermédios e por fim os clientes.

---

## Cenário 1 — overlay com 4 nós + S2

```
 S1 ──┐
      ├── O2 (router) ──┬── C1
 S2 ──┘                 └── C2
```

| Máquina | Papel | Comando |
|---|---|---|
| n2-bootstrapper (10.0.4.20) | bootstrapper | `python3 bootstrapper.py ../topologias/cenario1.json` |
| S1 | servidor | `python3 servidor.py S1 10.0.4.20 movie.Mjpeg outro.Mjpeg` |
| S2 | servidor | `python3 servidor.py S2 10.0.4.20 clip.Mjpeg video2.Mjpeg` |
| O2 (router) | intermédio | `python3 ott.py O2 10.0.4.20` |
| C1 | cliente | `python3 cliente.py C1 10.0.4.20` |
| C2 | cliente | `python3 cliente.py C2 10.0.4.20` |

**Testes**
1. `l` num cliente → 4 fluxos (2 do S1, 2 do S2).
2. C1: `ver S1/movie.Mjpeg`; C2: `ver S2/clip.Mjpeg` → `t` no O2: dois fluxos
   de servidores diferentes no mesmo nó.
3. C1: `ver S2/clip.Mjpeg` → `t` no O2: `S2/clip` com Destinos C1 e C2; no S2,
   `t` mostra **um só Destino** (O2).
4. `p` em S1 e S2 → PING com caminho `S1>O2>C1`, `S2>O2>C1,C2`.
5. Poda: `parar` nos clientes → fluxos inativos nos servidores.
6. Ctrl+C no S2 → os fluxos do S2 desaparecem da lista (`l`) e quem os via é
   avisado.

---

## Cenário 2 — overlay com 6 nós + S2

```
              ┌── O3 (router) ── C1
 S1 ── O2 ────┤        │
              └── O4 (router) ── C2
                       │
                       S2
```

| Máquina | Papel | Comando |
|---|---|---|
| n2-bootstrapper (10.0.4.20) | bootstrapper | `python3 bootstrapper.py ../topologias/cenario2.json` |
| S1 | servidor | `python3 servidor.py S1 10.0.4.20 movie.Mjpeg outro.Mjpeg` |
| S2 | servidor | `python3 servidor.py S2 10.0.4.20 clip.Mjpeg video2.Mjpeg` |
| O2 (router) | intermédio | `python3 ott.py O2 10.0.4.20` |
| O3 (router) | intermédio | `python3 ott.py O3 10.0.4.20` |
| O4 (router) | intermédio | `python3 ott.py O4 10.0.4.20` |
| C1 | cliente | `python3 cliente.py C1 10.0.4.20` |
| C2 | cliente | `python3 cliente.py C2 10.0.4.20` |

**Testes**
1. C1 e C2: `ver S1/movie.Mjpeg` → `t` no O2: Destinos O3 e O4; O3 e O4 com
   reserva um pelo outro. `p` no S1: caminhos `S1>O2>O3>C1` e `S1>O2>O4>C2`.
2. C1: `ver S2/clip.Mjpeg` → o pedido sobe O3 → O4 → S2 (link n7–n8); `p` no
   S2: caminho `S2>O4>O3>C1`. **As árvores dos dois servidores seguem
   caminhos diferentes.**
3. Falha do link O2–O3 (loss 100% no CORE): O3 passa a receber `S1/movie`
   pelo O4; no C1, `e` mostra ~20 perdidos; `p` mostra o caminho novo.
   Repor o link: regresso sem perdas.
4. Atraso de 100 ms no link O2–O3: troca para a rota pelo O4 (ver D49).
5. `x` no O3: o C1 não tem reserva e mantém a Origem (D47).
6. **Falha de um nó** (com `arrancar.py 2r`): Ctrl+C na janela do O3 → o C1
   passa a receber pelo O4.

---

## Cenário 3 — figura 1 do enunciado + S2

Overlay da figura 1 (S1 = O1, C1 = O4, C2 = O8, C3 = O9, C4 = O10, C5 = O11),
mais o S2 (O12) ligado ao O6:

```
 S1 ─ O2 ─┬─ O3 ─┬─ C1
          │      └─ O5 ─┬─ C4
          │             ├─ C5
          │             ├─ O6 ─┬─ C3
          │             │      └─ S2
          └─ O7 ────────┤
             │   (O5–O7, O6–O7)
             └─ C2
```

| Máquina | Papel | IP | Comando |
|---|---|---|---|
| n24-bootstrapper | bootstrapper | 10.0.19.21 | `python3 bootstrapper.py ../topologias/cenario3.json` |
| S1 | servidor | 10.0.20.20 | `python3 servidor.py S1 10.0.19.21 movie.Mjpeg outro.Mjpeg` |
| S2 | servidor | 10.0.17.21 | `python3 servidor.py S2 10.0.19.21 clip.Mjpeg video2.Mjpeg` |
| O2 (router) | intermédio | 10.0.20.1 | `python3 ott.py O2 10.0.19.21` |
| O3 (router) | intermédio | 10.0.15.1 | `python3 ott.py O3 10.0.19.21` |
| O5 (router) | intermédio | 10.0.4.1 | `python3 ott.py O5 10.0.19.21` |
| O6 (router) | intermédio | 10.0.0.1 | `python3 ott.py O6 10.0.19.21` |
| O7 (router) | intermédio | 10.0.13.1 | `python3 ott.py O7 10.0.19.21` |
| C1 | cliente | 10.0.19.20 | `python3 cliente.py C1 10.0.19.21` |
| C2 | cliente | 10.0.18.21 | `python3 cliente.py C2 10.0.19.21` |
| C3 | cliente | 10.0.17.20 | `python3 cliente.py C3 10.0.19.21` |
| C4 | cliente | 10.0.16.21 | `python3 cliente.py C4 10.0.19.21` |
| C5 | cliente | 10.0.16.20 | `python3 cliente.py C5 10.0.19.21` |

Livres: n21, n25 (podem servir para mais clientes, acrescentando-os ao JSON).

**Testes**
1. **Árvore do S1 com 5 clientes:** todos `ver S1/movie.Mjpeg`; `t` em cada
   intermédio e `p` no S1. O S1 tem um só Destino (O2); a replicação
   acontece onde os caminhos se separam (comparar com as setas da figura 1).
2. **Dois servidores ao mesmo tempo:** C4 `ver S2/clip.Mjpeg`; `p` no S2. O
   fluxo do S2 entra pelo O6 e segue O6 → O5 → C4, sem passar pelo O2: as
   árvores do S1 e do S2 atravessam o overlay em sentidos opostos.
3. **Falha de um intermédio com reserva:** Ctrl+C na janela do O7. O O6
   recebia `S1/movie` pelo O7 (S1 → O2 → O7 → O6, 3 saltos) e passa à reserva
   pelo O5 (4 saltos); o C3 continua a receber (`p` mostra o caminho novo). O
   C2 só tinha o O7 → fica isolado, pede um vizinho de substituição ao
   bootstrapper (link de emergência, D58) e retoma o fluxo sozinho (D59).
4. **Falha de um intermédio sem reserva a jusante:** Ctrl+C no O6. O C3 e o
   S2 só tinham o O6 → ficam isolados e criam links de emergência com o O5
   (D58); o C3 e o C4 retomam sozinhos em 2–3 s (D59, teste
   3.7c).
5. **Atraso:** 50 ms no link n9–n10 (O3–O2) → o O3 e o O5 podem trocar de
   rota (pelo O7); confirmar com `t`, `v` e `p`.
6. **Falha de link na underlay:** loss 100% no link n5–n9. O OSPF recalcula as
   rotas IP; o overlay só deve notar a mudança de atraso.
