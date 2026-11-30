# F9 · Estatísticas da IS — spec

**Estado:** aprovado · **Data:** 2026-11-30
**Spec mãe:** [`SGIS_SPEC_MVP_v0.4.md`](../SGIS_SPEC_MVP_v0.4.md), seção 5 (F9), seções 6 e 10 · **Constituição:** [`00-constituicao.md`](../00-constituicao.md) · **Depende de:** [`F5-execucao`](../F5-execucao/spec.md) (execuções, atraso e fila de validação); usa dados de F1, F2 e F4

---

## 1. Objetivo

Dar à IS uma visão geral do programa de incubação numa única tela: quantas contas, empreendimentos e inscrições existem, como as atividades estão andando e onde a validação está parada. Os números ajudam a IS a decidir onde agir e a prestar contas do trabalho.

## 2. Requisitos cobertos

| ID | Prior. | Resumo |
|---|---|---|
| EST-01 | M | Painel da IS: contas, empreendimentos, inscrições, atividades e fila de validação |
| EST-02 | S | Quadro por professor: trilhas, empreendimentos atendidos, atividades aguardando validação |
| EST-03 | C | Gráficos |

## 3. Regras

### 3.1 Painel da IS (EST-01)
O painel mostra, sempre com os dados do momento em que é aberto:

| Bloco | Números |
|---|---|
| **Contas** | Quantidade por papel (IS, professor, empreendedor) e por situação (ativa, desativada). O admin não entra [ASSUMIDO] |
| **Empreendimentos** | Ativos e desativados; ativos por etapa atual (Pré-incubação, Incubação, Desincubação, sem etapa) e quantos concluíram a incubação |
| **Inscrições** | Por trilha: quantas ativas, pausadas, concluídas e canceladas, com a desistência separada do cancelamento pela IS (F4, 3.5.5) |
| **Atividades** | Execuções por status (Pendente, Aguardando validação, Devolvida, Concluída), quantas estão atrasadas e a **taxa geral de conclusão** |
| **Fila de validação** | Quantas execuções aguardam validação, no total, e a **idade da mais antiga** (em dias desde a marcação) |

1. **Taxa geral de conclusão** = execuções concluídas de atividades obrigatórias ÷ execuções de atividades obrigatórias, com as mesmas exclusões do progresso (F5, 3.5): só execuções liberadas, de atividades não arquivadas. Entram as inscrições ativas e pausadas (decisão 7.1).
2. **Atrasadas** segue a definição da F5 (RN-07): calculada, nunca gravada, e sem contar inscrições pausadas.
3. Todos os números são **calculados** na hora, nunca gravados (Constituição, Art. 4.3).
4. Cada número leva, quando existe, à lista correspondente. Por exemplo, "empreendimentos em Incubação" leva à lista de empreendimentos filtrada por essa etapa.

### 3.2 Quadro por professor (EST-02, prioridade S)
1. Uma linha por **professor ativo**, com:
   - quantas trilhas ele tem, por estado (rascunho, publicada, arquivada);
   - quantos empreendimentos ele atende (RN-03);
   - quantas execuções aguardam a validação dele, e a idade da mais antiga.
2. Ordenado pela quantidade aguardando validação, da maior para a menor.

### 3.3 Gráficos (EST-03, prioridade C)
1. Só se sobrar tempo. Se entrar: empreendimentos por etapa e execuções por status, com os números também em texto ou tabela ao lado (RNF-05).

### 3.4 Como cada número é calculado
1. **Todo número** do painel e do quadro por professor tem, junto dele, a explicação de **como é calculado**: o que entra, o que fica de fora e a data de referência. Exemplo, para a taxa de conclusão: "Atividades obrigatórias concluídas ÷ atividades obrigatórias, nas inscrições ativas e pausadas. Não contam atividades ocultas nem arquivadas."
2. A explicação é **texto na página**, que se abre num controle "Como é calculado" junto do número. Ela não depende de passar o mouse, e funciona pelo teclado e com leitor de tela (RNF-05).
3. Os textos das explicações ficam num **único lugar** no código, junto das funções que calculam os números, para que a explicação e o cálculo não se separem.
4. Os gráficos (3.3), se entrarem, usam as mesmas explicações.

### 3.5 Quem vê
1. Só a **IS**. Professor, empreendedor e admin recebem 403.
2. O painel é uma área própria da IS ("Estatísticas", seção 10 da spec mãe).

### 3.6 Desempenho
1. O painel abre em até 3 segundos com 100 empreendimentos, 30 trilhas e 2.000 execuções (RNF-06; decisão 7.3).

## 4. Critérios de aceite

- **A-01 (EST-01):** *Dado* 2 professores ativos, 1 desativado e 3 empreendedores, *quando* a IS abre o painel, *então* vê esses números por papel e situação, e o admin não aparece na contagem.
- **A-02 (EST-01):** *Dado* empreendimentos em cada etapa, um sem etapa, um que concluiu a incubação e um desativado, *então* o painel mostra cada contagem, e o desativado não entra nas contagens por etapa.
- **A-03 (EST-01):** *Dado* uma trilha com uma inscrição ativa, uma pausada, uma cancelada pela IS e uma desistência, *então* o painel mostra, para essa trilha, 1 ativa, 1 pausada, 1 cancelada pela IS e 1 desistência.
- **A-04 (EST-01):** *Dado* execuções em cada status e duas atrasadas, *então* o painel mostra a contagem por status, 2 atrasadas e a taxa de conclusão calculada como em 3.1.1.
- **A-05 (EST-01):** *Dado* três execuções aguardando validação, a mais antiga marcada há 9 dias, *então* o painel mostra 3 na fila e "9 dias" como a mais antiga.
- **A-06 (3.1.1):** *Dado* uma execução oculta e uma de atividade arquivada, *então* nenhuma das duas entra na taxa de conclusão.
- **A-07 (3.5):** *Dado* um professor, um empreendedor ou o admin, *quando* tenta abrir o painel, *então* o acesso é negado.
- **A-08 (EST-02, S):** *Dado* o professor X com 2 trilhas publicadas, 3 empreendimentos atendidos e 4 execuções aguardando validação, *então* o quadro mostra esses números na linha de X, e X aparece antes de um professor com 1 aguardando.
- **A-09 (3.4):** *Dado* o painel, *então* cada número tem um controle "Como é calculado" que mostra, em texto, o que entra e o que fica de fora da conta, e esse controle abre pelo teclado.
- **A-10 (3.4.1):** *Dado* a explicação da taxa de conclusão, *então* ela diz que entram só as atividades obrigatórias das inscrições ativas e pausadas, e que as ocultas e arquivadas ficam de fora.

## 5. Fora de escopo

- Exportar os números (planilha, PDF).
- Séries históricas e comparação entre períodos: os números são do momento.
- Estatísticas para professores ou empreendedores.
- Níveis por eixo no painel (F8, dúvida 7.4 da F8), salvo pedido da IS.

## 6. Situação atual

- Não existe painel de estatísticas.
- Contas, empreendimentos, etapa atual e inscrições já existem (F1, F2, F4). Execuções, atraso e fila de validação dependem da **F5**.

## 7. Dúvidas abertas

| # | Pergunta | Proposta |
|---|---|---|
| 7.1 | A taxa geral de conclusão considera só as inscrições em andamento, ou também as concluídas e canceladas? | **Decidido** (2026-11-30): só as ativas e pausadas |
| 7.2 | A IS quer ver algum número por período (por exemplo, empreendimentos que entraram neste semestre)? | **Decidido** (2026-11-30): não no MVP |
| 7.3 | Qual o volume esperado de dados num ano? | **Decidido** (2026-11-30): 100 empreendimentos, 30 trilhas e 2.000 execuções como referência |
| 7.4 | O quadro por professor (S) entra junto com o painel ou depois? | **Decidido** (2026-11-30): depois do painel, como última tarefa |
| 7.5 | Transparência dos cálculos (3.4) | **Decidido** (2026-11-30): o usuário precisa saber como cada estatística é calculada |
