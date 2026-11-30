# F6 · Visão do professor — tasks

**Estado:** aprovado · **Data:** 2026-11-30 (aprovado pelo responsável na conversa de trabalho, Constituição 9.2)
**Spec:** [`spec.md`](spec.md) (aprovada) · **Plano:** [`plan.md`](plan.md) (aprovado)

Cada tarefa cabe num PR e vira uma issue no GitHub. O título da issue é o título da tarefa; o corpo é o bloco da tarefa. Toda tarefa termina com `python manage.py test` e `python manage.py makemigrations --check --dry-run` sem erros.

**Tamanho:** P (algumas horas) · M (1 a 2 dias).

| Tarefa | Issue | Entrada na `main` |
|---|---|---|
| T1 · Situação e números do painel | #94 | — |
| T2 · Painel do professor | #95 | — |
| T3 · Fila de validação filtrada por inscrição | #96 | — |

---

## Ordem e dependências

```text
F5 T3, T4, T5 ─▶ T1 ─▶ T2
F5 T3 ─────────▶ T3
```

- **T1** usa a devolução no histórico (F5 T3), o atraso (F5 T4) e o progresso (F5 T5).
- **T2** usa T1 e, para a aparência, o layout e os selos da F11 (T1 a T3). Se a F11 ainda não tiver entrado, T2 usa as classes atuais e é ajustada depois.
- **T3** só depende da fila da F5 e pode andar em paralelo.

---

## T1 · Situação e números do painel

**Branch:** `feat/f6-regras-painel` · **Tamanho:** M · **Depende de:** F5 T3, T4 e T5

**Objetivo:** calcular, para cada empreendimento que o professor atende, os números de cada inscrição nas trilhas dele e a situação (PRO-01, PRO-02, PRO-03, RN-03). `plan.md`, seção 2.

**Fazer:**
- [ ] `trilhas/regras_painel.py` com `Situacao`, `DIAS_ATENCAO`, `numeros_por_inscricao`, `situacao` e `painel`.
- [ ] Filtros por situação, por trilha e "mostrar desativados".

**Testes novos:**
- [ ] `test_a02_atencao_vem_antes_de_em_dia`
- [ ] `test_a03_devolvida_ha_8_dias_e_atencao_e_ha_6_nao`
- [ ] `test_a04_tudo_concluido_e_concluido_e_tudo_oculto_e_sem_atividades`
- [ ] `test_a07_atraso_em_trilha_de_outro_professor_nao_conta`
- [ ] `test_todas_as_inscricoes_terminadas_e_concluido`
- [ ] `test_desativado_so_aparece_com_o_filtro`
- [ ] `test_filtros_por_situacao_e_trilha_e_ordem_por_nome_no_grupo`
- [ ] `test_painel_usa_numero_fixo_de_consultas`

---

## T2 · Painel do professor

**Branch:** `feat/f6-painel` · **Tamanho:** M · **Depende de:** T1

**Objetivo:** o professor abre o sistema e vê, primeiro, quem precisa de atenção, com o progresso, o que espera validação e o que está atrasado em cada trilha dele (PRO-01, PRO-02, PRO-03, J-6). `plan.md`, seções 3 a 5.

**Fazer:**
- [ ] Rota `trilhas/painel/` com `@papel_requerido(PROFESSOR)` e `FiltroPainelForm`.
- [ ] `trilhas/painel.html`: cartões por empreendimento, selo da situação com texto, linhas por inscrição, filtros, paginação e lista vazia.
- [ ] Início do professor redireciona para o painel; "Painel" no menu do professor.
- [ ] `popular_banco` com exemplos de cada situação.

**Testes novos:**
- [ ] `test_a01_painel_mostra_atendidos_com_progresso_aguardando_e_atrasadas`
- [ ] `test_a05_inscricao_concluida_continua_no_painel_e_perfil_abre`
- [ ] `test_a06_professor_que_nao_atende_nao_ve_e_recebe_403_no_perfil`
- [ ] `test_a08_painel_nega_is_empreendedor_e_admin`
- [ ] `test_a09_situacao_escrita_em_texto`
- [ ] `test_inicio_do_professor_leva_ao_painel`
- [ ] `test_j6_professor_acompanha_pelo_painel`

---

## T3 · Fila de validação filtrada por inscrição

**Branch:** `feat/f6-fila-filtrada` · **Tamanho:** P · **Depende de:** F5 T3

**Objetivo:** do painel, o professor vai direto às atividades de um empreendimento que esperam validação (3.2.4). `plan.md`, seção 3.

**Fazer:**
- [ ] `fila_validacao` aceita `?inscricao=<pk>`; ignora inscrição de trilha de outro dono.
- [ ] A fila mostra o filtro ativo e "Ver toda a fila".

**Testes novos:**
- [ ] `test_fila_filtrada_por_inscricao_e_filtro_de_outro_dono_ignorado`
