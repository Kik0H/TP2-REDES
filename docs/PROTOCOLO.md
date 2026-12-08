# Protocolo do overlay

Especificação das mensagens de controlo e dos pacotes de dados (secção
"Especificação do(s) protocolo(s)" do relatório). Ver decisões em
[DECISOES.md](DECISOES.md).

## Transporte e formato

- **TCP** (D02). Bootstrapper na porta **5000**, nós na porta **6000** (D12).
- Cada mensagem é um **objeto JSON em UTF-8 terminado por `\n`** (D07).
- O campo `type` identifica a mensagem. Os nós são identificados pelo
  **nome lógico** (D09), não pelo IP.

## Mensagens — Etapa 1 (topologia overlay)

| `type` | Sentido | Campos | Significado |
|---|---|---|---|
| `REGISTER` | nó → bootstrapper | `nome`, `papel` | Entrada no overlay; repetido a cada 5 s como refresh (D18). `papel` = `servidor` / `intermedio` / `cliente` (D58b) |
| `REGISTER_OK` | bootstrapper → nó | `nome`, `ip`, `vizinhos: [{nome, ip}]` | IP do próprio nó e vizinhos configurados **já ativos** (D13) |
| `REGISTER_ERR` | bootstrapper → nó | `motivo` | Nome não existe na topologia |
| `HELLO` | nó ↔ nó | `nome`, `ip`, [`emergencia`] | Primeira mensagem numa ligação nova, nos dois sentidos. `ip` = IP configurado onde o nó está à escuta (TCP 6000, UDP 6001). `emergencia: true` num link de emergência (D58) |
| `SUBSTITUTO` | nó → bootstrapper | `nome` | "Estou isolado": pede um vizinho de substituição (D58) |
| `SUBSTITUTO_OK` | bootstrapper → nó | `vizinhos: [{nome, ip}]` | Sugestões por ordem: vizinhos dos vizinhos configurados, ativos e não clientes (intermédios primeiro); senão qualquer intermédio ativo |
| `HEARTBEAT` | nó ↔ nó | `nome`, `t`, `eco`, `espera` | Sinal de vida a cada 2 s (D15) e medição do RTT do link (D24) |
| `LEAVE` | nó → vizinhos e bootstrapper | `nome` | Saída limpa (D11) |

Exemplos:

```json
{"type": "REGISTER", "nome": "O3", "papel": "intermedio"}
{"type": "REGISTER_OK", "nome": "O3", "ip": "10.0.2.10", "vizinhos": [{"nome": "O2", "ip": "10.0.1.10"}]}
{"type": "HELLO", "nome": "O3", "ip": "10.0.0.20"}
```

## Mensagens — Etapa 2 (rotas)

| `type` | Sentido | Campos | Significado |
|---|---|---|---|
| `ANUNCIO` | servidor → todos (inundação) | `servidor`, `arranque`, `seq`, `fluxos`, `custo`, `saltos`, `caminho` | "Tenho estes fluxos". `custo` = atraso acumulado (ms) até ao servidor, `caminho` = nós por onde passou (D22, D24, D28, D29) |
| `ATIVAR` | nó → a sua Origem | `fluxo` | Quero receber o fluxo (D31); sobe até ao 1.º nó já ativo (D32) |
| `DESATIVAR` | nó → a sua Origem | `fluxo` | Deixei de precisar do fluxo (D31, poda D33, troca D38, suspensão D45, qualquer falha da Origem D57) |
| `ATIVAR_ERRO` | nó → quem pediu | `fluxo`, `motivo` | Não tenho rota para esse fluxo (D34, D44) |

Exemplos:

```json
{"type": "ANUNCIO", "servidor": "S1", "arranque": 1794830400000, "seq": 42,
 "fluxos": ["movie.Mjpeg", "outro.Mjpeg"], "custo": 0.8, "saltos": 2, "caminho": ["S1", "O2"]}
{"type": "ATIVAR", "fluxo": "S1/movie.Mjpeg"}
{"type": "ATIVAR_ERRO", "fluxo": "S1/movie.Mjpeg", "motivo": "sem rota para o fluxo"}
{"type": "HEARTBEAT", "nome": "C", "t": 81234.5, "eco": 90112.8, "espera": 3.1}
```

### Medição do atraso de cada link (D24, D55, D67)

```
 A                                   B
  |--- HEARTBEAT {t: tA} ------------>|   B guarda tA e a hora a que o recebeu
  |<-- HEARTBEAT {t: tB, eco: tA, ----|
  |              espera: w}           |   A: RTT = agora − tA − w   (só o relógio de A)
  atraso(A,B) = mediana das últimas 5 medições de RTT/2   (D55)
```

As ligações de controlo usam `TCP_NODELAY` (sem algoritmo de Nagle), para os
heartbeats não ficarem retidos à espera do ACK da mensagem anterior (D67).

### Anúncio e inundação (D22, D29, D30)

O servidor envia o anúncio a todos os vizinhos a cada 2 s. Cada nó que o recebe:

1. **descarta-o** se o seu nome já estiver no `caminho` (ciclo);
2. **ignora-o** se o identificador `(arranque, seq)` for mais antigo do que o último visto desse servidor;
3. **regista** em cada fluxo uma candidata "pelo vizinho que enviou", com
   `atraso = custo + atraso do link` e `saltos + 1`;
4. **reencaminha-o** a todos os vizinhos (menos a quem lho enviou e aos que já estão no caminho) se for a 1.ª cópia deste nº **ou** uma cópia com custo melhor do que a que já reencaminhou, atualizando `custo`, `saltos` e `caminho`.

Uma candidata sem novo anúncio há 6 s é apagada (D30).

### Comparação de rotas (D24–D26, D43, D55)

1. atraso — ganha o menor; diferenças < 10% **ou** < 2 ms contam como empate;
2. nº de saltos — ganha o menor;
3. desempate — mantém a Origem atual; sem Origem, ganha o vizinho de nome menor.

### Ativação, propagação e poda (D31–D33)

```
 cliente D          C (inativo)        A (inativo)        X (ativo)
  |--- ATIVAR F ---->|                  |                  |
  |                  |--- ATIVAR F ---->|                  |
  |                  |                  |--- ATIVAR F ---->|  X já recebe F:
  |                  |                  |                  |  junta A aos Destinos e pára
  |<====== dados F ==|<====== dados F ==|<====== dados F ==|
```

Quando um nó (não cliente) fica sem Destinos, envia `DESATIVAR` à sua Origem, e a poda sobe enquanto os nós de cima também ficarem vazios.

### Falhas (D35–D38, D45, D47, D57)

| Situação | Deteção | Reação |
|---|---|---|
| Origem perdida (`LEAVE`, TCP fechado, heartbeats) | imediata a 6 s | passa à melhor reserva (`ATIVAR`); sem reserva, espera por um anúncio |
| Rota da Origem expirou | 6 s sem anúncio | passa à melhor reserva; a Origem antiga (se ainda é vizinha) recebe `DESATIVAR` (D57); sem reserva, espera por um anúncio |
| Origem viva mas sem dados | ~1 s sem pacotes dela | com reserva: passa à reserva, a Origem recebe `DESATIVAR` e fica suspensa 10 s; **sem reserva: mantém a Origem** (D47) |
| `ATIVAR_ERRO` da Origem | — | tenta reservas; sem reserva, passa o erro aos Destinos |
| Rota melhor (atraso melhor fora do empate — > 10% e > 2 ms — ou, em empate, menos saltos) | 3 anúncios seguidos | troca sem corte: `ATIVAR` à nova, recebe pelas duas (descarta repetidos), `DESATIVAR` à antiga quando chega o 1.º pacote pela nova |

**Regra geral (D57):** sempre que um nó deixa de usar um vizinho como Origem, por qualquer motivo, envia-lhe `DESATIVAR` (se ainda for vizinho), para sair dos Destinos dele.

### Fail-safe: nó isolado (D58) e retoma no cliente (D59)

Se um nó fica **sem nenhum vizinho** (mas a rede IP ainda funciona — ex.: só
morreu o programa do vizinho, o router continua a encaminhar):

1. Pede `SUBSTITUTO` ao bootstrapper — logo, se perdeu o último vizinho; no
   arranque, só se continuar isolado ao fim de 15 s (D58a). Repete a cada 5 s
   enquanto estiver isolado.
2. Liga-se à 1.ª sugestão que responder, com `HELLO` + `emergencia: true` →
   **link de emergência** (o `v` mostra-o como tal nos dois lados). Os
   anúncios passam por ele como por qualquer link, por isso os fluxos voltam
   a estar disponíveis.
3. Quando um vizinho original volta (refresh, D18/D21), as rotas por ele
   reaparecem e as trocas normais (D37/D38) mudam os fluxos se for melhor. O
   nó que abriu o link de emergência fecha-o (`LEAVE` só nesse link) quando
   **nenhum fluxo o usa** (como Origem, nova Origem ou Destino) — sem cortes.

```
S2 ── ✘ O6 ── O5            S2 ┄┄emergência┄┄ O5      (o IP continua a passar por n1)
```

No cliente (D59): se um fluxo que está a ver falha, fica "à espera" e, de
1 em 1 s, pede-o de novo mal ele volte a ser anunciado (até `parar`). Os
pacotes que faltaram durante a falha contam como perdidos.

## Pacotes de dados (D23, D46, D60–D65)

UDP, porta 6001. Cada nó, ao reencaminhar, escreve o seu nome como remetente.

```
+------+----------------------+------+--------------+---------------------------+
| 1 B  | id do fluxo (UTF-8)  | 1 B  | remetente    | RTP: cabeçalho 12 B +     |
| tam. | ex.: S1/movie.Mjpeg  | tam. | ex.: C       | conteúdo                  |
+------+----------------------+------+--------------+---------------------------+
```

- RTP versão 2, tipo 26 (MJPEG), nº de sequência de 16 bits, timestamp em ms.
- Conteúdo (Etapa 4): **uma imagem JPEG inteira por pacote** (5–17 KB; o IP fragmenta, D61), 20 por segundo por fluxo ativo. O vídeo repete em ciclo e o nº de sequência continua a subir (D60). (Na Etapa 2 eram 1000 bytes de teste, D42 — substituídos pela D65.)
- No cliente, as imagens vão para um buffer de reprodução: começa a mostrar com 5 imagens (250 ms) e depois mostra uma a cada 50 ms, numa janela por fluxo (D62, D63).
- Um nó só aceita pacotes da sua Origem (ou da nova Origem numa troca), descarta os repetidos pelo nº de sequência e envia uma cópia a cada Destino.

## PING de teste de percurso — Etapa 3 (D51)

Pacote de dados (mesmo formato acima) com **tipo RTP 96** e conteúdo JSON:

```json
{"id": "1795530000000-3", "n": 3, "fluxo": "S1/movie.Mjpeg",
 "caminho": [["S1", 1795530012345.1], ["O2", 1795530012345.8], ["O3", 1795530012346.4]]}
```

- Gerado pelo servidor com o comando `p [fluxo]`.
- Cada nó aceita-o como o vídeo (só da Origem), acrescenta `[nome, hora em ms]`
  ao `caminho`, escreve uma linha no log e envia uma cópia a cada Destino.
- Cada nó descarta ids de PING que já reencaminhou.
- O cliente mostra, por exemplo:

```
PING S1/movie.Mjpeg #3 recebido: 3 saltos, 1.32 ms desde o servidor
   S1     +   0.00 ms   (acumulado    0.00 ms)
   O2     +   0.70 ms   (acumulado    0.70 ms)
   O3     +   0.62 ms   (acumulado    1.32 ms)
```

## Interações — Etapa 1

### Entrada de um nó

```
 O3                     Bootstrapper                  O2 (já ativo)
  |--- REGISTER {O3} -------->|                          |
  |<-- REGISTER_OK {O2} ------|                          |
  |  (abre escuta TCP 6000)                              |
  |------------------- ligação TCP --------------------->|
  |------------------- HELLO {O3} ---------------------->|
  |<------------------ HELLO {O2} -----------------------|
  |<========= HEARTBEAT a cada 2 s, nos dois sentidos ===>|
```

- Pedidos ao bootstrapper usam uma ligação TCP curta (um pedido, uma
  resposta, fecha).
- Ligações entre vizinhos são persistentes durante toda a execução.
- Quem inicia a ligação é sempre o nó que chegou por último (D13).

### Saída

- **Limpa** (Ctrl+C ou SIGTERM): `LEAVE` a cada vizinho e ao bootstrapper.
- **Abrupta**: se o processo morre, o sistema operativo fecha o socket e o
  vizinho deteta-o de imediato. Se o nó fica sem resposta (link em baixo,
  processo bloqueado), o vizinho deteta-o ao fim de **6 s sem qualquer
  mensagem** (D15). Qualquer mensagem recebida, não só `HEARTBEAT`, conta
  como sinal de vida.

### Refresh e religação (D18)

```
 O2                     Bootstrapper                  O3
  |--- REGISTER {O2} -------->|   (a cada 5 s: renova o registo de O2)
  |<-- REGISTER_OK {O3} ------|
  |  O3 ativo mas não ligado e "O2" < "O3"  ->  O2 religa:
  |------------------- ligação TCP + HELLO ------------->|
```

- O `REGISTER` é idempotente: o mesmo pedido serve para entrar e para
  renovar. Se o bootstrapper reiniciar, os nós voltam a registar-se sozinhos
  no refresh seguinte.
- O bootstrapper esquece nós sem refresh há mais de **15 s**.
- Numa religação só o nó de nome menor inicia a ligação. Se ainda assim
  surgirem duas ligações para o mesmo par, os dois lados ficam com a iniciada
  pelo nó de nome menor.

### Heartbeats vs. refresh

| | Heartbeats | Refresh |
|---|---|---|
| Quem → quem | nó → cada vizinho (nos dois sentidos) | nó → bootstrapper |
| Por onde | ligação TCP persistente entre vizinhos | ligação TCP curta |
| Período / limite | 2 s / 6 s | 5 s / 15 s |
| Serve para | o vizinho detetar falhas depressa (visão local) | visão global do bootstrapper e religação |

## Como executar

Na pasta `src/`:

```bash
python3 bootstrapper.py ../topologias/<topologia>.json [ip_escuta] [-v]
python3 servidor.py <nome> <ip_bootstrapper> <video> [<video> ...]   # servidor (vídeos em ../videos/)
python3 ott.py      <nome> <ip_bootstrapper>                          # nó intermédio
python3 cliente.py  <nome> <ip_bootstrapper> [--ver <fluxo>]          # cliente
```

Comandos no terminal de cada nó (D41):

| Comando | Onde | Faz |
|---|---|---|
| `t` | todos | tabela de rotas (fluxos, Origem, Destinos, candidatas, estatísticas de dados) |
| `v` | todos | vizinhos e atraso medido de cada link |
| `x` | todos | liga/desliga uma falha simulada **só nos dados** (para testar a D36/D45/D47) |
| `p [fluxo]` | servidor | envia um PING de teste de percurso (sem argumento: todos os fluxos ativos) |
| `h` | todos | ajuda |
| `l` | cliente | fluxos disponíveis |
| `ver <fluxo>` / `parar <fluxo>` | cliente | começar / deixar de ver (abre / fecha a janela do vídeo, D63) |
| `e` | cliente | estatísticas: recebidos, perdidos, duplicados; vídeo: imagens mostradas, interrupções, nível do buffer (D62); fluxos "à espera de que volte" (D59) |

Teste local da Etapa 2 (Linux; um terminal por nó):

```bash
python3 bootstrapper.py ../topologias/etapa2-local.json 127.0.0.1
python3 servidor.py S1 127.0.0.1 movie.Mjpeg video2.Mjpeg
python3 servidor.py S2 127.0.0.1 outro.Mjpeg clip.Mjpeg
python3 ott.py X 127.0.0.1      # e o mesmo para Y, A, B, C
python3 cliente.py D 127.0.0.1 --ver S1/movie.Mjpeg
python3 cliente.py E 127.0.0.1
```

No macOS, criar antes os endereços: `for i in $(seq 21 29); do sudo ifconfig lo0 alias 127.0.0.$i up; done`.
