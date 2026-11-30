# F9 · Estatísticas da IS — tasks

**Estado:** aprovado · **Data:** 2026-11-30 (aprovado pelo responsável na conversa de trabalho, Constituição 9.2)
**Spec:** [`spec.md`](spec.md) (aprovada) · **Plano:** [`plan.md`](plan.md) (aprovado)

Cada tarefa cabe num PR e vira uma issue no GitHub. O título da issue é o título da tarefa; o corpo é o bloco da tarefa. Toda tarefa termina com `python manage.py test` e `python manage.py makemigrations --check --dry-run` sem erros.

**Tamanho:** P (algumas horas) · M (1 a 2 dias).

| Tarefa | Issue | Entrada na `main` |
|---|---|---|
| T1 · Cálculos das estatísticas com explicação | #103 | — |
| T2 · Painel de estatísticas da IS | #104 | — |
| T3 · Quadro por professor | #105 | — |
| T4 · Gráficos das estatísticas | #106 | — |

---

## Ordem e dependências

```text
F5 T5 + F4 T8 ─▶ T1 ─▶ T2 ─┬─▶ T3
                           └─▶ T4
```

- A F9 começa depois da F5 T5 (atraso, progresso e fila) e da F4 T8 (desistência).
- **T3** é prioridade S e vem depois do painel (decisão 7.4). **T4** é prioridade C: só se sobrar tempo.

---

## T1 · Cálculos das estatísticas com explicação

**Branch:** `feat/f9-calculos` · **Tamanho:** M · **Depende de:** F5 T5, F4 T8

**Objetivo:** calcular, na hora e com consultas fixas, os números do painel da IS, cada um com o texto de como é calculado (EST-01, 3.1, 3.4). [`plan.md`](plan.md), seções 2, 3 e 6.

**Fazer:**
- [ ] App `estatisticas`, registrado em `INSTALLED_APPS` e `AGENTS.md`.
- [ ] `Numero` e as funções `contas`, `empreendimentos`, `inscricoes`, `atividades` e `fila`, com as explicações ao lado.
- [ ] `anotar_incubacao_concluida` em `trilhas/regras.py`.

**Testes novos:**
- [ ] `test_a01_contas_por_papel_e_situacao_sem_admin`
- [ ] `test_a02_empreendimentos_por_etapa_concluidos_e_desativado_fora`
- [ ] `test_a03_inscricoes_por_trilha_com_desistencia_separada`
- [ ] `test_a04_execucoes_por_status_atrasadas_e_taxa`
- [ ] `test_a05_fila_com_total_e_mais_antiga_em_dias`
- [ ] `test_a06_oculta_e_arquivada_fora_da_taxa`
- [ ] `test_a10_explicacao_da_taxa_diz_o_que_entra_e_o_que_fica_fora`
- [ ] `test_sem_dado_mostra_traco`
- [ ] `test_incubacao_concluida_em_consulta_igual_a_funcao`

---

## T2 · Painel de estatísticas da IS

**Branch:** `feat/f9-painel` · **Tamanho:** M · **Depende de:** T1

**Objetivo:** a IS abre "Estatísticas" e vê, numa tela, contas, empreendimentos, inscrições, atividades e a fila de validação, com "Como é calculado" em cada número e links para as listas (EST-01, 3.1.4, 3.4, 3.5). [`plan.md`](plan.md), seções 3.1, 4, 5 e 6.

**Fazer:**
- [ ] Rota `estatisticas/`, só para a IS, e "Estatísticas" no menu da IS.
- [ ] `painel.html` e `_numero.html`, com `<details>` "Como é calculado" e a hora da consulta.
- [ ] Links dos números para as listas filtradas.
- [ ] Opção `--volume` no `popular_banco` e a medição manual no PR (até 3 segundos).

**Testes novos:**
- [ ] `test_a07_painel_nega_professor_empreendedor_e_admin`
- [ ] `test_a09_todo_numero_tem_como_e_calculado_em_details`
- [ ] `test_numeros_levam_as_listas_filtradas`
- [ ] `test_painel_usa_numero_fixo_de_consultas`

---

## T3 · Quadro por professor

**Branch:** `feat/f9-professores` · **Tamanho:** P · **Depende de:** T2

**Objetivo:** abaixo do painel, uma linha por professor ativo com trilhas por estado, empreendimentos atendidos e o que aguarda a validação dele, os mais atrasados primeiro (EST-02). [`plan.md`](plan.md), seções 3 e 5.

**Fazer:**
- [ ] `por_professor` em `calculos.py`, com as explicações de cada coluna.
- [ ] `_quadro_professores.html` no painel.

**Testes novos:**
- [ ] `test_a08_quadro_por_professor_ordenado_por_aguardando`
- [ ] `test_atendidos_igual_a_regra_da_f3`

---

## T4 · Gráficos das estatísticas

**Branch:** `feat/f9-graficos` · **Tamanho:** P · **Depende de:** T2

**Objetivo:** barras de empreendimentos por etapa e de execuções por status, com os números escritos e as mesmas explicações (EST-03, prioridade C). [`plan.md`](plan.md), seção 7.

**Fazer:**
- [ ] Barras em HTML e CSS no painel, sem biblioteca, com a tabela de números ao lado.

**Testes novos:**
- [ ] Os gráficos mostram os mesmos números da tabela, em texto.
