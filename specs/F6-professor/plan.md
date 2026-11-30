# F6 · Visão do professor — plan

**Estado:** aprovado · **Data:** 2026-11-30 (aprovado pelo responsável na conversa de trabalho, Constituição 9.2)
**Spec:** [`spec.md`](spec.md) (aprovada) · **Constituição:** [`../00-constituicao.md`](../00-constituicao.md) · **Depende de:** F5 T3, T4 e T5 (devolução no histórico, atraso e progresso) e, para a aparência, F11 T1 a T3

Como implementar o painel do professor sobre as execuções da F5. Nenhuma regra nova: onde este plano precisa de uma decisão técnica, ela está marcada como **Decisão de plano**.

---

## 1. Visão geral

| Camada | Arquivo | O que muda |
|---|---|---|
| Regras | `trilhas/regras_painel.py` (**novo**) | Números por inscrição, situação do empreendimento e a lista ordenada do painel |
| Forms | `trilhas/forms.py` | `FiltroPainelForm`: situação, trilha e "mostrar desativados" |
| Views e URLs | `trilhas/views.py`, `trilhas/urls.py` | Rota `trilhas/painel/`; a fila de validação da F5 aceita filtro por inscrição |
| Início | `usuarios/views.py` | O Início do professor passa a ser o painel |
| Navegação | `sgis/navegacao.py` (F11) | Destino "Painel" no menu do professor |
| Templates | `trilhas/templates/trilhas/painel.html` (**novo**) | Painel com cartões por empreendimento |
| Testes | `trilhas/test_f6.py` (**novo**) | A-01 a A-09 e a jornada J-6 |

**Nenhuma dependência nova. Nenhum model novo, nenhuma migração:** tudo é calculado sobre `Inscricao`, `Execucao` e `HistoricoExecucao` (Art. 4.3).

---

## 2. Regras (`trilhas/regras_painel.py`)

### 2.1 Situação

```python
class Situacao(models.TextChoices):      # na ordem do painel (3.4.1)
    ATENCAO = 'atencao', 'Atenção'
    EM_DIA = 'em_dia', 'Em dia'
    SEM_ATIVIDADES = 'sem_atividades', 'Sem atividades'
    CONCLUIDO = 'concluido', 'Concluído'

DIAS_ATENCAO = 7   # pendência 6 da spec mãe; decisão 7.4
```

`situacao(numeros)` aplica a tabela de 3.3 sobre as execuções **consideradas** (F5: liberadas, de atividade não arquivada) das inscrições **ativas ou pausadas** do empreendimento nas trilhas do professor, nesta ordem:

1. Nenhuma inscrição ativa ou pausada nas trilhas do professor → **Concluído** (todas terminaram).
2. Alguma execução atrasada, ou devolvida há mais de 7 dias → **Atenção**.
3. Alguma execução não concluída → **Em dia**.
4. Nenhuma execução considerada → **Sem atividades**.
5. Senão (todas concluídas) → **Concluído**.

- **Atrasada:** o `filtro_atrasadas` da F5, que já exclui as inscrições pausadas.
- **Devolvida há mais de 7 dias** (3.3.1): status Devolvida e a última linha "devolvida" do histórico com data **anterior a hoje menos 7 dias**, comparando datas locais. Devolvida há 8 dias entra; há 7 ou menos, não (A-03).

**Decisão de plano · a ordem das regras.** A spec lista Concluído antes de Sem atividades e diz que a ordem da tabela é a prioridade (3.3.3). O plano põe "todas as inscrições terminaram" primeiro, porque, sem inscrição em andamento, nada é considerado, e o empreendimento cairia em "Sem atividades" em vez de "Concluído", que é o que 3.3 manda para esse caso. Para as inscrições em andamento, a ordem é a da tabela.

### 2.2 Números por inscrição (PRO-01)

```python
def numeros_por_inscricao(professor):
    """Uma consulta: para cada inscrição nas trilhas do professor, as contagens."""
```

Uma consulta agregada sobre `Execucao`, filtrada por `inscricao__trilha__usuario_criador=professor` e pelas consideradas, agrupada por inscrição, com `Count(..., filter=Q(...))`:

| Contagem | Uso |
|---|---|
| obrigatórias e obrigatórias concluídas | Progresso (F5, EXE-09) |
| aguardando validação | Coluna e link para a fila |
| atrasadas | Coluna e situação |
| não concluídas | Situação (Em dia) |
| devolvidas há mais de 7 dias | Situação (Atenção), por `Exists` sobre o histórico |
| consideradas | Situação (Sem atividades) |

As inscrições sem execução nenhuma também aparecem, com zeros.

### 2.3 Lista do painel

```python
def painel(professor, situacao=None, trilha=None, desativados=False):
    """PRO-01, PRO-02, PRO-03: empreendimentos atendidos, com inscrições e situação, ordenados."""
```

- **Quem entra** (3.1): `empreendimentos_atendidos(professor)` (F3), que já inclui as inscrições em qualquer status (PRO-03). Os desativados só com `desativados=True` (decisão 7.3).
- **O que entra de cada um** (3.2): só as inscrições nas trilhas **do professor**, com trilha, status (`rotulo_status`, F4) e os números de 2.2. As de outros donos não entram nos números (decisão 7.1).
- **Ordem** (3.4.1): Atenção, Em dia, Sem atividades, Concluído; dentro de cada grupo, por nome.
- **Filtros** (3.4.2): situação e uma trilha do professor.

**Decisão de plano · ordenar em Python.** A situação depende de várias contagens e não é um campo. O painel monta a lista inteira do professor (os empreendimentos que ele atende, na casa das dezenas) com duas consultas (2.2 e a dos empreendimentos com as inscrições), ordena e pagina a lista com o `paginar` da F11 (20 por página). Se um professor passar a atender centenas de empreendimentos, a ordenação vai para a consulta; ver seção 7.

---

## 3. Rotas e views

| Rota | Nome | Método | Quem | O que faz | Critérios |
|---|---|---|---|---|---|
| `trilhas/painel/` | `painel` | GET | Professor | `regras_painel.painel` com o `FiltroPainelForm`; lista paginada | A-01 a A-04, A-07 a A-09 |
| `/` (Início) | `home` | GET | Professor | Redireciona para `trilhas:painel` em vez de `trilhas:minhas` (decisão 7.2) | J-6 |
| `trilhas/validacao/?inscricao=<pk>` | `fila_validacao` (F5) | GET | Professor e IS | Aceita o filtro por uma inscrição, para o link de "aguardando validação" (3.2.4). A inscrição precisa ser de trilha do dono; senão, o filtro é ignorado | A-01 |

- `@papel_requerido(Usuario.Papel.PROFESSOR)`: a IS, o empreendedor e o admin recebem 403 (A-08).
- Cada empreendimento leva ao perfil (F2), que já aplica a regra de quem vê (EMP-05, RN-03). O painel não muda essa regra (A-05, A-06).
- **Decisão de plano · o painel é uma rota própria, e o Início redireciona.** Assim o item "Painel" do menu tem uma área própria, e a F10 acrescenta o carrossel de banners no topo do painel quando ele for o Início do professor.

---

## 4. Template `trilhas/painel.html`

- Largura de lista (F11). Título "Painel".
- Filtros no topo, com "Limpar filtros". Lista vazia no padrão da F11, com motivo: "Nenhum empreendimento inscrito nas suas trilhas" ou "Nenhum resultado para os filtros".
- Um **cartão por empreendimento**: nome (link para o perfil), etapa atual (F4, `etapa_atual`) e o **selo da situação**, com texto (A-09; o selo entra na tabela `SELOS` da F11).
- Dentro do cartão, uma linha por inscrição nas trilhas do professor: trilha (link para o detalhe), status da inscrição, progresso em texto ("3 de 5 obrigatórias"), "2 aguardando validação" (link para a fila filtrada) e "1 atrasada".
- Inscrição concluída ou cancelada aparece em leitura, sem números de pendência (PRO-03).
- No celular, a linha de cada inscrição quebra em blocos, sem rolar na horizontal (F11, 3.4).

---

## 5. Outros ajustes

- **`sgis/navegacao.py`:** o professor ganha "Painel" como primeiro destino, área `painel`.
- **`popular_banco`:** o professor de exemplo passa a ter um empreendimento em Atenção, um Em dia e um Concluído.

---

## 6. Testes

Arquivo novo `trilhas/test_f6.py`, com o ID no nome (Art. 6.2). Datas controladas com `unittest.mock.patch` de `timezone.now`, como na F5.

| Critério | Teste |
|---|---|
| A-01 | `test_a01_painel_mostra_atendidos_com_progresso_aguardando_e_atrasadas` |
| A-02 | `test_a02_atencao_vem_antes_de_em_dia` |
| A-03 | `test_a03_devolvida_ha_8_dias_e_atencao_e_ha_6_nao` |
| A-04 | `test_a04_tudo_concluido_e_concluido_e_tudo_oculto_e_sem_atividades` |
| A-05 | `test_a05_inscricao_concluida_continua_no_painel_e_perfil_abre` |
| A-06 | `test_a06_professor_que_nao_atende_nao_ve_e_recebe_403_no_perfil` |
| A-07 | `test_a07_atraso_em_trilha_de_outro_professor_nao_conta` |
| A-08 | `test_a08_painel_nega_is_empreendedor_e_admin` |
| A-09 | `test_a09_situacao_escrita_em_texto` |
| 3.1.3 | `test_desativado_so_aparece_com_o_filtro` |
| 3.4 | `test_filtros_por_situacao_e_trilha_e_ordem_por_nome_no_grupo` |
| 3.2.4 | `test_fila_filtrada_por_inscricao_e_filtro_de_outro_dono_ignorado` |
| 2.1 | `test_todas_as_inscricoes_terminadas_e_concluido` |
| Início | `test_inicio_do_professor_leva_ao_painel` |
| J-6 | `test_j6_professor_acompanha_pelo_painel` |
| Consultas | `test_painel_usa_numero_fixo_de_consultas` (`assertNumQueries`, com 1 e com 10 empreendimentos) |

**Verificação final:** `python manage.py test` e `python manage.py makemigrations --check --dry-run` sem erros.

---

## 7. Riscos

| Risco | Mitigação |
|---|---|
| A situação calculada aqui divergir do que a F5 chama de atrasada ou de progresso | O painel usa `filtro_atrasadas` e as mesmas consideradas da F5, sem regra própria |
| Professor com muitos empreendimentos deixar o painel lento | Duas consultas fixas (teste de `assertNumQueries`); se passar de 3 s com dados reais (RNF-06), a ordenação vai para a consulta com `Case`/`When` |
| A F5 mudar nomes de funções antes de a F6 começar | A F6 começa depois da F5 T5; os nomes estão no plano da F5 |
