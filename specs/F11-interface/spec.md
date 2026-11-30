# F11 · Interface — spec

**Estado:** aprovado · **Data:** 2026-11-30
**Spec mãe:** [`SGIS_SPEC_MVP_v0.4.md`](../SGIS_SPEC_MVP_v0.4.md), seções 2, 10 e 11 · **Constituição:** [`00-constituicao.md`](../00-constituicao.md) · **Diagnóstico:** [`diagnostico-interface.md`](../diagnostico-interface.md) · **Identidade visual:** [Manual da Identidade Visual da Incubadora Social da UFSM](https://www.ufsm.br/pro-reitorias/pre/incubadora-social/identidade-visual) (2018) · **Depende de:** nada; vale para as telas que já existem (F0 a F4) e para as que vierem depois

---

## 1. Objetivo

Dar ao sistema uma interface **coerente, utilizável no celular e acessível**, com a **identidade visual da Incubadora Social**. Hoje cada tela resolve sozinha a largura, a navegação, os botões, os status e as mensagens. O resultado é um sistema que muda de cara a cada clique, quebra no celular e é difícil de usar pelo teclado (ver o [diagnóstico](../diagnostico-interface.md)).

Esta feature **não cria funcionalidade nem muda regra de negócio**. Ela cumpre os requisitos não funcionais de interface da spec mãe nas telas que já existem e define o padrão que as telas das próximas features (F5 a F10) seguem.

## 2. Requisitos cobertos

| ID | Prior. | Resumo |
|---|---|---|
| RNF-04 | M | Telas do empreendedor utilizáveis em celular |
| RNF-05 | M | Contraste, navegação por teclado, status que não dependem só de cor |
| RNF-06 | M | Listas paginadas (a parte de desempenho, "até 3 s", não é tratada aqui) |
| RNF-07 | M | Interface toda em pt-BR |
| RNF-01 | M | Só a parte que passa pelo cabeçalho: sair do sistema protegido contra CSRF |
| Seção 2 | — | Vocabulário: os rótulos das telas usam os termos da spec |
| Seção 10 | — | As telas que já existem, por papel |

**Fica para outras features:** o Início com banners é da **F10** (BAN-03). O painel do professor e a fila de validação são da **F5/F6**. As estatísticas são da **F9**. Essas telas nascem já seguindo as regras desta spec.

## 3. Regras

### 3.1 Consistência entre telas (RNF-09)
1. Toda tela autenticada tem a **mesma estrutura**: cabeçalho, área de conteúdo e, quando houver, mensagens do sistema, sempre no mesmo lugar.
2. A área de conteúdo tem **uma largura para listas e painéis** e **outra para formulários**. Nenhuma tela escolhe uma largura própria.
3. Elementos do mesmo tipo têm a mesma aparência em todas as telas:
   - **ação principal**, **ação secundária** e **ação perigosa** (cancelar, arquivar, remover, desativar);
   - **campo de formulário** e **mensagem de erro do campo**;
   - **selo de status**;
   - **cartão**, **tabela** e **lista vazia**.
4. A mesma informação tem a mesma cor e o mesmo texto em qualquer tela. Por exemplo, "Ativa" é sempre o mesmo selo, na lista de inscrições, no perfil e em "Minhas trilhas".

### 3.2 Navegação (RNF-09)
1. O cabeçalho mostra, para cada papel, só os **destinos** desse papel: as áreas da seção 10 que já existem. Ações como "Nova trilha" ficam dentro da tela correspondente, não no menu.
2. O item do menu da área atual aparece **marcado**, de forma visível e também para leitores de tela.
3. Toda tela abaixo de uma área tem um caminho de volta para **a área de onde veio**, e não para o Início. Por exemplo, o detalhe de uma trilha volta para a lista de trilhas daquele papel.
4. O nome de quem está logado e o acesso a "Minha conta" e "Sair" ficam sempre ao alcance, também no celular.
5. **Sair** é uma ação enviada por formulário, e não um link: abrir uma página ou imagem não pode encerrar a sessão de ninguém (RNF-01, proteção CSRF).

### 3.3 Mensagens e confirmações (RNF-09)
1. Toda mensagem do sistema (sucesso, aviso ou erro de uma ação) aparece na **primeira tela exibida depois da ação**, qualquer que seja essa tela.
2. Erros de formulário aparecem **junto ao campo**, e o campo com erro fica destacado. Quando o formulário tem erro, a tela também avisa no topo que há campos a corrigir.
3. Toda ação irreversível ou que a spec manda confirmar usa **um único padrão de confirmação**. O padrão diz **o que vai acontecer** e **o que não poderá ser desfeito**, e nomeia o botão com a ação ("Arquivar trilha"), não com "OK".
   - Isso vale para: arquivar trilha, apagar ou arquivar atividade, concluir ou cancelar inscrição, desistir de inscrição (F4, INS-12), avançar etapa, remover contato e a confirmação das alterações da IS em trilha alheia (F3, TRL-07).
   - O padrão muda só a apresentação. Onde a spec da feature exige que a confirmação seja checada no servidor, como em TRL-07, essa checagem continua.
4. Uma ação perigosa nunca fica colada à ação comum de forma que um toque no celular acerte a errada.

### 3.4 Celular (RNF-04)
1. Em uma tela de **360 px** de largura, **nenhuma página** rola na horizontal, para nenhum papel. O cabeçalho recolhe o menu num botão. (decisão 7.6)
2. As telas do **empreendedor** (seção 10: Minhas trilhas, Detalhe da trilha, Meu empreendimento, Minha conta) ficam **inteiramente utilizáveis** em 360 px: todo o conteúdo e todas as ações aparecem sem zoom e sem rolagem horizontal.
3. Nas telas da IS e do professor, uma tabela larga pode rolar na horizontal **dentro do próprio quadro**, desde que a página não role (decisão 7.6).
4. Botões e links de ação têm área de toque de pelo menos **24 × 24 px**, com espaço entre ações vizinhas. É o mínimo do WCAG 2.2 AA (decisão 7.7).

### 3.5 Acessibilidade (RNF-05)

**Referência** (decisão 7.7): **WCAG 2.2 nível AA**, que é a base da ABNT NBR 17225:2025, mais os atalhos do eMAG que o portal da UFSM usa (3.5.7).
1. **Contraste:** texto comum tem contraste de pelo menos **4,5 : 1** com o fundo. Texto grande, ícones e bordas de campos têm pelo menos **3 : 1**.
2. **Teclado:** toda ação pode ser feita só pelo teclado, na ordem visual da tela. O elemento em foco tem um **indicador de foco bem visível** em todos os campos, botões e links.
3. **Status sem depender de cor:** todo selo de status tem **texto**. A cor só reforça (já exigido nos planos da F2, F3 e F4).
4. **Rótulos:** todo campo tem rótulo visível. Todo botão só com ícone tem nome acessível.
5. **Tamanho do texto:** o texto de leitura (conteúdo, rótulos e botões) não é menor que **14 px**. Textos menores só para metadados secundários (datas, contagens).
6. A estrutura da página é navegável por leitor de tela: um título principal por página, a área de navegação e a de conteúdo identificadas, e o idioma da página em pt-BR.
7. **Atalhos do eMAG**, os mesmos do portal da UFSM: **Alt + 1** leva ao início do conteúdo principal e **Alt + 2** ao menu principal. Toda página tem também um link "Ir para o conteúdo", que aparece ao receber o foco.

### 3.6 Listas paginadas (RNF-06)
1. Toda lista que cresce com o uso (contas, empreendimentos, trilhas, inscrições) é **paginada**, com **20 itens por página** (decisão 7.2).
2. A paginação mantém os filtros escolhidos ao trocar de página.
3. A tela mostra o total de itens encontrados e em que página se está.

### 3.7 Idioma e vocabulário (RNF-07, seção 2)
1. Nenhum texto da interface aparece em outro idioma, inclusive os textos que vêm prontos do framework. Por exemplo, a opção vazia das listas de seleção hoje mostra "- Select an option -".
2. Os rótulos usam o vocabulário da seção 2 da spec mãe. Os casos encontrados no diagnóstico estão em **7. Dúvidas abertas**.

### 3.8 Listas vazias (RNF-09)
1. Uma lista sem itens diz **por que está vazia**: sem cadastros ou sem resultados para o filtro.
2. Quando o papel puder resolver, a lista vazia diz **o que fazer** em seguida. Por exemplo: "Nenhuma trilha ainda. Crie a primeira."

### 3.9 Identidade visual da Incubadora Social
1. A aparência do sistema segue o **Manual da Identidade Visual da Incubadora Social da UFSM** (2018), publicado na página de identidade visual da IS.
2. **Marca:**
   - O cabeçalho e a tela de login mostram a **marca da IS** (símbolo + "Incubadora Social UFSM"), sempre a partir dos arquivos oficiais, sem redesenhar.
   - A marca fica sobre **fundo branco**, como o manual pede para a aplicação preferencial.
   - Na tela, a marca nunca fica menor que o mínimo digital do manual: **101 × 29 px** na versão horizontal e **83 × 54 px** na outra versão.
   - Valem as proibições do manual: não aplicar sobre fundo de tom próximo ao do símbolo, nem sobre textura ou degradê; não alterar nem inverter as cores; não distorcer; não mudar a proporção entre símbolo e texto.
3. **Cores:** as cores da interface vêm das **cores institucionais** do manual (roxo, rosa, vermelho, laranja, amarelo, amarelo-verde, verde claro, verde escuro, azul escuro e azul claro).
4. **A acessibilidade prevalece sobre a paleta** (3.5.1). Contraste de cada cor sobre fundo branco:

   | Cor | Contraste | Uso |
   |---|---|---|
   | Azul escuro `#00008F` | 15,0 : 1 | Qualquer uso |
   | Roxo `#4000FF` | 7,9 : 1 | Qualquer uso |
   | Verde escuro `#127D09` | 5,3 : 1 | Qualquer uso |
   | Vermelho `#FF0000` | 4,0 : 1 | Texto grande, ícones e bordas |
   | Laranja `#FF330D` | 3,7 : 1 | Texto grande, ícones e bordas |
   | Rosa `#FF26FF` | 3,0 : 1 | Texto grande, ícones e bordas |
   | Azul claro, verde claro, amarelo-verde, amarelo | 1,1 a 1,7 : 1 | Só decoração e fundos claros, **nunca** texto, borda de campo ou indicador de foco |

5. **Tipografia:** a fonte institucional da IS e da UFSM é a **ZapfHumnst BT**, que aparece na marca. No texto da interface, usa-se uma fonte livre e legível, de uma só família; a ZapfHumnst BT fica só na marca, que já vem na imagem oficial (decisão 7.11).

## 4. Critérios de aceite

**Consistência e navegação**
- **A-01 (3.1.1):** *Dado* qualquer tela autenticada, de qualquer papel, *então* ela tem o cabeçalho, a área de conteúdo e a área de mensagens do layout comum.
- **A-02 (3.2.1, 3.2.2):** *Dado* um usuário de cada papel, *quando* abre uma tela de uma área do menu, *então* o menu mostra só os destinos do papel dele, e exatamente um item aparece marcado como atual, inclusive para leitores de tela.
- **A-03 (3.2.3):** *Dado* o empreendedor no detalhe de uma trilha, *quando* usa o caminho de volta, *então* chega a "Minhas trilhas", e não ao Início. O mesmo vale para a IS no detalhe de trilha (volta a "Trilhas") e no formulário de nova trilha.
- **A-04 (3.2.5, RNF-01):** *Dado* um usuário logado, *quando* abre o endereço de saída por um link ou uma imagem (GET), *então* a sessão **continua**. *Quando* usa o botão "Sair", *então* a sessão é encerrada e ele vai para o login.

**Mensagens e confirmações**
- **A-05 (3.3.1):** *Dado* uma ação que gera mensagem de sucesso, em qualquer tela, *quando* o sistema redireciona, *então* a mensagem aparece na tela seguinte.
- **A-06 (3.3.2):** *Dado* um formulário enviado com campo obrigatório vazio, *então* a tela mostra um aviso no topo, o erro junto ao campo e o campo destacado, e nada é salvo.
- **A-07 (3.3.3):** *Dado* cada ação listada em 3.3.3, *quando* o usuário a inicia, *então* vê a confirmação no padrão único, com o que vai acontecer e um botão nomeado com a ação. *Quando* desiste, *então* nada muda.

**Celular**
- **A-08 (3.4.1, RNF-04):** *Dado* uma tela de 360 px, *quando* qualquer papel abre qualquer tela que já existe, *então* a página não rola na horizontal, e o menu, "Minha conta" e "Sair" ficam acessíveis pelo botão do menu.
- **A-09 (3.4.2, RNF-04):** *Dado* o empreendedor numa tela de 360 px, *então* em Minhas trilhas, no detalhe da trilha, em Meu empreendimento e em Minha conta ele lê todo o conteúdo e alcança todas as ações sem zoom.
- **A-10 (3.4.3):** *Dado* a IS na lista de empreendimentos numa tela de 360 px, *então* a página não rola na horizontal. Se a tabela for mais larga, só ela rola, dentro do quadro.

**Acessibilidade**
- **A-11 (3.5.1, RNF-05):** *Dado* o conjunto de cores do sistema, *então* toda combinação de texto e fundo usada atinge 4,5 : 1, e a de elementos grandes, ícones e bordas de campos atinge 3 : 1.
- **A-12 (3.5.2, RNF-05):** *Dado* o login, o cadastro de usuário, a inscrição em trilha e a edição de contato, *quando* o usuário os percorre só com o teclado, *então* completa a ação, e o foco fica visível a cada passo.
- **A-13 (3.5.3, RNF-05):** *Dado* qualquer selo de status (inscrição, trilha, conta, empreendimento, contato responsável ou provisório), *então* o estado está escrito em texto.
- **A-14 (3.5.4):** *Dado* qualquer formulário, *então* todo campo tem rótulo associado, e todo botão só com ícone tem nome acessível.

**Listas**
- **A-15 (3.6, RNF-06):** *Dado* 45 empreendimentos e o filtro "ativos", *quando* a IS abre a lista, *então* vê 20 itens, o total encontrado e a página 1 de 3. *Quando* vai para a página 2, *então* o filtro continua aplicado.
- **A-16 (3.8):** *Dado* uma lista sem resultados para o filtro escolhido, *então* a tela diz que não há resultados para o filtro e oferece limpar os filtros.

**Idioma**
**Identidade visual**
- **A-18 (3.9.2):** *Dado* o cabeçalho e a tela de login, *então* mostram a marca oficial da IS sobre fundo branco, sem distorção e não menor que o mínimo digital do manual.
- **A-19 (3.9.3, 3.9.4):** *Dado* o conjunto de cores do sistema, *então* as cores de marca vêm das cores institucionais da IS, e nenhuma cor clara da tabela 3.9.4 é usada em texto, borda de campo ou indicador de foco.
- **A-20 (3.5.7):** *Dado* qualquer tela, *quando* o usuário tecla Alt + 1, *então* o foco vai para o início do conteúdo principal. *Quando* tecla Alt + 2, *então* o foco vai para o menu.

**Idioma**
- **A-17 (3.7.1, RNF-07):** *Dado* qualquer tela com lista de seleção, *então* a opção vazia está em português, e nenhuma tela mostra "Select an option".

## 5. Fora de escopo

- **Funcionalidade nova** de qualquer tipo: telas, campos, filtros ou ações que a spec mãe não prevê. Se a revisão de uma tela mostrar que falta algo, isso vira pendência na spec da feature dona.
- **Início com banners** (F10). Esta feature só cuida de que o Início que existe hoje siga o layout comum.
- **A marca do Hub de Inovação Social** (Hub IS UFSM), que tem manual próprio: o sistema usa só a marca da Incubadora Social.
- **Recursos de acessibilidade além do WCAG** que o portal da UFSM oferece, como a opção de alto contraste e o tradutor de Libras (VLibras). Fora do MVP (decisão 7.12).
- **Desempenho** ("telas em até 3 s", RNF-06): fica para quando houver dados reais.
- **Modo escuro**, temas e preferências de exibição.
- O comportamento do mini editor (TXT-01), já definido na F2. Ele só passa a seguir as cores e o foco do padrão comum.

## 6. Situação atual (do [`diagnostico-interface.md`](../diagnostico-interface.md))

- **Celular:** o cabeçalho estoura a largura em 375 px para todos os papéis. "Minha conta" e "Sair" saem da tela (contraria RNF-04).
- **Inglês na interface:** "- Select an option -" nos selects de Inscrições (contraria RNF-07).
- **Foco:** foco de teclado quase invisível nos campos e sem estilo próprio em links e botões (contraria RNF-05).
- **Padronização:** não há layout comum. Há 19 variações de botão principal, 6 larguras de página e mensagens exibidas só em 9 telas.
- **Confirmações:** dois padrões diferentes.
- **Navegação:** o menu não marca a área atual, e o "voltar" é diferente em cada tela.
- **Paginação:** não há em nenhuma lista.
- **Texto:** 91 usos de texto de 12 px e textos cinza abaixo do contraste mínimo.
- **Sair:** a saída funciona por GET, a partir de um link.
- **Identidade:** a interface usa um verde próprio (`#1a6b4f`), que não está entre as cores institucionais da IS, e um quadrado com "SGIS" no lugar da marca.
- **O que já atende:** selos com texto nas telas da F2, F3 e F4; erros junto ao campo; rótulos nos formulários; botão de mostrar senha acessível; páginas 403 e 404 próprias.

## 7. Dúvidas abertas

| # | Pergunta | Proposta ou decisão |
|---|---|---|
| 7.1 | A IS tem identidade visual que o sistema deve seguir? | **Decidido** (2026-11-30): sim, o manual de 2018 da página de identidade visual da IS (3.9) |
| 7.2 | Quantos itens por página nas listas (3.6.1)? | **Decidido** (2026-11-30): 20 |
| 7.3 | O botão "+ Novo empreendedor", na lista de Empreendimentos, cria a conta e o empreendimento juntos (ACE-05). Qual é o rótulo, segundo o vocabulário? | **Decidido** (2026-11-30): "Novo empreendimento", porque é a lista de empreendimentos e o formulário cria os dois |
| 7.4 | O cadastro de usuário chama o campo `papel` de "Perfil". Usar "Papel", como a seção 2? | **Decidido** (2026-11-30): Sim, "Papel". "Perfil" já é a tela do empreendimento |
| 7.5 | O empreendedor deve ver o estado "Publicada" da trilha? É um estado de gestão; para ele, toda trilha em que está inscrito já está publicada | **Decidido** (2026-11-30): Não mostrar o estado da trilha para o empreendedor, só o da inscrição dele |
| 7.6 | O critério de celular (3.4.1) vale para todos os papéis ou só para o empreendedor, como diz RNF-04? | **Decidido** (2026-11-30): Todos, quanto a não rolar na horizontal. "Inteiramente utilizável" só para o empreendedor |
| 7.7 | Qual é a referência de acessibilidade de RNF-05 (3.5)? O portal da UFSM cita o **WCAG** e o **eMAG** (Portaria nº 3/2007). A **ABNT NBR 17225:2025** é a norma brasileira atual, feita a partir do WCAG 2.2 | **Decidido** (2026-11-30): **WCAG 2.2 nível AA**, que atende na prática a NBR 17225, mais os atalhos do eMAG que o portal da UFSM usa (3.5.7). A spec mãe cita essa referência em RNF-05 desde a v0.5.4 |
| 7.8 | As regras marcadas [ASSUMIDO] em 3.1, 3.2, 3.3 e 3.8 vão para a spec mãe como um requisito novo (por exemplo, RNF-09 "Interface consistente")? | **Decidido** (2026-11-30): Sim, um RNF curto na spec mãe, detalhado aqui |
| 7.9 | O número da feature. F0 é a outra feature transversal, e F1 a F10 são da spec mãe | **Decidido** (2026-11-30): F11, como está neste rascunho |
| 7.10 | O Início da IS mostra hoje um aviso "em fase de implantação" com quatro atalhos. Até a F10, o que fica? | **Decidido** (2026-11-30): Os atalhos para as áreas da IS, sem o aviso |
| 7.11 | Qual fonte usar no texto da interface? A ZapfHumnst BT é da Bitstream, só para baixar no site da UFSM, e não há licença clara para uso na web | **Decidido** (2026-11-30): Na marca, a ZapfHumnst BT, que já vem na imagem oficial. No texto, uma fonte livre e legível de uma só família |
| 7.12 | O sistema oferece alto contraste e o VLibras, como o portal da UFSM? | **Decidido** (2026-11-30): Não no MVP. O contraste AA já é exigido, e o VLibras seria um script externo, que precisaria de justificativa no `plan.md` |
| 7.13 | A marca da IS tem duas versões no manual (horizontal e outra). Qual vai no cabeçalho e qual no login? | **Decidido** (2026-11-30): Horizontal no cabeçalho; a outra no login |
| 7.14 | Qual cor institucional é a cor principal das ações, como botões e links? | **Decidido** (2026-11-30): Azul escuro `#00008F` para ações e o roxo como destaque. As cores claras ficam em detalhes decorativos |
