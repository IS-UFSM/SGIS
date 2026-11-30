# F5 · Execução e validação — spec

**Estado:** aprovado · **Data:** 2026-11-30 (com as decisões 7.8 a 7.11, tomadas ao revisar o plano)
**Spec mãe:** [`SGIS_SPEC_MVP_v0.4.md`](../SGIS_SPEC_MVP_v0.4.md), seção 5 (F5), seções 6, 7 e 9 (J-5, J-9) · **Constituição:** [`00-constituicao.md`](../00-constituicao.md) · **Depende de:** [`F3-trilhas`](../F3-trilhas/spec.md) (atividades e "visível desde a inscrição") e [`F4-inscricao`](../F4-inscricao/spec.md) (inscrições, pausa e etapas)

---

## 1. Objetivo

Fazer as trilhas andarem: cada empreendimento inscrito tem uma **execução** para cada atividade, marca o que fez, e o dono da trilha libera, valida, devolve ou reabre. A partir das execuções, o sistema calcula o **progresso** e o que está **atrasado**. É o coração do sistema: a visão do professor (F6) e as estatísticas (F9) são feitas sobre as execuções.

## 2. Requisitos cobertos

| ID | Prior. | Resumo |
|---|---|---|
| EXE-01 | M | Execuções criadas na inscrição e ao acrescentar atividade; nascem liberadas ou ocultas |
| EXE-02 | M | Prazo da execução, contado da disponibilidade e adiado pela pausa |
| EXE-03 | M | Status Pendente, Aguardando validação, Devolvida, Concluída; Atrasada calculada |
| EXE-04 | M | O empreendedor marca como concluída, com confirmação |
| EXE-05 | S | O empreendedor desfaz a marcação enquanto aguarda validação |
| EXE-06 | M | O dono valida ou devolve; devolução com comentário |
| EXE-07 | S | O dono reabre uma atividade concluída, com motivo |
| EXE-08 | M | Histórico de cada execução, nunca apagado |
| EXE-09 | M | Progresso da inscrição |
| EXE-10 | M | Minhas atividades (empreendedor) |
| EXE-11 | M | Fila de validação do dono |
| EXE-12 | M | Liberação por empreendimento |
| INS-08 | M | Na inscrição pausada, o empreendedor vê e não marca; os prazos não correm (regra da F4, aplicada aqui) |
| RN-04 | — | Quem valida é sempre o dono da trilha |
| RN-05 | — | Só o empreendedor marca |
| RN-06 | — | Atividade que exige validação só conta depois de validada |
| RN-07 | — | Atrasada é calculada, nunca gravada |
| RN-11 | — | Execuções e histórico nunca são apagados |
| RN-17 | — | Só o dono libera, uma inscrição por vez; atividade oculta não é vista, marcada, nem conta |
| TXT-01, RN-19 | — | Comentários de devolução e motivos de reabertura em texto formatado |

## 3. Regras

### 3.1 Execução
1. Uma **execução** é o andamento de uma atividade para uma inscrição. Há **no máximo uma** por par inscrição–atividade.
2. **Quando nasce** (EXE-01):
   - ao criar uma inscrição: uma execução para cada atividade **ativa** (não arquivada) da trilha;
   - ao acrescentar uma atividade a uma trilha **publicada**: uma execução para cada inscrição **ativa ou pausada** dessa trilha.
3. **Liberada ou oculta:** a execução nasce **liberada** se a atividade é visível desde a inscrição; senão, nasce **oculta** e só é liberada pelo dono (3.6).
4. Toda execução nasce **Pendente**.
5. Execuções nunca são apagadas (RN-11). Quando a inscrição termina (concluída ou cancelada), as execuções ficam como estão, congeladas, no histórico (3.3.3).
6. **Atividade arquivada** (F3): as execuções dela ficam no histórico, mas saem do progresso (3.5), de "Minhas atividades" e da fila de validação (decisão 7.4). Nenhuma ação muda essas execuções: marcar, desfazer, validar, devolver, reabrir e liberar são recusados, também por endereço direto (decisão 7.8).

### 3.2 Status

| Status | Significado |
|---|---|
| Pendente | Ainda não marcada, ou desfeita, ou reaberta |
| Aguardando validação | Marcada pelo empreendedor, esperando o dono |
| Devolvida | O dono devolveu, com comentário; o empreendedor pode marcar de novo |
| Concluída | Validada pelo dono, ou marcada numa atividade que não exige validação |

**Atrasada** não é status: é calculada (RN-07). Uma execução está atrasada quando está liberada, não está Concluída, tem prazo, e o prazo já passou. Enquanto a inscrição está pausada, nenhuma execução dela está atrasada (INS-08).

### 3.3 Transições

| Ação | Quem | De | Para | Condição |
|---|---|---|---|---|
| Marcar | Conta do empreendimento | Pendente, Devolvida | Aguardando validação; ou Concluída, se a atividade não exige validação | Inscrição **ativa**; execução **liberada**; com confirmação |
| Desfazer (S) | Conta do empreendimento | Aguardando validação | Pendente | Inscrição ativa |
| Validar | Dono da trilha | Aguardando validação | Concluída | Inscrição ativa ou pausada (3.3.3) |
| Devolver | Dono da trilha | Aguardando validação | Devolvida | Comentário obrigatório; inscrição ativa ou pausada |
| Reabrir (S) | Dono da trilha | Concluída | Pendente | Motivo obrigatório; inscrição ativa ou pausada |
| Liberar | Dono da trilha | Oculta (qualquer status) | Liberada | Ver 3.6 |

1. **Quem marca:** só a conta do empreendimento da inscrição (RN-05). Nenhum outro papel marca por ele.
2. **Dono da trilha** (RN-04): a IS nas trilhas de etapa e nas personalizadas que criou; o professor nas dele. A IS **não** valida, devolve, reabre nem libera nas trilhas de professores, mesmo com seus poderes de edição (F3, 3.3.6).
3. Validar, devolver e reabrir valem com a inscrição **ativa ou pausada**: na pausada, porque o empreendedor marcou antes da pausa. Com a inscrição concluída ou cancelada, as execuções ficam congeladas e não mudam mais (decisão 7.3).
4. Toda transição grava uma linha no histórico (3.4).
5. Uma transição fora da tabela é recusada, inclusive por endereço direto, e nada muda.

### 3.4 Histórico (EXE-08)
1. Cada execução tem um histórico com as ações **liberada, marcada, desfeita, validada, devolvida e reaberta**. Cada linha tem a ação, o autor, a data e, quando houver, o comentário ou o motivo.
2. O histórico **só recebe** linhas: nada é editado nem apagado (RN-11).
3. Quem vê a execução vê o histórico dela. O empreendedor vê o comentário da devolução e o motivo da reabertura.
4. O comentário de devolução e o motivo de reabertura são texto formatado (TXT-01), limpos no servidor (RN-19).

### 3.5 Progresso (EXE-09)
1. **Progresso da inscrição** = execuções **concluídas** de atividades **obrigatórias** ÷ execuções de atividades **obrigatórias**.
2. Entram na conta só as execuções **liberadas** de atividades **não arquivadas**. As ocultas e as das atividades arquivadas ficam de fora (RN-17).
3. *Aguardando validação* ainda **não** conta (RN-06).
4. Sem nenhuma atividade obrigatória na conta, o progresso aparece como "sem atividades obrigatórias", e não como 0% nem 100% (decisão 7.5).
5. O progresso é calculado, nunca gravado (Constituição, Art. 4.3).

### 3.6 Liberação (EXE-12, RN-17)
1. Uma execução **oculta** não aparece para o empreendimento: nem o título. Não pode ser marcada, não tem prazo e não conta no progresso.
2. **Só o dono da trilha** libera, para **uma inscrição de cada vez**, quando achar adequado. A IS não libera atividades das trilhas de professores.
3. Liberar não muda o status: a execução continua Pendente e passa a liberada, com a data da liberação.
4. Uma execução liberada **não volta** a ficar oculta. [ASSUMIDO na spec mãe]
5. Só se libera com a inscrição **ativa**. Com a inscrição pausada, o dono libera depois que a IS reativar (decisão 7.1; pendência 13 da spec mãe).
6. O dono vê, para cada inscrição da sua trilha, quais atividades estão ocultas e as libera numa tela própria ("Liberação de atividades por inscrição", seção 10 da spec mãe).
7. **Substitui a regra provisória da F3** (decisão 11.8 do plano da F3), que escondia do empreendedor as atividades com "visível desde a inscrição" desmarcado.

### 3.7 Prazo (EXE-02)
1. Se a atividade tem **prazo fixo**, o prazo da execução é essa data.
2. Se tem **prazo em dias**, o prazo é a data em que a atividade ficou **disponível** para a inscrição, somada aos dias. A data de disponibilidade é:
   - para execução que nasceu liberada: a mais recente entre a data da inscrição e a da criação da atividade;
   - para execução que nasceu oculta: a data da liberação.
3. Execução oculta não tem prazo.
4. **Pausa** (INS-08, F4 3.6): ao reativar a inscrição, o prazo em dias de cada execução ainda não concluída é **adiado** pelo número de dias em que ela ficou pausada. Várias pausas se somam.
5. O **prazo fixo não é adiado** pela pausa (decisão 7.2; pendência 12 da spec mãe). Durante a pausa nada fica atrasado (INS-08), mas, ao reativar, uma execução cujo prazo fixo já passou aparece como atrasada.

### 3.8 Telas
1. **Detalhe da trilha, para o empreendedor:** as atividades liberadas, em ordem, cada uma com status, prazo, "atrasada" quando for o caso, o comentário da última devolução e o botão "Marcar como concluída". Mostra o progresso da inscrição.
2. **Minhas atividades** (EXE-10): as execuções liberadas de todas as inscrições ativas e pausadas do empreendimento, ordenadas por prazo (sem prazo por último), com os filtros Pendentes, Devolvidas, Concluídas e Atrasadas.
3. **Fila de validação** (EXE-11): as execuções aguardando validação nas trilhas de que o usuário é dono, da mais antiga para a mais nova (pela data da marcação), com acesso a validar e devolver.
4. **Liberação de atividades por inscrição:** para o dono, as inscrições da trilha e as atividades ocultas de cada uma, com o botão "Liberar".
5. **Detalhe da execução:** atividade, status, prazo e histórico (3.4). O dono valida, devolve e reabre daqui.
6. Na inscrição **pausada**, o empreendedor vê as atividades e o aviso de que a inscrição está pausada, sem o botão de marcar (INS-08).

### 3.9 Quem vê
| Quem | Vê |
|---|---|
| Conta do empreendimento | As execuções **liberadas** das inscrições do próprio empreendimento |
| Professor | As execuções das inscrições que ele vê (F3, 3.6; F4): todas, inclusive ocultas, nas suas trilhas; nas outras trilhas dos empreendimentos que atende, em leitura |
| IS | Todas |
| Admin | Nenhuma (RN-16) |

## 4. Critérios de aceite

**Execuções**
- **A-01 (EXE-01, J-4):** *Dado* uma trilha publicada com três atividades ativas e uma arquivada, *quando* a IS inscreve A, *então* A tem três execuções Pendentes, uma por atividade ativa.
- **A-02 (EXE-01):** *Dado* uma trilha publicada com A ativa, B pausada e C cancelada, *quando* o dono acrescenta uma atividade, *então* A e B ganham uma execução dela, e C não.
- **A-03 (EXE-01, EXE-12, J-9):** *Dado* uma trilha com quatro atividades, das quais só as duas primeiras são visíveis desde a inscrição, *quando* a IS inscreve A, *então* A vê só as duas primeiras, e as outras duas existem como execuções ocultas.

**Marcar e desfazer**
- **A-04 (EXE-04, J-5):** *Dado* uma atividade que exige validação, *quando* a conta de A a marca e confirma, *então* ela fica Aguardando validação e o progresso não muda.
- **A-05 (EXE-04):** *Dado* uma atividade que não exige validação, *quando* a conta de A a marca, *então* ela fica Concluída e o progresso sobe.
- **A-06 (EXE-04, INS-08):** *Dado* uma inscrição pausada, *então* o botão de marcar não aparece, e uma marcação forjada é recusada.
- **A-07 (EXE-12, J-9):** *Dado* uma execução oculta, *quando* a conta de A tenta marcá-la por endereço direto, *então* o sistema recusa, e a resposta não mostra o título da atividade.
- **A-08 (RN-05):** *Dado* a IS, um professor ou a conta de B, *quando* tenta marcar uma execução de A, *então* o acesso é negado.
- **A-09 (EXE-05, S):** *Dado* uma execução Aguardando validação, *quando* a conta de A desfaz, *então* ela volta a Pendente. *Dado* uma execução Concluída, *então* não há como desfazer.

**Validar, devolver e reabrir**
- **A-10 (EXE-06, J-5):** *Dado* uma execução Aguardando validação, *quando* o dono devolve sem comentário, *então* o sistema recusa. *Com* comentário, *então* ela fica Devolvida e a conta de A vê o comentário. *Quando* A marca de novo e o dono valida, *então* ela fica Concluída e o progresso é recalculado.
- **A-11 (RN-04, J-5):** *Dado* um professor que não é dono da trilha, ou a IS numa trilha de professor, *quando* tenta validar, devolver ou reabrir, *então* o acesso é negado.
- **A-12 (EXE-07, S):** *Dado* uma execução Concluída, *quando* o dono reabre sem motivo, *então* o sistema recusa. *Com* motivo, *então* ela volta a Pendente e A vê o motivo.
- **A-12b (3.3.3):** *Dado* uma execução Aguardando validação numa inscrição pausada, *quando* o dono valida, *então* ela fica Concluída. *Dado* a mesma execução numa inscrição concluída ou cancelada, *quando* o dono tenta validar, devolver ou reabrir, *então* o sistema recusa e nada muda.
- **A-13 (TXT-01, RN-19):** *Dado* um comentário de devolução com negrito e `<script>`, *então* a conta de A vê o negrito, e o `<script>` foi removido antes de gravar.

**Histórico**
- **A-14 (EXE-08, J-5):** *Dado* uma execução marcada, devolvida, marcada de novo e validada, *então* o histórico mostra as quatro ações em ordem, com autor, data e o comentário da devolução. *Então* não existe tela nem rota para editar ou apagar uma linha do histórico.

**Liberação**
- **A-15 (EXE-12, J-9):** *Dado* A e B inscritos, com a terceira atividade oculta, *quando* o dono a libera para A, *então* A a vê, com prazo contado da data da liberação, e B continua sem vê-la.
- **A-16 (EXE-12, RN-17, J-9):** *Dado* um professor que não é dono da trilha, ou a IS numa trilha de professor, *quando* tenta liberar, *então* o acesso é negado.
- **A-17 (3.6.4):** *Dado* uma execução liberada, *então* não há como ocultá-la de novo.
- **A-18 (3.6.5):** *Dado* uma inscrição pausada, *quando* o dono tenta liberar uma atividade dela, *então* o sistema recusa.

**Prazo e atraso**
- **A-19 (EXE-02):** *Dado* uma atividade com prazo de 10 dias criada antes da inscrição, *quando* A é inscrito no dia 1, *então* o prazo é o dia 11. *Dado* uma atividade com 10 dias acrescentada no dia 5, *então* o prazo dela para A é o dia 15.
- **A-20 (EXE-03, RN-07):** *Dado* uma execução Pendente com prazo vencido, *então* ela aparece como atrasada, e nenhum campo grava "atrasada". *Quando* é concluída, *então* deixa de estar atrasada.
- **A-21 (INS-08, F4 A-18b):** *Dado* uma atividade com prazo em 10 dias, *quando* a IS pausa a inscrição por 5 dias e reativa, *então* o prazo passa a ser 15 dias depois do início, e a atividade não aparece como atrasada durante a pausa. *Dado* duas pausas de 3 e 4 dias, *então* o prazo é adiado em 7 dias.
- **A-21b (3.7.5):** *Dado* uma atividade com prazo fixo no dia 10, *quando* a inscrição fica pausada do dia 5 ao dia 12, *então* o prazo continua sendo o dia 10: durante a pausa a atividade não aparece como atrasada, e depois de reativar aparece.

**Progresso**
- **A-22 (EXE-09, J-9):** *Dado* quatro atividades obrigatórias, duas ocultas, *quando* uma das liberadas é concluída, *então* o progresso é 1 de 2 (50%). *Quando* uma oculta é liberada, *então* passa a 1 de 3.
- **A-23 (EXE-09):** *Dado* uma atividade obrigatória concluída que é arquivada, *então* ela sai do progresso, e a execução continua no histórico.
- **A-24 (3.5.4):** *Dado* uma inscrição sem nenhuma atividade obrigatória liberada, *então* o progresso aparece como "sem atividades obrigatórias".

**Listas**
- **A-25 (EXE-10):** *Dado* a conta de A com execuções em duas trilhas, *quando* abre "Minhas atividades" e filtra por Atrasadas, *então* vê só as liberadas e atrasadas de A, ordenadas por prazo, e nenhuma de B.
- **A-27 (3.1.6):** *Dado* uma execução de atividade arquivada, *quando* a conta do empreendimento tenta marcá-la ou o dono tenta validar, devolver, reabrir ou liberar, inclusive por endereço direto, *então* o sistema recusa e nada muda.
- **A-26 (EXE-11):** *Dado* o professor X, dono de uma trilha com duas execuções aguardando validação, *quando* abre a fila, *então* vê as duas, da mais antiga para a mais nova, e nenhuma das trilhas de outro professor. *Dado* a IS, *então* a fila dela tem só as trilhas de etapa e as personalizadas da IS.

## 5. Fora de escopo

- **Conclusão automática da inscrição** quando o progresso chega a 100% (F4, decisão 7.2): a IS continua concluindo à mão as personalizadas, e as de etapa concluem ao avançar (decisão 7.9).
- **Início do empreendedor** com as próximas atividades e as devoluções (seção 10 da spec mãe): fica para uma revisão de spec. Até lá, "Minhas atividades" cumpre esse papel (decisão 7.10).

- Upload de evidências ou arquivos na marcação (pendência 3 da spec mãe: o MVP sai sem upload).
- Notificações por e-mail.
- Painel do professor e situação do empreendimento (*Em dia*, *Atenção*): **F6**.
- Contagens e taxas para a IS: **F9**.
- Liberar uma atividade para todos os inscritos de uma vez (pendência 11 da spec mãe).
- Desistir de inscrição pausada (F4, 7.12).

## 6. Situação atual

- Não existem execuções, histórico, progresso, "Minhas atividades", fila de validação nem liberação.
- A F3 v0.5 (rascunho do plano, decisão 11.8) prevê esconder do empreendedor as atividades com "visível desde a inscrição" desmarcado até esta feature. A liberação daqui substitui esse filtro.
- A F4 guarda `pausado_em` e `reativado_em` só da pausa **mais recente** (F4, 3.5.4). Para somar várias pausas (3.7.4), é preciso saber quanto durou cada uma. O plano desta feature decide como (por exemplo, acumulando os dias de pausa na própria inscrição ou ajustando o prazo das execuções a cada reativação).

## 7. Dúvidas abertas

| # | Pergunta | Proposta ou decisão |
|---|---|---|
| 7.1 | Enquanto a IS mantém a inscrição **pausada**, o dono da trilha pode **liberar** para esse empreendimento uma atividade que ainda está oculta? Exemplo: A está pausado; o professor quer deixar a próxima atividade já visível para quando A voltar. (pendência 13 da spec mãe) | **Decidido** (2026-11-30): não. O dono libera só depois que a IS reativar a inscrição |
| 7.2 | O adiamento da pausa vale também para o prazo fixo? | **Decidido** (2026-11-30): não. O prazo fixo não é adiado; só o prazo em dias |
| 7.3 | O dono valida, devolve ou reabre com a inscrição concluída ou cancelada? | **Decidido** (2026-11-30): não. Com a inscrição encerrada, as execuções ficam congeladas. Com a inscrição pausada, sim |
| 7.4 | Atividade arquivada: as execuções dela somem de "Minhas atividades" e da fila? | **Decidido** (2026-11-30): sim. Ficam só no histórico da inscrição |
| 7.5 | Como o progresso aparece sem atividade obrigatória? | **Decidido** (2026-11-30): "Sem atividades obrigatórias" |
| 7.6 | A marcação pede algum texto do empreendedor? | **Decidido** (2026-11-30): não no MVP. Só a confirmação |
| 7.7 | Reabrir (S) e desfazer (S) entram nesta feature? | **Decidido** (2026-11-30): sim, como as últimas tarefas |
| 7.8 | As execuções de atividade arquivada ainda mudam de status por endereço direto? (plano, 12.1) | **Decidido** (2026-11-30): não. Todas as ações são recusadas (3.1.6, A-27) |
| 7.9 | A inscrição é concluída automaticamente com 100% de progresso? (plano, 12.2) | **Decidido** (2026-11-30): não nesta feature (seção 5) |
| 7.10 | O Início do empreendedor, com próximas atividades e devoluções, é desta feature? (plano, 12.3) | **Decidido** (2026-11-30): não; fica para uma revisão de spec (seção 5) |
| 7.11 | Na implantação, as inscrições antigas podem aparecer com prazos já vencidos? (plano, 12.4) | **Decidido** (2026-11-30): sim, o atraso é real. A IS é avisada antes do deploy |
