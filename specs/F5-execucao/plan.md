# F5 · Execução e validação — plan

**Estado:** aprovado · **Data:** 2026-11-30
**Spec:** [`spec.md`](spec.md) (aprovada) · **Constituição:** [`../00-constituicao.md`](../00-constituicao.md) · **Depende de:** F3 T9 (campo `visivel_desde_inscricao`) e F4 (inscrições, pausa e reativação)

Como implementar a F5 no código atual. Nenhuma regra nova: onde este plano precisa de uma decisão técnica, ela está marcada como **Decisão de plano**. Os pontos que a spec não respondia estão na seção 12; o responsável os decidiu em 2026-11-30, e a spec os registra nas decisões 7.8 a 7.11.

---

## 1. Visão geral

| Camada | Arquivo | O que muda |
|---|---|---|
| Models | `trilhas/models.py` | Novos `Execucao` e `HistoricoExecucao` |
| Migrações | `trilhas/migrations/` | Esquema novo; execuções das inscrições que já existem (seção 3) |
| Regras | `trilhas/regras.py` | Criação das execuções na inscrição e na atividade nova; adiamento dos prazos na reativação |
| Regras | `trilhas/regras_execucao.py` (**novo**) | Transições das execuções (`TRANSICOES_EXECUCAO`), liberação, consultas de prazo, atraso, progresso e listas |
| Texto | `sgis/texto.py` | Função `texto_vazio`, para recusar comentário e motivo vazios |
| Forms | `trilhas/forms.py` | `ComentarioExecucaoForm` (devolver e reabrir) e `FiltroAtividadesForm` |
| Views e URLs | `trilhas/views.py`, `trilhas/urls.py` | Detalhe da execução, ações, Minhas atividades, fila de validação e liberação |
| Templates | `trilhas/templates/trilhas/` | Telas novas; detalhe da trilha e "Minhas trilhas" com execuções e progresso |
| Cabeçalho | `sgis/templates/partials/header.html` | Links "Minhas atividades" (empreendedor) e "Fila de validação" (professor e IS) |
| Testes | `trilhas/test_f5.py` (**novo**) | A-01 a A-27, A-12b, A-21b, os casos negados e as jornadas J-5 e J-9 |

**Nenhuma dependência nova.** O texto formatado usa `TextoFormatadoField` e os filtros que a F2 criou.

---

## 2. Models

### 2.1 `Execucao`

```python
class Execucao(models.Model):
    """Andamento de uma atividade para uma inscrição (EXE-01)."""

    class Status(models.TextChoices):
        PENDENTE = 'pendente', 'Pendente'
        AGUARDANDO = 'aguardando', 'Aguardando validação'
        DEVOLVIDA = 'devolvida', 'Devolvida'
        CONCLUIDA = 'concluida', 'Concluída'

    inscricao = models.ForeignKey(Inscricao, on_delete=models.PROTECT, related_name='execucoes')
    atividade = models.ForeignKey(AtividadeTrilha, on_delete=models.PROTECT, related_name='execucoes')
    status = models.CharField('status', max_length=10, choices=Status.choices, default=Status.PENDENTE)
    liberada_em = models.DateTimeField('liberada em', null=True, blank=True,
                                       help_text='Vazio = oculta para o empreendimento.')
    prazo = models.DateField('prazo', null=True, blank=True)
    dias_adiados = models.PositiveIntegerField('dias adiados pela pausa', default=0)
    criada_em = models.DateTimeField('criada em', auto_now_add=True)

    class Meta:
        constraints = [
            # 3.1.1: no máximo uma execução por inscrição e atividade.
            models.UniqueConstraint(fields=['inscricao', 'atividade'], name='execucao_unica'),
        ]
        ordering = ['atividade__ordem', 'atividade_id']

    @property
    def liberada(self): ...          # liberada_em preenchido
    @property
    def atrasada(self): ...          # 3.2, calculada (seção 4.4)
```

**Decisão de plano · `liberada_em` é também a data de disponibilidade.** A execução que nasce liberada nasce no momento em que a atividade fica disponível: na inscrição, ou ao acrescentar a atividade a uma trilha com inscritos. Esse momento é a data mais recente entre a inscrição e a criação da atividade (spec 3.7.2). A que nasce oculta recebe `liberada_em` na liberação. Assim, um único campo diz se a execução está liberada e de quando conta o prazo em dias.

**Decisão de plano · o prazo é gravado; o atraso é calculado.** O Art. 4.3 manda calcular os estados derivados, como "atrasada". O **prazo**, porém, é um dado fixado quando a execução fica disponível: a atividade de uma trilha publicada não muda de prazo (F3, 3.5.3), e só a pausa o adia. Gravar o prazo na execução deixa as listas, os filtros e as contagens da F6 e da F9 numa consulta simples. "Atrasada" continua calculada a partir dele (seção 4.4) e não tem campo.

**Decisão de plano · `dias_adiados`.** A F4 guarda só a data da pausa mais recente (F4, 3.5.4). Para somar várias pausas (spec 3.7.4), cada reativação soma os dias da pausa em `dias_adiados` das execuções afetadas e adia o `prazo` delas na mesma quantidade. O campo deixa registrado quanto do prazo veio da pausa.

### 2.2 `HistoricoExecucao`

```python
class HistoricoExecucao(models.Model):
    """Linha do histórico de uma execução (EXE-08). Só recebe linhas (RN-11)."""

    class Acao(models.TextChoices):
        LIBERADA = 'liberada', 'Liberada'
        MARCADA = 'marcada', 'Marcada como concluída'
        DESFEITA = 'desfeita', 'Marcação desfeita'
        VALIDADA = 'validada', 'Validada'
        DEVOLVIDA = 'devolvida', 'Devolvida'
        REABERTA = 'reaberta', 'Reaberta'

    execucao = models.ForeignKey(Execucao, on_delete=models.PROTECT, related_name='historico')
    acao = models.CharField('ação', max_length=10, choices=Acao.choices)
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                              related_name='historico_execucoes')
    em = models.DateTimeField('em', auto_now_add=True)
    texto = models.TextField('comentário ou motivo', blank=True)   # HTML limpo (TXT-01)

    class Meta:
        ordering = ['em', 'id']
```

- A marcação numa atividade que não exige validação grava a linha "marcada"; o status vai direto para Concluída (3.3).
- A execução que nasce liberada não tem linha "liberada": ela nunca esteve oculta.
- Nenhuma view, form ou regra edita ou apaga linhas do histórico. `Execucao` e `HistoricoExecucao` não aparecem no `/admin/` (RN-16, F0).

---

## 3. Migrações

Os números são decididos no PR: as revisões da F3 (T8, T9) e da F4 (T8) também criam migrações em `trilhas`. A F5 vem depois da F3 T9, porque usa `visivel_desde_inscricao`.

| Migração | Tipo | Conteúdo | Reversa |
|---|---|---|---|
| `00NN_execucao` | Esquema | `CreateModel` de `Execucao` e `HistoricoExecucao` | Automática |
| `00NN_execucoes_existentes` | Dados | Cria as execuções das inscrições **ativas e pausadas** que já existem, como a regra de criação (seção 4.1) faria | Apaga as execuções criadas, se nenhuma tiver histórico |

- Na migração de dados, a execução de atividade visível nasce liberada, com `liberada_em` na data mais recente entre `inscrito_em` e `criada_em` da atividade, e o prazo calculado a partir dela. A de atividade oculta nasce oculta.
- **Decisão de plano · inscrições concluídas e canceladas ficam sem execuções.** Elas terminaram antes de existir a marcação. Criar execuções Pendentes nelas mostraria trabalho "não feito" que ninguém podia ter feito. Ver também a observação 12.4, sobre prazos que já venceram.
- A reversa recusa (levanta erro) se alguma execução já tiver histórico: aí já há trabalho registrado, e a reversa não pode apagá-lo (Art. 4.1).

**A testar à mão antes do PR** (Art. 7.4): rodar as duas migrações para frente e para trás numa cópia do `db.sqlite3` com inscrições ativas, pausadas, concluídas e canceladas.

---

## 4. Regras

### 4.1 Criação das execuções (`trilhas/regras.py`)

A criação fica em `regras.py`, junto do único ponto em que uma inscrição nasce (`_criar_inscricao`, plano da F4, seção 4), e da criação de atividades.

```python
def criar_execucoes_da_inscricao(inscricao): ...      # 3.1.2, primeira parte
def criar_execucoes_da_atividade(atividade): ...      # 3.1.2, segunda parte
def _nova_execucao(inscricao, atividade, agora): ...   # 3.1.3 e 3.7
```

- `_criar_inscricao` chama `criar_execucoes_da_inscricao` depois de criar a inscrição: uma execução por atividade **não arquivada** da trilha (A-01).
- `acrescentar_atividade` chama `criar_execucoes_da_atividade` quando a trilha está publicada: uma execução para cada inscrição **ativa ou pausada** (A-02).
- `_nova_execucao`: se a atividade é visível desde a inscrição, `liberada_em = agora` e o prazo é calculado (4.4); senão, nasce oculta, sem prazo (A-03).
- Tudo dentro da transação de quem chamou (inscrever, avançar, definir etapa, lote e acrescentar atividade já são atômicos ou passam a ser).

### 4.2 Transições (`trilhas/regras_execucao.py`)

```python
# ação -> (status de origem, status de destino, quem, status da inscrição, texto obrigatório)
TRANSICOES_EXECUCAO = {
    'marcar':   ({PENDENTE, DEVOLVIDA}, AGUARDANDO, 'empreendimento', {ATIVA}, False),
    'desfazer': ({AGUARDANDO}, PENDENTE, 'empreendimento', {ATIVA}, False),
    'validar':  ({AGUARDANDO}, CONCLUIDA, 'dono', {ATIVA, PAUSADA}, False),
    'devolver': ({AGUARDANDO}, DEVOLVIDA, 'dono', {ATIVA, PAUSADA}, True),
    'reabrir':  ({CONCLUIDA}, PENDENTE, 'dono', {ATIVA, PAUSADA}, True),
}

def executar(execucao, usuario, acao, texto=''): ...
def liberar(execucao, usuario): ...
```

`executar` é o único caminho para mudar o status, como `alterar_status` na F4 (Constituição, Art. 7.5). Dentro de `transaction.atomic`, com a execução travada por `select_for_update` (dois cliques não marcam duas vezes), ele recusa nesta ordem:

1. **Quem** (`PermissionDenied`, 403):
   - `'empreendimento'`: só a conta do empreendimento da inscrição (RN-05; A-08);
   - `'dono'`: só o dono da trilha, por `regras.e_dono` (RN-04). A IS numa trilha de professor recebe 403, mesmo podendo editá-la (spec 3.3.2; A-11).
2. **Oculta** (`Http404` para o empreendimento): uma execução oculta não existe para ele. A resposta não traz o título (A-07).
3. **Atividade arquivada** (`RegraViolada`): nenhuma ação muda a execução (decisão 7.8; A-27).
4. **Inscrição** (`RegraViolada`): status fora do permitido. A mensagem diz que a inscrição está pausada ou encerrada (A-06, A-12b).
5. **Status** (`RegraViolada`): status de origem fora da tabela (A-09, 3.3.5).
6. **Texto** (`RegraViolada`): devolver e reabrir sem texto, depois da limpeza (`texto_vazio`, seção 4.6; A-10, A-12).

Se passar: grava o status e uma linha no histórico, com o autor, a data e o texto limpo. Na ação `marcar`, o destino é **Concluída** quando a atividade não exige validação (3.3; A-05).

**`liberar`** (EXE-12, RN-17): só o dono (A-16), só de atividade não arquivada (A-27), só com a execução oculta (A-17: liberada não volta a oculta, e liberar de novo é recusado), só com a inscrição **ativa** (decisão 7.1; A-18). Grava `liberada_em`, calcula o prazo a partir dessa data e grava a linha "liberada" (A-15).

### 4.3 Reativação e prazos (`trilhas/regras.py`)

Em `alterar_status`, na ação `reativar`, depois de gravar o status:

```python
dias = (hoje - inscricao.pausado_em.date()).days
if dias:
    inscricao.execucoes.filter(
        liberada_em__isnull=False, atividade__dias_apos_inscricao__isnull=False,
    ).exclude(status=Execucao.Status.CONCLUIDA).update(
        prazo=F('prazo') + timedelta(days=dias), dias_adiados=F('dias_adiados') + dias,
    )
```

- Só as execuções liberadas, não concluídas e com **prazo em dias**. O prazo fixo não é adiado (decisão 7.2; spec 3.7.5).
- **Decisão de plano · dias de calendário, pela data local.** Pausar e reativar no mesmo dia adia 0 dias. Pausar no dia 5 e reativar no dia 10 adia 5 (A-21).
- `F('prazo') + timedelta(...)` funciona no SQLite e no PostgreSQL. O teste A-21 roda nos dois na CI, se a CI tiver PostgreSQL; senão, no SQLite, e a conferência no PostgreSQL fica no teste manual do PR.

### 4.4 Prazo e atraso (`trilhas/regras_execucao.py`)

```python
def calcular_prazo(atividade, disponivel_em): ...   # 3.7.1 e 3.7.2
def filtro_atrasadas(hoje=None): ...                # Q() reaproveitado por listas, F6 e F9
```

- `calcular_prazo`: o `prazo_fixo`, se houver; senão, `disponivel_em` (data local) mais `dias_apos_inscricao`; senão, nenhum (A-19).
- **Atrasada** (RN-07, 3.2): liberada, não Concluída, com prazo, prazo **antes de hoje** e inscrição **não pausada**. Calculada na propriedade `Execucao.atrasada` e no `Q` de `filtro_atrasadas`, que dizem a mesma coisa; um teste confere que os dois concordam (A-20).
- **Decisão de plano · o dia do prazo ainda está em dia.** Com prazo no dia 11, a execução fica atrasada a partir do dia 12.

### 4.5 Consultas (`trilhas/regras_execucao.py`)

| Função | Para quê | Critérios |
|---|---|---|
| `execucoes_visiveis(usuario)` | Escopo de cada papel (spec 3.9): a conta do empreendimento vê só as **liberadas** das próprias inscrições; o professor, as das inscrições das trilhas que vê (`regras.trilhas_visiveis`); a IS, todas; o admin, nenhuma | A-07, A-25, A-26 |
| `consideradas(qs)` | Liberadas e de atividade **não arquivada** (3.1.6, 3.5.2) | A-22, A-23 |
| `progresso(inscricao)` | `(concluidas, total)` das obrigatórias consideradas, ou `None` sem obrigatória (3.5) | A-22 a A-24 |
| `minhas_atividades(usuario, filtro)` | Consideradas das inscrições **ativas e pausadas** do empreendimento, por prazo (sem prazo por último), com o filtro | A-25 |
| `fila_validacao(usuario)` | Aguardando validação, consideradas, nas trilhas em que o usuário é dono, da marcação mais antiga para a mais nova | A-26 |
| `ocultas_por_inscricao(trilha)` | Para a tela de liberação: inscrições ativas e pausadas e as execuções ocultas de cada uma | A-15 |

- A data da marcação, para ordenar a fila, vem da última linha "marcada" do histórico, por `Subquery`, sem campo novo.
- O progresso é calculado, nunca gravado (Art. 4.3). Para listas com muitas inscrições, `anotar_progresso(qs)` calcula as duas contagens na própria consulta, com `Count(..., filter=...)`.

### 4.6 Texto vazio (`sgis/texto.py`)

```python
def texto_vazio(html):
    """Sem texto visível depois da limpeza: só espaços, quebras e marcações vazias."""
```

Usada em `executar` (devolver e reabrir) e, depois, na F7 (nota vazia). Não muda nada do que já existe.

---

## 5. Forms (`trilhas/forms.py`)

| Form | Campos | Uso |
|---|---|---|
| `ComentarioExecucaoForm` | `texto` (`TextoFormatadoField`, obrigatório) | Devolver (rótulo "Comentário") e reabrir (rótulo "Motivo") |
| `FiltroAtividadesForm` | `filtro`: Todas, Pendentes, Devolvidas, Concluídas, Atrasadas | Minhas atividades, por GET |

- Nenhum form tem status, autor, data ou inscrição: o servidor define tudo (Art. 3.4).
- O form recusa texto vazio para mostrar o erro no campo; a regra recusa de novo, para o POST forjado.

---

## 6. Rotas e views

| Rota | Nome | Método | Quem | O que faz | Critérios |
|---|---|---|---|---|---|
| `trilhas/execucoes/<pk>/` | `execucao` | GET | Quem vê a execução | Atividade, status, prazo, atraso e histórico; botões das ações que o usuário pode fazer | A-14 |
| `trilhas/execucoes/<pk>/<marcar\|desfazer\|validar\|devolver\|reabrir>/` | `execucao_acao` | GET/POST | Conforme a tabela de 4.2 | GET: confirmação (marcar, desfazer, validar) ou form (devolver, reabrir). POST: `regras_execucao.executar` | A-04 a A-13 |
| `trilhas/execucoes/<pk>/liberar/` | `execucao_liberar` | POST | Dono | `regras_execucao.liberar`; volta para a tela de liberação | A-15 a A-18 |
| `trilhas/atividades/` | `minhas_atividades` | GET | Empreendedor | Lista paginada (20 por página, F11) com o filtro | A-25 |
| `trilhas/validacao/` | `fila_validacao` | GET | Professor e IS | Fila paginada, com link para cada execução | A-26 |
| `trilhas/<pk>/liberacao/` | `liberacao` | GET | Dono | Inscrições da trilha e as atividades ocultas de cada uma, com "Liberar" | A-15 |
| `trilhas/<pk>/` | `detalhe` | GET | `pode_ver` | Para o empreendedor: as execuções liberadas da inscrição dele (4.5) e o progresso, em vez da lista de atividades | A-03, A-22 |

- `@papel_requerido` nas rotas de um papel só (`minhas_atividades`: empreendedor; `fila_validacao`: professor e IS). Nas outras, a permissão está na regra, que distingue o dono dos outros professores.
- As ações mudam estado só por POST. O GET da ação mostra a confirmação, que funciona sem JavaScript, como a desistência da F4 (plano da F4, 11.5).
- **Decisão de plano · `Http404` para a execução oculta**, também na rota de detalhe: para o empreendimento, a execução não existe (A-07). Para os outros papéis, quem não vê a execução recebe 403 (Art. 3.3).
- `RegraViolada` vira mensagem de erro e volta para a execução, como na F3 e na F4.
- **Substitui o filtro da F3** (decisão 11.8 do plano da F3): o detalhe da trilha deixa de filtrar por `visivel_desde_inscricao` e passa a mostrar as execuções liberadas. O teste `test_a07b_empreendedor_nao_ve_atividade_oculta_antes_da_f5` sai, e o A-03 desta feature cobre a mesma regra.

**Qual inscrição o detalhe mostra ao empreendedor.** A ativa ou pausada da trilha. Se não houver, a mais recente, em leitura. A spec da F4 garante no máximo uma em andamento por trilha (INS-07).

---

## 7. Templates

| Template | Situação |
|---|---|
| `trilhas/detalhe.html` | Para o empreendedor: as execuções liberadas, em ordem, com status, prazo, "Atrasada", o comentário da última devolução, o botão "Marcar como concluída" e o progresso. Na inscrição pausada, o aviso já existente e nenhum botão de marcar (A-06). Para o dono: link "Liberar atividades" |
| `trilhas/execucao.html` | **Novo.** Detalhe da execução com o histórico |
| `trilhas/execucao_acao.html` | **Novo.** Confirmação ou form da ação, com o botão nomeado pela ação ("Marcar como concluída", "Devolver") |
| `trilhas/minhas_atividades.html` | **Novo.** Lista com filtro e paginação |
| `trilhas/fila_validacao.html` | **Novo.** Fila com empreendimento, trilha, atividade e data da marcação |
| `trilhas/liberacao.html` | **Novo.** Inscrições e atividades ocultas, com "Liberar" |
| `trilhas/_selo_execucao.html` | **Novo.** Selo de status e de atraso, sempre com texto (RNF-05) |
| `trilhas/trilhas_inscritas.html` | Progresso de cada inscrição ("2 de 5 obrigatórias" ou "Sem atividades obrigatórias") |
| `partials/header.html` | Links "Minhas atividades" e "Fila de validação" |

O progresso aparece em texto, com ou sem barra (RNF-05). Comentários e motivos usam o filtro `texto_formatado`.

---

## 8. Outros ajustes

- **`popular_banco`:** as inscrições já ganham execuções pela regra de criação. Acrescentar uma execução marcada, uma devolvida e uma atividade oculta, para a demonstração.
- **`AGENTS.md`:** citar `TRANSICOES_EXECUCAO` em `trilhas/regras_execucao.py` ao lado de `TRANSICOES_INSCRICAO`.
- **`/admin/`:** nada; os models novos não são registrados (RN-16).

---

## 9. Testes

Arquivo novo `trilhas/test_f5.py`, com o ID no nome (Art. 6.2). Todo controle de acesso testa o caso negado (Art. 6.3). Para mudar "hoje" nos testes de prazo, `unittest.mock.patch` em `django.utils.timezone.now`, sem dependência nova.

| Critério | Teste |
|---|---|
| A-01 | `test_a01_inscricao_cria_execucoes_das_atividades_ativas` |
| A-02 | `test_a02_atividade_nova_cria_execucoes_so_para_ativas_e_pausadas` |
| A-03 | `test_a03_atividade_oculta_nasce_oculta_e_nao_aparece` |
| A-04 | `test_a04_marcar_com_validacao_fica_aguardando_e_progresso_nao_muda` |
| A-05 | `test_a05_marcar_sem_validacao_conclui_e_progresso_sobe` |
| A-06 | `test_a06_inscricao_pausada_sem_botao_e_marcacao_forjada_recusada` |
| A-07 | `test_a07_execucao_oculta_por_endereco_direto_da_404_sem_titulo` |
| A-08 | `test_a08_so_a_conta_do_empreendimento_marca` (IS, professor dono, conta de B) |
| A-09 | `test_a09_desfazer_volta_a_pendente_e_concluida_nao_desfaz` |
| A-10 | `test_a10_devolver_exige_comentario_e_ciclo_ate_concluir` |
| A-11 | `test_a11_so_o_dono_valida_devolve_e_reabre` (outro professor; IS em trilha de professor) |
| A-12 | `test_a12_reabrir_exige_motivo_e_volta_a_pendente` |
| A-12b | `test_a12b_valida_com_pausada_e_recusa_com_encerrada` |
| A-13 | `test_a13_comentario_formatado_e_limpo` |
| A-14 | `test_a14_historico_em_ordem_sem_rota_de_edicao` |
| A-15 | `test_a15_liberar_para_um_nao_libera_para_outro_e_prazo_conta_da_liberacao` |
| A-16 | `test_a16_so_o_dono_libera` |
| A-17 | `test_a17_liberada_nao_volta_a_oculta` |
| A-18 | `test_a18_nao_libera_com_inscricao_pausada` |
| A-19 | `test_a19_prazo_em_dias_conta_da_disponibilidade` |
| A-20 | `test_a20_atrasada_calculada_e_some_ao_concluir`, `test_a20_propriedade_e_filtro_de_atraso_concordam` |
| A-21 | `test_a21_reativar_adia_prazo_em_dias_e_soma_pausas`, `test_a21_pausada_nao_fica_atrasada` |
| A-21b | `test_a21b_prazo_fixo_nao_e_adiado` |
| A-22 | `test_a22_progresso_ignora_ocultas_e_muda_ao_liberar` |
| A-23 | `test_a23_atividade_arquivada_sai_do_progresso_e_execucao_fica` |
| A-24 | `test_a24_sem_obrigatoria_mostra_sem_atividades_obrigatorias` |
| A-25 | `test_a25_minhas_atividades_filtra_atrasadas_ordena_e_isola` |
| A-26 | `test_a26_fila_do_dono_em_ordem_e_fila_da_is` |
| A-27 | `test_a27_execucao_de_atividade_arquivada_nao_muda` (marcar, validar, devolver, reabrir e liberar) |
| Permissão | `test_rotas_da_f5_negam_admin_e_papeis_errados` (incluindo `minhas_atividades` para professor e `fila_validacao` para empreendedor) |
| Clique duplo | `test_marcar_duas_vezes_grava_uma_linha` |
| Migração | `test_migracao_cria_execucoes_das_inscricoes_em_andamento` |
| J-5 | `test_j5_marcar_devolver_marcar_validar` |
| J-9 | `test_j9_liberacao_por_empreendimento` |

**Testes existentes:** `test_a07b_empreendedor_nao_ve_atividade_oculta_antes_da_f5` (F3) sai, substituído por A-03 (seção 6). Os testes da F4 que criam inscrições passam a criar execuções sem mudar o que verificam; a contagem de registros considera a trilha de Pré-incubação criada pela migração `0005`.

**Verificação final:** `python manage.py test` e `python manage.py makemigrations --check --dry-run` sem erros.

---

## 10. Desempenho (RNF-06)

- Detalhe da trilha, Minhas atividades e fila usam `select_related('atividade', 'inscricao__empreendimento', 'inscricao__trilha')` e as contagens da seção 4.5 na própria consulta, sem uma consulta por linha.
- Índices: a restrição `execucao_unica` já indexa `(inscricao, atividade)`. Um índice em `(status)` atende a fila. Outros só se a medição pedir.

---

## 11. Riscos

| Risco | Mitigação |
|---|---|
| Esquecer a criação de execuções num caminho de inscrição | Um único ponto, `_criar_inscricao` (F4); teste para inscrever, lote, avançar, definir etapa e Pré-incubação automática |
| Prazo e atraso divergirem entre a propriedade e a consulta | Um teste compara os dois (A-20) |
| Conflito de numeração de migrações com F3 T8/T9 e F4 T8 | Números decididos no PR; a F5 entra depois da F3 T9 |
| Reversa da migração de dados apagar trabalho | A reversa recusa se houver histórico (seção 3) |
| Prazos já vencidos aparecerem como atrasados assim que a F5 entrar | Aceito (decisão 7.11). Antes do deploy, contar quantas execuções nascem atrasadas e avisar a IS |

---

## 12. Pontos levados à spec

A spec aprovada não respondia a estes pontos. O responsável aceitou as propostas em 2026-11-30, e a spec as registra.

| # | Ponto | Decisão | Na spec |
|---|---|---|---|
| 12.1 | Execução de atividade arquivada por endereço direto | Todas as ações são recusadas (seção 4.2, passo 3) | 3.1.6, 7.8, A-27 |
| 12.2 | Conclusão automática da inscrição pelo progresso | Fora da F5 | Seção 5, 7.9 |
| 12.3 | Início do empreendedor com próximas atividades e devoluções | Fora da F5; depende de uma revisão de spec | Seção 5, 7.10 |
| 12.4 | Prazos já vencidos na implantação | Aceitos; a IS é avisada antes do deploy (seção 11) | 7.11 |
