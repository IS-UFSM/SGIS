# F6 · Visão do professor — spec

**Estado:** aprovado · **Data:** 2026-11-30
**Spec mãe:** [`SGIS_SPEC_MVP_v0.4.md`](../SGIS_SPEC_MVP_v0.4.md), seção 5 (F6), seções 6, 9 (J-6) e 10 · **Constituição:** [`00-constituicao.md`](../00-constituicao.md) · **Depende de:** [`F5-execucao`](../F5-execucao/spec.md) (execuções, progresso, atraso e fila de validação)

---

## 1. Objetivo

Dar ao professor um **painel** com os empreendimentos que ele atende e, para cada um, como estão as trilhas dele: progresso, o que espera validação e o que está atrasado. O painel põe primeiro quem precisa de **atenção**, para o professor saber por onde começar.

## 2. Requisitos cobertos

| ID | Prior. | Resumo |
|---|---|---|
| PRO-01 | M | Painel: empreendimentos atendidos e, para cada um, as trilhas, com progresso, aguardando validação e atrasadas |
| PRO-02 | M | Situação do empreendimento: Sem atividades, Em dia, Atenção, Concluído; Atenção primeiro |
| PRO-03 | M | O professor continua vendo o empreendimento depois que a inscrição na trilha dele termina (leitura) |
| RN-03 | — | O professor se relaciona com o empreendimento só pelas trilhas dele |

## 3. Regras

### 3.1 Quem aparece no painel
1. Os empreendimentos que o professor **atende** (RN-03): os que estão ou estiveram inscritos em **alguma trilha dele**, em qualquer status da inscrição.
2. Depois que a inscrição termina (concluída ou cancelada), o empreendimento **continua** no painel, em leitura (PRO-03).
3. Empreendimentos **desativados** aparecem só no filtro "desativados" (decisão 7.3).

### 3.2 O que aparece de cada empreendimento (PRO-01)
1. Nome, etapa atual e a **situação** (3.3).
2. Para cada inscrição do empreendimento **nas trilhas do professor**:
   - a trilha e o status da inscrição;
   - o **progresso** (F5, EXE-09);
   - quantas execuções estão **aguardando validação**;
   - quantas estão **atrasadas**.
3. As inscrições do empreendimento em trilhas de **outros** donos não entram nos números do painel. O professor as vê no perfil do empreendimento, em leitura (F2, F3) (decisão 7.1).
4. Cada empreendimento leva ao seu perfil, e cada contagem de "aguardando validação" leva à fila de validação filtrada (F5, EXE-11).

### 3.3 Situação do empreendimento (PRO-02)
A situação é **calculada**, nunca gravada (Constituição, Art. 4.3), olhando as execuções **liberadas**, de atividades não arquivadas, nas inscrições **ativas ou pausadas** do empreendimento nas trilhas do professor:

| Situação | Quando |
|---|---|
| **Atenção** | Alguma execução **atrasada**, ou alguma **devolvida há mais de 7 dias** (pendência 6 da spec mãe) |
| **Em dia** | Há execuções não concluídas, e nenhuma em Atenção |
| **Concluído** | Todas as execuções consideradas estão concluídas, ou todas as inscrições nas trilhas do professor terminaram |
| **Sem atividades** | Nenhuma execução considerada (por exemplo, só atividades ocultas ou trilha sem atividades) |

1. "Devolvida há mais de 7 dias" conta da data da **última devolução** daquela execução, no histórico (F5, EXE-08).
2. A situação aparece com **texto**, não só com cor (RNF-05).
3. A ordem das regras da tabela é a ordem de prioridade: uma execução atrasada põe o empreendimento em Atenção mesmo que todas as outras estejam concluídas.

### 3.4 Ordem e filtros
1. O painel lista primeiro os empreendimentos em **Atenção**, depois **Em dia**, **Sem atividades** e **Concluído**. Dentro de cada grupo, por nome.
2. Filtros pela situação e pela trilha do professor.
3. O painel é paginado (RNF-06).

### 3.5 Quem vê
1. Só o **professor** tem o painel, com os empreendimentos que **ele** atende. Outro professor nunca vê o painel de um colega.
2. A IS não tem painel de professor. A visão geral da IS é a da **F9**.
3. O painel é o **Início** do professor, junto com os banners (F10) (decisão 7.2).

## 4. Critérios de aceite

- **A-01 (PRO-01, J-6):** *Dado* o professor X com A e B inscritos nas trilhas dele, *quando* abre o painel, *então* vê A e B, cada um com as trilhas de X, o progresso, quantas atividades aguardam validação e quantas estão atrasadas.
- **A-02 (PRO-02, J-6):** *Dado* A com uma atividade atrasada e B em dia, *então* A aparece primeiro, como "Atenção", e B como "Em dia".
- **A-03 (PRO-02):** *Dado* uma execução de A devolvida há 8 dias e não marcada de novo, *então* A está em "Atenção". *Devolvida há 6 dias*, *então* não, se não houver outro motivo.
- **A-04 (PRO-02):** *Dado* A com todas as execuções liberadas concluídas, *então* A está "Concluído". *Dado* B inscrito numa trilha em que todas as atividades estão ocultas, *então* B está "Sem atividades".
- **A-05 (PRO-03, J-6):** *Dado* a inscrição de A na trilha de X concluída, *então* A continua no painel de X, e X abre o perfil de A em leitura.
- **A-06 (RN-03):** *Dado* o professor Z, que não atende A, *então* A não aparece no painel de Z, e Z recebe 403 no perfil de A.
- **A-07 (3.2.3):** *Dado* A inscrito também numa trilha do professor Y, com uma atividade atrasada só lá, *então* no painel de X a situação de A não é afetada por essa atividade.
- **A-08 (3.5):** *Dado* um empreendedor, a IS ou o admin, *quando* tenta abrir o painel do professor, *então* o acesso é negado.
- **A-09 (3.3.2, RNF-05):** *Dado* o painel, *então* a situação de cada empreendimento está escrita em texto.

## 5. Fora de escopo

- Execuções, progresso, atraso e a fila de validação em si: **F5**.
- Visão consolidada de todos os professores: **F9** (EST-02).
- Notificações e lembretes ao professor.
- Escrever no prontuário a partir do painel: o prontuário fica no perfil (**F7**).

## 6. Situação atual

- Não existe painel. O professor entra direto em "Minhas trilhas" (F1).
- A lista de empreendimentos que o professor atende já existe em `trilhas/regras.py` (`empreendimentos_atendidos`).
- Progresso, atraso e devolução dependem da **F5**, que ainda não existe.

## 7. Dúvidas abertas

| # | Pergunta | Proposta |
|---|---|---|
| 7.1 | A situação e os números do painel consideram só as trilhas do professor, ou todas as trilhas do empreendimento? | **Decidido** (2026-11-30): só as trilhas do professor. As outras ele vê no perfil |
| 7.2 | O painel é o Início do professor, junto com os banners da F10? | **Decidido** (2026-11-30): sim |
| 7.3 | Empreendimentos desativados aparecem no painel? | **Decidido** (2026-11-30): só com o filtro "desativados" |
| 7.4 | O prazo de 7 dias para "Atenção" (pendência 6 da spec mãe) está confirmado? | **Decidido** (2026-11-30): 7 dias |
