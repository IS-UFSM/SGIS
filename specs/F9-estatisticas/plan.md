# F9 · Estatísticas da IS — plan

**Estado:** aprovado · **Data:** 2026-11-30 (aprovado pelo responsável na conversa de trabalho, Constituição 9.2)
**Spec:** [`spec.md`](spec.md) (aprovada) · **Constituição:** [`../00-constituicao.md`](../00-constituicao.md) · **Depende de:** F5 T4 e T5 (atraso, progresso e fila de validação), F4 T8 (desistência); para a aparência, F11 T1 a T3

Como implementar o painel de estatísticas da IS. Nenhuma regra nova: onde este plano precisa de uma decisão técnica, ela está marcada como **Decisão de plano**.

---

## 1. Visão geral

| Camada | Arquivo | O que muda |
|---|---|---|
| App | `estatisticas/` (**novo**) | Cálculos, explicações, view, templates e testes. **Sem models e sem migrações** (Art. 4.3) |
| Cálculos | `estatisticas/calculos.py` | Uma função por bloco do painel, cada número com a sua explicação (3.4.3) |
| Etapa | `trilhas/regras.py` | `anotar_incubacao_concluida`, a versão em consulta de `incubacao_concluida` |
| Views e URLs | `estatisticas/views.py`, `estatisticas/urls.py` | Rota `estatisticas/`, só para a IS |
| Templates | `estatisticas/templates/estatisticas/` | Painel, quadro por professor e o componente de número com "Como é calculado" |
| Navegação | `sgis/navegacao.py` (F11) | "Estatísticas" no menu da IS |
| Configuração | `sgis/settings.py`, `sgis/urls.py`, `AGENTS.md` | App novo e sua rota |
| Testes | `estatisticas/tests.py` | A-01 a A-10 e o desempenho |

**Nenhuma dependência nova.** Os gráficos (EST-03), se entrarem, são barras em HTML e CSS, sem biblioteca (seção 7).

**Decisão de plano · app próprio, sem models.** O painel lê dados de `usuarios`, `empreendimentos` e `trilhas`; um app separado deixa os cálculos de relatório fora das regras de cada um e não cria dependência circular.

---

## 2. Número com explicação (3.4)

```python
@dataclass(frozen=True)
class Numero:
    rotulo: str          # "Aguardando validação"
    valor: int | str     # 3, "62%", "9 dias", "—"
    explicacao: str      # "Como é calculado", em texto
    link: str = ''       # lista correspondente, quando existe (3.1.4)
```

- Cada função de `calculos.py` devolve `Numero`s. As explicações ficam em constantes no mesmo arquivo, logo acima da função que faz a conta (3.4.3): quem muda uma vê a outra.
- Toda explicação diz o que entra, o que fica de fora e que os números são do momento em que a página foi aberta (3.4.1).
- **Decisão de plano · número sem dado.** Divisão por zero (nenhuma atividade obrigatória) e fila vazia mostram "—", com a explicação dizendo por quê, em vez de 0% ou "0 dias".

Explicações obrigatórias pela spec (A-10), redigidas no plano para não serem decididas na hora:

| Número | Explicação |
|---|---|
| Taxa de conclusão | "Atividades obrigatórias concluídas ÷ atividades obrigatórias, nas inscrições ativas e pausadas. Não contam atividades ocultas nem arquivadas, nem inscrições concluídas ou canceladas." |
| Atrasadas | "Atividades com prazo vencido e ainda não concluídas, nas inscrições ativas. Inscrições pausadas não contam atraso. Não contam atividades ocultas nem arquivadas." |
| Mais antiga na fila | "Dias desde que o empreendimento marcou como feita a atividade que espera validação há mais tempo, contados até hoje." |

---

## 3. Cálculos (`estatisticas/calculos.py`)

| Função | Bloco | Como | Consultas |
|---|---|---|---|
| `contas()` | Contas (A-01) | `Usuario` sem o papel admin, `values('papel', 'is_active').annotate(Count)` | 1 |
| `empreendimentos()` | Empreendimentos (A-02) | Ativos e desativados; os ativos com `anotar_etapa_atual` e `anotar_incubacao_concluida`, agregados por etapa | 2 |
| `inscricoes()` | Inscrições (A-03) | Por trilha, `Count` com `filter` por status; cancelamento separado entre desistência e cancelada pela IS | 1 |
| `atividades()` | Atividades (A-04, A-06) | Sobre as execuções **consideradas** da F5 nas inscrições ativas e pausadas: `Count` por status, atrasadas com `filtro_atrasadas`, taxa com obrigatórias e obrigatórias concluídas | 1 |
| `fila()` | Fila de validação (A-05) | Execuções aguardando validação: `Count` e `Min` da data da marcação | 1 |
| `por_professor()` | Quadro (A-08) | Professores ativos com trilhas por estado, atendidos e aguardando com a mais antiga; ordenado pelo aguardando, decrescente, e por nome | 3 |

- **Atividades: o mesmo universo das consultas da F5.** `consideradas` e `filtro_atrasadas` vêm de `trilhas/regras_execucao.py`, sem regra própria. O painel conta as execuções por status no mesmo universo da taxa (inscrições ativas e pausadas, execuções consideradas).
  **Decisão de plano.** A spec define o universo só para a taxa (3.1.1) e para as atrasadas (3.1.2). Contar os status no mesmo universo faz os números do bloco somarem entre si; a explicação de cada um diz isso.
- **Desistência** (A-03): `cancelado_por = empreendimento.representante`, a mesma definição de `Inscricao.foi_desistencia` (F4, seção 11), escrita como `Q(cancelado_por=F('empreendimento__representante'))`.
- **Fila: data da marcação.** A data é a da última linha "marcada como feita" do `HistoricoExecucao`, por `Subquery`. Os dias são contados entre datas locais (`timezone.localdate`), como o atraso na F5.
- **Concluíram a incubação** (A-02): `anotar_incubacao_concluida(queryset)` em `trilhas/regras.py`, com a regra de `incubacao_concluida` (sem etapa atual e inscrição de etapa mais recente na Desincubação, concluída) escrita com `Subquery`. Um teste compara as duas versões nos mesmos dados.
- **Atendidos por professor** (3.2.1): a regra de `empreendimentos_atendidos` (RN-03), contada com `Count('trilhas__inscricoes__empreendimento', distinct=True)`, e um teste compara com a função da F3.
- **Decisão de plano · desativados.** Contas e empreendimentos desativados aparecem só nas próprias contagens de situação. Inscrições e execuções contam todas, sem olhar se o empreendimento foi desativado, porque a desativação já encerra o que estava em andamento (F2).

### 3.1 Links (3.1.4)

| Número | Leva para |
|---|---|
| Contas por papel e situação | `usuarios:lista?papel=…&status=…` |
| Empreendimentos por situação e por etapa | `empreendimentos:lista?situacao=…&etapa=…` |
| Inscrições de uma trilha | Detalhe da trilha (F3) |
| Aguardando validação, no total | `trilhas:fila_validacao` (F5) |

Os números sem lista que os mostre (por status de execução, atrasadas, taxa, concluíram a incubação) ficam sem link. Nenhuma lista nova é criada para isso (spec, seção 5).

---

## 4. Rotas e views

| Rota | Nome | Método | Quem | O que faz | Critérios |
|---|---|---|---|---|---|
| `estatisticas/` | `estatisticas:painel` | GET | IS | Os cinco blocos do painel e, abaixo, o quadro por professor | A-01 a A-10 |

- `@papel_requerido(Usuario.Papel.IS)`: professor, empreendedor e admin recebem 403 (A-07).
- A página diz no topo "Números de DD/MM/AAAA às HH:MM", a hora da consulta (3.1).

---

## 5. Templates

| Template | Conteúdo |
|---|---|
| `estatisticas/painel.html` | Um bloco por seção de 3.1, em largura de lista (F11); no celular, um bloco abaixo do outro |
| `estatisticas/_numero.html` | Rótulo, valor (com link, se houver) e `<details><summary>Como é calculado</summary>…</details>` |
| `estatisticas/_quadro_professores.html` | Tabela com cabeçalhos de coluna (`<th scope="col">`) e a explicação de cada coluna abaixo da tabela |

**Decisão de plano · `<details>` para "Como é calculado".** É texto na página, abre pelo teclado (Enter e espaço) e é anunciado pelo leitor de tela, sem JavaScript (3.4.2, A-09). No quadro por professor, a explicação vai uma vez por coluna, e não em cada célula, para a tabela continuar legível.

---

## 6. Desempenho (3.6)

- Cada bloco usa um número fixo de consultas (tabela da seção 3), que não cresce com os dados: 9 no total, mais as da sessão.
- Teste `assertNumQueries` com dados pequenos e com dez vezes mais dados, que devem dar o mesmo número de consultas.
- Medição manual, descrita no PR: `popular_banco` com uma opção de volume (100 empreendimentos, 30 trilhas, 2.000 execuções) e o tempo da página no `runserver`, que tem de ficar abaixo de 3 segundos.
- **Decisão de plano · sem cache.** Os números são do momento (3.1); com consultas fixas, o volume de referência não precisa de cache.

---

## 7. Gráficos (EST-03, prioridade C)

Só se a tarefa T4 for feita. Barras horizontais em HTML (`<div>` com largura proporcional), para empreendimentos por etapa e execuções por status, com a tabela de números ao lado e as mesmas explicações (3.3, 3.4.4). Cores da F11, com o número escrito em cada barra, sem depender da cor (RNF-05).

---

## 8. Outros ajustes

- **`sgis/settings.py`:** `estatisticas` em `INSTALLED_APPS`.
- **`sgis/urls.py`:** `path('estatisticas/', include('estatisticas.urls'))`.
- **`sgis/navegacao.py`:** "Estatísticas" no menu da IS, área `estatisticas`.
- **`AGENTS.md`:** `estatisticas/` na tabela de estrutura.
- **`popular_banco`:** opção `--volume` com os dados de referência de 3.6, só para medir em desenvolvimento.

---

## 9. Testes

Arquivo `estatisticas/tests.py`, com o ID no nome (Art. 6.2). Datas controladas com `unittest.mock.patch` de `timezone.now`, como na F5. Lembrar que a migração `trilhas/0005` cria a trilha de pré-incubação também no banco de testes.

| Critério | Teste |
|---|---|
| A-01 | `test_a01_contas_por_papel_e_situacao_sem_admin` |
| A-02 | `test_a02_empreendimentos_por_etapa_concluidos_e_desativado_fora` |
| A-03 | `test_a03_inscricoes_por_trilha_com_desistencia_separada` |
| A-04 | `test_a04_execucoes_por_status_atrasadas_e_taxa` |
| A-05 | `test_a05_fila_com_total_e_mais_antiga_em_dias` |
| A-06 | `test_a06_oculta_e_arquivada_fora_da_taxa` |
| A-07 | `test_a07_painel_nega_professor_empreendedor_e_admin` |
| A-08 | `test_a08_quadro_por_professor_ordenado_por_aguardando` |
| A-09 | `test_a09_todo_numero_tem_como_e_calculado_em_details` |
| A-10 | `test_a10_explicacao_da_taxa_diz_o_que_entra_e_o_que_fica_fora` |
| 2 | `test_sem_dado_mostra_traco` |
| 3 | `test_incubacao_concluida_em_consulta_igual_a_funcao` e `test_atendidos_igual_a_regra_da_f3` |
| 3.1.4 | `test_numeros_levam_as_listas_filtradas` |
| 3.6 | `test_painel_usa_numero_fixo_de_consultas` |

**Verificação final:** `python manage.py test` e `python manage.py makemigrations --check --dry-run` sem erros.

---

## 10. Riscos

| Risco | Mitigação |
|---|---|
| Os números divergirem do que a F5 e a F6 mostram | O painel usa `consideradas` e `filtro_atrasadas` da F5, sem regra própria; testes comparam as versões em consulta com as funções originais |
| A explicação ficar desatualizada quando o cálculo mudar | Explicação e cálculo no mesmo arquivo, lado a lado (3.4.3); o teste A-10 confere o texto da taxa |
| A F5 mudar nomes antes de a F9 começar | A F9 começa depois da F5 T5; os nomes estão no plano da F5 |
| Página lenta com volume real | Consultas fixas, teste de consultas e medição com `popular_banco --volume` |
