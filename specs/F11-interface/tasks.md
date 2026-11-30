# F11 · Interface — tasks

**Estado:** aprovado · **Data:** 2026-11-30 (aprovado pelo responsável na conversa de trabalho, Constituição 9.2)
**Spec:** [`spec.md`](spec.md) (aprovada) · **Plano:** [`plan.md`](plan.md) (aprovado)

Cada tarefa cabe num PR e vira uma issue no GitHub. O título da issue é o título da tarefa; o corpo é o bloco da tarefa. Toda tarefa termina com `python manage.py test` e `python manage.py makemigrations --check --dry-run` sem erros.

**Tamanho:** P (algumas horas) · M (1 a 2 dias).

| Tarefa | Issue | Entrada na `main` |
|---|---|---|
| T1 · Layout comum com a identidade da IS | #87 | — |
| T2 · Cabeçalho e navegação | #88 | — |
| T3 · Formulários, mensagens e selos | #89 | — |
| T4 · Confirmação única | #90 | — |
| T5 · Paginação e listas vazias | #91 | — |
| T6 · Vocabulário e Início da IS | #92 | — |
| T7 · Revisão de celular e teclado | #93 | — |

---

## Ordem e dependências

```text
T1 ─┬─▶ T2 ─┐
    ├─▶ T3 ─┼─▶ T7
    ├─▶ T4 ─┤
    ├─▶ T5 ─┤
    └─▶ T6 ─┘
```

- **T1** vem primeiro: as outras usam as cores, as classes e o layout dela.
- **T2 a T6** podem andar em paralelo depois de T1. Várias mexem nos mesmos templates: combinem quem mergeia primeiro.
- **T7** é a revisão final, com o roteiro manual (`plan.md`, seção 10).
- As tarefas da F3, F4 e F5 que mudam telas usam as classes da T1 assim que ela entrar.

---

## T1 · Layout comum com a identidade da IS

**Branch:** `feat/f11-layout` · **Tamanho:** M · **Depende de:** —

**Objetivo:** toda tela tem a mesma estrutura, as cores e a fonte da IS e a marca oficial (3.1, 3.5.1, 3.5.5, 3.5.6, 3.9). `plan.md`, seções 2 e 3.

**Fazer:**
- [ ] `base.html`: link "Ir para o conteúdo", `main#conteudo`, área de mensagens, blocos `largura` e `voltar`, `lang="pt-BR"`.
- [ ] Cores institucionais no `tailwind.config` e em `sgis/interface.py`; sai a cor `brand`.
- [ ] Classes de componente (`botao-*`, `campo*`, `selo`, `cartao`, `tabela*`, foco).
- [ ] Open Sans em `sgis/static/sgis/fontes/`, com a licença.
- [ ] Marca oficial horizontal e vertical em `sgis/static/sgis/marca/`; cabeçalho e login com a marca.
- [ ] Templates existentes estendem o layout e escolhem a largura.

**Testes novos:**
- [ ] `test_a01_toda_tela_autenticada_usa_o_layout_comum`
- [ ] `test_a11_contraste_dos_pares_de_cor`, `test_a19_cores_claras_fora_de_texto_e_foco`, `test_cores_do_base_iguais_as_de_interface`
- [ ] `test_a18_marca_oficial_no_cabecalho_e_no_login_com_tamanho_minimo`

---

## T2 · Cabeçalho e navegação

**Branch:** `feat/f11-navegacao` · **Tamanho:** M · **Depende de:** T1

**Objetivo:** cada papel vê só os seus destinos, sabe onde está, volta para onde veio e usa tudo no celular; sair é seguro (3.2, 3.4.1, 3.5.7, RNF-01). `plan.md`, seção 4.

**Fazer:**
- [ ] `sgis/navegacao.py` e o context processor; item atual com `aria-current`.
- [ ] Menu recolhível com `<details>` abaixo de 768 px, com "Minha conta" e "Sair".
- [ ] "Nova trilha" sai do menu e vai para a tela de trilhas.
- [ ] `partials/voltar.html` em todas as telas abaixo de uma área.
- [ ] `logout_view` só por POST; "Sair" como formulário.
- [ ] `accesskey` 1 e 2 e o script de apoio.

**Testes novos:**
- [ ] `test_a02_menu_so_com_destinos_do_papel_e_um_item_atual`
- [ ] `test_a03_voltar_leva_a_area_de_origem`
- [ ] `test_a04_sair_por_get_nao_encerra_a_sessao`, `test_a04_sair_por_post_encerra`
- [ ] `test_a20_atalhos_e_link_ir_para_o_conteudo`

---

## T3 · Formulários, mensagens e selos

**Branch:** `feat/f11-componentes` · **Tamanho:** M · **Depende de:** T1

**Objetivo:** todo formulário mostra os erros do mesmo jeito, toda mensagem aparece na tela seguinte e todo status tem o mesmo selo com texto (3.1.3, 3.1.4, 3.3.1, 3.3.2, 3.5.3, 3.5.4, 3.7.1). `plan.md`, seções 5 e 6.

**Fazer:**
- [ ] `FORM_RENDERER` e os modelos `field.html` e `widgets/select.html`; `partials/erros_formulario.html`.
- [ ] Mensagens só no `base.html`; sair das telas que as mostram por conta própria.
- [ ] `SELOS`, a tag `{% selo %}` e `partials/selo.html` em todas as telas com status.
- [ ] Achar e trocar o "- Select an option -".

**Testes novos:**
- [ ] `test_a05_mensagem_aparece_na_tela_seguinte`
- [ ] `test_a06_form_com_erro_avisa_no_topo_e_marca_o_campo`
- [ ] `test_a13_todo_selo_tem_texto`
- [ ] `test_a14_campos_com_rotulo_e_botoes_de_icone_com_nome`
- [ ] `test_a17_nenhuma_tela_mostra_select_an_option`

---

## T4 · Confirmação única

**Branch:** `feat/f11-confirmacao` · **Tamanho:** M · **Depende de:** T1

**Objetivo:** toda ação irreversível pede confirmação do mesmo jeito, dizendo o que vai acontecer (3.3.3, 3.3.4). `plan.md`, seção 7.

**Fazer:**
- [ ] `partials/confirmacao.html`.
- [ ] GET de confirmação nas rotas da tabela da seção 7 do plano; sai todo `confirm()` do navegador.
- [ ] Remover contato e a confirmação da IS em trilha alheia passam ao padrão, mantendo a checagem no servidor.

**Testes novos:**
- [ ] `test_a07_cada_acao_de_3_3_3_tem_confirmacao_e_desistir_nao_muda_nada`
- [ ] Os testes atuais de TRL-07 continuam passando

---

## T5 · Paginação e listas vazias

**Branch:** `feat/f11-listas` · **Tamanho:** P · **Depende de:** T1

**Objetivo:** listas longas em páginas de 20, sem perder o filtro, e listas vazias que dizem o porquê e o que fazer (3.6, 3.8). `plan.md`, seção 8.

**Fazer:**
- [ ] `sgis/paginacao.py` e `partials/paginacao.html`.
- [ ] Paginar contas, empreendimentos, todas as trilhas, minhas trilhas (professor) e inscrições.
- [ ] `partials/lista_vazia.html` em todas as listas.

**Testes novos:**
- [ ] `test_a15_lista_paginada_mantem_o_filtro`
- [ ] `test_a16_lista_vazia_explica_e_oferece_limpar_filtros`

---

## T6 · Vocabulário e Início da IS

**Branch:** `feat/f11-vocabulario` · **Tamanho:** P · **Depende de:** T1

**Objetivo:** os rótulos usam os termos da spec, e o Início da IS deixa de dizer que o sistema está em implantação (3.7.2; decisões 7.3, 7.4, 7.5 e 7.10). `plan.md`, seção 9.

**Fazer:**
- [ ] "Novo empreendimento" na lista de empreendimentos.
- [ ] "Papel" no cadastro e na edição de conta.
- [ ] Empreendedor sem o estado da trilha, só o da inscrição.
- [ ] Início da IS só com os atalhos.

**Testes novos:**
- [ ] Um teste por decisão, com o rótulo esperado na tela

---

## T7 · Revisão de celular e teclado

**Branch:** `feat/f11-revisao` · **Tamanho:** M · **Depende de:** T2 a T6

**Objetivo:** todas as telas passam no roteiro manual de celular (360 px) e teclado (3.4, 3.5.2). `plan.md`, seção 10.

**Fazer:**
- [ ] Rodar o roteiro em todas as telas da seção 9 do plano, no Chrome e no Firefox.
- [ ] Corrigir o que rolar na horizontal, ficar fora da tela ou perder o foco.
- [ ] Registrar o resultado do roteiro no PR, tela por tela.

**Pronto quando:**
- [ ] A-08, A-09, A-10 e A-12 conferidos e registrados no PR.
