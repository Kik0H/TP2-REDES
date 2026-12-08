# Registo de Decisões — TP2 ESR (Serviço OTT para entrega de multimédia)

Registo das decisões tomadas pelo grupo ao longo do trabalho, com a respetiva
justificação e alternativas consideradas. Serve de base às secções
"Arquitetura", "Especificação dos protocolos" e "Implementação" do relatório.

Formato de cada entrada: **contexto → decisão → porquê → alternativas rejeitadas**.

---

## Etapa 0 — Preparação

### D01 · Linguagem de programação: Python
- **Data:** 2026-10-27
- **Decisão:** Implementar o projeto em Python 3.
- **Porquê:** Considerada a opção mais fácil para o grupo; o código de exemplo
  fornecido pelos docentes (livro Kurose, adaptado) existe em Python e pode ser
  reaproveitado na Etapa 4 (streaming).
- **Alternativas:** Java (o exemplo também existe em Java).

### D02 · Transporte: TCP para controlo do overlay, UDP para o streaming
- **Data:** 2026-10-27
- **Decisão:**
  - **TCP** para as mensagens de controlo entre nós do overlay (vizinhança,
    anúncios de rotas, ativação, heartbeats, etc.).
  - **UDP** para os pacotes de vídeo (RTP).
- **Porquê:**
  - As mensagens de controlo não se podem perder (um anúncio ou ativação de rota
    perdido deixa a árvore de distribuição inconsistente). O TCP garante entrega
    e ordem sem termos de implementar ACKs/retransmissões.
  - No streaming em tempo real um frame atrasado já não tem utilidade; com UDP
    um pacote perdido é simplesmente ignorado e o vídeo continua. Com TCP, uma
    perda bloquearia os frames seguintes até à retransmissão (bloqueio à cabeça
    da fila), causando congelamentos.
  - É a mesma divisão usada no exemplo fornecido (RTSP sobre TCP + RTP sobre UDP).
- **Alternativas rejeitadas:**
  - Tudo em TCP — congelamentos no vídeo em caso de perda.
  - Tudo em UDP — obrigaria a implementar fiabilidade própria para o controlo.
- **Implicações a ter em conta (resolvidas depois pelas D07, D15 e D23):**
  - TCP é um fluxo de bytes → é preciso definir o enquadramento das mensagens.
  - TCP não deteta rapidamente um vizinho que "morreu" sem fechar a ligação →
    serão necessários heartbeats ao nível da aplicação.
  - Os pacotes UDP têm de identificar o fluxo (servidor + stream) para os nós
    intermédios saberem reencaminhar.
- **Ideia para os testes:** comparar o comportamento do vídeo com perda
  configurada nos links do CORE (ex.: 5%) para justificar a escolha.
  *(Não realizado: os testes com perdas fizeram-se com corte total do link,
  teste 2.4.)*

### D03 · Buffer no cliente (intenção, Etapa 4)
- **Data:** 2026-10-27
- **Decisão (provisória):** O cliente terá um pequeno buffer na aplicação
  (jitter buffer) que ordena os frames pelo número de sequência, descarta
  frames atrasados e não pede retransmissões.
- **Porquê:** Absorver variações de atraso sem precisar de confirmações.
- **Estado:** concretizada pela **D62** (Etapa 4).

### D04 · Repositório: o código de exemplo não é versionado
- **Data:** 2026-10-27
- **Decisão:** A pasta `ProgEx/` (exemplo dos docentes) fica no `.gitignore`;
  o enunciado é versionado.
- **Acrescento (2026-12-08):** a pasta `videos/` (o `movie.Mjpeg` e as 3
  variantes da D64, ~19 MB) **é versionada**, para o repositório e o zip de
  entrega ficarem completos sem passos extra (o tamanho foi considerado
  aceitável). O `gerar_videos.py` continua disponível para os gerar de novo.

## Etapa 1 — Construção da topologia overlay

### D05 · Construção do overlay: estratégia com bootstrapper
- **Data:** 2026-10-27
- **Decisão:** Cada nó arranca com `ott <bootstrapper>`, regista-se no
  bootstrapper e recebe como resposta a lista dos seus vizinhos. O bootstrapper
  obtém a informação "quem liga a quem" de um ficheiro de configuração
  construído manualmente.
- **Porquê:** Corresponde ao requisito do enunciado ("ao iniciar, o nó tem de
  conhecer pelo menos um outro nó, que o ajuda a obter a sua lista de X
  vizinhos") e facilita a entrada/saída dinâmica de nós, ao contrário da
  abordagem manual em que a vizinhança é fixa.
- **Alternativas rejeitadas:** Estratégia manual (`ott viz1 viz2 viz3`) —
  mais simples, mas a tabela de vizinhos não se adapta durante a execução.
- **Por decidir:** estratégia de abandono (o nó avisa? registo periódico?),
  formato do ficheiro de configuração.

### D06 · Bootstrapper como processo dedicado
- **Data:** 2026-10-27
- **Decisão:** O bootstrapper é um programa à parte, num endereço bem
  conhecido, independente dos servidores de streaming.
- **Porquê:** Como o trabalho exige pelo menos 2 servidores, evita eleger um
  deles como "especial"; separa a função de controlo da topologia da função de
  servir conteúdos.
- **Alternativas rejeitadas:** Usar um dos servidores de streaming como
  bootstrapper (sugestão do enunciado) — menos processos, mas mistura funções.

### D07 · Formato das mensagens de controlo: JSON, uma mensagem por linha
- **Data:** 2026-10-27
- **Decisão:** Cada mensagem de controlo é um objeto JSON codificado em UTF-8
  e terminado por `\n` (ex.: `{"type": "HELLO", ...}\n`). O campo `type`
  identifica o tipo de mensagem.
- **Porquê:** Resolve o enquadramento sobre TCP (que é um fluxo de bytes) de
  forma simples; é legível, fácil de depurar e de documentar; novos tipos de
  mensagem acrescentam-se sem mudar a estrutura.
- **Alternativas rejeitadas:**
  - Prefixo de tamanho + JSON — mais robusto, mas mais trabalhoso.
  - Binário (struct) — compacto, mas difícil de depurar e de estender.

### D08 · Concorrência dentro de cada nó: threads
- **Data:** 2026-10-27
- **Decisão:** Cada nó usa threads: uma para aceitar novas ligações, uma por
  cada ligação de vizinho (e, mais tarde, para o socket UDP e para tarefas
  periódicas como heartbeats). As estruturas partilhadas (tabela de vizinhos,
  tabela de rotas) são protegidas com locks (`threading.Lock`).
- **Porquê:** `recv()`/`accept()` bloqueiam; com uma thread por socket cada uma
  pode bloquear sem parar o resto do nó. O código de cada thread lê-se como
  código sequencial, é o modelo já usado no exemplo fornecido (facilita
  reaproveitar o streaming) e, com poucos vizinhos por nó (3–5), o número de
  threads é pequeno.
- **Custo assumido:** acesso concorrente às tabelas → obrigatório usar locks.
- **Alternativas rejeitadas:**
  - `selectors` — um só ciclo de eventos sem locks, mas nada pode bloquear e
    buffers/temporizadores têm de ser geridos à mão.
  - `asyncio` — sem locks e código limpo, mas obriga a tornar todo o programa
    assíncrono e a adaptar o código de streaming do exemplo.

### D09 · Identificação dos nós por nome lógico
- **Data:** 2026-10-27
- **Decisão:** Cada nó é identificado por um nome lógico (ex.: `O3`), passado
  no arranque: `ott O3 <bootstrapper>`. O nó indica o seu nome ao registar-se;
  o ficheiro de configuração do bootstrapper associa cada nome ao seu IP e aos
  seus vizinhos.
- **Porquê:** No CORE uma máquina pode ter várias interfaces/IPs, e o IP de
  origem de uma ligação depende da interface por onde sai — pode não coincidir
  com o IP configurado. Um nome lógico elimina essa ambiguidade e torna os
  logs mais legíveis.
- **Alternativas rejeitadas:** Identificar pelo IP de origem da ligação —
  mais simples, mas frágil com múltiplas interfaces.

### D10 · Ficheiro de configuração do bootstrapper em JSON
- **Data:** 2026-10-27
- **Decisão:** A topologia do overlay (nome → IP + lista de vizinhos) é
  descrita num ficheiro JSON, ex.:
  `{"O3": {"ip": "10.0.1.2", "vizinhos": ["O1", "O5"]}}`.
- **Porquê:** Lido com a biblioteca standard (`json`), sem dependências;
  coerente com o formato das mensagens (D07).
- **Alternativas rejeitadas:**
  - Texto simples — rápido de escrever, mas exige parser próprio.
  - YAML — requer PyYAML, que pode não estar disponível nas máquinas do CORE.

### D11 · Deteção de saída de nós: mensagem LEAVE + heartbeats
- **Data:** 2026-10-27
- **Decisão:**
  - **Saída limpa** (ex.: Ctrl+C): o nó envia `LEAVE` aos vizinhos e ao
    bootstrapper antes de terminar.
  - **Saída abrupta** (processo morto, link em baixo): os vizinhos trocam
    heartbeats periódicos e declaram o vizinho morto após um timeout.
- **Porquê:** Cobre os dois casos. O LEAVE permite reagir de imediato numa
  saída normal; os heartbeats são necessários porque o TCP, por si só, não
  deteta rapidamente um par que desapareceu sem fechar a ligação (D02).
- **Alternativas rejeitadas:**
  - Só heartbeats — uma saída limpa demoraria tanto a detetar como uma falha.
  - Registo periódico no bootstrapper — o bootstrapper saberia quem está vivo,
    mas os vizinhos continuariam a precisar de detetar falhas entre si.
- **Por decidir:** período e timeout dos heartbeats.

### D12 · Portas fixas
- **Data:** 2026-10-27
- **Decisão:** Todos os nós usam **TCP 6000** (controlo) e **UDP 6001**
  (dados); o bootstrapper escuta em **TCP 5000**.
- **Porquê:** Portas iguais em todos os nós simplificam a configuração (basta
  saber o IP do vizinho); números distintos para TCP e UDP facilitam a leitura
  do código e das capturas no Wireshark; não colidem com a porta do exemplo
  (25000).
- **Alternativas rejeitadas:** mesmo número para TCP e UDP (possível, mas
  confuso); portas configuráveis (flexível, mas desnecessário por agora).

### D13 · Ligação entre vizinhos: só a vizinhos já ativos, iniciada pelo nó mais recente
- **Data:** 2026-10-27
- **Decisão:** Ao registar-se, o nó recebe do bootstrapper apenas os vizinhos
  configurados **que já estão registados/ativos**, e liga-se a eles. Os
  vizinhos que arrancarem mais tarde é que se ligam a este nó.
- **Porquê:** Quem inicia a ligação é sempre o nó que chega por último, logo
  nunca há duas ligações para o mesmo par (sem necessidade de desempate) e
  ninguém tenta ligar-se a um nó que ainda não está a correr.
- **Alternativas rejeitadas:** Devolver todos os vizinhos configurados e
  tentar periodicamente os que faltam — possíveis ligações duplicadas quando
  dois nós tentam em simultâneo, exigindo uma regra de desempate.

### D14 · Papéis: núcleo comum de nó overlay + programas por papel
- **Data:** 2026-10-27
- **Decisão:** Um módulo com a lógica comum de nó do overlay (vizinhos,
  heartbeats, rotas, reencaminhamento), sobre o qual assentam os programas de
  cada papel: nó intermédio (`ott`), servidor de streaming e cliente.
- **Porquê:** O enunciado define que servidores e clientes também são nós do
  overlay; partilhando o núcleo, a lógica do overlay existe num só sítio.
- **Alternativas rejeitadas:**
  - Um único programa com flags (`--servidor`, `--cliente`) — mistura
    responsabilidades num ficheiro grande.
  - Programas independentes — duplicaria a lógica do overlay.
- **Por decidir:** como os papéis reutilizam o núcleo (herança vs. composição).

### D15 · Heartbeats: 2 s de período, 6 s de timeout
- **Data:** 2026-10-27
- **Decisão:** Cada nó envia `HEARTBEAT` a cada vizinho a cada 2 s; um vizinho
  sem mensagens há 6 s (3 heartbeats falhados) é declarado morto.
- **Porquê:** Deteção de falhas em ~6 s com pouco tráfego de controlo; tolera
  a perda/atraso pontual de um heartbeat sem falsos positivos.
- **Alternativas rejeitadas:** 1 s/3 s (o dobro do tráfego, mais falsos
  positivos em links com atraso/perdas); 5 s/15 s (falhas detetadas tarde, o
  vídeo ficaria parado até 15 s).

### D16 · Organização do repositório: `src/` com módulos
- **Data:** 2026-10-27
- **Decisão:** Código em `src/` dividido em módulos (ex.: protocolo de
  mensagens, núcleo do nó, bootstrapper, programas por papel); topologias de
  teste (JSON do bootstrapper e `.imn` do CORE) em `topologias/`;
  documentação em `docs/`.
- **Porquê:** Separação de responsabilidades; escala à medida que o projeto
  cresce.

### D17 · Reutilização do núcleo por herança
- **Data:** 2026-10-27
- **Decisão:** O núcleo é uma classe `No` (módulo `no.py`); os papéis são
  subclasses importadas desse módulo — `class Servidor(No)`,
  `class Cliente(No)` — que reescrevem apenas os métodos cujo comportamento
  muda (ex.: tratamento de mensagens). O nó intermédio usa `No` diretamente.
- **Porquê:** Traduz diretamente o enunciado ("o servidor S1 é também o nó
  O1"); modelo familiar ao grupo (vindo de Java: `extends`, `super`,
  `@Override`); com três papéis o acoplamento extra não pesa.
- **Alternativas rejeitadas:** Composição (o papel *tem* um `No` e recebe
  eventos por callbacks) — mais desacoplado, mas mais código de ligação.
- **Nota:** escolha feita pelo Claude a pedido do grupo ("usa a melhor").

### D18 · Refresh periódico no bootstrapper + expiração de registos
- **Data:** 2026-10-27
- **Problema (detetado nos testes):** um nó bloqueado durante 9 s foi
  declarado morto pelo vizinho; quando recuperou, nenhum dos lados voltou a
  ligar-se e o overlay ficou partido. Além disso, um nó morto sem `LEAVE`
  ficava "ativo" para sempre no bootstrapper.
- **Decisão:**
  - **Refresh:** a cada **5 s**, cada nó volta a contactar o bootstrapper,
    renovando o seu registo e obtendo a lista atual dos seus vizinhos ativos;
    liga-se aos que lhe faltam. Para evitar ligações duplicadas, numa
    religação **só o nó com o nome "menor" inicia a ligação**.
  - **Expiração:** o bootstrapper guarda a hora do último contacto de cada nó
    e considera inativo quem não renova há mais de **15 s** (3 refreshes
    falhados).
- **Porquê:** recupera de qualquer falha temporária (nó bloqueado, link
  momentaneamente em baixo) sem intervenção manual, e mantém a visão global
  do bootstrapper correta. O refresh já é o sinal de vida, logo a expiração
  não acrescenta tráfego.
- **Diferença para os heartbeats (D11/D15):** os heartbeats são entre
  vizinhos (visão local, deteção rápida de falhas, 2 s/6 s); o refresh é de
  cada nó para o bootstrapper (visão global, religação, 5 s/15 s). O
  bootstrapper nunca inicia contactos — só responde.
- **Alternativas rejeitadas:**
  - Religar diretamente ao IP do vizinho perdido — os dois lados podem
    tentar em simultâneo e desiste ao fim de N tentativas.
  - Não religar — o overlay fica partido após falhas temporárias.
  - Vizinhos reportarem mortes ao bootstrapper — um link em baixo entre dois
    nós poderia marcar como morto um nó que está vivo.

## Etapa 2 — Construção das rotas para os fluxos

### D22 · Estratégia de construção das rotas: anúncios periódicos dos servidores (Estratégia 1 do enunciado)
- **Data:** 2026-11-10
- **Decisão:** Cada servidor inunda periodicamente o overlay com anúncios dos
  seus fluxos. Cada nó reencaminha o anúncio aos vizinhos (inundação
  controlada, atualizando a métrica) e guarda as rotas na sua tabela, em
  estado **inativo**. Quando um cliente quer um fluxo, envia um pedido de
  ativação pelo caminho inverso (seguindo o campo Origem); cada nó no caminho
  acrescenta quem pediu aos seus Destinos e ativa a rota.
- **Porquê:**
  - Rotas alternativas "de graça": cada nó ouve o anúncio de vários vizinhos
    e pode guardá-los como reservas, permitindo reagir de imediato a falhas.
  - Métricas de rede (ex.: atraso) fáceis de medir: o anúncio pode levar um
    timestamp e cada nó mede à chegada.
  - Suporta naturalmente vários servidores e fluxos (cada servidor anuncia
    os seus).
  - Decisões locais em cada nó, sem entidade central; usa só as ligações entre
    vizinhos da Etapa 1.
  - É a estratégia descrita com mais pormenor no enunciado.
- **Custo assumido:** tráfego de controlo periódico (anúncios pequenos).
- **Alternativas rejeitadas:**
  - Estratégia 2a (cálculo central da rota) — exige que uma entidade conheça
    o overlay e as métricas em tempo real; o bootstrapper (D06) só conhece a
    topologia estática; reação a falhas lenta e ponto central de falha.
  - Estratégia 2b (pedido do cliente por inundação) — não guarda rotas
    alternativas e obriga a nova inundação a cada falha.
- **Por decidir:** métrica, período dos anúncios, controlo da inundação,
  formato das mensagens, comportamento em falhas (ver questões em aberto).

### D23 · Identificação dos fluxos: nome textual `servidor/vídeo`
- **Data:** 2026-11-10
- **Decisão:** Cada fluxo é identificado por `<servidor>/<vídeo>` (ex.:
  `S1/movie.Mjpeg`), em todas as mensagens de controlo e nos pacotes de
  vídeo. Nos pacotes UDP de vídeo o id vai num pequeno cabeçalho próprio
  antes do pacote RTP: 1 byte com o tamanho do id + o id em UTF-8.
- **Porquê:** Único sem coordenação entre servidores (os nomes dos nós já são
  únicos, D09); legível nos logs e no Wireshark; não altera o código RTP do
  exemplo (o pacote RTP vai intacto lá dentro). Custo ~15 bytes por pacote,
  desprezável face a frames de até ~14 KB.
- **Alternativas rejeitadas:**
  - Número no campo SSRC do RTP — sem bytes extra, mas ilegível e obriga a
    alterar o RTP do exemplo.
  - Número global definido por configuração — exige que todos os servidores
    partilhem o mesmo ficheiro.

### D24 · Métrica: atraso por link (RTT medido pelos heartbeats) + nº de saltos
- **Data:** 2026-11-10
- **Decisão:** O custo de uma rota é o **atraso acumulado** ao longo do
  caminho. Cada nó mede o atraso de cada link para os vizinhos através dos
  heartbeats (que passam a levar um timestamp devolvido pelo vizinho → RTT;
  atraso do link ≈ RTT/2, suavizado). Cada anúncio vai somando o atraso de
  cada link que atravessa. O **nº de saltos** é o critério secundário.
- **Porquê:** Cumpre o requisito de usar métricas da rede e reage a links
  lentos ou congestionados. Não depende de relógios sincronizados (o RTT é
  medido com o relógio do próprio nó), pelo que funcionaria numa rede real e
  não só no CORE. Aproveita os heartbeats já existentes (D15).
- **Custo assumido:** as medições oscilam → é preciso suavização (média
  móvel) e histerese na troca de rotas (decisão em aberto).
- **Alternativas rejeitadas:**
  - Só nº de saltos — simples e estável, mas ignora a qualidade dos links.
  - Atraso fim-a-fim com timestamp do servidor — simples no CORE (relógio
    partilhado), mas numa rede real exigiria relógios sincronizados (NTP).
- **Por decidir:** fórmula de suavização. (Tolerância de empate: D25.)

### D25 · Tolerância de empate no atraso: 10% (relativa)
- **Data:** 2026-11-10
- **Decisão:** Dois atrasos contam como **iguais** se a diferença for menor do
  que 10% do menor dos dois (ex.: 10 ms e 10,8 ms empatam; 10 ms e 12 ms
  não). Ordem de comparação entre duas rotas: (1) atraso, com esta
  tolerância; (2) nº de saltos; (3) regra de desempate final.
- **Porquê:** Atrasos medidos quase nunca são exatamente iguais (ruído de
  medição); sem tolerância, a rota trocaria por diferenças de décimas de
  milissegundo e o critério dos saltos nunca seria usado. Uma tolerância
  relativa adapta-se tanto a links rápidos como lentos.
- **Origem do valor:** os 10% foram sugeridos pelo docente (confirmado pelo
  grupo em 2026-12-08).
- **Alternativas rejeitadas:** tolerância absoluta de 1 ms (demasiado grande
  para links muito rápidos, irrelevante para links lentos); sem tolerância
  (trocas por ruído).
- **Nota:** valor de 10% discutido com o professor, sugerido por ele e
  aprovado.
- **Complemento (D43):** diferenças menores do que 1 ms também contam como
  empate.

### D26 · Desempate final: manter a Origem atual, depois o nome do vizinho
- **Data:** 2026-11-10
- **Decisão:** Se, depois do atraso (com a tolerância da D25) e dos saltos,
  duas rotas continuarem empatadas: se uma delas é a **Origem atual**, fica
  essa; se não houver Origem atual (ex.: primeira ativação), ganha o
  **vizinho de nome alfabeticamente menor**.
- **Porquê:** Um empate nunca provoca uma troca de rota — só uma rota
  claramente melhor ou uma falha o fazem. Evita trocas inúteis (pedidos de
  ativação/desativação e possíveis cortes no vídeo) e o resultado é
  determinístico, logo reproduzível nos testes.
- **Exemplo:** com o C a receber pelo A (15,2 ms, 3 saltos) e um anúncio pelo
  B a 14,9 ms e 3 saltos (diferença de 2% < 10%), o C mantém-se no A.
- **Alternativas rejeitadas:**
  - Primeiro a chegar — não determinístico; a rota pode saltar a cada anúncio.
  - Só o nome menor — obrigaria a largar a Origem atual sem ganho (ex.: voltar
    ao A só porque "A" < "B").

### D27 · Período dos anúncios: 2 s
- **Data:** 2026-11-10
- **Decisão:** Cada servidor envia um anúncio a cada **2 s**.
- **Porquê:** Um nó ou cliente novo descobre os fluxos em ≤ 2 s e as mudanças
  de atraso refletem-se depressa; o tráfego é baixo (mensagens de ~200 bytes,
  face a ~280 KB/s de vídeo). Igual ao período dos heartbeats (D15). As
  falhas não dependem dos anúncios (são tratadas por heartbeats e reservas).
- **Alternativas rejeitadas:** 1 s (o dobro do tráfego sem ganho relevante);
  5 s (nós novos esperariam até 5 s e a adaptação a mudanças de atraso seria
  lenta).

### D28 · Um anúncio por servidor (lista todos os seus fluxos)
- **Data:** 2026-11-10
- **Decisão:** Cada anúncio identifica o servidor e lista todos os seus
  fluxos (ex.: `{servidor: S1, fluxos: [movie.Mjpeg, outro.Mjpeg], …}`). A
  tabela de rotas continua a ter uma entrada **por fluxo** (D23).
- **Porquê:** O caminho e o atraso até um servidor são os mesmos para todos
  os seus fluxos; agrupar reduz o nº de inundações (metade, com 2 vídeos por
  servidor).
- **Alternativas rejeitadas:** um anúncio por fluxo — mais inundações sem
  informação adicional.

### D29 · Controlo da inundação: nº de sequência + caminho, com reenvio quando melhora
- **Data:** 2026-11-10
- **Decisão:**
  - Cada anúncio leva um identificador `(arranque do servidor, nº de
    sequência)` e o **caminho** percorrido.
  - Um nó **descarta** o anúncio se o seu nome já estiver no caminho (volta a
    ele próprio → evita ciclos e reservas falsas).
  - Caso contrário, **regista** a entrada (fluxo pelo vizinho que enviou) e
    **reencaminha** se for a primeira cópia daquele número, **ou** se for uma
    cópia posterior do mesmo número com custo **melhor** (para além da
    tolerância da D25) do que o que já anunciou.
  - A hora de arranque no identificador evita que, quando um servidor
    reinicia e volta ao nº 1, os nós tomem os anúncios novos por antigos.
- **Porquê:** Um nº repetido não significa ciclo — significa que o anúncio
  chegou por outro caminho (ex.: num triângulo, o nó da direita recebe-o pelos
  dois extremos, e a cópia que chega primeiro pode não ser a de menor custo).
  Reencaminhar só a primeira cópia faria um nó anunciar aos vizinhos um custo
  pior do que o seu melhor. Esta opção garante: sem circulação infinita, sem
  reservas falsas e com os custos certos, com poucos reenvios extra.
- **Alternativas rejeitadas:**
  - Nº de sequência + caminho, só a 1.ª cópia — menos mensagens, mas os
    custos anunciados podem não ser os melhores.
  - Só caminho — nº de mensagens pode explodir em redes densas.
  - TTL — não evita duplicados nem reservas falsas.

### D30 · Expiração das rotas: 3 períodos sem anúncio (6 s)
- **Data:** 2026-11-10
- **Decisão:** Cada entrada da tabela ("fluxo F pelo vizinho V") guarda a hora
  do último anúncio recebido por V para esse servidor. Se passarem **6 s**
  (3 períodos) sem novo anúncio por V, a entrada é apagada. Se a ligação ao V
  cair (`LEAVE`, fecho do TCP ou heartbeats), todas as entradas por V são
  apagadas **de imediato**, sem esperar.
- **Porquê:** Apaga em ~6 s as rotas para servidores que desapareceram ou por
  vizinhos que perderam o caminho, tolerando a perda pontual de 1–2 anúncios.
  Mesma lógica dos heartbeats (3 falhados = morto).
- **Alternativas rejeitadas:** 5 períodos (10 s — mais lento a esquecer rotas
  mortas); só ao perder o vizinho (rotas "fantasma" para servidores que já
  não existem).
- **Por decidir:** o que acontece quando a entrada que expira é a Origem ativa
  (bloco das falhas).

### D31 · Ativação explícita: mensagens ATIVAR / DESATIVAR
- **Data:** 2026-11-17
- **Decisão:** O cliente envia `ATIVAR` uma vez; a rota mantém-se ativa até
  chegar um `DESATIVAR` ou até o vizinho de baixo se perder (`LEAVE`, fecho do
  TCP ou heartbeats — mecanismos da Etapa 1), caso em que é retirado dos
  Destinos.
- **Porquê:** As mensagens vão por TCP (D02), logo não se perdem; a deteção de
  vizinhos perdidos já existe e trata os clientes que morrem sem avisar. Só há
  tráfego de controlo quando alguém entra ou sai.
- **Alternativas rejeitadas:** renovação periódica (soft state) — robusta a
  mensagens perdidas, problema que não temos, à custa de tráfego constante e
  mais temporizadores.

### D32 · O pedido de ativação pára no primeiro nó já ativo (por fluxo)
- **Data:** 2026-11-17
- **Decisão:** Quando um nó recebe `ATIVAR` para um fluxo que **já está a
  receber**, acrescenta quem pediu aos Destinos desse fluxo e não propaga o
  pedido. Se ainda não o recebe, acrescenta-o aos Destinos e envia `ATIVAR` à
  sua Origem para esse fluxo. A regra aplica-se **por fluxo**: um nó ativo
  para `S1/movie.Mjpeg` mas não para `S2/outro` propaga normalmente um pedido
  do segundo.
- **Porquê:** Garante que cada link transporta no máximo uma cópia de cada
  fluxo (a replicação acontece no nó onde os caminhos se separam) com o
  mínimo de mensagens.
- **Alternativas rejeitadas:** propagar sempre até ao servidor — o servidor
  saberia de todos os clientes, mas com mais mensagens e o risco de
  duplicar envios se algum nó não verificasse que já está ativo.

### D33 · Poda imediata dos ramos sem Destinos
- **Data:** 2026-11-17
- **Decisão:** Quando um nó que não é cliente fica sem Destinos para um fluxo
  (por `DESATIVAR` de um vizinho ou por perda do vizinho), envia logo
  `DESATIVAR` à sua Origem desse fluxo e a rota volta a inativa. A poda sobe
  em cadeia enquanto os nós de cima também ficarem sem Destinos, e pára no
  primeiro nó que ainda tenha outros Destinos.
- **Porquê:** Liberta a largura de banda de imediato; o vídeo só circula onde
  há quem o veja. A reativação também é rápida (o pedido sobe só até ao
  primeiro nó ativo, D32), pelo que não compensa esperar.
- **Alternativas rejeitadas:**
  - Tempo de graça de ~5 s — evita reativações se um cliente sair e voltar
    logo, mas desperdiça até 5 s de vídeo por ramo e exige mais um
    temporizador.
  - Não podar — ramos inúteis a receber vídeo para sempre.

### D34 · Pedidos para fluxos sem rota: o cliente só pede o que conhece; erro explícito
- **Data:** 2026-11-17
- **Decisão:**
  - O cliente, sendo um nó do overlay, recebe os anúncios; a sua tabela de
    rotas é a **lista de vídeos disponíveis**, que mostra ao utilizador. Só
    envia `ATIVAR` para fluxos dessa lista (um fluxo desconhecido é recusado
    localmente, sem mensagens na rede).
  - Um nó que receba `ATIVAR` para um fluxo sem rota (caso raro: a rota
    expirou nele mas ainda não nos nós de baixo) responde `ATIVAR_ERRO`. Quem
    o recebe retira o pedinte dos Destinos desse fluxo e passa o erro para
    baixo, até ao cliente, que mostra "fluxo indisponível de momento".
- **Porquê:** O cliente nunca fica à espera de um vídeo que não vem; o caso
  normal não gera tráfego inútil; o utilizador vê os vídeos disponíveis,
  que aparecem e desaparecem sozinhos com os anúncios.
- **Alternativas rejeitadas:**
  - Pedido pendente até chegar um anúncio — mais estado e temporizadores; o
    cliente só saberia do problema no fim do tempo limite.
  - Ignorar — o cliente ficaria à espera para sempre.

### D35 · Falha da Origem ativa: passa à melhor reserva local; sem reserva, espera pelo anúncio
- **Data:** 2026-11-17 · *(resposta à pergunta do professor de 2026-11-03)*
- **Decisão:** Quando a Origem ativa de um fluxo cai (vizinho perdido) ou
  falha (D36), o nó **imediatamente abaixo** — o que recebia dela — apaga as
  entradas por essa Origem e escolhe a **melhor reserva** da sua tabela para
  esse fluxo (critérios D24–D26), enviando-lhe `ATIVAR`; se essa reserva não
  estiver ativa, propaga o pedido para cima (D32). Os nós mais abaixo não
  fazem nada (continuam ligados ao mesmo nó e não notam a troca). Se não houver
  reserva, a rota fica inativa (mantendo os Destinos) até um anúncio trazer um
  caminho novo, sendo então reativada.
- **Porquê:** As reservas já existem na tabela graças aos anúncios (D22, D30);
  a reparação é imediata, local e sem entidade central. Ninguém precisa de
  "nomear" um substituto.
- **Alternativas rejeitadas:**
  - Só esperar pelo próximo anúncio — mais lento (até mais 2 s) e desperdiça
    as reservas.
  - Reparação central — lenta e cria um ponto central de falha.

### D36 · Deteção da falha: mecanismos da Etapa 1 + ~1 s sem vídeo
- **Data:** 2026-11-17
- **Decisão:** Para além de `LEAVE`, fecho do TCP e heartbeats (até 6 s),
  qualquer nó com uma rota **ativa** vigia o fluxo: se não chegar nenhum
  pacote desse fluxo pela Origem durante **~1 s** (20 frames a 20 fps),
  considera a Origem falhada **para esse fluxo** e aplica a D35.
- **Porquê:** Reduz o vídeo parado de até 6 s para ~1 s quando um link cai, e
  apanha também vizinhos vivos que deixaram de reencaminhar (ex.: perderam a
  sua própria Origem).
- **Requisito para a Etapa 4:** o servidor tem de enviar continuamente (ex.:
  repetir o vídeo em ciclo); caso contrário, o fim do vídeo seria confundido
  com uma falha.
- **Alternativas rejeitadas:** só os mecanismos atuais — até 6 s de vídeo
  parado.

### D37 · Regresso do nó original: troca só se for >10% melhor durante 3 anúncios seguidos
- **Data:** 2026-11-17 · *(resposta à pergunta do professor de 2026-11-03)*
- **Decisão:** Quando um nó volta e os anúncios voltam a passar por ele, **não
  "reclama" nada**: é o nó de baixo que decide. Este só troca a sua Origem
  atual por outra se a nova rota for **mais de 10% melhor** (D25) em **3
  anúncios seguidos** (~6 s, D27). Aplica-se a qualquer troca por uma rota
  melhor, não só ao regresso de um nó.
- **Porquê:** Usa a melhor rota passado pouco tempo, mas um nó instável
  (que liga e desliga) não provoca trocas sucessivas (histerese).
- **Alternativas rejeitadas:**
  - Só a margem de 10% — trocaria no primeiro anúncio melhor; um nó instável
    provocaria uma troca de cada vez que volta.
  - Nunca voltar sozinho / só no fim do fluxo — um fluxo ao vivo pode nunca
    acabar; ficar-se-ia indefinidamente na rota pior.
- **Por decidir:** como se faz a troca em si (make-before-break ou não).

### D38 · Troca de Origem por make-before-break
- **Data:** 2026-11-17 · *(completa a resposta à pergunta do professor)*
- **Decisão:** Numa troca por uma rota melhor (D37), o nó: (1) envia `ATIVAR`
  à nova Origem, mantendo a antiga; (2) enquanto recebe pelos dois caminhos,
  reencaminha **cada frame uma só vez**, descartando os repetidos pelo nº de
  sequência do RTP (cada nó guarda, por fluxo, o último nº reencaminhado);
  (3) quando chega o primeiro frame pela nova Origem, envia `DESATIVAR` à
  antiga (que é podada como na D33). Numa falha (D35) não se aplica: a Origem
  antiga já não envia nada.
- **Porquê:** A troca não corta o vídeo — o cliente recebe todos os frames.
  Custo: um contador por fluxo em cada nó e uns instantes de tráfego
  duplicado no troço que muda.
- **Alternativas rejeitadas:** break-before-make — mais simples, mas perde os
  frames enviados enquanto a nova rota ainda não começou a transmitir.

### D39 · Suavização do atraso: média móvel exponencial com α = 0,25 *(substituída pela D55: mediana de 5)*
- **Data:** 2026-11-17
- **Decisão:** O atraso de cada link é atualizado a cada medição de RTT (uma
  por heartbeat, a cada 2 s) por
  `atraso = 0,75 × atraso_anterior + 0,25 × nova_medição` (atraso ≈ RTT/2).
- **Porquê:** Filtra o ruído das medições mas reflete uma mudança real em
  ~8 s; somado à estabilidade de 3 anúncios da D37 (~6 s), uma degradação real
  de um link leva a troca de rota em ~8–14 s. É a técnica usada pelo TCP para
  o RTT (SRTT).
- **Alternativas rejeitadas:**
  - α = 0,125 (valor do TCP) — pensado para medições por pacote; com uma
    medição a cada 2 s demoraria ~16 s a reagir.
  - α = 0,5 — reage em ~4 s, mas oscila mais e, com a margem de 10%, poderia
    trocar de rota por ruído.
  - Média das últimas 5 medições — comportamento semelhante (~10 s), com mais
    estado.

### D40 · Tabela de rotas: uma entrada por fluxo, com as candidatas por vizinho
- **Data:** 2026-11-17
- **Decisão:** Cada nó guarda, por fluxo (D23):
  `estado` (ativa/inativa), `origem` (vizinho de onde recebe), `destinos`
  (vizinhos a quem reenvia), `sou_cliente`, `ultimo_seq` (último frame
  reencaminhado, D38), `ultimo_pacote` (hora, D36) e `candidatas` — uma por
  vizinho que anunciou o fluxo, com `atraso`, `saltos`, `caminho`,
  `ultimo_anuncio` (D30) e `melhor_seguidos` (contador da D37). Por servidor,
  guarda o identificador do último anúncio visto e o custo já anunciado
  (D29).
- **Porquê:** Corresponde diretamente ao enunciado ("uma rota por fluxo:
  Fluxo, Custo, Origem, Destinos, Estado"), com as reservas agrupadas no
  fluxo a que pertencem; Destinos e Origem guardados uma só vez.
- **Alternativas rejeitadas:** tabela plana com uma linha por (fluxo, vizinho)
  — mais simples de imprimir, mas Destinos repetidos e menos fiel ao
  enunciado.

### D41 · Inspeção da tabela durante os testes: comandos no terminal do nó
- **Data:** 2026-11-17
- **Decisão:** No terminal onde corre o nó, `t` + Enter imprime a tabela de
  rotas atual e `v` + Enter imprime os vizinhos com o atraso medido de cada
  link. Mantêm-se os logs de cada mudança (ex.: "Origem do F passou de B para
  A").
- **Porquê:** Permite ver o estado completo no momento exato (testes no CORE,
  Etapa 3 e capturas para o relatório) sem encher o ecrã.
- **Alternativas rejeitadas:** impressão periódica (enche o ecrã); só logs
  (não mostra o estado completo).

### D42 · Dados de teste já na Etapa 2
- **Data:** 2026-11-17
- **Decisão:** Na Etapa 2 o servidor já envia, a 20 pacotes/s por fluxo ativo,
  pacotes de dados **numerados** com o formato da D23 (id do fluxo + cabeçalho
  RTP + conteúdo de teste), que os nós reencaminham pelas rotas (UDP 6001,
  D12). O cliente conta recebidos, perdidos e duplicados. Na Etapa 4 o
  conteúdo de teste é substituído pelos frames do vídeo.
- **Porquê:** Permite implementar e testar já a D36 (deteção por falta de
  vídeo) e a D38 (descarte de duplicados), e demonstrar no CORE as falhas e a
  troca sem corte. A Etapa 4 fica reduzida ao vídeo real (ler o ficheiro e
  mostrar a janela).
- **Alternativas rejeitadas:** só o plano de controlo agora — a D36, a D38 e o
  reencaminhamento ficariam todos para a Etapa 4, sem forma de testar as
  falhas na Etapa 2.

### D43 · Empate no atraso: diferença < 10% **ou** < 1 ms (complementa a D25) *(mínimo alterado para 2 ms pela D55)*
- **Data:** 2026-11-17
- **Decisão:** Dois atrasos empatam se a diferença for menor do que 10% do
  menor (D25) **ou** menor do que 1 ms.
- **Porquê:** Com links sem atraso configurado (testes locais ou CORE por
  omissão) o atraso medido é ~0,1 ms, quase só tempo de processamento; uma
  variação de 0,02 ms já excederia os 10% e as rotas mudariam por ruído. O
  mínimo absoluto faz com que, nesses casos, decidam os saltos; em links reais
  (vários ms) a regra dos 10% acordada com o professor mantém-se.
- **Alternativas rejeitadas:** só os 10% (obrigaria a configurar atrasos em
  todos os testes para evitar trocas por ruído).

### D44 · `ATIVAR_ERRO`: tentar as reservas antes de passar o erro (complementa a D34)
- **Data:** 2026-11-17
- **Decisão:** Quem recebe `ATIVAR_ERRO` da sua Origem apaga essa candidata
  para o fluxo e tenta a melhor reserva (como na D35). Só se não houver
  nenhuma é que passa o `ATIVAR_ERRO` aos seus Destinos (que os retiram e
  fazem o mesmo), até ao cliente.
- **Porquê:** Se existir outro caminho, o cliente recebe o vídeo em vez de um
  erro; mantém uma só regra para "a minha Origem não serve" (D35).
- **Alternativas rejeitadas:** passar o erro logo (D34 à letra) — o cliente
  receberia um erro mesmo havendo caminho alternativo.

### D45 · Vizinho que deixou de enviar vídeo: candidata suspensa ~10 s
- **Data:** 2026-11-17
- **Decisão:** Quando a D36 dispara (~1 s sem vídeo pela Origem), além de
  passar à reserva, o nó marca a candidata por essa Origem como **suspensa
  durante 10 s para esse fluxo**: continua a ser atualizada pelos anúncios,
  mas não pode ser escolhida (nem pela D35 nem pela D37) até a suspensão
  acabar.
- **Porquê:** Um vizinho pode estar vivo e a anunciar a melhor rota sem
  reencaminhar o vídeo (falha só no plano de dados: thread de UDP com erro,
  firewall no porto 6001, ou perda tão alta que o TCP ainda passa mas o UDP
  não). Sem suspensão, a D37 voltaria a ele após 3 anúncios e haveria um corte
  de ~1 s a cada ~7 s. Com suspensão, um problema temporário recupera em
  ~16 s e um persistente custa uma tentativa a cada ~17 s.
- **Alternativas rejeitadas:** sem suspensão (ciclo de cortes); só voltar a
  contar depois de a ligação ao vizinho cair e voltar (um problema temporário
  nunca seria recuperado).

### D46 · Pacotes de dados levam também o nome do vizinho que os enviou (complementa a D23)
- **Data:** 2026-11-17
- **Decisão:** O cabeçalho próprio dos pacotes de dados passa a ser:
  1 byte com o tamanho do id do fluxo + id do fluxo (D23) + 1 byte com o
  tamanho do nome do remetente + nome do remetente + pacote RTP. Cada nó, ao
  reencaminhar, escreve o seu próprio nome como remetente.
- **Porquê:** Na troca sem corte (D38), o nó tem de saber quando chega o
  primeiro pacote **pela nova Origem**; o IP de origem do UDP não serve, porque
  um nó com várias interfaces (ex.: um router) pode enviar por um IP diferente
  do configurado (mesmo problema da D09). Também permite à D36 contar só os
  pacotes vindos da Origem e ajuda nos logs/Wireshark. Custo: ~3 bytes.
- **Alternativas rejeitadas:**
  - Temporizador fixo (~0,5 s) — se a nova rota demorasse mais, haveria corte.
  - Confirmação `ATIVAR_OK` — mais uma mensagem, sem garantir que os pacotes
    já estão a chegar.

### D47 · Cascata na D36: sem reserva, o nó mantém a Origem
- **Data:** 2026-11-17
- **Problema (detetado nos testes locais):** quando um nó deixa de enviar
  dados, **todos** os nós abaixo dele ficam sem dados ao mesmo tempo e a D36
  disparava em todos ao mesmo tempo. Os clientes (sem reserva) suspendiam e
  desativavam a sua Origem, que ficava sem Destinos e podava a árvore inteira;
  num teste, um cliente perdeu ~24 s de vídeo (486 pacotes).
- **Decisão:** quando a D36 dispara num nó **sem nenhuma reserva**, o nó não
  faz nada: mantém a Origem, não suspende nem desativa (só regista no log).
  Só muda quem tem alternativa.
- **Porquê:** Só o nó imediatamente abaixo da falha deve reagir; os de baixo
  recebem o vídeo de volta assim que ele muda. Resolve o caso mais comum
  (clientes e nós com um só caminho) sem tornar a deteção mais lenta. No mesmo
  teste, a perda passou para 23 pacotes (~1,1 s, o tempo de deteção).
- **Alternativas rejeitadas:**
  - Tempo da D36 escalonado pela distância ao servidor — deteção mais lenta
    para nós longe do servidor.
  - Aviso `RECUPERAR` aos Destinos — mensagem nova e corrida com os
    temporizadores dos nós de baixo.
  - (O escalonamento pode juntar-se mais tarde se houver trocas
    desnecessárias em topologias com muitas reservas.)

### D48 · Cenário 2 no CORE (1 servidor) e variante com reservas nos clientes
- **Data:** 2026-11-24
- **Topologia underlay (CORE):** n1 (servidor, 10.0.3.20) e bootstrapper
  (10.0.4.20) no router n4; n4–n3; n3 ligado aos routers n7 e n8; **link
  n7–n8**; cliente n5 (10.0.2.20) no n7 e cliente n6 (10.0.5.20) no n8.
  Ficheiro do CORE: a guardar em `topologias/`.
- **Mapeamento overlay → underlay** (nós intermédios nos routers, como na D20;
  IP de cada router = interface virada para o servidor):

  | Nó overlay | Papel | Máquina | IP |
  |---|---|---|---|
  | O1 | Servidor | n1 | 10.0.3.20 |
  | O2 | Intermédio (centro) | router n3 | 10.0.0.2 |
  | O3 | Intermédio (cima) | router n7 | 10.0.7.1 |
  | O4 | Intermédio (baixo) | router n8 | 10.0.8.2 |
  | O5 | Cliente 1 | n5 | 10.0.2.20 |
  | O6 | Cliente 2 | n6 | 10.0.5.20 |

- **`cenario2.json` (igual à figura do enunciado):** O1–O2, O2–O3, O2–O4,
  **O3–O4**, O3–O5, O4–O6. O link n7–n8 dá um caminho alternativo real: se o
  link n3–n7 cair, O3 continua a receber via O4.
- **`cenario2-reservas.json` (variante proposta pelo Claude, aceite pelo
  grupo):** igual, mas cada cliente é vizinho de O3 **e** O4 (a ligação
  overlay O5–O4 passa fisicamente por n7–n8; nenhum cabo novo). Serve para
  demonstrar a falha de um **nó** com tráfego (pergunta do professor): com a
  figura original, cada cliente só tem um vizinho e não tem reserva se esse
  nó cair (D47).
- **2.º servidor:** o requisito "pelo menos 2 servidores com 2 fluxos" (pág. 3)
  não aparece nos cenários de teste do enunciado (todos com 1 servidor). O
  professor confirmou a 2026-11-28 que **é obrigatório na entrega final**;
  falta decidir em que cenário do CORE se demonstra.

### D49 · Limitação aceite: estimativa do atraso (RTT/2) com rotas IP assimétricas
- **Data:** 2026-11-24
- **Observação (teste no CORE, cenário 2):** com 100 ms de atraso no link
  n3–n7, o O3 passou corretamente a receber pelo O4 (51 ms contra 101 ms),
  mas o atraso estimado da ligação overlay O3–O4 subiu para ~50 ms, apesar de
  o cabo n7–n8 não ter atraso. No O4, a rota pelo O3 passou a 151 ms.
- **Causa:** os nós do overlay correm nos routers (D20) e o IP de cada um é o
  da interface virada para o servidor (D48): O3 = 10.0.7.1 (cabo n3–n7) e
  O4 = 10.0.8.2 (cabo n3–n8). O OSPF encaminha para **redes**, não para nós:
  para chegar à rede 10.0.8.0/24 o n7 tem dois caminhos com o mesmo custo
  (pelo n8 ou pelo n3), e o mesmo para o n8 até 10.0.7.0/24. Resultado: um
  dos sentidos entre O3 e O4 vai direto (n7↔n8, ~0 ms) e o outro passa pelo
  n3 e pelo link com 100 ms. O RTT medido (~100 ms) está certo, mas o atraso
  do link é calculado como RTT/2 (D24), que pressupõe ida e volta iguais —
  aqui dá 50 ms para um link que tem ~0 ms num sentido e ~100 ms no outro.
- **Decisão:** manter o código como está e **documentar a limitação no
  relatório**.
- **Consequência:** a estimativa pode fazer uma rota alternativa parecer pior
  (ou melhor) do que é, levando a uma rota não ótima; nunca causa perda do
  fluxo. Neste teste a escolha foi a correta.
- **Para o relatório:**
  - Ligação overlay ≠ ligação física: o caminho de uma ligação virtual é
    decidido pelo encaminhamento IP da underlay, e pode ser assimétrico.
  - O problema resulta de correr os nós do overlay em routers com várias
    interfaces (simplificação permitida pelos docentes, D20). Com nós em PCs
    de uma só interface (como o enunciado aconselha) a rede de cada nó só tem
    uma saída e as rotas tendem a ser simétricas.
  - Alternativas consideradas e não adotadas: nós intermédios em PCs (mais
    trabalho no CORE); medir o atraso num só sentido com timestamps (reabriria
    a D24 — exigiria relógios sincronizados numa rede real).
  - Verificação possível no CORE: `ip route get 10.0.8.2` no n7 e
    `ip route get 10.0.7.1` no n8 (o "via" indica por que router sai).
  - Capturas: tabelas do O3 e do O4 do teste de 2026-11-24.
- **Nota posterior (2026-12-08, depois da D67):** o Nagle (D67) **não**
  explica esta observação: produz picos de RTT/2 até ~15–20 ms, intermitentes
  e sem relação com o link que tem atraso; aqui o valor foi ~50 ms = metade
  exata dos 100 ms configurados, e apareceu com o atraso. No teste 2.3 de
  2026-12-08 (mesmo atraso de 100 ms no link n3–n7) o link O3–O4 **não** foi
  afetado (rota "via O4" no O3 com 0,32 ms): como os dois caminhos têm o
  mesmo custo OSPF, o sentido escolhido depende da escolha entre caminhos
  iguais (ECMP) feita pelo router, que pode mudar de execução para execução
  (ex.: com as portas TCP da ligação). A limitação continua possível; desta
  vez não aconteceu. Para confirmar numa execução: `ip route get` /
  `traceroute` nos dois sentidos durante o atraso.

### D50 · 2.º servidor em todos os cenários e cenário 3 a partir da figura 1
- **Data:** 2026-12-06
- **Contexto:** o professor confirmou (2026-11-28) que a entrega final tem de
  ter 2 servidores com 2 fluxos cada. Os cenários do enunciado só têm 1.
- **Decisão:**
  - **Cenário 1:** S2 num PC novo (n7-S2, 10.0.5.20) ligado ao router n4,
    vizinho de O2 no overlay (simétrico ao S1). Nó overlay O5.
  - **Cenário 2:** S2 num PC novo (n9-S2, 10.0.9.20) ligado ao router n8,
    vizinho de O4. Nó overlay O7. Do lado oposto ao S1: as árvores dos dois
    servidores seguem em sentidos diferentes (o S2 chega ao C1 pelo link
    n7–n8).
  - **Cenário 3:** underlay e overlay da figura 1 do enunciado (O1–O11, com os
    nós intermédios nos routers n10, n9, n2, n1 e n7, como na figura e na D20);
    S2 no PC n20 (O12), ligado ao overlay pelo O6 (n1), do lado oposto ao S1
    (n16); bootstrapper no PC n24.
  - S1 disponibiliza `movie.Mjpeg` e `outro.Mjpeg`; S2 `clip.Mjpeg` e
    `video2.Mjpeg`.
  - IP de cada nó overlay num router: interface no 1.º salto do caminho mais
    curto até ao S1 (critério das D20/D48; empate → vizinho de nome menor).
- **Ficheiros:** `topologias/cenario{1,2,3}.xml` (CORE, gerados a partir do
  formato do `cenario1.xml` do grupo) e `.json` (bootstrapper). Comandos e
  testes em [CENARIOS.md](CENARIOS.md).
- **Alternativas rejeitadas:** S2 ao lado do S1 (n4 no cenário 2; n25 no
  cenário 3) — partilhariam quase os mesmos caminhos; S2 no n21 (cenário 3);
  nós intermédios do cenário 3 em PCs (mais realista e evitaria a D49, mas
  afasta-se da figura).

## Etapa 3 — Teste dos percursos no overlay

### D51 · PING de teste de percurso: plano de dados, a pedido, caminho + tempo por salto
- **Data:** 2026-12-06
- **Decisão:**
  - **Transporte:** o PING é um pacote de dados (UDP, formato D23/D46) com
    **tipo RTP 96** e conteúdo JSON `{"id", "n", "fluxo", "caminho"}`. Segue
    exatamente as mesmas regras do vídeo: só é aceite da Origem (ou da nova
    Origem numa troca), e cada nó envia uma cópia a cada Destino do fluxo.
  - **Quando:** a pedido, com o comando `p [fluxo]` no terminal do servidor
    (sem argumento: todos os fluxos ativos desse servidor).
  - **Registo:** cada nó acrescenta ao `caminho` o seu nome e a hora de
    passagem, e escreve uma linha no log (de quem veio, caminho até ali,
    tempo desde o servidor, para quem segue). O cliente mostra o caminho
    completo com o atraso de cada salto e o acumulado; o último PING aparece
    também no comando `e` (não no resumo periódico de 5 s — corrigido a
    2026-12-06, porque repetia o mesmo PING e parecia que chegavam vários).
- **Porquê:** testa o percurso **real** do vídeo (o mesmo código de
  reencaminhamento, remetente e Destinos), não só a tabela; a pedido dá um
  resultado por teste, sem encher os logs; os tempos por salto permitem
  comparar o atraso observado com a métrica das tabelas no relatório.
- **Nota sobre os tempos:** usam a hora de cada nó; no CORE todos os nós
  partilham o relógio da VM, por isso são fiáveis **para teste**. A métrica
  das rotas continua a não depender de relógios sincronizados (D24).
- **Pormenores:** o id do PING inclui a hora de arranque do servidor (um
  servidor reiniciado volta a contar do 1 sem que os nós tomem os PINGs por
  repetidos); cada nó guarda os últimos 64 ids por fluxo para descartar
  cópias repetidas (ex.: durante uma troca sem corte); o PING não conta para
  os nºs de sequência do vídeo, mas conta como "dados recebidos da Origem"
  para a D36.
- **Alternativas rejeitadas:** PING pelo controlo (TCP) — não se perderia,
  mas não testaria o reencaminhamento UDP; periódico — encheria os logs; só
  o caminho (sem tempos) — pouco útil para o relatório; resposta PONG ao
  servidor — mais uma mensagem e um caminho de volta a definir.

### D52 · Script para arrancar todos os nós de um cenário (`src/arrancar.py`)
- **Data:** 2026-12-06
- **Decisão:** na VM, com a emulação a correr, `sudo -E python3 arrancar.py
  <1|2|2r|3>` abre **uma janela de terminal por nó** com o programa certo já
  a correr, pela ordem bootstrapper → servidores → intermédios → clientes.
  Usa o `vcmd` do CORE (`vcmd -c /tmp/pycore.<sessão>/<nó> -- <comando>`).
  Os clientes arrancam sem `--ver` (escolhe-se o fluxo com `ver`).
- **Porquê:** o cenário 3 tem 13 programas para arrancar; o script evita
  fazê-lo um a um e mantém os comandos interativos (`t`, `v`, `ver`, `p`, …)
  em cada janela.
- **Alternativas rejeitadas:** arranque em segundo plano com logs em
  ficheiros (perde os comandos interativos); arranque manual.

### D53 · Registo inicial com novas tentativas (até 30 s)
- **Data:** 2026-12-06
- **Problema:** no primeiro teste do `arrancar.py` no cenário 3, os servidores
  (os primeiros a arrancar depois do bootstrapper) falharam com `Network is
  unreachable`: logo após o ▶ o CORE ainda está a configurar as rotas (rotas
  por omissão dos PCs, convergência do OSPF).
- **Decisão:** se o registo inicial no bootstrapper falhar por um erro de rede,
  o nó tenta de novo a cada 2 s, durante até 30 s, antes de desistir. Uma
  recusa do bootstrapper (`REGISTER_ERR`, ex.: nome inexistente) não é
  repetida.
- **Porquê:** funciona tanto com o script como no arranque manual, sem
  depender de quanto tempo a rede demora a ficar pronta.
- **Alternativas rejeitadas:** o script esperar pela rede (só resolvia no
  arranque pelo script); esperar ~30 s à mão depois do ▶.
- **Captura:** [`d53-servidor-network-unreachable.png`](capturas/cenario3/d53-servidor-network-unreachable.png)
  (S1 a falhar no arranque, antes da D53).

### D54 · Nomes das máquinas no CORE = nomes no overlay
- **Data:** 2026-12-06 · *(sugestão do professor, para simplificar)*
- **Decisão:** cada máquina que faz parte do overlay tem no CORE o nome do seu
  nó no overlay, e os nós do overlay passam a ter nomes por papel: servidores
  **S1, S2**; clientes **C1…C5**; intermédios **O2, O3, O5, O6, O7**
  (numeração da figura 1). As máquinas fora do overlay (routers e switches
  sem programa, PCs livres, bootstrapper) mantêm o nome `nX`. Os fluxos
  passam a chamar-se `S1/movie.Mjpeg`, etc.
- **Correspondência com a figura 1 (cenário 3):** S1 = O1 (n16), C1 = O4
  (n23), C2 = O8 (n22), C3 = O9 (n19), C4 = O10 (n18), C5 = O11 (n17),
  S2 = O12 (n20); O2 = n10, O3 = n9, O5 = n2, O6 = n1, O7 = n7.
- **Porquê:** a mesma designação no CORE, nos comandos, nos logs e no
  relatório; distingue-se logo o que é overlay do que é só underlay.
- **Alternativas rejeitadas:** todos com o nome O da figura (O1…O12) — menos
  legível (não se vê o papel de cada nó).
- **Nota:** substitui os nomes usados nas D19, D20, D48 e D50 (ex.: no
  cenário 2, O1→S1, O5→C1, O6→C2, O7→S2).

### D55 · Filtro de picos no atraso (mediana de 5) e mínimo de empate de 2 ms (altera D39 e D43)
- **Data:** 2026-12-06
- **Problema (teste no CORE, cenário 3, links sem atraso configurado):** o O5
  trocou de Origem 6 vezes em ~3 min entre O3, O6 e O7 (ex.: "O6 1,9 ms
  contra O3 11,3 ms", e minutos depois o contrário). Os atrasos medidos
  (1–11 ms) eram quase só ruído — tempo de resposta dos programas Python, com
  13 processos e as janelas de log na mesma VM — e variavam vários ms entre
  medições. Os clientes não perderam pacotes (troca sem corte, D38), mas havia
  `ATIVAR`/`DESATIVAR` desnecessários.
- **Decisão:**
  - O atraso de cada link passa a ser a **mediana das últimas 5 medições** de
    RTT/2 (janela de ~10 s, com um heartbeat a cada 2 s), em vez da média
    móvel exponencial da D39. Um pico isolado não altera o valor.
  - O mínimo absoluto de empate passa de **1 ms para 2 ms** (D43). Os **10%**
    (D25, sugeridos pelo professor) mantêm-se.
- **Porquê:** a mediana elimina os picos de medição (que a média exponencial
  propagava durante várias medições) e o mínimo de 2 ms cobre a variação
  normal do tempo de processamento; mudanças reais de atraso (links com
  atraso configurado, congestão persistente) continuam a ser detetadas, em
  ~3 medições (metade da janela).
- **Verificação:** teste unitário — medições de RTT 2; 2,2; **40**; 2,1; 1,9
  → atraso do link mantém-se ~1,05 ms (o pico de 40 ms é ignorado).
- **Alternativas rejeitadas:** só subir o mínimo para 5 ms (picos de 10 ms
  continuariam a causar trocas); exigir 5 anúncios seguidos na D37 (mudanças
  reais demorariam ~10 s); deixar como está (só documentar).
- **Confirmado no CORE (2026-12-06, teste 3.2b):** com o cenário 3 a correr
  ~8 min sem mexer (15:46–15:54), o O5 e o O6 **não trocaram de Origem
  nenhuma vez** (antes da D55: 6 trocas em ~3 min no O5). Os 5 clientes
  continuaram com 0 perdidos.
- **Capturas:** antes — [`d55-antes-O5-trocas-de-origem.png`](capturas/cenario3/d55-antes-O5-trocas-de-origem.png);
  depois — [`3.2b-logs-O5-O6-sem-trocas.png`](capturas/cenario3/3.2b-logs-O5-O6-sem-trocas.png).
- **Mantido (2026-12-08):** o grupo decidiu manter o mínimo de 2 ms (e não
  voltar a 1 ms) depois da D67 — foi o valor usado em todos os testes finais.
- **Nota posterior (2026-12-08, D67):** a causa principal do "ruído" que
  motivou a D55 era, muito provavelmente, o algoritmo de Nagle no TCP de
  controlo (heartbeats retidos até ~40 ms), e não só o tempo de
  processamento — descoberto no cenário 2 com vídeo e corrigido pela D67
  (`TCP_NODELAY`). A D55 continua válida e útil: a mediana filtra os picos
  que restam (VM/processos ocupados) e os resultados dos testes com ela
  mantêm-se; mas a explicação do problema original deve citar a D67.

### D56 · Expiração de rotas de reserva só aparece no log em modo detalhado
- **Data:** 2026-12-06
- **Problema (teste 3.2b, cenário 3):** o log do O5 repetia
  `S2/clip.Mjpeg: rota por O3 expirou` dezenas de vezes. Era uma candidata de
  reserva para fluxos que ninguém estava a ver: o O3 recebe o anúncio do S2
  pelo O2 e pelo O5 e só o reenvia ao O5 quando a 1.ª cópia vem pelo O2 (D29),
  por isso a candidata aparece e expira. Inofensivo, mas enchia o log e
  escondia os eventos importantes.
- **Decisão:** a mensagem de expiração só aparece no ecrã quando a rota que
  expirou é a **Origem de um fluxo ativo**. As restantes expirações passam a
  nível DEBUG (só visíveis com o modo detalhado). Só muda o log: o
  comportamento (D30 — remover a candidata, tratar a falha da Origem) é igual.
- **Continuam a aparecer:** expiração da Origem de um fluxo ativo e a falha
  que se segue; `fluxo X deixou de estar disponível` (nenhuma rota para o
  fluxo); vizinho perdido (heartbeats); trocas de Origem; `ATIVAR_ERRO`.
- **Alternativas rejeitadas:** deixar como está (log cheio); nunca mostrar
  expirações (perdia-se informação útil nos testes de falha).

### D57 · Quem deixa de usar um vizinho como Origem avisa-o sempre (`DESATIVAR`) (complementa D30, D35, D45)
- **Data:** 2026-12-06
- **Problema (teste 3.4, cenário 3, 50 ms no link O2–O3):** o O3 ficou preso
  na Origem O2 (50,7 ms) apesar de ter uma rota pelo O5 com 1,6 ms. Sequência:
  1. com o atraso, a 1.ª cópia de cada anúncio do S1 chega ao O3 pelo O5
     (`S1>O2>O7>O5`); o O3 não a pode reenviar ao O5 (está no caminho) e a
     cópia lenta pelo O2 chega depois e é pior, por isso não é reenviada
     (D29) → o O5 deixa de receber anúncios "via O3" (correto);
  2. a rota do O5 "via O3" expira (D30) e o O5 passa à reserva O7 (D35) —
     mas, nesse caminho do código, **não avisava a Origem antiga**: só o
     fazia numa troca normal (D38) ou por falta de dados (D45), porque a
     expiração tinha sido pensada para "o vizinho morreu / o servidor saiu";
  3. o O3 continuava com o O5 nos Destinos: enviava-lhe cópias inúteis e,
     pela regra contra ciclos (nunca receber de quem se alimenta), não podia
     escolher o O5 como Origem.
- **Decisão:** sempre que um nó deixa de usar um vizinho como Origem, **por
  qualquer motivo** (rota expirou, falta de dados, `ATIVAR_ERRO`, troca),
  envia-lhe `DESATIVAR`, se ele ainda for vizinho. Quem recebe `DESATIVAR`
  tira o remetente dos Destinos (e poda, D33, se ficar sem Destinos).
- **Porquê:** a lista de Destinos só muda por mensagens (`ATIVAR` /
  `DESATIVAR`); um nó não vê a tabela dos vizinhos. Regra simples e
  coerente: "quem deixa de receber, avisa". Se o vizinho já não existe
  (perdido por heartbeats/TCP) não se envia nada.
- **Verificação:** teste unitário — Origem O3 expira com O3 ainda vizinho →
  `DESATIVAR` ao O3 + `ATIVAR` à reserva O7; com O3 já perdido → só
  `ATIVAR` ao O7. **Confirmado no CORE** (teste 3.4 repetido, 2026-12-06):
  o O3 trocou para o O5, o O5 passou a ter o O3 nos Destinos e o PING do C1
  passou a `S1>O2>O7>O5>O3>C1`.
- **Alternativas rejeitadas:** rede de segurança no plano de dados (quem
  recebe dados de quem não é a sua Origem responde `DESATIVAR`, máx. 1/s) —
  mais código e só apanha o problema depois de acontecer; as duas juntas.

### D58 · Fail-safe: nó isolado pede um vizinho de substituição ao bootstrapper
- **Data:** 2026-12-06
- **Contexto:** no teste 3.6, a queda do O6 deixou o S2 (e o C3) sem nenhum
  vizinho no overlay, embora a rede IP continuasse a funcionar (só morreu o
  programa; o router n1 continuou a encaminhar). Segundo um colega, um
  professor referiu que "fail-safes" deste tipo valorizam o trabalho.
- **Decisão:**
  - **Mecanismo:** um nó que fica isolado pede ao bootstrapper um vizinho de
    substituição e liga-se a ele (`HELLO`) — "link de emergência".
  - **Quando:** só quando fica com **0 vizinhos**; repete a cada ~5 s
    enquanto continuar isolado.
  - **Quem o bootstrapper sugere:** os **vizinhos dos vizinhos** configurados
    do nó, que estejam vivos e não sejam clientes (para o S2: O5 ou O7, os
    vizinhos do O6); se não houver, qualquer intermédio vivo.
  - **Fim do link de emergência:** quando o vizinho original volta, as rotas
    por ele reaparecem e as trocas normais (D37/D38) mudam os fluxos se for
    melhor; o link de emergência **fecha quando já nenhum fluxo o usa** (sem
    cortes).
- **Porquê:** o overlay recompõe-se sozinho quando ainda há caminho IP;
  aproveita o que já existe (o bootstrapper conhece a topologia e quem está
  vivo; os nós aceitam `HELLO` de qualquer nó; o refresh, D21, religa os
  vizinhos originais quando voltam). Escolher os vizinhos do vizinho perdido
  mantém o desvio perto do caminho original; fechar só sem fluxos é coerente
  com a troca sem corte (D38).
- **Limite:** não resolve isolamento físico (router ou link IP em baixo) —
  aí não há caminho nenhum.
- **Alternativas rejeitadas:** não fazer nada (só documentar); só dar mais
  vizinhos na configuração (não é um mecanismo); substituto sem bootstrapper
  (cada nó aprender os vizinhos dos vizinhos — mais complexo); pedir quando
  fica com < 2 vizinhos (os clientes têm 1 vizinho por desenho e a topologia
  deixava de ser a configurada); sugerir qualquer nó vivo ou o mais próximo
  por medição; fechar o link logo (possível corte) ou nunca o fechar.
- **D58a · Arranque:** quem perde o último vizinho pede logo; no arranque,
  só pede se continuar isolado ao fim de **15 s** (dá tempo a que os
  vizinhos configurados arranquem e sejam ligados pelo refresh). Rejeitado:
  nunca pedir no arranque (um nó que arranca com o vizinho em baixo ficaria
  isolado para sempre); pedir sempre logo (links de emergência inúteis em
  cada arranque).
- **D58b · Quem é cliente:** cada nó diz o seu papel no `REGISTER` (campo
  `papel`: `servidor`/`intermedio`/`cliente`). Rejeitado: campo no JSON
  (mudar 6 ficheiros e o gerador); pelo nome (frágil).
- **Implementação:** mensagens `SUBSTITUTO` / `SUBSTITUTO_OK` (nó ↔
  bootstrapper); `HELLO` com `emergencia: true`; thread `failsafe` no nó
  (verifica a cada 0,5 s). Detalhes (validados pelo grupo em 2026-12-08): as sugestões vêm por ordem
  (intermédios antes de servidores, depois por nome) e o nó liga-se à 1.ª
  que responder; só o nó que abriu o link de emergência o fecha.
- **Verificação (local, 127.0.0.x, topologia S2–O6–{O5,O7}, C4–O5):**
  - *Perda:* O6 sai (`LEAVE`) → no mesmo segundo o S2 pede substituto, o
    bootstrapper sugere `[O5, O7]` (vizinhos dos vizinhos) e o S2 liga-se
    ao O5; ~1 s depois o `S2/clip` volta a ser conhecido no O5 e no C4.
    Quando o O6 volta e nenhum fluxo usa o link, o S2 fecha-o.
  - *Arranque:* S2 arranca com o O6 em baixo → pede substituto ao fim de
    exatamente 15 s → link com o O5; o C4 vê o `S2/clip` por ele. O O6
    volta: o link **mantém-se** enquanto o fluxo o usa (no O5, via S2 com 1
    salto é melhor do que via O6 com 2); depois de `parar` no C4, a poda
    deixa o link sem fluxos e o S2 fecha-o.
  - *Nota:* na perda, o C4 recebeu `ATIVAR_ERRO` (sem rota) ~1 s **antes**
    de o fluxo voltar pelo link de emergência e, como hoje o cliente
    desiste do fluxo, foi preciso fazer `ver` outra vez → reforça a questão
    em aberto "cliente retoma sozinho".
  - **Confirmado no CORE** (cenário 3, testes 3.7 e 3.7b, 2026-12-06): S2 e
    C3 criaram links de emergência com o O5 no mesmo segundo da queda do O6;
    o link do S2 manteve-se enquanto o C4 via o `S2/clip` e fechou depois do
    `parar`.

### D59 · O cliente retoma sozinho um fluxo depois de uma falha (complementa D34, D58)
- **Data:** 2026-12-06
- **Problema (testes 3.5 e 3.7):** quando um fluxo que o cliente está a ver
  falha (`ATIVAR_ERRO` ou "deixou de ser anunciado"), o cliente desistia e
  era preciso fazer `ver` outra vez, mesmo que a rede se reparasse ~1 s
  depois (D58). No 3.7 o C4 recuperou sozinho (o seu vizinho O5 reparou a
  rota por cima, D44/D47) mas o C3 não (ficou isolado e desistiu antes de
  o link de emergência existir).
- **Decisão:**
  - **Duração:** o cliente fica "à espera" do fluxo **até fazerem
    `parar`** (sem limite de tempo); de 1 em 1 s verifica se o fluxo voltou
    à lista (`l`) e, se voltou, pede-o de novo; se falhar, continua à
    espera.
  - **Erros:** **todos** (no protocolo todos significam "agora não há
    caminho" e são temporários).
  - **Ecrã:** linha `<fluxo>: à espera de que volte (há N s; …)` no resumo
    de 5 s e no `e`, e aviso `<fluxo> retomado automaticamente após N s
    (D59)`.
- **Porquê:** é o comportamento esperado de um serviço de streaming; fecha a
  "história" do fail-safe (a rede repara-se e os clientes continuam a ver
  sem fazer nada); custo baixo (só o `cliente.py`, sem mudar o protocolo);
  tentar não custa nada (verificação local, só envia `ATIVAR` quando o
  fluxo é anunciado).
- **Implementação (validada pelo grupo em 2026-12-08):** as estatísticas continuam depois da retoma
  (se a rota foi apagada e criada de novo, somam-se as anteriores) e os
  pacotes que faltaram durante a falha contam como **perdidos** (salto no
  nº de sequência entre o último pacote antes da falha e o 1.º depois).
- **Verificação (local, 127.0.0.x, S1–O5–{O6,O7}, C3 só ligado ao O6):** O6
  sai → C3 `indisponível de momento` → `à espera de que volte` → link de
  emergência com o O5 (D58) → `retomado automaticamente após 1 s` →
  continua a contar (119 recebidos antes da falha, depois 178, 256…) com
  **23 perdidos** (~1,2 s de falha a 20 pacotes/s). **Confirmado no CORE**
  (teste 3.7c, 2026-12-06): C3 retomou após 2 s (50 perdidos) e C4 após 3 s
  (60 perdidos), sem nenhum comando.
- **Alternativas rejeitadas:** desistir ao fim de 60 s (limite arbitrário);
  só retomar com alguns erros (os outros também são temporários); não
  mostrar nada enquanto espera.

## Etapa 4 — Streaming de vídeo

Factos de partida: o `movie.Mjpeg` do ProgEx tem 500 imagens JPEG
independentes, de 5 a 14 KB (média 8,5 KB); a 20 imagens/s dura 25 s e cada
fluxo ocupa ~1,4 Mbit/s. O servidor do ProgEx envia uma imagem inteira por
pacote RTP (PT 26, nº de sequência = nº da imagem) a cada 50 ms; o cliente
(`ClienteGUI`) mostra cada imagem que chega numa janela Tkinter.

**Base: Estratégia 1 do enunciado** (código do livro, ajustado pelos docentes
— ProgEx), adaptado ao overlay:

| Do ProgEx | Na nossa solução |
|---|---|
| `VideoStream.nextFrame()`: lê `[5 dígitos com o tamanho][JPEG]` | mesmo formato (`ler_mjpeg` no `servidor.py`, `gerar_videos.py`); as imagens ficam em memória e o vídeo repete (D60) |
| `Servidor.sendRtp()`: uma imagem a cada 50 ms, um pacote RTP por imagem | igual (D61), mas só nos fluxos com Destinos e pelo overlay |
| `RtpPacket.encode()`: RTP v2, PT 26 (MJPEG), nº de sequência = nº da imagem | mesmo cabeçalho (`protocolo.rtp_codificar`, escrito por nós porque o ProgEx não é versionado, D04), dentro do nosso pacote de dados com o id do fluxo e o remetente (D23, D46) |
| Envio direto do servidor para um cliente (`127.0.0.1:25000`) | o pacote percorre a árvore do overlay (UDP 6001), replicado onde os caminhos se separam |
| RTSP (SETUP/PLAY/TEARDOWN) no `Client.py` | não usado: o `ATIVAR`/`DESATIVAR` do nosso protocolo faz esse papel (D31, D33) |
| `ClienteGUI`: janela Tkinter, `ImageTk.PhotoImage`, descarta pacotes atrasados, escreve cada imagem num ficheiro `cache-*.jpg` | janela Tkinter com `ImageTk` (D63), imagens descodificadas em memória (sem ficheiro de cache), buffer de 5 imagens a ritmo fixo (D62); os atrasados já são descartados nos nós (D38) |

### D60 · Fim do vídeo: repete em ciclo, com o nº de sequência sempre a subir
- **Data:** 2026-12-06
- **Decisão:** quando chega à última imagem, o servidor volta à 1.ª e
  continua; o nº de sequência RTP não volta a 0 (continua a subir, módulo
  2^16).
- **Porquê:** cumpre o requisito da D36 (o servidor nunca para de enviar,
  senão o fim do vídeo pareceria uma falha); como o nº não recomeça, o
  recomeço do vídeo não é confundido com pacotes repetidos (D38).
- **Consequência:** cada fluxo funciona como um canal "em direto": o vídeo
  avança mesmo sem ninguém a ver, e quem começa a ver apanha-o a meio — é o
  único modo coerente com a árvore partilhada (vários clientes recebem o
  mesmo pacote).
- **Sem pausa / avançar / recuar:** o enunciado não os pede (objetivo:
  entrega "com requisitos de tempo real" a N clientes; Etapa 4: "reproduzir
  o vídeo numa janela"), e no `ClienteGUI` do ProgEx os botões *Setup* e
  *Pause* estão por implementar. Num canal partilhado, um cliente não pode
  pausar ou recuar o envio sem afetar os outros; teria de ser feito só no
  cliente (ex.: guardar as imagens recebidas enquanto está em pausa) →
  trabalho futuro.
- **Alternativas rejeitadas:** terminar no fim (os nós achariam que houve uma
  falha e o fluxo desaparecia ao fim de 25 s).

### D61 · Uma imagem por pacote UDP; a fragmentação fica para o IP
- **Data:** 2026-12-06
- **Decisão:** cada imagem vai inteira num pacote RTP/UDP (como no ProgEx); o
  IP divide-o em ~6–10 fragmentos (MTU 1500) e junta-os no destino.
- **Porquê:** simples e não mexe no nº de sequência por pacote nem na lógica
  de duplicados e troca sem corte (D23, D38).
- **Limitação (para o relatório):** com perdas num link, perder 1 fragmento
  faz perder a imagem inteira (probabilidade de perder uma imagem ≈ 1 − (1 −
  p)^n, com n fragmentos). Trabalho futuro: fragmentar na aplicação (vários
  pacotes RTP por imagem, como no RFC 2435).
- **Alternativas rejeitadas:** fragmentar na aplicação (mais robusto, mas
  bastante mais código: nº por fragmento, remontagem, imagens incompletas).

### D62 · Buffer de reprodução no cliente: ~5 imagens, mostradas a 20/s (concretiza a D03)
- **Data:** 2026-12-06
- **Decisão:** o cliente guarda as imagens recebidas por ordem de nº de
  sequência e só começa a mostrar quando tem **5** (250 ms); depois mostra
  uma a cada 50 ms. Se o buffer esvaziar (ex.: durante uma falha), pára e
  volta a encher ("interrupção"). Imagens mais antigas do que a última
  mostrada são descartadas. Sem retransmissões.
- **Porquê:** vídeo a ritmo constante mesmo quando os pacotes chegam
  irregulares; cumpre a intenção da D03.
- **Custo:** +250 ms de atraso no arranque e depois de cada interrupção.
- **Alternativas rejeitadas:** sem buffer (mostrar cada imagem ao chegar —
  vídeo aos solavancos com variação de atraso).

### D63 · Uma janela por fluxo no cliente
- **Data:** 2026-12-06
- **Decisão:** `ver <fluxo>` abre uma janela com o vídeo; `parar <fluxo>`
  fecha-a, e fechar a janela equivale a `parar`. Título `<cliente> —
  <fluxo>` e uma linha de estado (recebidos, perdidos, buffer, mostradas,
  interrupções). Durante uma falha a janela fica aberta, com a última imagem
  e "à espera de que volte" (D59).
- **Porquê:** um cliente com dois fluxos (ex.: o C4 no teste 3.3) mostra os
  dois; o mapeamento comando ↔ janela é direto.
- **Alternativas rejeitadas:** uma só janela com o fluxo escolhido.

### D64 · Quatro vídeos: o `movie.Mjpeg` e três variantes geradas com o nome na imagem
- **Data:** 2026-12-06
- **Decisão:** um script gera `outro`, `clip` e `video2` a partir do
  `movie.Mjpeg`, com uma etiqueta colorida em cada imagem (nome do vídeo);
  o `movie` fica igual ao original.
- **Porquê:** cada servidor tem de ter 2 fluxos (requisito confirmado pelo
  professor) e só há um vídeo de teste; na demonstração vê-se logo que
  fluxo mostra cada janela.
- **Alternativas rejeitadas:** copiar o movie 4 vezes (indistinguíveis); 1
  vídeo por servidor (não cumpre o requisito).

### D65 · O servidor envia sempre vídeo (acabam os dados de teste da D42)
- **Data:** 2026-12-06
- **Decisão:** o conteúdo de teste (1000 B) é substituído pelas imagens do
  vídeo; se um ficheiro de vídeo não existir, o servidor não arranca.
- **Porquê:** um só modo, menos código; os testes finais são todos com
  vídeo real.
- **Alternativas rejeitadas:** manter uma opção `--teste`.

### Implementação e testes da Etapa 4 (validados pelo grupo em 2026-12-08)
- `src/gerar_videos.py` (D64): lê o `movie.Mjpeg` do ProgEx e escreve em
  `videos/` o `movie` (cópia) e `outro` (azul), `clip` (verde) e `video2`
  (laranja) com o nome numa etiqueta (JPEG qualidade 75; 5–17 KB por imagem).
- `servidor.py`: carrega os vídeos para memória ao arrancar (procura-os em
  `../videos/` se o caminho não existir); a cada 50 ms avança uma imagem em
  todos os vídeos e envia-a nos fluxos ativos (D60, D61).
- `ecra.py` (novo): `Reprodutor` = buffer da D62 (por ordem de nº de
  sequência; alvo de 5 imagens = nível normal, máximo de 60 imagens = limite
  de segurança, só atingido se o ecrã parar ≥ 3 s; conta mostradas,
  interrupções e descartadas);
  `Ecra` = janelas Tkinter da D63. O Tkinter tem de correr na thread
  principal, por isso o `ott.correr` passa a chamar `no.ciclo_principal()`
  (no cliente é o ciclo das janelas) e o Ctrl+C passa a só pedir a saída.
  Sem DISPLAY ou sem Tkinter/Pillow o cliente corre **sem janelas** (o buffer
  e as estatísticas funcionam na mesma) e avisa no log.
- `cliente.py`: `ver` abre a janela, `parar` (ou fechar a janela) fecha-a;
  na retoma (D59) o buffer recomeça; o `e` e o resumo mostram mostradas,
  interrupções e nível do buffer.
- **Teste local sem ecrã** (S1–O2–{C1,C2}): `S1/movie` no C1 e `S1/outro` no
  C2, 0 perdidos, ~20 imagens mostradas por segundo, 0 interrupções, buffer
  entre 4 e 5; `parar` e Ctrl+C terminam limpos.
- **Teste local com ecrã virtual** (Xvfb): duas janelas no C1 (`movie` e
  `outro`, este com a etiqueta azul), linha de estado a atualizar; `parar
  S1/movie.Mjpeg` fecha só essa janela.
- **A testar no CORE** (janelas nos nós, vídeo pelos 3 cenários).

### D66 · Buffer com imagens a mais: mostra ~10% mais depressa até voltar ao alvo (complementa a D62)
- **Data:** 2026-12-06
- **Problema (teste 4.2, cenário 1):** o buffer do C1 ficou estável em
  9–10 imagens (alvo: 5). O ecrã atrasou-se algures (provavelmente quando o
  C2 abriu as janelas e a VM ficou ocupada) e, como o buffer mostrava
  exatamente 20 imagens/s — o mesmo ritmo a que chegam —, o excesso nunca
  era recuperado: ~250 ms de atraso a mais para sempre, a crescer a cada
  "engasgo" (até ao limite de 60 imagens = 3 s).
- **Decisão:** quando, depois de mostrar uma imagem, ficam no buffer 5 ou
  mais (o normal são 4), a seguinte é mostrada ao fim de **45 ms** em vez de
  50 ms (vídeo a 1,1x), até voltar ao alvo. Nenhuma imagem é saltada.
- **Porquê:** recupera o atraso sem saltos visíveis (o vídeo não tem som,
  por isso 10% mais rápido durante uns segundos quase não se nota); é a
  técnica habitual dos leitores de vídeo.
- **Implementação:** cada `Reprodutor` decide quando mostra a próxima
  imagem; o ecrã verifica de 10 em 10 ms (antes: tique fixo de 50 ms).
- **Verificação:** teste unitário — chegam 20 imagens/s e o ecrã congela
  0,5 s → o buffer sobe para 14 e volta a 5 em ~4,5 s (2 imagens/s
  recuperadas), sem interrupções.
- **Confirmado no CORE** (teste 4.2b): com 3 fluxos em 2 clientes o buffer
  ficou sempre em 4/5 (alvo), sem interrupções.
- **Relação com a teoria (para o relatório):** a regra "depois de a
  reprodução começar, respeitar o ritmo original" (o buffer absorve o
  jitter) é respeitada em regime normal (uma imagem a cada 50 ms, venha
  quando vier). A D66 é uma **exceção consciente**: só quando há atraso
  acumulado a mais, troca fidelidade ao ritmo (1,1x durante uns segundos)
  por latência controlada. Nenhuma opção respeita tudo: saltar imagens
  quebra a continuidade, não fazer nada deixa o atraso crescer. Técnica
  conhecida como *adaptive media playout* (ex.: leitores em direto que
  aceleram ligeiramente para "apanhar" o direto). Do mesmo modo, quando o
  buffer esvazia a reprodução pára e volta a encher (D62) — comportamento
  típico de streaming a pedido; em tempo real estrito as imagens atrasadas
  seriam descartadas e a reprodução nunca pararia.
- **Alternativas rejeitadas:** saltar imagens acima de 10 (salto visível de
  250 ms); deixar como está (o atraso só aumenta).

### D67 · Ligações de controlo sem o algoritmo de Nagle (`TCP_NODELAY`)
- **Data:** 2026-12-08
- **Problema (cenário 2 com vídeo):** o atraso medido em alguns links subia
  de ~0,5 ms para **15–20 ms** durante minutos e depois voltava ao normal,
  provocando trocas de Origem ida-e-volta (sem perdas, D38). Na captura, era
  o link O3–O2 medido pelo O3 (rota "via O2" com 15,8 ms, quando o O2 está a
  0,5 ms do S1). A VM **não** estava sobrecarregada (`top`: 76% parada,
  carga 0,09), por isso não era CPU.
- **Causa provável:** o TCP das ligações de controlo usava o algoritmo de
  Nagle. Depois de um nó enviar uma mensagem pequena (ex.: um anúncio), o
  outro lado atrasa o ACK até ~40 ms (ACK atrasado do Linux) e, entretanto,
  o Nagle **retém** o heartbeat seguinte até esse ACK chegar → o RTT medido
  sobe. Como anúncios e heartbeats têm ambos período de 2 s (temporizadores
  independentes), quando ficam "em fase" todos os heartbeats caem nessa
  janela e o atraso fica alto durante minutos; com a deriva dos
  temporizadores volta ao normal — o padrão observado.
- **Decisão:** desligar o Nagle (`TCP_NODELAY`) em todas as ligações de
  controlo entre nós (as que abrimos e as que aceitamos).
- **Porquê:** corrige a causa provável em vez de esconder o sintoma; é o
  habitual em protocolos com mensagens pequenas e sensíveis ao tempo (as
  nossas mensagens são poucas e pequenas, o custo em pacotes é desprezável).
- **Plano:** se os picos continuarem, acrescentar a opção B (atraso do link
  = mínimo das últimas 5 medições).
- **Alternativas rejeitadas (por agora):** mínimo das últimas 5 medições
  (filtra o sintoma, esconde a causa); as duas juntas; deixar e documentar.
- **Verificação:** teste local sem erros (links a ~0,4 ms). **Confirmado no
  CORE** (teste 2.2b): ~5 min com vídeo sem picos nem trocas; o atraso
  normal dos links baixou de ~0,3–0,6 ms para ~0,1 ms. O plano B (mínimo de
  5) não foi preciso.
- **Nota:** isto explica provavelmente também observações anteriores (as
  oscilações do O5 no cenário 3 antes da D55 e os 16 ms no link O5–O7 no
  arranque) — a D55 filtrava parte do efeito sem atacar a causa.
- 📷 [`c2-pico-O3-O2-15ms.png`](capturas/etapa4/c2-pico-O3-O2-15ms.png), [`c2-top-vm.png`](capturas/etapa4/c2-top-vm.png)

## Cenários de teste

### D19 · Cenário 1: nó intermédio do lado dos clientes
- **Data:** 2026-11-03
- **Topologia underlay (CORE):** routers n4 e n3 ligados entre si; PCs n1
  (10.0.3.20) e n2 (10.0.4.20) no n4; PCs n5 (10.0.0.20), n6 (10.0.1.20) e
  n7 (novo, 10.0.5.20) no n3.
- **Mapeamento overlay → underlay:**

  | Nó overlay | Papel | PC | IP |
  |---|---|---|---|
  | O1 | Servidor S1 | n1 | 10.0.3.20 |
  | O2 | Nó intermédio | n7 → **router n3** (D20) | 10.0.5.20 → **10.0.2.1** |
  | O3 | Cliente C1 | n5 | 10.0.0.20 |
  | O4 | Cliente C2 | n6 | 10.0.1.20 |
  | — | Bootstrapper | n2 | 10.0.4.20 |

- **Ligações overlay:** O1–O2, O2–O3, O2–O4 (como na figura do enunciado).
- **Porquê o intermédio no n3:** a replicação tem de acontecer *depois* do
  troço partilhado pelos clientes. Com o intermédio no n3, o link n4–n3 leva
  uma só cópia do stream. Com o intermédio do lado do servidor (ex.: no n2),
  o O2 replicaria antes do troço comum e o link n4–n3 levaria duas cópias —
  tanto como sem overlay.
- **Bootstrapper no n2:** escolha do Claude (o grupo não tinha preferência);
  o n2 ficou livre e assim cumpre-se a D06 (processo dedicado).
- **Ideia para os testes (Etapa 4):** comparar com o intermédio do lado do
  servidor e medir no Wireshark o tráfego no link n4–n3.

### D20 · Cenário 1: nó intermédio no router n3 (substitui o PC n7 da D19)
- **Data:** 2026-11-03
- **Decisão:** O nó intermédio O2 corre no **router n3**, com o IP
  **10.0.2.1** (interface do link n4–n3). O PC n7 deixa de ser necessário.
- **Porquê:** Os docentes permitem correr o overlay em routers para
  simplificar. Com o intermédio no próprio router onde os caminhos para os
  clientes se separam, desaparece o desvio n3 → n7 → n3 da D19: o link n4–n3
  continua a levar uma só cópia e a duplicação acontece no ponto ótimo.
- **IP escolhido:** o n3 tem um IP por interface; qualquer um funciona (o OSPF
  encaminha para todos). Escolheu-se o 10.0.2.1, do link n4–n3, por estar no
  backbone e não depender do link de nenhum cliente.
- **Alternativas rejeitadas:** manter o intermédio no PC n7 — mais
  "realista" (aplicação só em sistemas terminais, como aconselha o
  enunciado), mas com o desvio pelo link n3–n7.
- **Para o relatório:** referir que numa rede real os routers não executam
  aplicações genéricas, e que a alternativa realista é a da D19.

### D21 · Religação pelo refresh numa thread própria (correção de bug)
- **Data:** 2026-11-03
- **Problema (detetado no teste 5 no CORE, link n3–n6 com 100% de perda):**
  a religação a um vizinho inacessível era feita na própria thread de
  refresh. Cada tentativa esperava até 3 s pelo timeout (3 tentativas +
  pausas ≈ 10,5 s), pelo que o refresh do O2 só se repetia ao fim de
  ~15,5 s — acima do limite de 15 s do bootstrapper. Resultado: o O2, que
  estava vivo, **expirou no bootstrapper** (12:41:44) e voltou 1 s depois.
  Um nó que se registasse nesse intervalo não receberia o O2 como vizinho.
- **Decisão:** o refresh lança cada religação numa thread própria e nunca
  fica bloqueado. A religação pelo refresh faz **uma só tentativa** (o
  refresh seguinte volta a tentar) e nunca há duas religações em simultâneo
  para o mesmo vizinho.
- **Alternativas rejeitadas:**
  - Só reduzir tentativas/timeout — o refresh continuaria a bloquear com
    vários vizinhos inacessíveis.
  - Aumentar o timeout do bootstrapper — escondia o problema e os nós mortos
    seriam esquecidos mais tarde.
- **Verificação:** teste local com um vizinho que o bootstrapper dá como
  ativo mas cujas ligações dão timeout: durante 40 s, o refresh do O2
  manteve-se a cada 5 s e o O2 nunca expirou.

---

## Detalhes de implementação da Etapa 2 (validados pelo grupo em 2026-12-08)

Pequenas escolhas feitas ao escrever o código, dentro das decisões acima.
Revistas e confirmadas pelo grupo (2026-12-08).

**Correção necessária encontrada nos testes**
- O `HELLO` passou a levar o **IP configurado** do nó (`ip`). Antes, o IP de
  um vizinho que se ligava a nós era o IP de origem da ligação TCP, que pode
  não ser o IP onde ele está à escuta (localmente é sempre 127.0.0.1; no CORE
  um router pode ligar por outra interface — o problema da D09). Os pacotes de
  dados iam para um IP sem ninguém à escuta.

**Medição do atraso (D24, D55, D67)**
- `HEARTBEAT {t, eco, espera}`: RTT = agora − eco − espera, só com o relógio
  de quem mede. Ao ligar a um vizinho envia-se logo um heartbeat, e quem
  recebe um heartbeat sem eco responde de imediato — o atraso fica medido em
  milissegundos, sem esperar 2–4 s.
- A primeira estimativa de quem inicia a ligação é o RTT do `HELLO`.
- Enquanto um link não foi medido, usa-se 1 ms.

**Anúncios (D29)**
- Um anúncio não é reencaminhado para vizinhos que já estão no caminho
  (seriam descartados por eles).

**Escolha da Origem e ciclos**
- A Origem nunca é escolhida entre os Destinos do próprio fluxo.
- Um `ATIVAR` vindo da própria Origem (ou da nova Origem numa troca) é
  recusado com `ATIVAR_ERRO` ("pedido em ciclo").
- O contador da D37 conta anúncios recebidos de cada candidata e volta a 0
  sempre que ela não é melhor ou que a Origem muda.

**Plano de dados (D36, D38, D42)**
- Ao ativar uma rota, o temporizador da D36 começa nesse momento (dá 1 s até
  ao primeiro pacote).
- Só são aceites pacotes da Origem ou da nova Origem numa troca; os de outros
  remetentes são ignorados.
- O último nº de sequência mantém-se numa falha (evita reenviar repetidos se
  a nova Origem vier atrasada); se passar mais de 1 s sem pacotes aceita-se
  qualquer número (ex.: servidor reiniciado).
- Troca sem corte (D38) em que a nova Origem não envia nada em 1 s: é
  cancelada, a candidata recebe `DESATIVAR` e fica suspensa 10 s (como na
  D45). O vídeo continua pela Origem atual, sem corte.
- Fluxo que deixa de ter candidatas (ninguém o anuncia, ex.: servidor saiu):
  é apagado da tabela; se estava ativo, os Destinos recebem `ATIVAR_ERRO` e o
  cliente local é avisado.

**Servidor e cliente**
- O servidor só envia dados de um fluxo enquanto ele tem Destinos; o nº de
  sequência continua a contar mesmo sem Destinos. Conteúdo de teste de
  1000 bytes *(substituído pelas imagens do vídeo na Etapa 4, D65)*;
  timestamp RTP em ms; tipo RTP 26 (MJPEG).
- O servidor é um nó normal: também reencaminha anúncios e dados de outros
  servidores.
- Cliente: comandos `l` (lista), `ver <fluxo>`, `parar <fluxo>`,
  `e` (estatísticas); opção `--ver <fluxo>` no arranque (espera até 15 s que
  o fluxo apareça); resumo das estatísticas a cada 5 s.
- Comando de teste `x` em qualquer nó: simula uma falha **só nos dados** (o nó
  continua vivo e a anunciar, mas não reencaminha) — serve para demonstrar a
  D36/D45/D47.
- A manutenção (expirações, D36, trocas pendentes) corre a cada 0,2 s.

## Detalhes de implementação da Etapa 1 (validados pelo grupo em 2026-12-08)

Pequenas escolhas feitas ao escrever o código, dentro das decisões acima.
Revistas e confirmadas pelo grupo (2026-12-08).

- Nomes das mensagens: `REGISTER`, `REGISTER_OK`, `REGISTER_ERR`, `HELLO`,
  `HEARTBEAT`, `LEAVE` (ver [PROTOCOLO.md](PROTOCOLO.md)).
- O bootstrapper recusa nomes que não existem na topologia (`REGISTER_ERR`).
- Pedidos ao bootstrapper usam ligações TCP curtas (pedido/resposta).
- O `HELLO` é trocado nos dois sentidos (teste full-duplex pedido na Etapa 1).
- Cada nó escuta no IP que lhe está atribuído no ficheiro de configuração
  (permite testar vários nós numa só máquina com 127.0.0.x).
- Ligação a um vizinho: 3 tentativas com 0,5 s de intervalo no arranque;
  1 tentativa nas religações feitas pelo refresh (D21).
- Qualquer mensagem recebida conta como sinal de vida, não só `HEARTBEAT`.
- Se um vizinho volta a ligar-se com o mesmo nome, a ligação nova substitui
  a antiga.
- `SIGTERM` (ex.: quando o CORE pára o nó) é tratado como saída limpa.
- O refresh (D18) reutiliza a mensagem `REGISTER` em vez de criar uma nova:
  o mesmo pedido serve para entrar e para renovar, e se o bootstrapper
  reiniciar os nós voltam a registar-se sozinhos.
- Se apesar do desempate surgirem duas ligações para o mesmo par, os dois
  lados ficam com a ligação iniciada pelo nó de nome menor.
- O bootstrapper só regista no log os refreshes com `-v` (para não encher
  o ecrã de 5 em 5 s).

## Testes realizados (Etapa 4 — vídeo, CORE — cenário 1) — 2026-12-06

Arranque com `arrancar.py 1`. Servidores S1 (`movie`, `outro`) e S2 (`clip`,
`video2`); links sem atraso nem perdas configurados. Capturas em
[`docs/capturas/etapa4/`](capturas/etapa4/).

| Teste | Resultado |
|---|---|
| **4.1 · Janela de vídeo no CORE** (`ver S1/movie.Mjpeg` no C1) | ✔ A janela abre dentro do nó do CORE (título `C1 — S1/movie.Mjpeg`) e mostra o vídeo. Linha de estado ao fim de ~35 s: `via O2 · 699 recebidos · 0 perdidos · buffer 4/5 · 695 mostradas · 0 interrupções` — as imagens de 5–14 KB (fragmentadas pelo IP, D61) chegam todas; a diferença recebidos − mostradas (4) são as imagens no buffer (D62).<br>📷 [`4.1-C1-janela-movie.png`](capturas/etapa4/4.1-C1-janela-movie.png) |
| **4.2 · Dois servidores, dois fluxos no mesmo cliente** (C2: `ver S1/movie.Mjpeg` e `ver S2/clip.Mjpeg`; ~2 min a correr) | ✔ O C2 tem **duas janelas** a mostrar ao mesmo tempo o `S1/movie` e o `S2/clip` (etiqueta verde), cada um vindo de um servidor diferente. Ambos com **0 perdidos, 0 duplicados, 0 interrupções**, buffer 5/5; o vídeo (25 s) já repetiu várias vezes sem cortes (2 864 imagens mostradas, D60).<br>✔ O2: `S1/movie` Origem S1 → Destinos **C1, C2** (1 cópia recebida, 2 enviadas — replicação no O2); `S2/clip` Origem S2 → C2; `S1/outro` e `S2/video2` inativos (ninguém os vê, nada é enviado).<br>⚠ **Observação — buffer do C1 acima do alvo:** o `e` do C1 mostra o buffer em **9–10/5** de forma estável (o do C2 está em 5/5). Algures o C1 atrasou-se a mostrar (provavelmente quando o C2 abriu as janelas e a VM ficou ocupada); como o buffer mostra exatamente 20 imagens/s, o mesmo ritmo a que chegam, o excesso nunca é recuperado: o C1 fica com ~250 ms de atraso a mais, para sempre (limite: 60 imagens = 3 s). → corrigido pela **D66** (confirmado no 4.2b).<br>📷 [`4.2-C2-janelas-movie-clip.png`](capturas/etapa4/4.2-C2-janelas-movie-clip.png), [`4.2-C1-C2-e-buffer.png`](capturas/etapa4/4.2-C1-C2-e-buffer.png), [`4.2-O2-t-replicacao.png`](capturas/etapa4/4.2-O2-t-replicacao.png) |
| **4.2b · Repetição do 4.2 com a D66** (código novo; C1 `ver S1/movie`, C2 `ver S1/movie` + `ver S2/clip`) | ✔ Os três fluxos ficaram **no alvo**: buffer 4/5 em todos durante ~1 min (o do C1 passou por 5/5 no início e desceu sozinho). 0 perdidos, 0 duplicados, 0 interrupções (C1: 2 366 recebidos / 2 362 mostradas; C2: `movie` 1 990 / 1 986 e `clip` 1 183 / 1 179 — a diferença de 4 são as imagens no buffer). → **D66 confirmada**.<br>📷 [`4.2b-C1-C2-buffer-no-alvo-D66.png`](capturas/etapa4/4.2b-C1-C2-buffer-no-alvo-D66.png) |
| **4.3 · Fechar a janela = `parar`** (C2 fecha com ✕ a janela do `S2/clip` às 19:37:15) | ✔ C2: `S2/clip.Mjpeg: sem Destinos -> DESATIVAR a O2 (poda)` → `deixou de ver S2/clip.Mjpeg`; a janela do `S1/movie` continua (0 perdidos, buffer 4/5).<br>✔ O2: `DESATIVAR S2/clip.Mjpeg de C2` → `S2/clip.Mjpeg: sem Destinos -> DESATIVAR a S2 (poda)` — como o C2 era o único a ver o `clip`, a poda sobe **até ao servidor** e o S2 deixa de o enviar (D33). O `S1/movie` continua com Destinos C1, C2.<br>(O plano era fechar a do `S1/movie`; com o `clip` o resultado é mais completo: mostra a poda a subir até ao servidor. Fechar o `S1/movie` só tiraria o C2 dos Destinos do O2, que continuaria a receber pelo C1.)<br>📷 [`4.3-C2-fecha-janela-clip.png`](capturas/etapa4/4.3-C2-fecha-janela-clip.png), [`4.3-O2-poda-ate-S2.png`](capturas/etapa4/4.3-O2-poda-ate-S2.png) |

## Testes realizados (Etapa 4 — vídeo, CORE — cenário 2) — 2026-12-08

Arranque com `arrancar.py 2`. Servidores S1 (`movie`, `outro`) e S2 (`clip`,
`video2`). Capturas em [`docs/capturas/etapa4/`](capturas/etapa4/) (prefixo
`c2-`).

| Teste | Resultado |
|---|---|
| Observação · oscilação do O3 no início do 2.1 (C1 e C2 a ver `S1/movie`, 15:50–15:52) | ⚠ O O3 trocou de Origem 6 vezes em ~2 min entre O2 e O4 (trocas sem corte, D38: **0 perdidos e 0 interrupções no C1**). Padrão: o custo pelo O2 (2 saltos) dava picos de **12–20 ms** (os links medem ~0,5 ms no `v`) → troca para o O4 (3 saltos); com o vídeo fora desse caminho o custo voltava a 0,3 ms → empate → menos saltos → volta ao O2. Hipótese inicial: o próprio tráfego de vídeo atrasaria os heartbeats (métrica sensível à carga). *Causa confirmada depois:* Nagle + ACK atrasado no TCP de controlo, com os temporizadores de anúncios e heartbeats (ambos de 2 s) em fase → **D67** (teste 2.2b: sem picos nem trocas). Depois de 15:52:37 **estabilizou** (≥ 2 min sem trocas). Decisão do grupo na altura: ignorar e vigiar; voltou a acontecer no 2.2 → resolvido pela D67.<br>📷 [`c2-2.1-O3-oscila-O2-O4.png`](capturas/etapa4/c2-2.1-O3-oscila-O2-O4.png) |
| **2.1 · Árvore do S1 com vídeo** (C1 e C2 a ver `S1/movie`; ~16:00) | ✔ O2: Origem S1 → Destinos **O3, O4** (replicação no O2, 0 perdidos). O3: Origem O2 → C1, reserva via O4 (3 saltos). O4: Origem O2 → C2, reserva via O3 (3 saltos). Fluxos não pedidos inativos.<br>✔ PING: C1 `S1>O2>O3>C1` (3 saltos, 3,63 ms); C2 `S1>O2>O4>C2` (3 saltos, 4,30 ms).<br>✔ Vídeo: C1 11 443 recebidos / 11 439 mostradas, C2 11 460 / 11 456 — **0 perdidos, 0 interrupções**, buffer 4–5/5 (~9,5 min de vídeo). Os 3 duplicados descartados no O3 vêm das trocas sem corte da observação acima (D38).<br>📷 [`c2-2.1-O2-O4-t.png`](capturas/etapa4/c2-2.1-O2-O4-t.png), [`c2-2.1-O3-t.png`](capturas/etapa4/c2-2.1-O3-t.png), [`c2-2.1-C1-ping.png`](capturas/etapa4/c2-2.1-C1-ping.png), [`c2-2.1-C2-ping.png`](capturas/etapa4/c2-2.1-C2-ping.png) |
| **2.2 · Dois servidores, caminhos diferentes** (C1 a ver `S1/movie` + `ver S2/clip.Mjpeg`; `p` no S2, ~16:03) | ✔ PING do clip no C1: `S2>O4>O3>C1` (3 saltos, 1,34 ms); o do movie continua `S1>O2>O3>C1`.<br>✔ O3: `S1/movie` Origem **O2** → C1 e `S2/clip` Origem **O4** → C1 — dois fluxos, duas Origens. O4: `S1/movie` Origem O2 → C2 e `S2/clip` Origem S2 → **O3**. O link O3–O4 só leva o fluxo do S2: **as árvores dos dois servidores seguem caminhos diferentes**.<br>✔ C1 com as duas janelas: `movie` 15 585 / 15 581 e `clip` 372 / 367 (recebidos / mostradas), 0 perdidos, 0 interrupções.<br>⚠ Observação: durante o teste houve **picos de ~20 ms** no custo das rotas do S2 (medidos no link O4–S2 e propagados a todos os custos a jusante), que desciam passado algum tempo e provocaram algumas trocas ida-e-volta (ex.: 5 duplicados descartados no O3 = trocas sem corte). Diagnóstico: a VM não estava sobrecarregada (`top`: 76% parada); o link afetado era o O3–O2 (medido no O3); causa provável = Nagle + ACK atrasado no TCP de controlo → **D67**.<br>📷 [`c2-2.2-C1-ping-clip.png`](capturas/etapa4/c2-2.2-C1-ping-clip.png), [`c2-2.2-O3-O4-t.png`](capturas/etapa4/c2-2.2-O3-O4-t.png) |
| **2.2b · Repetição do 2.2 com a D67** (`TCP_NODELAY`; C1 `movie` + `clip`, C2 `movie`; ~5 min sem mexer) | ✔ **0 trocas de Origem e nenhum pico** em ~5 min. Atrasos dos links no `v`: O3 → C1 0,14 / O2 0,10 / O4 0,13 ms; O4 → C2 0,09 / O2 0,10 / O3 0,13 / S2 0,12 ms — não só os picos de 15–20 ms desapareceram como o valor normal baixou de ~0,3–0,6 ms para **~0,1 ms** (o Nagle também atrasava um pouco as medições "normais"). PING do clip no C1: `S2>O4>O3>C1` em **0,69 ms** (antes: 1,34 ms). Árvores iguais às do 2.2; C1 com os dois fluxos a 0 perdidos, 0 interrupções. → **D67 confirmada**.<br>📷 [`c2-2.2b-C1-ping-D67.png`](capturas/etapa4/c2-2.2b-C1-ping-D67.png), [`c2-2.2b-O3-t-v-D67.png`](capturas/etapa4/c2-2.2b-O3-t-v-D67.png), [`c2-2.2b-O4-t-v-D67.png`](capturas/etapa4/c2-2.2b-O4-t-v-D67.png) |
| **2.3 · Atraso de 100 ms no link O2–O3** (Delay 100000 us; C1 a ver `movie` + `clip`) | ✔ O3: `O4 é melhor há 3 anúncios (0,3 ms/3 saltos contra 100,3 ms/2)` → troca sem corte O2 → **O4** (16:24:22). Tabela: `S1/movie` via O2 100,33 ms vs via O4 0,32 ms (Origem O4); o `S2/clip` já vinha do O4 e não mudou.<br>✔ PING do movie no C1: `S1>O2>O4>O3>C1` (4 saltos, **2,28 ms**) — o link lento deixou de ser usado (pelo caminho direto seriam >100 ms).<br>✔ Vídeo: **0 interrupções**, buffer 4–5/5; **1 perdido** no `movie`. Explicação provável: na troca sem corte (D38) o caminho novo é ~100 ms mais rápido, por isso o 1.º pacote pelo O4 chega "à frente" dos que ainda vinham pelo link lento; esses deixam de ser aceites (já não vêm da Origem) e a imagem entre os dois conta como perdida. Limitação conhecida da D38 quando os dois caminhos têm atrasos muito diferentes; o buffer (D62) escondeu-a (sem interrupção).<br>📷 [`c2-2.3-O3-t-delay100.png`](capturas/etapa4/c2-2.3-O3-t-delay100.png), [`c2-2.3-C1-ping-desvio.png`](capturas/etapa4/c2-2.3-C1-ping-desvio.png), [`c2-2.3-C1-janela.png`](capturas/etapa4/c2-2.3-C1-janela.png) |
| **2.3b · Delay reposto a 0** | ✔ O3 (16:30:49): `O2 é melhor há 3 anúncios (0,2 ms/2 saltos contra 0,3 ms/3)` → troca sem corte O4 → **O2**. Atrasos empatados (< 2 ms) → decidem os saltos (2 vs 3). Sem novas perdas (continua 1 perdido no `movie`, do 2.3); `S2/clip` continua pelo O4.<br>📷 [`c2-2.3b-O3-volta-O2.png`](capturas/etapa4/c2-2.3b-O3-volta-O2.png) |
| **2.4 · Corte do link O2–O3** (Loss 100%; C1 a ver `movie` + `clip`) | ✔ O3 (16:34:17): `Origem O2 falhou (1,0 s sem dados) -> reserva O4 (D35)` — deteção pela falta de vídeo em ~1 s (D36); 6 s depois `vizinho O2 perdido (sem heartbeat há mais de 6s)` (Etapa 1). Tabela: `S1/movie` Origem **O4** (`S1>O2>O4`), `S2/clip` não afetado (já vinha do O4).<br>✔ C1: `movie` com **21 perdidos e 1 interrupção** (o vídeo congelou ~1 s e continuou: ~1 s de deteção a 20 imagens/s ≈ 20 imagens); PING `S1>O2>O4>O3>C1` (4 saltos, 2,28 ms). `clip`: 0 perdidos, 0 interrupções.<br>Observação: o O3 registou `refresh no bootstrapper falhou: timed out` e depois `[Errno 113] No route to host`. O caminho IP do O3 (n7) até ao bootstrapper passava pelo link cortado e o OSPF do CORE demora ~40 s a perceber que o vizinho morreu e a encontrar outro caminho (pelo n8). Só afeta o refresh (D18): o plano de dados e as rotas do overlay não dependem do bootstrapper; se ficar >15 s sem refresh, o bootstrapper esquece o O3 até ao próximo refresh bem-sucedido.<br>📷 [`c2-2.4-C1-janela-freeze.png`](capturas/etapa4/c2-2.4-C1-janela-freeze.png), [`c2-2.4-C1-e.png`](capturas/etapa4/c2-2.4-C1-e.png), [`c2-2.4-O3-log-t.png`](capturas/etapa4/c2-2.4-O3-log-t.png) |
| **2.4b · Link cortado durante minutos e depois reposto** | Com o link ainda cortado (e o OSPF já convergido), o `v` do O3 mostrava só **C1 e O4**: a ligação de overlay O2–O3 **não voltou** por outro caminho IP. Motivo: o IP do O3 no overlay é 10.0.7.1, a interface do próprio cabo n3–n7 (D48); para o O2 (n3) essa rede está diretamente ligada, por isso tenta sempre pelo cabo cortado e nunca pelo n8. (Com nós em PCs de uma só interface, ou com o IP numa interface de loopback, a ligação voltaria pelo caminho alternativo — nota para o relatório, ligada à D20/D49.)<br>✔ Loss reposta a 0: 16:38:27 `HELLO recebido de O2 (10.0.7.2)` (religação pelo refresh, D18/D21) → 16:38:33 `O2 é melhor há 3 anúncios (0,3 ms/2 saltos contra 0,6 ms/3)` → troca sem corte O4 → **O2** (1 duplicado descartado, **sem novos perdidos**: continua com os 21 do corte).<br>📷 [`c2-2.4b-O3-v-link-cortado.png`](capturas/etapa4/c2-2.4b-O3-v-link-cortado.png), [`c2-2.4b-O3-volta-O2.png`](capturas/etapa4/c2-2.4b-O3-volta-O2.png) |
| **2.5 · Falha do O3 sem reserva: fail-safe + retoma com vídeo** (Ctrl+C no O3 às 16:41:00; C1 a ver `movie` + `clip`, nada escrito no C1) | ✔ C1: `vizinho O3 perdido (LEAVE)` → os 4 fluxos `deixaram de estar disponíveis` → `à espera de que volte` (D59) → 16:41:01 `isolado … a pedir um vizinho de substituição` → **`link de emergência com O2 criado (D58)`** (o bootstrapper sugere os vizinhos do O3 — O2, O4 — por ordem de nome) → `S1/movie retomado automaticamente após 1 s` e `S2/clip … após 2 s` (o clip chega agora por `S2>O4>O2>C1`).<br>✔ Vídeo: as janelas congelaram ~1,5–2,5 s e retomaram sozinhas; `movie` +31 perdidos (52 no total, 21 eram do 2.4) e +1 interrupção; `clip` 51 perdidos, 1 interrupção. Depois, 0 novas perdas.<br>📷 [`c2-2.5-C1-failsafe-retoma.png`](capturas/etapa4/c2-2.5-C1-failsafe-retoma.png) |
| **2.5b · O3 volta; o link de emergência mantém-se** | ✔ `v` do C1: **O3** (original) e **O2 `(link de emergência, D58)`**, ambos a 0,13 ms. `t`: `S1/movie` Origem O2 (`S1>O2`, 2 saltos) contra via O3 (3 saltos) → fica no O2; `S2/clip` Origem O2 (0,34 ms) contra via O3 (0,29 ms), ambos com 3 saltos → empate, mantém a atual (D43/D55). Como os dois fluxos usam o link de emergência, ele **não fecha** — comportamento decidido na D58 (fecha só quando nenhum fluxo o usa). Sem novas perdas.<br>📷 [`c2-2.5b-C1-link-emergencia-mantem.png`](capturas/etapa4/c2-2.5b-C1-link-emergencia-mantem.png) |
| **2.5c · Fechar as janelas: o link de emergência fecha** | ✔ Fechadas as duas janelas no C1: `S1/movie: sem Destinos -> DESATIVAR a O2 (poda)` (16:45:54), `S2/clip: … (poda)` (16:45:56) → 16:45:57 **`link de emergência com O2 fechado: há vizinhos originais e nenhum fluxo passa por ele (D58)`** → o C1 fica só com o O3 (topologia configurada).<br>📷 [`c2-2.5c-C1-link-emergencia-fecha.png`](capturas/etapa4/c2-2.5c-C1-link-emergencia-fecha.png) |
| **2.6 · Falha do O3 com reserva configurada** (`arrancar.py 2r`: C1 com vizinhos O3 e O4; C1 a ver `S1/movie`; Ctrl+C no O3 às 16:48:21) | ✔ C1: `vizinho O3 perdido (LEAVE)` → **no mesmo segundo** `Origem O3 falhou … -> reserva O4 (D35)` → `Origem O3 -> O4 (reserva)`. Nenhum "isolado" nem link de emergência (não foi preciso o fail-safe).<br>✔ Vídeo: **0 perdidos, 0 interrupções** (182 recebidos antes, 382 depois, buffer 4/5) — a troca demorou menos do que o intervalo entre imagens e o buffer (250 ms) cobriu-a.<br>**Comparação 2.5 × 2.6 (para o relatório):** sem reserva configurada, o fail-safe (D58) + retoma (D59) recuperam em ~1–2,5 s (31–51 imagens perdidas, 1 interrupção por fluxo) e dependem do bootstrapper; com uma reserva já configurada a recuperação é imediata e sem perdas. As duas proteções complementam-se: a reserva configurada é mais rápida, o fail-safe cobre o que a configuração não previu.<br>📷 [`c2r-2.6-C1-reserva-0-perdidos.png`](capturas/etapa4/c2r-2.6-C1-reserva-0-perdidos.png) |

## Testes realizados (Etapa 4 — vídeo, CORE — cenário 3) — 2026-12-08

Arranque com `arrancar.py 3` (código com a D67). Repetição do 3.1 + 3.3 com
vídeo real (escolha do grupo). Capturas com prefixo `c3-`.

| Teste | Resultado |
|---|---|
| **3.1 + 3.3 com vídeo** (C1–C5 a ver `S1/movie`; C4 também `S2/clip`; ~5 min, 13 programas e 6 janelas na mesma VM) | ✔ **6 janelas a mostrar vídeo ao mesmo tempo**; as 5 do `S1/movie` mostram **a mesma imagem no mesmo instante** (um só fluxo partilhado, "em direto", D60). Todos os clientes com **0 perdidos, 0 duplicados, 0 interrupções**, buffer 4–5/5 (ex.: C1 4 903 recebidos, C5 3 657, C4 `clip` 2 865).<br>✔ PING `movie`: C1 `S1>O2>O3>C1` (3,66 ms); C2 `S1>O2>O7>C2` (2,58 ms); C3 `S1>O2>O7>O6>C3` (3,83 ms); C4 `S1>O2>O3>O5>C4` (4,13 ms); C5 `S1>O2>O3>O5>C5` (4,04 ms). PING `clip` no C4: `S2>O6>O5>C4` (0,73 ms).<br>✔ Árvores: O2 Origem S1 → **O3, O7**; O3 Origem O2 → C1, O5; O7 Origem O2 → C2, O6; O5 `movie` Origem **O3** → C4, C5 e `clip` Origem **O6** → C4; O6 `movie` Origem **O7** → C3 e `clip` Origem **S2** → O5 — iguais às do 3.1/3.3, com as duas árvores cruzadas no O5 e no O6.<br>✔ Estabilidade: nenhuma troca de Origem nos logs dos intermédios durante o teste; atrasos dos links ~0,1–0,6 ms (D67). A VM aguentou a carga sem interrupções no vídeo.<br>📷 [`c3-6-janelas-5-clientes.png`](capturas/etapa4/c3-6-janelas-5-clientes.png), [`c3-C1-C4-e-ping.png`](capturas/etapa4/c3-C1-C4-e-ping.png), [`c3-C5-e-ping.png`](capturas/etapa4/c3-C5-e-ping.png), [`c3-O2-O3-O5-O6-t.png`](capturas/etapa4/c3-O2-O3-O5-O6-t.png), [`c3-O7-t.png`](capturas/etapa4/c3-O7-t.png) |

## Testes realizados (Etapas 2 e 3, CORE — cenário 3, D50/D54) — 2026-12-06

Arranque com `arrancar.py 3`. Servidores S1 (`movie`, `outro`) e S2 (`clip`,
`video2`); links sem atraso nem perdas configurados.
**Nota (D67):** estes testes são anteriores à D67. Os atrasos de link medidos
pelos heartbeats (`v`, custos no `t`) incluem por isso até ~0,5 ms (e, às
vezes, picos de 15–20 ms) de atraso do TCP de controlo; com a D67 os links sem
atraso medem ~0,1 ms. As conclusões (caminhos escolhidos, trocas com atrasos
de 50–100 ms, falhas, fail-safe) não dependem disso. Os tempos do PING (plano
de dados, UDP) não são afetados.
Capturas de ecrã em [`docs/capturas/cenario3/`](capturas/cenario3/) (ligadas em cada teste).

| Teste | Resultado |
|---|---|
| Arranque (13 nós com o `arrancar.py`) | Todos os nós arrancaram; os 4 fluxos dos 2 servidores aparecem em todos os clientes ✔. (1.ª tentativa: os servidores falharam com `Network is unreachable` por a rede do CORE ainda não estar pronta → D53) |
| 3.1 (1.ª execução, antes da D55) · Árvore do S1 com 5 clientes (`ver S1/movie.Mjpeg` em C1–C5, `p` no S1) | Todos a receber, **0 perdidos, 0 duplicados** ✔. PING #1 recebido nos 5 clientes ✔:<br>C1: `S1>O2>O3>C1` (3 saltos, 8,85 ms)<br>C2: `S1>O2>O7>C2` (3 saltos, 9,40 ms)<br>C3: `S1>O2>O7>O6>C3` (4 saltos, 13,81 ms)<br>C4: `S1>O2>O7>O5>C4` (4 saltos, 12,28 ms)<br>C5: `S1>O2>O7>O5>C5` (4 saltos, 8,24 ms)<br>Árvore: O2 replica para O3 e O7; O7 para C2, O6 e O5; O5 para C4 e C5; O6 para C3. O primeiro troço (S1>O2) é comum a todos (+0,71 ms no mesmo PING) — uma só cópia. |
| Nota 3.1 | C4/C5 foram por O7 e não por O3 (empate em saltos: 4); decidiu o atraso medido. Os atrasos por salto (1–8 ms) são quase só tempo de processamento, porque os links não têm atraso configurado. |
| Observação: trocas de Origem no O5 | Com as regras D37/D39/D43, o O5 trocou de Origem 6 vezes em ~3 min (O3 ↔ O6 ↔ O7) por causa do ruído das medições de atraso; **0 pacotes perdidos** nos clientes (troca sem corte). Também normal: a candidata do O5 "por O3" para os fluxos do S2 aparece e expira, porque o O3 só lhe reenvia o anúncio quando a 1.ª cópia não veio pelo próprio O5 (D29). → corrigido pela **D55** (a confirmar). 📷 [`d55-antes-O5-trocas-de-origem.png`](capturas/cenario3/d55-antes-O5-trocas-de-origem.png) <br>*Nota posterior:* a causa mais provável do ruído era o Nagle no TCP de controlo → **D67** (2026-12-08). |
| **3.1 (repetido com a D55, 15:46)** · `ver S1/movie.Mjpeg` em C1–C5, `p` no S1, `e` nos clientes | Todos a receber, **0 perdidos, 0 duplicados** nos 5 clientes ✔ (C1 2656, C2 2874, C3 1335, C4 2286, C5 2703 pacotes no `e`). PING #1 recebido nos 5 ✔:<br>C1: `S1>O2>O3>C1` (3 saltos, 4,22 ms)<br>C2: `S1>O2>O7>C2` (3 saltos, 8,49 ms)<br>C3: `S1>O2>O7>O6>C3` (4 saltos, 10,56 ms)<br>C4: `S1>O2>O3>O5>C4` (4 saltos, 10,06 ms)<br>C5: `S1>O2>O3>O5>C5` (4 saltos, 7,00 ms)<br>Árvore: S1 → O2; O2 replica para O3 e O7; O3 para C1 e O5; O5 para C4 e C5; O7 para C2 e O6; O6 para C3. Os saltos comuns têm o mesmo tempo em todos os clientes (S1>O2 +0,84 ms em todos; O2>O3 +1,39 ms em C1/C4/C5; O2>O7 +3,30 ms em C2/C3) — é o mesmo pacote, copiado só onde os caminhos se separam ✔.<br>📷 [`3.1-C1-ping.png`](capturas/cenario3/3.1-C1-ping.png), [`3.1-C2-C3-C4-C5-ping.png`](capturas/cenario3/3.1-C2-C3-C4-C5-ping.png) |
| Nota 3.1 (repetido) | Desta vez C4/C5 foram por **O3** (na 1.ª execução foram por O7): os dois caminhos têm 4 saltos e atrasos medidos parecidos, por isso a escolha depende das medições no momento — o que se vê é o ruído de atraso que a D55 trata. Continua a aparecer no log do O5 `S2/clip.Mjpeg: rota por O3 expirou (sem anúncio há 6s)` (e o mesmo para `video2`): é a candidata "por O3" para os fluxos do S2, que só existe enquanto o O3 não recebe a 1.ª cópia do anúncio pelo próprio O5 (D29); não afeta nenhum fluxo ativo. A estabilidade (sem trocas de Origem) é verificada no teste 3.2b. |
| **3.2 · Replicação (tabelas `t`, ~16:05)** em S1, O2, O3, O5, O6, O7 | Tabelas coerentes com a árvore do 3.1 ✔:<br>S1: `S1/movie` FONTE, **Destinos: O2** (uma só cópia sai do servidor)<br>O2: Origem S1 → Destinos **O3, O7** (1.º ponto de replicação)<br>O3: Origem O2 → Destinos **C1, O5**<br>O7: Origem O2 → Destinos **C2, O6**<br>O5: Origem O3 → Destinos **C4, C5**<br>O6: Origem O7 → Destinos **C3**<br>Todos os nós com ~23 000 pacotes recebidos, **0 perdidos, 0 duplicados**. Os fluxos que ninguém pediu (`S1/outro`, `S2/clip`, `S2/video2`) estão **inativos** em todos os nós (só há anúncios, não há dados — estratégia 1). Cada rota tem reservas (ex.: O6 tem O5 como reserva para o S1; O3 tem O5).<br>📷 [`3.2-tabelas-O2-O3-O5-O7.png`](capturas/cenario3/3.2-tabelas-O2-O3-O5-O7.png), [`3.2-tabelas-O6-S1.png`](capturas/cenario3/3.2-tabelas-O6-S1.png) |
| Nota 3.2 · histerese a funcionar | No O5, a candidata via **O7** tem atraso menor (0,62 ms) do que a Origem via **O3** (0,87 ms), com os mesmos 3 saltos. A diferença (0,25 ms) está abaixo do mínimo de 2 ms (D43/D55) → **empate, mantém a Origem atual** — é este o comportamento que evita as trocas por ruído. Os atrasos por link medidos pelos heartbeats (~0,4–0,9 ms) são menores do que os tempos por salto do PING (1–5 ms), porque o PING inclui o processamento do pacote de dados em cada nó. |
| Observação 3.2 | O mesmo fenómeno da observação 3.2b aparece noutros nós: no O3 `S1/movie: rota por O5 expirou` (o O5 só reenvia o anúncio do S1 ao O3 quando a 1.ª cópia lhe chega pelo O7), no O7 `S2/...: rota por O2 expirou` e `S1/...: rota por O6 expirou`. Nenhuma destas é a Origem → com a **D56** deixam de aparecer no ecrã. |
| **3.2b · Estabilidade com a D55** (tudo a correr ~8 min sem mexer, 15:46–15:54; logs do O5 e O6) | **Nenhuma troca de Origem** ✔: o O6 escolheu O7 às 15:46:17 (pedido do C3) e o O5 escolheu O3 (pedidos do C4/C5) e não houve nenhuma `troca sem corte iniciada` até ao fim. Antes da D55 o O5 tinha trocado 6 vezes em ~3 min → **D55 confirmada**.<br>📷 [`3.2b-logs-O5-O6-sem-trocas.png`](capturas/cenario3/3.2b-logs-O5-O6-sem-trocas.png) (depois) vs [`d55-antes-O5-trocas-de-origem.png`](capturas/cenario3/d55-antes-O5-trocas-de-origem.png) (antes) |
| Observação 3.2b | O log do O5 repete `S2/clip.Mjpeg` / `S2/video2.Mjpeg: rota por O3 expirou (sem anúncio há 6s)` (~14 vezes cada em 8 min). É a candidata de reserva "por O3" para os fluxos do S2 (que nenhum cliente está a ver): o O3 recebe o anúncio do S2 por dois lados (O2 e O5) e só o reenvia ao O5 quando a 1.ª cópia chega pelo O2 (D29); como a corrida entre as duas cópias varia, a candidata aparece e expira. Não afeta fluxos ativos — só enche o log. → **D56**: estas expirações deixam de aparecer no ecrã. |
| **3.3 · Dois servidores ao mesmo tempo** (C4 já a ver `S1/movie`; `ver S2/clip.Mjpeg` no C4 às 16:15:41, `p` no S2) | ✔ O `ATIVAR` percorreu o caminho todo no mesmo segundo (16:15:41): C4 → O5 → O6 → S2 (o `S2/clip` estava inativo em todos os nós, por isso não parou antes do servidor).<br>PING no C4: `S2>O6>O5>C4` (3 saltos, 6,07 ms) — **não passa pelo O2** ✔.<br>O C4 recebe **dois fluxos de servidores diferentes** ao mesmo tempo: `S1/movie` via O5 e `S2/clip` via O5 (594 recebidos, **0 perdidos, 0 duplicados**).<br>Árvores cruzadas, uma por fluxo:<br>O5: `S1/movie` Origem **O3** → C4, C5 · `S2/clip` Origem **O6** → C4<br>O6: `S1/movie` Origem **O7** → C3 · `S2/clip` Origem **S2** → O5<br>S2: `S2/clip` FONTE → Destinos O6 (uma cópia); `S2/video2` continua inativo.<br>Escolha no O5 para o `S2/clip`: via O6 (0,77 ms, 2 saltos) vs via O7 (0,92 ms, 3 saltos) → atrasos empatam (< 2 ms) → decidem os saltos → O6 ✔. O `S1/movie` continuou sem perdas (O5 e O6 com 0 perdidos).<br>📷 [`3.3-C4-dois-fluxos-ping.png`](capturas/cenario3/3.3-C4-dois-fluxos-ping.png), [`3.3-tabelas-O5-O6.png`](capturas/cenario3/3.3-tabelas-O5-O6.png), [`3.3-S2-ativar-tabela.png`](capturas/cenario3/3.3-S2-ativar-tabela.png) |
| **3.4 · Atraso de 50 ms no link O2–O3** (1.ª tentativa, ~16:30) | ✘ **Bug encontrado.** O `v` do O3 mostra o atraso certo (O2: **50,46 ms**) e a tabela tem uma alternativa muito melhor (via O5: 1,59 ms contra 50,68 ms), mas o O3 **não troca** e fica com a Origem O2. O O5, por sua vez, já mudou sozinho para o O7 (Origem O7, 1 pacote perdido) e já nem tem candidata "via O3"; mas o O3 continua a ter o O5 nos **Destinos** (`C1,O5`).<br>Causa: (1) com o atraso, a 1.ª cópia do anúncio do S1 chega ao O3 pelo O5 (caminho rápido) e o O3 não a reenvia ao O5 (o caminho já tem o O5, D29) → a rota do O5 "via O3" expira (D30) → o O5 passa à reserva O7 (D35), **sem enviar `DESATIVAR` ao O3** (na expiração a Origem antiga não é avisada); (2) o O3 continua com o O5 como Destino e, para evitar ciclos, nunca escolhe um Destino como Origem → fica preso no link lento e continua a enviar dados ao O5, que os descarta. A métrica (D55) não é a causa: 1,59 vs 50,68 ms está muito acima dos 10%/2 ms. → corrigido pela **D57** (a repetir).<br>📷 [`3.4-bug-O5-v-t.png`](capturas/cenario3/3.4-bug-O5-v-t.png), [`3.4-bug-O3-v-t-preso-em-O2.png`](capturas/cenario3/3.4-bug-O3-v-t-preso-em-O2.png) |
| Observação · arranque (código novo, 2.ª execução) | Logo após o `arrancar.py`, o `v` do O5 mostrava **16 ms** no link O5–O7 (no 3.2 eram 0,48 ms); minutos depois baixou para **1,27 ms**. Efeito do arranque: os 13 programas arrancam ao mesmo tempo na mesma VM (CPU ocupado, janelas a abrir, OSPF do CORE a convergir), as primeiras medições de RTT saem altas e a mediana de 5 (D55) só as "esquece" depois de ~3 medições normais. Consequência: um fluxo pedido logo no arranque pode escolher mal a Origem (o O5 escolheu O7 com o O3 melhor); a troca normal (D37/D38) corrige. → esperar ~30–40 s depois do arranque antes de pedir fluxos.<br>*Nota posterior:* o valor ter ficado alto durante minutos (e não só no arranque) encaixa melhor no efeito do Nagle (D67) do que na carga do arranque; a recomendação de esperar ~30–40 s continua válida.<br>📷 [`arranque-O5-v-link-O7-inflacionado.png`](capturas/cenario3/arranque-O5-v-link-O7-inflacionado.png) |
| **3.4 (repetido com a D57, ~17:08)** · Delay no link O2–O3 | ✔ **O O3 desviou-se do link lento.** `v` do O3: O2 a **97,94 ms** (link com atraso), O5 a 0,35 ms.<br>O3: `S1/movie` **Origem O5** (1,89 ms, 4 saltos) em vez de O2 (98,49 ms), Destinos **C1** (o O5 já não está nos Destinos — D57), 0 perdidos.<br>O5: `S1/movie` Origem O7, Destinos **C4, C5, O3** (o O3 agora recebe do O5); 1 perdido (troca O3 → O7 por expiração no início do teste, D35). `S2/clip` continua Origem O6 → C4, 0 perdidos.<br>PING no C1: `S1>O2>O7>O5>O3>C1` (5 saltos, 18,92 ms) — **o link O2–O3 deixou de ser usado** ✔ (antes: `S1>O2>O3>C1`, 3 saltos).<br>Na tabela do O5 deixa de existir a rota `S1/movie` "via O3": o O3 é vizinho (está no `v`), mas o seu caminho para o S1 passa pelo próprio O5, por isso não lho anuncia (D29).<br>Nota: o PING tem tempos por salto altos (ex.: +8,87 ms no O3) mas os heartbeats medem 0,2–0,5 ms nesses links: a diferença é tempo de processamento dos nós (Python, 13 processos e janelas na mesma VM, fila do socket UDP com o vídeo), não atraso da rede.<br>📷 [`3.4-O3-v-t-origem-O5.png`](capturas/cenario3/3.4-O3-v-t-origem-O5.png), [`3.4-O5-v-t-destino-O3.png`](capturas/cenario3/3.4-O5-v-t-destino-O3.png), [`3.4-C1-ping-desvio.png`](capturas/cenario3/3.4-C1-ping-desvio.png) |
| **3.4b · Delay reposto a 0** (~17:15) | ✔ **Tudo voltou ao caminho direto.** O3: Origem **O2** (1,41 ms, 2 saltos) contra O5 (2,07 ms, 4 saltos) — atrasos empatam (< 2 ms), decidem os saltos → volta ao O2 (troca sem corte, D37/D38), Destinos C1.<br>O5: o O3 **saiu dos Destinos** (C4, C5) — o O3 enviou `DESATIVAR` ao trocar — e a rota `S1/movie` "via O3" **reapareceu** (1,43 ms, 3 saltos), porque a 1.ª cópia do anúncio volta a chegar ao O3 pelo O2. O O5 mantém a Origem O7 (1,52 ms, 3 saltos): empate com o O3 → mantém a atual (D43/D55). 2 duplicados descartados (pacotes que chegaram pelas duas Origens durante uma troca sem corte, D38).<br>PING #2 no C1: `S1>O2>O3>C1` (3 saltos, 10,46 ms) ✔.<br>**O C1 passou pelas duas trocas do O3 (O2 → O5 → O2) com 0 perdidos** (15 858 recebidos).<br>📷 [`3.4-reposto-O3-t-volta-O2.png`](capturas/cenario3/3.4-reposto-O3-t-volta-O2.png), [`3.4-reposto-O5-t.png`](capturas/cenario3/3.4-reposto-O5-t.png), [`3.4-reposto-C1-ping.png`](capturas/cenario3/3.4-reposto-C1-ping.png) |
| **3.5 · Falha do O7** (Ctrl+C no O7 às 17:20:43) | O6 ✔: recebeu o `LEAVE` do O7 e reagiu **no mesmo segundo**: `vizinho O7 perdido (LEAVE)` → `Origem O7 falhou (vizinho perdido: LEAVE) -> reserva O5 (D35)` → `Origem O7 -> O5 (reserva); Destinos ['C3']`. Tabela: `S1/movie` Origem **O5** (caminho `S1>O2>O3>O5`, 4 saltos), Destinos C3, **0 perdidos, 0 duplicados** (22 736 recebidos). `S2/clip` não foi afetado (Origem S2 → O5).<br>(Ctrl+C envia `LEAVE`, por isso a deteção é imediata; sem `LEAVE` seria pelos heartbeats, até 6 s.)<br>C3 ✔: continuou a receber sem interrupção — **0 perdidos, 0 duplicados** (25 431 recebidos). PING #3 no C3: `S1>O2>O3>O5>O6>C3` (5 saltos, 13,93 ms) — o caminho novo contorna o O7 e mostra que o O5 também passou a receber do **O3** (a sua Origem também era o O7).<br>C2 ✔ (esperado, D47): o O7 era o seu único vizinho → `Origem O7 falhou … e não há reserva -> à espera de um anúncio (D35)`, os 4 fluxos `deixaram de estar disponíveis` e o cliente avisa `fluxo S1/movie.Mjpeg indisponível de momento`; `e` → `não está a ver nenhum fluxo`.<br>📷 [`3.5-O6-falha-O7-reserva-O5.png`](capturas/cenario3/3.5-O6-falha-O7-reserva-O5.png), [`3.5-C3-continua-C2-sem-fluxo.png`](capturas/cenario3/3.5-C3-continua-C2-sem-fluxo.png) |
| Observação 3.5 | Depois do erro, o C2 **tira o fluxo da lista do que está a ver**: quando o O7 voltar, o C2 não retoma sozinho — é preciso escrever `ver S1/movie.Mjpeg` outra vez. Comportamento atual; retomar automaticamente seria uma decisão nova (ver Questões em aberto). |
| **3.5b · O7 volta** (`python3 ott.py O7 10.0.19.21` na janela do O7) | ✔ Em segundos o C2 voltou a ver os 4 fluxos no `l` (`S1/movie`, `S1/outro`, `S2/clip`, `S2/video2`). Depois de `ver S1/movie.Mjpeg`: 345 recebidos, **0 perdidos**; PING #4 `S1>O2>O7>C2` (3 saltos, 9,85 ms).<br>📷 [`3.5-C2-O7-voltou.png`](capturas/cenario3/3.5-C2-O7-voltou.png) |
| **3.6 · Falha do O6, que isola o S2** (Ctrl+C no O6 às ~17:29:39) | ✔ **C3** (só tinha o O6): às 17:29:39 os 4 fluxos `deixaram de estar disponíveis`, `S1/movie indisponível de momento`; `e` → `não está a ver nenhum fluxo`.<br>✔ **C4**: às 17:29:43 os fluxos do S2 deixaram de estar disponíveis e chegou `ATIVAR_ERRO S2/clip.Mjpeg de O5: fluxo deixou de ser anunciado`; o `l` mostra só `S1/movie` e `S1/outro`. O `S1/movie` **continuou a chegar** pelo O5 (PING #4 `S1>O2>O3>O5>C4`); o 1 perdido já vinha do 3.5 (troca O7 → O3 no O5).<br>✔ **O5**: a tabela já não tem os fluxos do S2; `S1/movie` com Origem O3 → C4, C5 (O7 1,18 ms vs O3 1,30 ms: empate, mantém a atual).<br>✔ **O6 volta**: em ~10 s o `l` do C4 volta a mostrar os 4 fluxos.<br>Nota: o C4 só soube ~4 s depois do C3. O C3 perdeu o único vizinho (imediato), mas o O5 ainda tinha uma rota de reserva para o S2 "via O7" (caminho `S2>O6>O7`, aprendida antes da falha); como o S2 deixou de anunciar, essa rota só desaparece quando expira (6 s sem anúncio, D30), e só então o fluxo é dado como indisponível. Dentro do previsto (≤ 6 s).<br>📷 [`3.6-C4-S2-indisponivel.png`](capturas/cenario3/3.6-C4-S2-indisponivel.png), [`3.6-C3-sem-fluxos.png`](capturas/cenario3/3.6-C3-sem-fluxos.png), [`3.6-O5-t-sem-S2.png`](capturas/cenario3/3.6-O5-t-sem-S2.png), [`3.6-C4-l-O6-voltou.png`](capturas/cenario3/3.6-C4-l-O6-voltou.png) |
| **3.7 · Fail-safe (D58): falha do O6 com o código novo** (C3 a ver `S1/movie`, C4 a ver `S2/clip`; Ctrl+C no O6 às 17:52:31) | ✔ **S2 e C3 ficaram isolados e pediram substituto no mesmo segundo**: `isolado (sem vizinhos) -> a pedir um vizinho de substituição` → `HELLO enviado a O5` → `link de emergência com O5 criado (D58)` (17:52:31). Às 17:52:32 os fluxos já eram conhecidos de novo (o C3 voltou a ver os 4 fluxos; o S2 voltou a ver os do S1) e o S2 recebeu `ATIVAR S2/clip de O5 -> ok`.<br>✔ **C4 nem teve de pedir de novo**: só notou um buraco de ~1 s (`1,1 s sem dados de O5, mas sem reserva -> mantém a Origem (D47)`, **26 perdidos**) e continuou. PING `S2>O5>C4` (2 saltos, 2,17 ms) — pelo link de emergência.<br>✔ **C3** teve de fazer `ver` outra vez (ver nota) e depois recebe pelo O5: PING `S1>O2>O3>O5>C3` (4 saltos, 12,53 ms), 0 perdidos.<br>Nota — porque é que o C4 retomou sozinho e o C3 não: o C3 perdeu o **seu único vizinho**, por isso, no próprio C3, todas as rotas desapareceram (`deixou de estar disponível`) e o cliente desistiu do fluxo antes de o link de emergência existir. O vizinho do C4 (O5) **sobreviveu** e reparou a rota por cima: perdeu a Origem O6, tentou as reservas (D44) e, ~1 s depois, ativou o fluxo pelo novo vizinho S2 (link de emergência); o C4 não recebeu nenhum `ATIVAR_ERRO`, só uma pausa nos dados, e a D47 manteve-lhe a Origem.<br>(Também visível: o S2 arrancou com `bootstrapper inalcançável (timed out); nova tentativa em 2 s` → D53 a funcionar.)<br>📷 [`3.7-S2-C3-pedem-substituto.png`](capturas/cenario3/3.7-S2-C3-pedem-substituto.png), [`3.7-C3-C4-ping-pelo-link-emergencia.png`](capturas/cenario3/3.7-C3-C4-ping-pelo-link-emergencia.png), [`3.7-C4-retoma-sozinho-26-perdidos.png`](capturas/cenario3/3.7-C4-retoma-sozinho-26-perdidos.png) |
| **3.7b · O6 volta e o link de emergência fecha** | ✔ Com o O6 de volta, o `v` do S2 mostra os dois vizinhos: `O6` e `O5 (link de emergência, D58)` — o link **manteve-se** porque o `S2/clip` do C4 passava por ele. Depois de `parar S2/clip.Mjpeg` no C4 (18:04:05): `DESATIVAR S2/clip.Mjpeg de O5` → `sem Destinos -> deixa de enviar` → `link de emergência com O5 fechado: há vizinhos originais e nenhum fluxo passa por ele` → o S2 fica só com o O6 (topologia configurada).<br>📷 [`3.7-S2-link-emergencia-fecha.png`](capturas/cenario3/3.7-S2-link-emergencia-fecha.png) |
| **3.7c · Retoma automática (D59)** — repetição do 3.7 com o código novo, sem escrever nada nos clientes (Ctrl+C no O6 às 18:28:18) | ✔ **C3** (isolado): `indisponível de momento` → `link de emergência com O5 criado (D58)` → `à espera de que volte` → 18:28:20 fluxos conhecidos de novo via O5 → **`S1/movie.Mjpeg retomado automaticamente após 2 s (D59)`**; continua a contar (2383 → 3084 recebidos), **50 perdidos** (~2,5 s de falha).<br>✔ **C4**: desta vez o O5 respondeu `ATIVAR_ERRO … sem rota para o fluxo` (no 3.7 o O5 tinha reparado a rota antes de o erro chegar — depende da corrida entre a falha e o link de emergência do S2) → `à espera de que volte` → 18:28:20 `S2/clip` conhecido via O5 → **`retomado automaticamente após 3 s (D59)`**; **60 perdidos** (~3 s).<br>Os dois clientes recuperaram **sem nenhum comando**, qualquer que fosse a ordem dos acontecimentos. O tempo de recuperação (2–3 s) é: link de emergência (imediato) + até 2 s pelo próximo anúncio do servidor (D27) + até 1 s pela verificação da retoma (D59).<br>📷 [`3.7c-C3-C4-retoma-automatica-D59.png`](capturas/cenario3/3.7c-C3-C4-retoma-automatica-D59.png) |

## Testes realizados (Etapa 2, local com 127.0.0.x)

Topologia `topologias/etapa2-local.json`: servidores S1 (`movie.Mjpeg`,
`video2.Mjpeg`) e S2 (`outro.Mjpeg`, `clip.Mjpeg`); o C chega ao S1 pelo A
(3 saltos) ou pelo B (4 saltos, via Y); clientes D e E ligados ao C.

| Teste | Resultado |
|---|---|
| T1 · Anúncios dos 2 servidores | Todos os nós conhecem os 4 fluxos; o C guarda as duas candidatas para os fluxos do S1 (pelo A e pelo B) com atraso, saltos e caminho ✔ |
| T2 · 2.º cliente pede o mesmo fluxo | O pedido do E pára no C (já ativo); o C replica para D e E ✔ (D32) |
| T3 · Fluxo do 2.º servidor + fluxo inexistente | `S2/outro` ativado pelo B ✔; `S9/nada` recusado localmente com a lista dos disponíveis, sem mensagens na rede ✔ (D34) |
| T4 · `kill -9` na Origem (A) | O C passa de imediato à reserva B; **0 pacotes perdidos** nos clientes ✔ (D35) |
| T5 · A volta (melhor em saltos) | Ao 3.º anúncio, troca sem corte para o A: **0 perdidos**, 1 duplicado descartado ✔ (D37, D38) |
| T6 · Falha só nos dados no A (comando `x`) | O C deteta em ~1 s e passa ao B, A suspenso 10 s ✔ (D36, D45); D e E sem reserva mantêm a Origem ✔ (D47): **23 pacotes perdidos** (~1,1 s). Na nova tentativa com o A ainda avariado, a troca é cancelada **sem corte** ✔; com o A reparado, troca sem corte ✔ |
| T6 (antes da D47) | Cascata: os clientes desativaram o C e perderam 486 pacotes (~24 s) ✘ → corrigido pela D47 |
| T7 · Poda | D e E deixam de ver: o C, o A e o X podam em cadeia até ao servidor ✔ (D33) |
| T8 · Servidor S2 sai | Os fluxos do S2 desaparecem das tabelas; o cliente que via `S2/outro` recebe `ATIVAR_ERRO` e é avisado ✔ |

## Testes realizados (Etapa 1, local com 127.0.0.x — cenário 1)

| Teste | Resultado |
|---|---|
| Entrada de 4 nós por ordem O1→O4 | Cada nó liga-se apenas aos vizinhos já ativos; HELLO nos dois sentidos ✔ |
| Nó com nome inexistente (O9) | `REGISTER_ERR`, o nó termina com mensagem de erro ✔ |
| Saída limpa (SIGTERM em O3) | O2 remove O3 de imediato (`LEAVE`); bootstrapper atualizado ✔ |
| Morte abrupta (kill -9 em O4) | O2 deteta de imediato (ligação fechada); bootstrapper expira O4 ao fim de ~15–20 s ✔ |
| Nó bloqueado 9 s (SIGSTOP em O1) | O2 declara O1 morto após 6 s sem heartbeat; ao recuperar, O1 religa-se em ~1 s pelo refresh ✔ |
| Reentrada de O3 | Volta a ligar-se a O2 normalmente ✔ |

## Trabalho futuro (para o relatório)

- **Enviar logo as rotas a um vizinho novo** (decidido deixar para trabalho
  futuro, 2026-12-08): depois de um link de emergência (D58), os fluxos
  demoram 2–3 s a voltar (até 2 s pelo anúncio seguinte + até 1 s pela
  retoma, D59); se um nó enviasse as rotas que conhece a um vizinho novo, a
  recuperação baixaria para ~1 s.
- **Fragmentar as imagens na aplicação** (D61): vários pacotes RTP por
  imagem, como no RFC 2435, para que a perda de um fragmento não faça
  perder a imagem inteira.
- **Pausa no cliente** (D60): guardar as imagens recebidas enquanto está em
  pausa, sem afetar os outros clientes do mesmo fluxo.
- **Nós do overlay em PCs (uma interface) ou com IP de loopback nos routers**
  (D20, D49, teste 2.4b): evita rotas IP assimétricas (RTT/2 errado) e
  permite que uma ligação de overlay sobreviva ao corte do cabo cujo IP usa.
- **Atraso de reprodução adaptativo** (D62): ajustar o tamanho do buffer ao
  jitter medido, em vez de 5 imagens fixas.
 
- **R7 · Conteúdo do zip do código (2026-12-08):** `src/`, `topologias/`,
  `videos/` (os 4, para correr sem passos extra), `docs/` **com** as capturas
  (o registo dos testes tem 71 ligações para elas) e um `README.md` novo
  (requisitos, estrutura, como correr, comandos). Ficam de fora `ProgEx/`
  (dos docentes), `vm/`, `relatorio/` (vai em PDF à parte), o enunciado,
  `.git`, `.github` e `__pycache__`. Antes do zip, comentários e documentos
  revistos: exemplos com nomes antigos (`O1` → `S1`), "< 1 ms" → "< 2 ms",
  "suavizado (D39)" → "mediana (D55)", vídeos em `videos/`, cenário 3 com o
  comportamento da D58/D59, cabeçalho do `no.py` com a D57, D58 e D67.

## Questões em aberto

- [x] **Plano de testes finais (combinado em 2026-12-06):** os testes dos
      **cenários 1 e 2** (2 servidores) fazem-se só depois da Etapa 4, já com
      **vídeo real**, para não testar duas vezes. No fim, escolher quais dos
      testes do cenário 3 (3.1–3.7c, feitos com dados de teste) vale a pena
      repetir com vídeo.
      Estado (2026-12-08): cenário 1 com vídeo ✔ (4.1–4.3); cenário 2 com
      vídeo ✔ (2.1–2.6). Do cenário 3, o grupo escolheu repetir com vídeo
      o **3.1 + 3.3** (5 clientes com o `movie` + C4 também com o `clip`,
      numa só execução); as falhas ficam cobertas pelos testes 2.4–2.6.
      **Feito (2026-12-08):** todos os testes com vídeo concluídos.
- [x] **Cliente sem fluxo depois de uma falha (testes 3.5, 3.7):** resolvido
      pela **D59** (o cliente retoma sozinho).
- [x] **Testar a Etapa 2 no CORE**: topologia com caminhos alternativos
      (Cenário 2) e um 2.º servidor com 2 fluxos; testes com atrasos e perdas
      configurados nos links (para ver as rotas seguirem o menor atraso).
      **Feito:** cenário 3 (3.1–3.7c) e cenário 2 com vídeo (2.1–2.6:
      atraso de 100 ms, corte de link, falhas com e sem reserva).
- [x] Rever os "Detalhes de implementação da Etapa 2" (validados pelo grupo em 2026-12-08).
- [x] **2 servidores com 2 fluxos cada — obrigatório na entrega final.**
      O professor confirmou (2026-11-28) que a solução final tem de estar
      implementada e demonstrada com 2 servidores, como diz o requisito da
      pág. 3 (apesar de os cenários de teste do enunciado terem 1 servidor).
      O protocolo já suporta vários servidores (D23, D28; testado localmente
      com S1 e S2). Cenários com 2 servidores criados (D50). **Testado no CORE
      no cenário 3 (2026-12-06, teste 3.3)**: S1 e S2 ao mesmo tempo, com
      árvores cruzadas e um cliente (C4) a receber fluxos dos dois.
      **Feito também com vídeo real nos cenários 1 (4.2), 2 (2.2) e 3
      (2026-12-08).**

- [x] **Pergunta do professor (2026-11-03) — falha de um nó com tráfego:**
      respondida pelas D35 (quem assume), D36 (deteção), D37 (regresso) e
      D38 (troca sem corte). Para demonstrar é preciso uma topologia com
      caminhos alternativos (Cenário 2 ou 3).
