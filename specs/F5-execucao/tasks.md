# F5 · Execução e validação — tasks

**Estado:** aprovado · **Data:** 2026-11-30
**Spec:** [`spec.md`](spec.md) (aprovada) · **Plano:** [`plan.md`](plan.md) (aprovado)

Cada tarefa cabe num PR e vira uma issue no GitHub. O título da issue é o título da tarefa; o corpo é o bloco da tarefa. Toda tarefa termina com `python manage.py test` e `python manage.py makemigrations --check --dry-run` sem erros.

**Tamanho:** P (algumas horas) · M (1 a 2 dias).

| Tarefa | Issue | Entrada na `main` |
|---|---|---|
| T1 · Execuções e histórico | #78 | — |
| T2 · Marcar como concluída | #79 | — |
| T3 · Validar, devolver e fila de validação | #80 | — |
| T4 · Prazo, atraso e pausa | #81 | — |
| T5 · Progresso | #82 | — |
| T6 · Minhas atividades | #83 | — |
| T7 · Liberação por empreendimento | #84 | — |
| T8 · Desfazer a marcação (S) | #85 | — |
| T9 · Reabrir atividade concluída (S) | #86 | — |

---

## Ordem e dependências

```text
F3 T9 ─▶ T1 ─▶ T2 ─▶ T3 ─┬─▶ T8 (S)
               │          └─▶ T9 (S)
               ├─▶ T4 ─▶ T6
               ├─▶ T5
               └─▶ T7
```

- **T1** depende da F3 T9, que cria `visivel_desde_inscricao`.
- **T2 → T3** é sequencial: só se valida o que foi marcado.
- **T4, T5 e T7** podem andar em paralelo depois de T1. Mexem em `trilhas/regras_execucao.py` e `trilhas/templates/trilhas/detalhe.html`: combinem quem mergeia primeiro.
- **T6** usa o atraso de T4.
- **T8 e T9** são prioridade S e ficam por último (decisão 7.7 da spec).
- A decisão 7.8 da spec (atividade arquivada) entra na T2, e cada tarefa seguinte a aplica à sua ação. As decisões 7.9 a 7.11 não geram tarefa: ficam fora da F5 ou são aviso de implantação.

---

## T1 · Execuções e histórico

**Branch:** `feat/f5-execucoes` · **Tamanho:** M · **Depende de:** F3 T9

**Objetivo:** toda inscrição tem uma execução por atividade, liberada ou oculta, com prazo (EXE-01, EXE-02, RN-11). `plan.md`, seções 2, 3 e 4.1.

**Fazer:**
- [ ] Models `Execucao` e `HistoricoExecucao`, com a restrição `execucao_unica` e `PROTECT`.
- [ ] Migração de esquema e migração de dados das inscrições ativas e pausadas, com a reversa que recusa se houver histórico.
- [ ] `criar_execucoes_da_inscricao` em `_criar_inscricao` e `criar_execucoes_da_atividade` em `acrescentar_atividade`.
- [ ] `calcular_prazo` (prazo fixo ou dias após a disponibilidade).
- [ ] Não registrar os models no `/admin/`.

**Testes novos:**
- [ ] `test_a01_inscricao_cria_execucoes_das_atividades_ativas`
- [ ] `test_a02_atividade_nova_cria_execucoes_so_para_ativas_e_pausadas`
- [ ] `test_a03_atividade_oculta_nasce_oculta_e_nao_aparece` (só a criação; a tela é da T2)
- [ ] `test_a19_prazo_em_dias_conta_da_disponibilidade`
- [ ] Criação nos caminhos de inscrição: inscrever, lote, avançar, definir etapa e Pré-incubação automática
- [ ] `test_migracao_cria_execucoes_das_inscricoes_em_andamento`
- [ ] Contar, numa cópia do banco de produção ou com a IS, quantas execuções nascem atrasadas, para o aviso antes do deploy (decisão 7.11)

**Pronto quando:**
- [ ] A migração foi rodada para frente e para trás numa cópia do banco local (`plan.md`, seção 3).

---

## T2 · Marcar como concluída

**Branch:** `feat/f5-marcar` · **Tamanho:** M · **Depende de:** T1

**Objetivo:** a conta do empreendimento vê as atividades liberadas e marca, com confirmação (EXE-03, EXE-04, EXE-08, RN-05, RN-06, INS-08). `plan.md`, seções 4.2, 6 e 7.

**Fazer:**
- [ ] `trilhas/regras_execucao.py` com `TRANSICOES_EXECUCAO`, `executar` e `execucoes_visiveis`. Nesta tarefa, só a ação `marcar`.
- [ ] Rotas `execucao` e `execucao_acao` (marcar), com a confirmação no GET.
- [ ] Detalhe da trilha para o empreendedor com as execuções liberadas; sai o filtro da decisão 11.8 do plano da F3 e o teste dele.
- [ ] Templates `execucao.html`, `execucao_acao.html` e `_selo_execucao.html`.
- [ ] Execução oculta responde 404 para o empreendimento.
- [ ] `AGENTS.md`: citar `TRANSICOES_EXECUCAO`.

**Testes novos:**
- [ ] `test_a03_atividade_oculta_nasce_oculta_e_nao_aparece` (a tela)
- [ ] `test_a04_marcar_com_validacao_fica_aguardando_e_progresso_nao_muda` (sem o progresso, que é da T5)
- [ ] `test_a05_marcar_sem_validacao_conclui_e_progresso_sobe` (idem)
- [ ] `test_a06_inscricao_pausada_sem_botao_e_marcacao_forjada_recusada`
- [ ] `test_a07_execucao_oculta_por_endereco_direto_da_404_sem_titulo`
- [ ] `test_a08_so_a_conta_do_empreendimento_marca`
- [ ] `test_marcar_duas_vezes_grava_uma_linha`
- [ ] `test_a27_execucao_de_atividade_arquivada_nao_muda` (marcar; as tarefas T3, T7 e T9 acrescentam as suas ações)

---

## T3 · Validar, devolver e fila de validação

**Branch:** `feat/f5-validar` · **Tamanho:** M · **Depende de:** T2

**Objetivo:** o dono valida ou devolve com comentário, a partir da fila (EXE-06, EXE-08, EXE-11, RN-04, TXT-01). `plan.md`, seções 4.2, 4.5, 4.6 e 6.

**Fazer:**
- [ ] Ações `validar` e `devolver` em `TRANSICOES_EXECUCAO`.
- [ ] `texto_vazio` em `sgis/texto.py` e `ComentarioExecucaoForm`.
- [ ] `fila_validacao` e a rota `trilhas/validacao/`, paginada.
- [ ] Histórico no detalhe da execução; comentário da última devolução no detalhe da trilha.
- [ ] Link "Fila de validação" no cabeçalho do professor e da IS.

**Testes novos:**
- [ ] `test_a10_devolver_exige_comentario_e_ciclo_ate_concluir`
- [ ] `test_a11_so_o_dono_valida_devolve_e_reabre` (validar e devolver)
- [ ] `test_a12b_valida_com_pausada_e_recusa_com_encerrada`
- [ ] `test_a13_comentario_formatado_e_limpo`
- [ ] `test_a14_historico_em_ordem_sem_rota_de_edicao`
- [ ] `test_a26_fila_do_dono_em_ordem_e_fila_da_is`
- [ ] `test_j5_marcar_devolver_marcar_validar`

---

## T4 · Prazo, atraso e pausa

**Branch:** `feat/f5-prazos` · **Tamanho:** P · **Depende de:** T1

**Objetivo:** atrasada é calculada, e a reativação adia o prazo em dias (EXE-02, RN-07, INS-08; decisão 7.2). `plan.md`, seções 4.3 e 4.4.

**Fazer:**
- [ ] Propriedade `Execucao.atrasada` e `filtro_atrasadas`.
- [ ] Adiamento em `alterar_status`, na ação `reativar`, só para prazo em dias.
- [ ] "Atrasada" com texto no detalhe da trilha e no detalhe da execução.

**Testes novos:**
- [ ] `test_a20_atrasada_calculada_e_some_ao_concluir`
- [ ] `test_a20_propriedade_e_filtro_de_atraso_concordam`
- [ ] `test_a21_reativar_adia_prazo_em_dias_e_soma_pausas`
- [ ] `test_a21_pausada_nao_fica_atrasada`
- [ ] `test_a21b_prazo_fixo_nao_e_adiado`

---

## T5 · Progresso

**Branch:** `feat/f5-progresso` · **Tamanho:** P · **Depende de:** T1

**Objetivo:** o progresso de cada inscrição, calculado (EXE-09, RN-06, RN-17). `plan.md`, seção 4.5.

**Fazer:**
- [ ] `consideradas`, `progresso` e `anotar_progresso`.
- [ ] Progresso no detalhe da trilha e em "Minhas trilhas", em texto.

**Testes novos:**
- [ ] `test_a22_progresso_ignora_ocultas_e_muda_ao_liberar` (a parte de liberar entra com a T7, se ela vier depois)
- [ ] `test_a23_atividade_arquivada_sai_do_progresso_e_execucao_fica`
- [ ] `test_a24_sem_obrigatoria_mostra_sem_atividades_obrigatorias`
- [ ] Completar A-04 e A-05 com o progresso

---

## T6 · Minhas atividades

**Branch:** `feat/f5-minhas-atividades` · **Tamanho:** P · **Depende de:** T4

**Objetivo:** a conta do empreendimento vê todas as suas atividades liberadas, com filtros (EXE-10). `plan.md`, seções 4.5, 5 e 6.

**Fazer:**
- [ ] `minhas_atividades` e `FiltroAtividadesForm`.
- [ ] Rota `trilhas/atividades/`, paginada, e link no cabeçalho do empreendedor.

**Testes novos:**
- [ ] `test_a25_minhas_atividades_filtra_atrasadas_ordena_e_isola`
- [ ] `test_rotas_da_f5_negam_admin_e_papeis_errados` (a parte de `minhas_atividades`)

---

## T7 · Liberação por empreendimento

**Branch:** `feat/f5-liberacao` · **Tamanho:** M · **Depende de:** T1

**Objetivo:** o dono libera uma atividade oculta para uma inscrição de cada vez (EXE-12, RN-17; decisão 7.1). `plan.md`, seções 4.2, 4.5 e 6.

**Fazer:**
- [ ] `liberar` e `ocultas_por_inscricao`.
- [ ] Rotas `trilhas/<pk>/liberacao/` e `trilhas/execucoes/<pk>/liberar/`; template `liberacao.html`.
- [ ] Link "Liberar atividades" no detalhe da trilha, para o dono.

**Testes novos:**
- [ ] `test_a15_liberar_para_um_nao_libera_para_outro_e_prazo_conta_da_liberacao`
- [ ] `test_a16_so_o_dono_libera`
- [ ] `test_a17_liberada_nao_volta_a_oculta`
- [ ] `test_a18_nao_libera_com_inscricao_pausada`
- [ ] `test_j9_liberacao_por_empreendimento`

---

## T8 · Desfazer a marcação (S)

**Branch:** `feat/f5-desfazer` · **Tamanho:** P · **Depende de:** T3

**Objetivo:** a conta do empreendimento desfaz a marcação enquanto aguarda validação (EXE-05).

**Fazer:**
- [ ] Ação `desfazer` em `TRANSICOES_EXECUCAO`, com confirmação.

**Testes novos:**
- [ ] `test_a09_desfazer_volta_a_pendente_e_concluida_nao_desfaz`

---

## T9 · Reabrir atividade concluída (S)

**Branch:** `feat/f5-reabrir` · **Tamanho:** P · **Depende de:** T3

**Objetivo:** o dono reabre uma atividade concluída, com motivo (EXE-07, TXT-01).

**Fazer:**
- [ ] Ação `reabrir` em `TRANSICOES_EXECUCAO`, com o `ComentarioExecucaoForm` (rótulo "Motivo").

**Testes novos:**
- [ ] `test_a12_reabrir_exige_motivo_e_volta_a_pendente`
- [ ] `test_a11_so_o_dono_valida_devolve_e_reabre` (a parte de reabrir)
