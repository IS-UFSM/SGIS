# F10 · Banners — tasks

**Estado:** aprovado · **Data:** 2026-11-30 (aprovado pelo responsável na conversa de trabalho, Constituição 9.2)
**Spec:** [`spec.md`](spec.md) (aprovada) · **Plano:** [`plan.md`](plan.md) (aprovado)

Cada tarefa cabe num PR e vira uma issue no GitHub. O título da issue é o título da tarefa; o corpo é o bloco da tarefa. Toda tarefa termina com `python manage.py test` e `python manage.py makemigrations --check --dry-run` sem erros.

**Tamanho:** P (algumas horas) · M (1 a 2 dias).

| Tarefa | Issue | Entrada na `main` |
|---|---|---|
| T1 · Banner com imagem no banco | #99 | — |
| T2 · Tela de banners da IS | #100 | — |
| T3 · Início de cada papel com os banners | #101 | — |
| T4 · Carrossel acessível | #102 | — |

---

## Ordem e dependências

```text
T1 ─┬─▶ T2
    └─▶ T3 ─▶ T4
```

- A F10 não depende da F5 nem da F6 e pode começar já.
- **T3** cria o Início do professor e do empreendedor. A F6 T2 depois troca o do professor pelo painel, com o mesmo carrossel.
- As telas usam as classes da F11 (T1 a T3) se já estiverem na `main`.

---

## T1 · Banner com imagem no banco

**Branch:** `feat/f10-banner` · **Tamanho:** M · **Depende de:** —

**Objetivo:** guardar banners com imagem conferida e servida pelo próprio sistema, só para quem pode vê-los (BAN-01, BAN-02, BAN-06, RN-16). [`plan.md`](plan.md), seções 2, 3, 4 e 8.

**Fazer:**
- [ ] App `banners`, registrado em `INSTALLED_APPS`, `sgis/urls.py` e `AGENTS.md`.
- [ ] Model `Banner` com a restrição `banner_com_publico` e a migração.
- [ ] `ler_imagem` (assinatura e 1 MB), `exigir_gestao`, `banners_do_inicio` e `pode_ver_imagem`.
- [ ] `BannerForm`.
- [ ] Rota `banners/<pk>/imagem/`.

**Testes novos:**
- [ ] `test_a03_recusa_mais_de_1mb_gif_e_texto_renomeado`
- [ ] `test_a04_sem_publico_recusa`
- [ ] `test_a05_link_javascript_ou_sem_http_recusado`
- [ ] `test_a06_imagem_no_banco_e_servida_pelo_sistema`
- [ ] `test_a07_imagem_exige_login_e_nega_quem_nao_e_publico`

---

## T2 · Tela de banners da IS

**Branch:** `feat/f10-gestao` · **Tamanho:** M · **Depende de:** T1

**Objetivo:** a IS cadastra, edita, ordena, desativa e reativa banners sem depender de ninguém (BAN-01, BAN-04, J-11). [`plan.md`](plan.md), seções 5 e 7.

**Fazer:**
- [ ] Rotas de lista, cadastro, edição, desativar e reativar, só para a IS.
- [ ] `banners/lista.html` (miniatura, título, público, situação, ordem) e `banners/form.html` (com a dica de medidas).
- [ ] "Banners" no menu da IS.
- [ ] Dois banners de exemplo no `popular_banco`.

**Testes novos:**
- [ ] `test_a01_is_cadastra_banner_ativo_que_aparece_na_lista`
- [ ] `test_a02_sem_titulo_alt_ou_imagem_recusa`
- [ ] `test_a10_desativar_some_do_carrossel_e_fica_na_lista_reativar_volta` (a parte da lista)
- [ ] `test_a15_professor_empreendedor_e_admin_nao_gerenciam`

---

## T3 · Início de cada papel com os banners

**Branch:** `feat/f10-inicio` · **Tamanho:** M · **Depende de:** T1

**Objetivo:** depois do login, cada papel vê no Início os banners ativos destinados a ele, na ordem; o professor e o empreendedor ganham um Início próprio (BAN-03, BAN-06, decisão 7.2, J-11). [`plan.md`](plan.md), seções 5.1 e 6.

**Fazer:**
- [ ] `home_view` com o Início de cada papel; `inicio_empreendedor.html` e `inicio_professor.html`.
- [ ] `banners/_carrossel.html` na versão sem JavaScript (banners um abaixo do outro).

**Testes novos:**
- [ ] `test_a08_banner_so_de_empreendedores_aparece_so_para_eles`
- [ ] `test_a09_carrossel_na_ordem_definida`
- [ ] `test_a10_desativar_some_do_carrossel_e_fica_na_lista_reativar_volta` (a parte do carrossel)
- [ ] `test_a11_sem_banner_para_o_papel_nao_ha_carrossel`
- [ ] `test_a12_admin_nao_ve_banners`
- [ ] `test_sem_javascript_banners_em_lista`
- [ ] `test_inicio_de_cada_papel`
- [ ] `test_j11_is_publica_banner_e_empreendedor_ve`

---

## T4 · Carrossel acessível

**Branch:** `feat/f10-carrossel` · **Tamanho:** P · **Depende de:** T3

**Objetivo:** o carrossel troca sozinho a cada 6 segundos, para quando o usuário interage e funciona pelo teclado e com leitor de tela (BAN-05, decisão 7.4). [`plan.md`](plan.md), seção 6.

**Fazer:**
- [ ] Script no `_carrossel.html`: anterior, próximo, pausar, `aria-live`, pausa ao passar o mouse e ao focar, movimento reduzido, nada com um banner só.
- [ ] Roteiro manual no PR: teclado, leitor de tela e movimento reduzido.

**Testes novos:**
- [ ] `test_a13_marcacao_acessivel_do_carrossel`
- [ ] Presença do script só com mais de um banner (A-14)
