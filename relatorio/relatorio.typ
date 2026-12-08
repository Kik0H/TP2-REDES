// Relatório TP2 — ESR 2026/2027 — Serviço OTT sobre uma rede overlay aplicacional
// Formato inspirado no LNCS (Springer): área de texto 122 × 193 mm, Times 10 pt.
// Compilar: typst compile --font-path <tex-gyre> relatorio.typ

#let titulo = [Serviço _Over-the-Top_ para entrega de multimédia sobre uma rede overlay aplicacional]
#let titulo-curto = [Serviço OTT sobre uma rede overlay]

#set document(title: "ESR TP2 — Serviço OTT sobre uma rede overlay aplicacional")
#set text(font: ("TeX Gyre Termes", "Times New Roman", "Libertinus Serif"), size: 10pt, lang: "pt", region: "pt")
#set page(
  paper: "a4",
  margin: (x: 44mm, top: 50mm, bottom: 54mm),
  header: context {
    let p = counter(page).get().first()
    if p > 1 {
      set text(8pt)
      if calc.even(p) [#p #h(1fr) Grupo PL1-G13] else [#titulo-curto #h(1fr) #p]
    }
  },
)
#set par(justify: true, leading: 0.52em, spacing: 0.52em, first-line-indent: (amount: 1em, all: false))
#set heading(numbering: "1.1")
#show heading.where(level: 1): it => block(above: 1.25em, below: 0.8em,
  text(12pt, weight: "bold", if it.numbering != none [#counter(heading).display() #h(0.6em) #it.body] else [#it.body]))
#show heading.where(level: 2): it => block(above: 1em, below: 0.6em,
  text(10pt, weight: "bold", [#counter(heading).display() #h(0.5em) #it.body]))
#show raw: set text(font: ("DejaVu Sans Mono", "Menlo"), size: 7.5pt)
#show figure.caption: set text(9pt)
#show figure.where(kind: table): set figure.caption(position: top)
#set figure(gap: 0.6em, placement: none)
#show figure: set block(above: 1em, below: 1em)
#set figure.caption(separator: [. ])
#show figure.where(kind: image): set figure(supplement: [Fig.])
#show figure.where(kind: table): set figure(supplement: [Tabela])
#show figure.caption: it => [#text(weight: "bold")[#it.supplement #context it.counter.display(it.numbering)#it.separator]#it.body]
#set table(stroke: none, inset: (x: 3pt, y: 2.2pt), align: left)
#show table: set par(justify: false)
#let regra = table.hline(stroke: 0.6pt)
#let regrafina = table.hline(stroke: 0.35pt)
#let D(n) = text(fill: rgb("#555555"))[D#n]

// ---------------------------------------------------------------- título
#align(center)[
  #text(14pt, weight: "bold", titulo)
  #v(1.2em)
  #text(10pt)[Francisco Dias (PG63958) #h(0.6em) · #h(0.6em) Rodrigo Rocha (PG65437) \
  Rodrigo Fernandes (PG64026)]
  #v(0.6em)
  #text(9pt)[Universidade do Minho, Mestrado em Engenharia Informática \
  Engenharia de Serviços em Rede 2026/2027 — Grupo PL1-G13]
]
#v(1.4em)
#pad(x: 25pt)[
  #set text(9pt)
  #set par(first-line-indent: 0pt)
  *Resumo.* Apresenta-se um protótipo de serviço _Over-the-Top_ que entrega vídeo
  de dois servidores a vários clientes através de uma rede overlay aplicacional
  construída sobre uma rede IP emulada no CORE. O overlay é formado com a
  ajuda de um _bootstrapper_ e mantido por _heartbeats_ que também medem o
  atraso de cada ligação. Os servidores inundam o overlay com anúncios
  periódicos, e cada nó guarda, por fluxo, a melhor rota e as alternativas. Os
  clientes ativam os fluxos pelo caminho inverso. Forma-se assim uma árvore por
  fluxo, em que cada ligação transporta no máximo uma cópia e a replicação
  acontece onde os caminhos divergem. As falhas são reparadas localmente pelas rotas de
  reserva, as mudanças de rota fazem-se sem corte, e um mecanismo de
  substituição religa nós que ficam isolados. O vídeo (MJPEG sobre RTP/UDP) é
  reproduzido no cliente a partir de um _buffer_. Nos testes, com dois
  servidores e dois fluxos cada em três cenários, a distribuição não perdeu
  pacotes em regime normal, um corte de ligação custou cerca de 1 s de vídeo e
  a falha de um nó com reserva não custou nenhum.

  #v(0.4em)
  *Palavras-chave:* overlay aplicacional · multicast na camada de aplicação · _streaming_ · RTP · CORE
]

= Introdução

A entrega de conteúdos multimédia em tempo real a muitos clientes ao mesmo
tempo continua a ser um desafio para a infraestrutura IP, que não foi
desenhada com esse objetivo. Os serviços _Over-the-Top_ (OTT) contornam o
problema ao nível da aplicação: um conjunto de nós forma uma rede _overlay_
sobre a rede IP (_underlay_) e encaminha os conteúdos de modo a poupar
recursos e a manter a qualidade de experiência @cap2[diap. 31, 40]. Na
prática, o overlay faz multicast na camada de aplicação: cada ligação
transporta uma só cópia dos dados, que é replicada onde os caminhos se
separam @mc[diap. 2--4].

Este trabalho concretiza um protótipo desse tipo de serviço e segue as
etapas do enunciado: construção da topologia overlay (Etapa 1), construção
das rotas para os fluxos (Etapa 2), teste dos percursos (Etapa 3) e
_streaming_ de vídeo (Etapa 4). A solução, escrita em Python, foi testada no
emulador CORE em três cenários, todos com dois servidores e dois fluxos
por servidor. Para além dos requisitos, inclui mecanismos de tolerância a
falhas (reservas por fluxo, troca de rota sem corte, deteção de falhas em
≈1 s, religação de nós isolados e retoma automática no cliente).

As decisões foram registadas ao longo do trabalho (identificadas aqui por
#D("xx"), como no registo de decisões do repositório). A Secção 2 descreve a
arquitetura, a Secção 3 os protocolos, a Secção 4 a implementação, a
Secção 5 os testes e a Secção 6 as conclusões.

= Arquitetura da solução

== Visão geral

A solução tem quatro componentes (@fig-arq). O _bootstrapper_ conhece a
topologia do overlay. Os nós intermédios reencaminham os fluxos. Os servidores
anunciam e enviam os vídeos, e os clientes pedem-nos e reproduzem-nos. Servidores e clientes são também nós do overlay e
partilham o mesmo núcleo de software #D(14). Cada fluxo é identificado por
`<servidor>/<vídeo>`, por exemplo `S1/movie.Mjpeg` #D(23), o que o torna
único sem coordenação entre servidores. Junta a fonte e o conteúdo, como o
par (S,G) do multicast IP @mc[diap. 16].

Há dois planos. O plano de controlo usa ligações TCP persistentes entre
vizinhos (vizinhança, medição de atraso, anúncios e ativação de rotas). O
plano de dados usa UDP para os pacotes RTP do vídeo. Cada fluxo tem uma
árvore de distribuição própria, com raiz no servidor e construída a pedido
dos clientes, como as árvores por fonte (_source-based trees_) do multicast
IP @mc[diap. 10, 16]. Cada ligação transporta no
máximo uma cópia de cada fluxo, e a replicação acontece no nó onde os
caminhos para os clientes se separam.

#figure(image("figuras/arquitetura.svg", width: 100%),
  caption: [Arquitetura: o overlay de nós da aplicação sobre a rede IP
  emulada. O vídeo do S1 percorre uma só vez o troço comum e é replicado no
  O3. O _bootstrapper_ só intervém no registo dos nós.]) <fig-arq>

== Construção e manutenção do overlay

Seguiu-se a estratégia com _bootstrapper_ #D("05"). O _bootstrapper_ é um
processo dedicado, num endereço bem conhecido #D("06"), que lê de um
ficheiro JSON a topologia do overlay: para cada nó, o IP e os vizinhos
#D(10). Os nós identificam-se por um nome lógico (ex.: `O3`) e não pelo IP,
porque no CORE uma máquina tem vários IPs e o IP de origem de uma ligação
depende da interface por onde sai #D("09").

Ao arrancar, o nó regista-se e recebe só os vizinhos já ativos, aos quais
se liga #D(13). Quem inicia uma ligação é sempre o nó que chegou por último,
o que evita ligações duplicadas. Os vizinhos trocam `HEARTBEAT` a cada 2 s,
e um vizinho sem mensagens há 6 s é dado como morto. Uma saída limpa envia
`LEAVE` e é detetada de imediato #D(11), #D(15). Para recuperar de falhas
temporárias, cada nó renova o registo a cada 5 s (_refresh_) e liga-se aos
vizinhos ativos que lhe faltem. Nesse caso só inicia a ligação o nó de nome
menor, numa _thread_ própria. O _bootstrapper_ esquece quem não renova há
15 s #D(18), #D(21). O
registo inicial é repetido durante até 30 s, porque logo após o arranque do
CORE a rede IP ainda pode não estar pronta #D(53).

== Transporte e organização do software

O controlo usa TCP, porque uma mensagem perdida (um anúncio ou uma ativação)
deixaria a árvore inconsistente, e o vídeo usa UDP, porque no vídeo um pacote
atrasado é um pacote perdido @cap9[diap. 26] e o TCP introduz atrasos
arbitrários ao esperar pelas retransmissões @sip[diap. 25] #D("02"). Cada mensagem de controlo é um objeto JSON terminado
por `\n` #D("07"), o que resolve o enquadramento sobre TCP e é fácil de
depurar. As portas são fixas: TCP 5000 no _bootstrapper_, TCP 6000 e UDP
6001 em todos os nós #D(12). As ligações de controlo usam `TCP_NODELAY`
(Secção 5.5) #D(67).

O código está em Python 3 #D("01") e cada nó usa _threads_ (uma por vizinho,
uma para o UDP e outras para tarefas periódicas), com as tabelas protegidas
por _locks_ #D("08"). O núcleo é a classe `No`, e `Servidor` e `Cliente` são
subclasses que só reescrevem o que muda #D(17).

== Mapeamento para o CORE

Os docentes permitiram, para simplificar, correr os nós intermédios nos
próprios _routers_ do CORE. Cada nó intermédio corre no _router_ onde os
caminhos para os clientes se separam, o que coloca a replicação no ponto
ótimo #D(19), #D(20). As máquinas do overlay têm no CORE o nome do nó
(`S1`, `O2`, `C1`…) #D(54). Esta simplificação tem efeitos na medição do
atraso, discutidos na Secção 5.6.

= Especificação dos protocolos

== Mensagens

A @tab-msg resume as mensagens de controlo. O campo `type` identifica
cada uma. Por exemplo, um anúncio:

```
{"type": "ANUNCIO", "servidor": "S1", "arranque": 1794830400000, "seq": 42,
 "fluxos": ["movie.Mjpeg", "outro.Mjpeg"], "custo": 0.8, "saltos": 2,
 "caminho": ["S1", "O2"]}
```

#figure(
  {
    set text(8pt)
    table(columns: (auto, auto, 1fr), align: (left, left, left),
      regra,
      [*Mensagem*], [*Sentido*], [*Campos e função*],
      regrafina,
      [`REGISTER`], [nó → boot], [`nome`, `papel`. Registo e _refresh_ (5 s).],
      [`REGISTER_OK`/`_ERR`], [boot → nó], [IP do nó e vizinhos já ativos / motivo da recusa.],
      [`SUBSTITUTO`(`_OK`)], [nó ↔ boot], [Nó isolado pede um vizinho de substituição (§3.5).],
      [`HELLO`], [nó ↔ nó], [`nome`, `ip` [, `emergencia`]. Abre uma ligação, nos dois sentidos.],
      [`HEARTBEAT`], [nó ↔ nó], [`nome`, `t`, `eco`, `espera`. Sinal de vida e medição do RTT (§3.2).],
      [`LEAVE`], [nó → todos], [Saída limpa.],
      [`ANUNCIO`], [servidor → todos], [`servidor`, `arranque`, `seq`, `fluxos`, `custo`, `saltos`, `caminho` (§3.3).],
      [`ATIVAR`], [nó → Origem], [`fluxo`. Quero receber o fluxo.],
      [`DESATIVAR`], [nó → Origem], [`fluxo`. Já não preciso do fluxo.],
      [`ATIVAR_ERRO`], [nó → pedinte], [`fluxo`, `motivo`. Não há rota para o fluxo.],
      regra,
    )
  },
  caption: [Mensagens de controlo (JSON sobre TCP).],
) <tab-msg>

== Medição do atraso das ligações

A métrica usa o atraso de cada ligação, medido pelos próprios _heartbeats_
#D(24). Cada `HEARTBEAT` leva a hora do emissor (`t`), devolve a última hora
recebida do vizinho (`eco`) e diz há quanto tempo a recebeu (`espera`). Quem
recebe calcula _RTT = agora − eco − espera_ só com o seu relógio, sem
precisar de relógios sincronizados. O atraso da ligação é RTT/2,
filtrado pela mediana das últimas 5 medições (janela de ≈10 s), para que um
pico isolado não mude o valor #D(55).

== Anúncios e tabela de rotas

Para construir as rotas usou-se a Estratégia 1 do enunciado #D(22): cada
servidor envia a cada 2 s um anúncio com todos os seus fluxos #D(27), #D(28).
O anúncio é inundado de forma controlada #D(29). Ao contrário do PIM-DM, que
inunda os próprios dados e depois poda os ramos sem interessados
@mc[diap. 26], aqui só se inundam os anúncios. Cada nó que o recebe segue
quatro regras:

+ Descarta-o se já estiver no `caminho`, o que evita ciclos.
+ Ignora-o se o identificador (`arranque`, `seq`) for mais antigo do que o
  último visto desse servidor.
+ Regista, em cada fluxo, uma rota candidata pelo vizinho que o enviou, com
  atraso igual a `custo` mais o atraso da ligação e saltos + 1.
+ Reencaminha-o aos outros vizinhos (exceto aos que já estão no caminho) se
  for a primeira cópia desse número ou uma cópia com custo melhor.

Uma candidata sem anúncios há 6 s é apagada #D(30). As rotas são, por isso,
_soft state_, como no PIM-SM: expiram se não forem renovadas @mc[diap. 23].

A tabela tem uma entrada por fluxo, com o estado (ativa/inativa), a Origem
(o vizinho a montante, de quem recebe), os Destinos (os vizinhos a jusante,
a quem reenvia) e as candidatas, uma
por vizinho que o anunciou #D(40). Corresponde ao tuplo {Fluxo, Custo, Origem,
Destinos, Estado} do enunciado. No cenário 3, por exemplo, o O2 tinha
{Fluxo: `S1/movie.Mjpeg`, Custo: 0,18 ms e 1 salto, Origem: S1, Destinos: O3,
O7, Estado: ativa}. As candidatas que não são a Origem são as
reservas. Duas rotas comparam-se por esta ordem:

+ Menor atraso. Diferenças inferiores a 10% (valor sugerido pelo docente) ou
  a 2 ms contam como empate #D(25), #D(43), #D(55).
+ Menor número de saltos.
+ Em empate, fica a Origem atual. Se não houver Origem, ganha o vizinho de
  nome menor #D(26).

Um empate nunca provoca uma troca.

== Ativação e poda

As rotas nascem inativas. A árvore constrói-se por adesão explícita
(_opt-in_), como no PIM-SM: só circula vídeo onde alguém o pediu
@mc[diap. 10, 22]. O `ATIVAR` faz o papel do _join_ e o `DESATIVAR` o do
_prune_. O cliente
recebe os anúncios como qualquer nó, por isso a sua tabela é a lista de
vídeos disponíveis, e só pede fluxos dessa lista #D(34). O pedido `ATIVAR`
segue pela Origem de cada nó, em sentido inverso ao anúncio, e pára no
primeiro nó que já recebe esse fluxo. Esse nó apenas junta o pedinte aos seus
Destinos #D(31), #D(32) (#ref(<fig-seq>)a). É isto que garante que cada
ligação transporta no máximo uma cópia de cada fluxo. Quando um nó fica sem Destinos, envia logo
`DESATIVAR` à sua Origem, e a poda sobe até ao primeiro nó que ainda tenha
outros Destinos #D(33). Um nó sem rota responde `ATIVAR_ERRO`. Quem o recebe
tenta primeiro as suas reservas e só depois passa o erro para baixo #D(44).

#figure(image("figuras/sequencias.svg", width: 100%),
  caption: [(a) Ativação: o pedido do C1 pára no O2, que já recebe o fluxo.
  (b) Troca de Origem sem corte (_make-before-break_) no O3.]) <fig-seq>

== Mudanças de rota e tolerância a falhas

A @tab-falhas resume o comportamento perante falhas e rotas melhores.
A reparação é sempre local. O nó imediatamente abaixo da falha passa à sua
melhor reserva e envia-lhe `ATIVAR`, e os nós mais abaixo não notam a troca
#D(35). Além dos mecanismos de vizinhança, cada nó com uma rota ativa vigia o
vídeo. Se passar ≈1 s sem pacotes da Origem, essa Origem é dada como falhada
para esse fluxo #D(36). Isto apanha também vizinhos vivos que deixaram de
reencaminhar.
Para evitar uma reação em cascata, um nó sem reservas mantém a Origem e
espera #D(47).

Uma rota melhor só substitui a atual se for melhor em 3 anúncios seguidos
(≈6 s), o que evita trocas sucessivas por um nó instável #D(37). A troca é
_make-before-break_ (#ref(<fig-seq>)b): o nó ativa a nova Origem, recebe pelas
duas e descarta os repetidos pelo número de sequência, e só desativa a
antiga quando chega o primeiro pacote pela nova #D(38). Para saber de onde
vem cada pacote, os pacotes de dados levam o nome do nó que os enviou #D(46).
Além disso, quem deixa de usar um vizinho como Origem, por qualquer motivo,
avisa-o com `DESATIVAR`, para sair dos Destinos dele #D(57).

#figure(
  {
    set text(8pt)
    table(columns: (auto, 0.8fr, 1.5fr),
      regra,
      [*Situação*], [*Deteção*], [*Reação*],
      regrafina,
      [Origem perdida], [`LEAVE` ou TCP: imediata. _Heartbeats_: 6 s.], [Passa à melhor reserva. Sem reserva, espera por um anúncio.],
      [Rota da Origem expirou], [6 s sem anúncio], [Igual, e a Origem antiga recebe `DESATIVAR`.],
      [Origem viva sem dados], [≈1 s sem pacotes], [Com reserva: troca e suspende essa Origem 10 s #D(45). Sem reserva: mantém.],
      [`ATIVAR_ERRO`], [mensagem], [Tenta as reservas. Sem reserva, passa o erro aos Destinos.],
      [Rota melhor], [3 anúncios seguidos], [Troca sem corte (#ref(<fig-seq>)b).],
      [Nó isolado], [0 vizinhos], [Pede um substituto ao _bootstrapper_ (_link_ de emergência).],
      regra,
    )
  },
  caption: [Reação a falhas e a rotas melhores.],
) <tab-falhas>

== Nós isolados e retoma no cliente

Se um nó fica sem nenhum vizinho mas a rede IP
ainda funciona (por exemplo, morreu o programa do vizinho mas não o
_router_), pede `SUBSTITUTO` ao _bootstrapper_ #D(58). O _bootstrapper_ sugere
os vizinhos dos vizinhos configurados que estão ativos e não são clientes
(intermédios primeiro). O nó liga-se ao primeiro que responder, e essa ligação
passa a ser um _link_ de emergência. O _link_ fecha-se quando um vizinho
original volta e nenhum fluxo passa por ele. No arranque, o pedido só é feito
ao fim de 15 s de isolamento, para dar tempo aos vizinhos configurados.

No cliente, um fluxo que falha fica "à espera" e é pedido de novo assim que
volta a ser anunciado, sem intervenção do utilizador #D(59).

== Plano de dados

Os pacotes de dados (UDP 6001) têm o formato da @tab-pacote. O cabeçalho
próprio antes do RTP identifica o fluxo e o nó que enviou o pacote.

#figure({
  set text(8pt)
  table(columns: 7, stroke: 0.5pt, inset: 3pt, align: (left,) + (center,) * 6,
    [*Campo*], [tam. do id], [id do fluxo], [tam. do rem.], [remetente], [cabeçalho RTP], [conteúdo],
    [*Tamanho*], [1 B], [variável], [1 B], [variável], [12 B], [variável],
    [*Exemplo*], [14], [`S1/movie.Mjpeg`], [2], [`O2`], [v2, PT 26, seq, ts], [imagem JPEG])
}, caption: [Formato dos pacotes de dados (UDP).]) <tab-pacote>

O cabeçalho RTP segue o do exemplo fornecido @cap9[diap. 40--44]: _payload
type_ 26 (Motion JPEG), número de sequência de 16 bits e _timestamp_. Um nó
só aceita pacotes da sua Origem (ou da nova Origem durante uma troca),
descarta os repetidos e envia uma cópia a cada Destino. É a regra do RPF: o
que chega por outro vizinho é descartado, o que evita duplicados e ciclos
@mc[diap. 21].

== Teste de percurso (Etapa 3)

O PING é um pacote de dados do mesmo formato, com tipo RTP 96 e conteúdo JSON,
gerado a pedido no servidor (`p`) #D(51). Segue exatamente o caminho do vídeo.
Cada nó acrescenta-lhe o seu nome e a hora de passagem e regista-o no _log_. O
cliente mostra o caminho completo e o tempo de cada salto. Os tempos usam o
relógio de cada nó, que no CORE é partilhado. A métrica das rotas não depende
disso.

= Implementação

== Estrutura e parâmetros

O código (≈2600 linhas) está organizado em módulos: `protocolo.py`
(mensagens, RTP, formato dos pacotes), `rotas.py` (tabela e comparação de
rotas), `no.py` (núcleo: vizinhança, anúncios, ativação, falhas,
reencaminhamento), `servidor.py`, `cliente.py`, `ecra.py` (_buffer_ e
janelas), `ott.py` (nó intermédio) e `bootstrapper.py`. Só usa a
biblioteca padrão do Python (`socket`, `threading`, `json`, `struct`,
`logging`…), mais o Tkinter e o Pillow para mostrar as imagens no cliente. A @tab-par
reúne os parâmetros.

#figure(
  {
    set text(8pt)
    table(columns: (1fr, auto, 1fr, auto), align: (left, center, left, center),
      regra,
      [*Parâmetro*], [*Valor*], [*Parâmetro*], [*Valor*],
      regrafina,
      [_Heartbeat_ / morte do vizinho], [2 s / 6 s], [Anúncios / expiração da rota], [2 s / 6 s],
      [_Refresh_ / expiração no boot], [5 s / 15 s], [Falha por falta de vídeo], [1 s],
      [Atraso da ligação], [mediana de 5], [Suspensão da Origem], [10 s],
      [Empate no atraso], [< 10% ou < 2 ms], [Anúncios para trocar], [3],
      [Imagens por segundo], [20], [_Buffer_ (alvo / máximo)], [5 / 60 imagens],
      regra,
    )
  },
  caption: [Parâmetros principais.],
) <tab-par>

== Streaming (Etapa 4)

Seguiu-se a Estratégia 1 do enunciado: o código do livro @kurose, adaptado
pelos docentes @progex, serviu de base, ajustado ao overlay. O servidor lê o
vídeo no formato do exemplo (tamanho de cada imagem em 5 dígitos, seguido do
JPEG) e envia uma imagem por pacote RTP a cada 50 ms. As imagens, de 5 a
17 KB, excedem a MTU e são fragmentadas pelo IP #D(61). O vídeo repete em
ciclo e o número de sequência continua a subir. Se o servidor parasse no fim
do vídeo, os nós tomá-lo-iam por uma falha #D(60). Cada fluxo comporta-se, por isso, como um
_streaming_ em direto (_live_) @cap9[diap. 7]. O RTSP do exemplo não é usado: o `ATIVAR`/`DESATIVAR` cumpre
esse papel. Como só existe um vídeo de teste, geraram-se três variantes com
o nome escrito em cada imagem, para cada servidor ter dois fluxos
distinguíveis #D(64).

No cliente, cada fluxo abre uma janela Tkinter (fechá-la equivale a `parar`)
#D(63). As imagens passam por um _playout buffer_ @cap9[diap. 11--14] que as
ordena pelo número de sequência. O atraso de reprodução inicial é de 5
imagens (250 ms). Depois, o cliente mostra uma imagem a cada 50 ms, o que
absorve o _jitter_ #D(62). Se o _buffer_ esvaziar, o vídeo congela até
voltar a encher. Se acumular imagens a mais (por exemplo, quando o ecrã se
atrasou), mostra-as 10% mais depressa até voltar ao alvo #D(66). É uma
exceção consciente à restrição de reprodução contínua @cap9[diap. 10], que
troca uma aceleração impercetível por latência controlada. Segue a ideia do
atraso de reprodução adaptativo do VoIP, que encurta ou alonga os silêncios
@cap9[diap. 30].

== Ferramentas de teste

Cada nó aceita comandos no terminal #D(41): `t` (tabela de rotas), `v`
(vizinhos e atraso de cada ligação), `x` (falha simulada só nos dados) e,
nos clientes, `l`, `ver`, `parar` e `e` (estatísticas: recebidos, perdidos,
duplicados, imagens mostradas, interrupções e nível do _buffer_). Um
_script_ arranca todos os nós de um cenário no CORE, cada um no seu terminal,
através do `vcmd` #D(52).

== Problemas encontrados

Os testes revelaram quatro problemas, todos corrigidos. (1) O _refresh_
bloqueava à espera das religações e um nó vivo chegou a expirar no
_bootstrapper_. As religações passaram a correr numa _thread_ própria #D(21).
(2) Quando um nó deixava de enviar, todos os nós abaixo reagiam ao mesmo
tempo e podavam a árvore inteira (um cliente perdeu 486 pacotes). Agora só
reage quem tem reserva, e a perda passou para 23 pacotes #D(47). (3) Um nó
que deixava de usar a Origem por expiração da rota não a avisava. A Origem
antiga ficava com ele nos Destinos e, pela regra contra ciclos, o nó nunca a
podia trocar por ele. O resultado era uma rota presa numa ligação lenta
#D(57). (4) O
algoritmo de Nagle atrasava os _heartbeats_ (Secção 5.5) #D(67).

= Testes e resultados

== Metodologia

Os testes correram no CORE, numa máquina virtual Xubuntu (4 GB), com os três
cenários da @fig-cen. O cenário 3 parte da figura 1 do enunciado. Todos
têm dois servidores: o S1 com `movie` e `outro`, o S2 com `clip` e `video2`
#D(50). As ligações não têm atraso nem perdas, exceto quando indicado. Os
resultados vêm das estatísticas dos clientes, das tabelas dos nós e do PING.
Os testes das falhas mais complexas no cenário 3 foram feitos com os pacotes
de teste da Etapa 2 (20 pacotes/s de 1000 B) #D(42). Todos os outros foram
repetidos com vídeo real.

#figure(
  grid(columns: (1fr, 1.25fr), column-gutter: 8pt, row-gutter: 4pt, align: center + horizon,
    image("figuras/cenario1.svg", width: 78%), image("figuras/cenario2.svg", width: 85%),
    text(8pt)[cenário 1], text(8pt)[cenário 2 (tracejado: variante com reservas)],
    grid.cell(colspan: 2, image("figuras/cenario3.svg", width: 60%)),
    grid.cell(colspan: 2, text(8pt)[cenário 3 (figura 1 do enunciado + S2)]),
  ),
  caption: [Overlays dos cenários de teste (servidores a escuro, nós intermédios
  em círculo, clientes em caixa).]) <fig-cen>

== Distribuição e replicação

No cenário 3, os cinco clientes viram o `S1/movie` e o C4 viu também o
`S2/clip`, com 13 programas e 6 janelas de vídeo na mesma VM (@fig-jan).
Durante cerca de 5 minutos, nenhum cliente perdeu pacotes nem teve
interrupções, e o _buffer_ ficou entre 4 e 5 imagens. As cinco janelas do `movie`
mostram a mesma imagem no mesmo instante, porque são um único fluxo
partilhado. As tabelas confirmam a árvore. O S1 envia uma só cópia ao O2, que
a replica para o O3 e o O7. O O3 replica-a para o C1 e o O5, e o O7 para o C2
e o O6. As árvores
dos dois servidores cruzam-se no O5 e no O6, onde cada fluxo tem a sua Origem
(o `movie` chega ao O5 pelo O3 e o `clip` pelo O6). A @tab-ping mostra
os percursos medidos pelo PING.

#figure(
  {
    set text(8pt)
    table(columns: (auto, 1fr, auto, auto), align: (left, left, center, right),
      regra,
      [*Cliente*], [*Percurso (PING)*], [*Saltos*], [*Tempo*],
      regrafina,
      [C1], [`S1 > O2 > O3 > C1`], [3], [3,66 ms],
      [C2], [`S1 > O2 > O7 > C2`], [3], [2,58 ms],
      [C3], [`S1 > O2 > O7 > O6 > C3`], [4], [3,83 ms],
      [C4], [`S1 > O2 > O3 > O5 > C4`], [4], [4,13 ms],
      [C5], [`S1 > O2 > O3 > O5 > C5`], [4], [4,04 ms],
      [C4 (`clip`)], [`S2 > O6 > O5 > C4`], [3], [0,73 ms],
      regra,
    )
  },
  caption: [Cenário 3 com vídeo: percursos e tempos do PING desde o servidor.],
) <tab-ping>

#figure(image("figuras/c3-6-janelas.png", width: 92%),
  caption: [Cenário 3: os cinco clientes a ver o `S1/movie` (a mesma imagem
  em todos) e o C4 também o `S2/clip`, todos sem perdas.]) <fig-jan>

Nos cenários 1 e 2 verificou-se o mesmo: cada nó intermédio recebe uma só
cópia e replica-a para os seus Destinos, e um cliente pode ver ao mesmo
tempo fluxos dos dois servidores, por árvores diferentes (no cenário 2, o
`clip` chega ao C1 por `S2 > O4 > O3`, enquanto o `movie` vem por
`S1 > O2 > O3`). Fechar a janela do único cliente de um fluxo podou a árvore
até ao servidor, que deixou de o enviar.

== Adaptação ao atraso

No cenário 2, com 100 ms de atraso na ligação O2–O3, o O3 trocou para a rota
pelo O4 ao fim de 3 anúncios (0,3 ms contra 100,3 ms). O PING passou de
`S1 > O2 > O3 > C1` para `S1 > O2 > O4 > O3 > C1` (2,28 ms) e o vídeo não
parou. Perdeu-se uma imagem: o caminho novo é ≈100 ms mais rápido, por isso
o primeiro pacote por ele chega "à frente" dos que ainda vinham pelo caminho
lento, e esses deixam de ser aceites. É uma limitação da troca sem corte
quando os dois caminhos têm atrasos muito diferentes, que o _buffer_ escondeu.
Sem o atraso, o O3 voltou ao O2 (empate no atraso, menos saltos) sem perdas.
No cenário 3, um teste semelhante revelou o problema (3) da Secção 4.4. Depois
da correção, o O3 desviou-se pelo `O7 > O5` e voltou sem perdas.

== Falhas

A @tab-res resume os testes de falha. Um corte de ligação custa o tempo
de deteção (≈1 s, ou seja, ≈20 imagens). A falha de um nó com reserva já
configurada não custa nada, porque a troca acontece no próprio segundo do
`LEAVE`. Sem reserva, o mecanismo de substituição e a retoma no cliente
recuperam o vídeo em 1–3 s, sem intervenção do utilizador, porque é preciso
esperar pelo anúncio seguinte. Antes da retoma automática, um cliente isolado
ficava sem vídeo até o utilizador o pedir de novo. Quando um nó volta,
religa-se aos vizinhos pelo _refresh_ e os fluxos voltam a ser anunciados em
poucos segundos. Com o O7 de volta, o C2 voltou a ver os quatro fluxos, e uma
ligação cortada e reposta voltou a ser usada sem novas perdas.

#figure(
  {
    set text(8pt)
    table(columns: (auto, 1fr, auto, auto), align: (left, left, right, center),
      regra,
      [*Teste*], [*Reação observada*], [*Perdidos*], [*Interr.*],
      regrafina,
      [Cen. 2: corte O2–O3 (perda 100%)], [O3 passa ao O4 após 1,0 s sem dados.], [21], [1],
      [Cen. 2: falha do O3 (C1 sem reserva)], [_Link_ de emergência C1–O2. Retoma em 1–2 s.], [31 / 51#super[a]], [1],
      [Cen. 2r: falha do O3 (C1 com reserva)], [C1 passa ao O4 no mesmo segundo.], [0], [0],
      [Cen. 3: falha do O7#super[b]], [O6 passa à reserva O5 e o C3 continua.], [0], [—],
      [Cen. 3: falha do O6#super[b]], [S2 e C3 isolados criam _links_ de emergência. C3 e C4 retomam em 2–3 s.], [50 / 60#super[c]], [—],
      regra,
    )
    v(-0.4em)
    align(left, text(7.5pt)[#super[a] `movie` / `clip`. #super[b] Pacotes de teste da Etapa 2 (sem _buffer_ de vídeo). #super[c] C3 / C4.])
  },
  caption: [Testes de falha (Cen. 2r: variante do cenário 2 com reservas nos clientes).],
) <tab-res>

== Estabilidade da métrica

Medir o atraso ao nível da aplicação mostrou-se sensível a efeitos do
sistema. Com as ligações a ≈0,1 ms, primeiro observaram-se trocas de rota
causadas por ruído: o O5 trocou de Origem 6 vezes em ≈3 min. A mediana de 5
medições e o mínimo de empate de 2 ms acabaram com estas trocas (0 em 8 min)
#D(55). Mais tarde, com vídeo, apareceram picos de 15–20 ms que duravam
minutos e provocavam trocas ida-e-volta, numa VM 76% ociosa. A causa destes picos, e
provavelmente também do ruído inicial, era o algoritmo de Nagle @nagle combinado com o ACK atrasado @rfc1122. Um
_heartbeat_ enviado logo a seguir a um anúncio ficava retido até ≈40 ms à
espera da confirmação. Como os anúncios e os _heartbeats_ têm o mesmo período
(2 s), quando ficavam em fase o efeito repetia-se em todas as medições. Com
`TCP_NODELAY`, os picos desapareceram (0 trocas em 5 min), o atraso normal
das ligações baixou de 0,3–0,6 ms para ≈0,1 ms e o PING do `clip` passou de
1,34 para 0,69 ms #D(67).

== Limitações observadas

Correr os nós nos _routers_ tem dois efeitos na medição e nas ligações. O
caminho IP de ida e o de volta entre dois nós podem ser diferentes, e o RTT/2
deixa de representar o atraso de cada sentido. Com 100 ms numa ligação, a
ligação overlay O3–O4 chegou a medir ≈50 ms (metade do RTT) sem ter atraso
próprio #D(49). Nem sempre acontece, porque o _router_ escolhe entre caminhos
de igual custo. Além disso, o IP de cada nó num _router_ é o de uma das suas
interfaces. Com a ligação dessa interface cortada, a ligação overlay não
voltou por outro caminho, apesar de o OSPF já ter convergido.

A fragmentação pelo IP faz perder a imagem inteira quando se perde um único
fragmento #D(61). Por fim, a underlay reage mais devagar do que o overlay. O
OSPF demorou ≈40 s a contornar uma ligação cortada, e nesse intervalo o
_refresh_ no _bootstrapper_ falhou. O vídeo não foi afetado, porque o overlay
o desviou em ≈1 s.

= Conclusões e trabalho futuro

O protótipo cumpre as quatro etapas: constrói e mantém o overlay, cria uma
árvore por fluxo a partir de anúncios dos servidores, com replicação apenas
onde os caminhos se separam, permite testar os percursos com um PING e
entrega vídeo real a vários clientes. Foi demonstrado com dois servidores e
dois fluxos cada, em três cenários. Três decisões pesaram mais no resultado.
Guardar as reservas recebidas nos anúncios permite reparar falhas localmente,
e sem perdas quando há reserva. Detetar falhas pela falta de vídeo reduz a
interrupção a ≈1 s. A troca de rota sem corte e com histerese evita cortes e
trocas desnecessárias. Os testes mostraram
também que uma métrica medida na aplicação precisa de filtragem e de atenção
ao transporte (Nagle) para ser estável.

Ficam cinco pontos para trabalho futuro. Um nó que ganha um vizinho novo
poderia enviar-lhe de imediato as rotas que conhece, o que baixaria a
recuperação de um nó isolado para ≈1 s. As imagens poderiam ser fragmentadas
na aplicação, em vários pacotes RTP com o mesmo _timestamp_ e números de
sequência seguidos @sip[diap. 33]. Os nós intermédios poderiam correr
em máquinas com uma só interface (ou com IP de _loopback_), o que evita as
limitações da Secção 5.6. O atraso de reprodução poderia adaptar-se ao
_jitter_ medido, como no atraso de reprodução adaptativo @cap9[diap. 30--31]. Por último, o cliente poderia ter pausa sem afetar os
restantes.

#set text(8.5pt)
#show bibliography: set heading(numbering: none)
#bibliography("referencias.yml", title: "Referências", style: "lncs.csl")
