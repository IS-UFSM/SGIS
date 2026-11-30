# F8 · Níveis por eixo — spec

**Estado:** rascunho · **Data:** 2026-11-30
> **Em espera** (2026-11-30): o responsável deixou as dúvidas da seção 7 para depois. Esta spec não segue para plano até elas serem respondidas.

**Spec mãe:** [`SGIS_SPEC_MVP_v0.4.md`](../SGIS_SPEC_MVP_v0.4.md), seção 5 (F8), seções 6, 7, 8 e 9 (J-7) · **Constituição:** [`00-constituicao.md`](../00-constituicao.md) · **Depende de:** [`F2-empreendimentos`](../F2-empreendimentos/spec.md) (perfil do empreendimento)

---

## 1. Objetivo

Mostrar, num relance, em que ponto o empreendimento está em cada área do seu desenvolvimento: um **nível atual** em cada um dos **5 eixos**, como um "status de RPG". A IS define os níveis; o empreendimento e os professores que o atendem os veem.

## 2. Requisitos cobertos

| ID | Prior. | Resumo |
|---|---|---|
| EIX-01 | M | 5 eixos fixos: Empreendedor, Tecnológico, Mercado, Gestão e Capital |
| EIX-02 | M | Um nível atual (N1, N2 ou N3) por eixo; sem histórico no MVP |
| EIX-03 | M | Só a IS define e altera, manualmente |
| EIX-04 | M | O empreendedor e os professores que atendem veem (leitura) |
| EIX-05 | M | Empreendimento novo: "não avaliado" até a IS definir [ASSUMIDO na spec mãe] |
| RN-12 | — | O nível por eixo só é alterado pela IS |

## 3. Regras

### 3.1 Eixos e níveis
1. Os eixos são **fixos**: **Empreendedor, Tecnológico, Mercado, Gestão e Capital**, nessa ordem. Nenhuma tela cria, renomeia ou apaga eixos.
2. Em cada eixo, o empreendimento está em **um** nível: **N1**, **N2** ou **N3**, ou **não avaliado**.
3. Um empreendimento novo começa com os 5 eixos **não avaliados** (EIX-05).
4. Há **um único** nível atual por empreendimento e eixo. Mudar o nível substitui o anterior. Não há histórico no MVP (EIX-02).
5. O significado de cada nível em cada eixo (o que é estar em N1, N2 ou N3) fica a definir pela IS (dúvida 7.1).

### 3.2 Quem define (EIX-03, RN-12)
1. Só a **IS** define e altera os níveis, manualmente, numa tela própria a partir do perfil do empreendimento.
2. A IS pode voltar um eixo para "não avaliado". [ASSUMIDO]
3. Professor, empreendedor e admin **não** alteram, nem forjando o formulário.

### 3.3 Quem vê (EIX-04)
1. A **IS**: de todos os empreendimentos.
2. O **professor**: dos empreendimentos que atende (RN-03).
3. A **conta do empreendimento**: do próprio.
4. O **admin**: nenhum (RN-16).
5. Quem não pode ver recebe 403 e nenhum nível é exibido.

### 3.4 Tela
1. Os níveis aparecem no **perfil do empreendimento** (F2, 3.5.2), numa seção com os 5 eixos e o nível de cada um.
2. O nível aparece com **texto** ("N2", "Não avaliado"), não só com cor ou desenho (RNF-05).
3. Para a IS, a seção tem o botão "Definir níveis", que abre um formulário com os 5 eixos.
4. Empreendimento desativado: os níveis continuam visíveis para quem os via. Ver a dúvida 7.3.

## 4. Critérios de aceite

- **A-01 (EIX-01, EIX-05):** *Dado* um empreendimento recém-criado, *então* o perfil mostra os 5 eixos, nessa ordem, todos "não avaliado".
- **A-02 (EIX-02, EIX-03, J-7):** *Dado* a IS, *quando* define Mercado = N2 e Gestão = N1 para A, *então* o perfil de A mostra esses níveis, e os outros eixos continuam "não avaliado".
- **A-03 (EIX-02):** *Dado* A com Mercado = N2, *quando* a IS muda para N3, *então* o perfil mostra N3, e existe um único nível de Mercado para A.
- **A-04 (EIX-04, J-7):** *Quando* a IS altera um nível de A, *então* a conta de A e os professores que atendem A veem o nível novo. *Dado* o professor Z, que não atende A, *então* recebe 403.
- **A-05 (EIX-03, RN-12, J-7):** *Dado* um professor, a conta de A ou o admin, *quando* tenta abrir a tela de definir níveis ou enviar o formulário, *então* o acesso é negado e nada muda.
- **A-06 (3.1.2):** *Dado* um formulário com o nível "N4" ou um eixo que não existe, *quando* a IS envia, *então* o sistema recusa e nada muda.
- **A-07 (3.4.2, RNF-05):** *Dado* o perfil com níveis definidos, *então* cada nível está escrito em texto.

## 5. Fora de escopo

- **Histórico** dos níveis (EIX-02: sem histórico no MVP).
- Cálculo automático do nível a partir das trilhas ou atividades: os níveis são manuais (EIX-03).
- Eixos configuráveis.
- Gráfico dos níveis (por exemplo, radar). Se for desejado, entra como C na F9 ou numa versão futura.

## 6. Situação atual

- Não existem níveis por eixo.
- O perfil do empreendimento (F2) já reserva o lugar da seção (spec da F2, 3.5.2), e a regra de quem o vê é a mesma de EIX-04.

## 7. Dúvidas abertas

| # | Pergunta | Proposta |
|---|---|---|
| 7.1 | O que significa cada nível em cada eixo? A tela deve mostrar essa descrição? | A IS fornece um texto curto para cada combinação eixo × nível (15 textos). Até lá, a tela mostra só "N1", "N2" e "N3" |
| 7.2 | A IS pode voltar um eixo para "não avaliado" (3.2.2)? | Sim, para corrigir um engano |
| 7.3 | Com o empreendimento desativado, a IS ainda altera os níveis? | Não; ficam só para leitura até a reativação |
| 7.4 | Os níveis aparecem em outras telas além do perfil (lista de empreendimentos, painel do professor)? | Não no MVP. A F9 pode contar empreendimentos por nível, se a IS pedir |
