# F11 · Interface — plan

**Estado:** aprovado · **Data:** 2026-11-30 (aprovado pelo responsável na conversa de trabalho, Constituição 9.2)
**Spec:** [`spec.md`](spec.md) (aprovada) · **Constituição:** [`../00-constituicao.md`](../00-constituicao.md) · **Diagnóstico:** [`../diagnostico-interface.md`](../diagnostico-interface.md)

Como implementar a F11 nas telas que já existem (F0 a F4) e deixar o padrão pronto para as próximas (F5 a F10). Nenhuma regra nova: onde este plano precisa de uma decisão técnica, ela está marcada como **Decisão de plano**.

---

## 1. Visão geral

| Camada | Arquivo | O que muda |
|---|---|---|
| Layout | `sgis/templates/base.html` | Estrutura única: link "Ir para o conteúdo", cabeçalho, mensagens, conteúdo com duas larguras; cores, fonte e componentes da IS |
| Cabeçalho | `sgis/templates/partials/header.html` | Marca da IS; menu por papel, com a área atual marcada; menu recolhível no celular; "Sair" por formulário |
| Navegação | `sgis/navegacao.py` (**novo**), `sgis/context_processors.py` (**novo**) | Destinos de cada papel e a área atual, num lugar só |
| Componentes | `sgis/templates/partials/` | Mensagens, erros do formulário, selo, confirmação, paginação, lista vazia, caminho de volta |
| Selos | `sgis/interface.py` (**novo**), `sgis/templatetags/interface.py` (**novo**) | Texto e cor de cada status, num lugar só |
| Formulários | `sgis/templates/django/forms/` (**novo**), `sgis/settings.py` | Um único modelo de campo para todos os forms, com rótulo, erro e destaque |
| Paginação | `sgis/paginacao.py` (**novo**) | 20 por página, mantendo os filtros |
| Saída | `logout_view` (rota `logout`) | Sair só por POST |
| Arquivos estáticos | `sgis/static/sgis/` | Marca oficial da IS e a fonte do texto |
| Telas | Templates de `usuarios`, `empreendimentos` e `trilhas` | Passam a usar o layout e os componentes; vocabulário corrigido |
| Testes | `sgis/test_f11.py` (**novo**) | A-01 a A-20 que podem ser automatizados; os de celular e teclado têm roteiro manual (seção 9) |

**Nenhuma dependência de Python nova.** A fonte é servida pelo próprio sistema (WhiteNoise), sem CDN novo.

---

## 2. Cores, fonte e marca (3.9, 3.5.1)

### 2.1 Cores

No `tailwind.config` do `base.html`, a cor `brand` (verde `#1a6b4f`, que não é da IS) sai, e entram as cores institucionais:

| Nome | Cor | Uso (spec 3.9.4) |
|---|---|---|
| `is-azul` | `#00008F` | Ação principal, links, indicador de foco |
| `is-roxo` | `#4000FF` | Destaque, item de menu atual |
| `is-verde` | `#127D09` | Selos de sucesso (Ativa, Concluída) |
| `is-vermelho` | `#FF0000` | Ação perigosa: borda e ícone; o texto do botão perigoso usa branco sobre `#C00000`, ver abaixo |
| `is-laranja`, `is-rosa` | `#FF330D`, `#FF26FF` | Só ícones e bordas |
| `is-amarelo`, `is-amarelo-verde`, `is-verde-claro`, `is-azul-claro` | do manual | Só fundos claros e decoração |

**Decisão de plano · vermelho escurecido para texto.** O vermelho institucional tem 4,0 : 1 sobre branco e não serve para texto comum (3.9.4). Para o texto de erro e o botão de ação perigosa, o plano usa `#C00000` (contraste 6,0 : 1), um tom do mesmo vermelho, e guarda o `#FF0000` para bordas e ícones. As outras cores de texto são cinzas com pelo menos 4,5 : 1 (`slate-600` ou mais escuro).

**Decisão de plano · as cores ficam numa tabela em Python.** `sgis/interface.py` tem `CORES = {...}`, com os mesmos valores do `tailwind.config`. O teste de A-11 e A-19 calcula o contraste de cada par de texto e fundo usado nos componentes a partir dessa tabela, e um teste confere que o `base.html` usa os mesmos valores.

### 2.2 Fonte

**Decisão de plano · Open Sans, servida pelo sistema.** É livre (SIL Open Font License), humanista como a ZapfHumnst e tem uma família só. Os arquivos `woff2` (regular, semibold e bold) ficam em `sgis/static/sgis/fontes/`, com o arquivo da licença, e são declarados por `@font-face` no `base.html`. Não há CDN nem dependência nova. Fallback: `system-ui, sans-serif`.

### 2.3 Marca

- Os arquivos oficiais da marca, nas versões horizontal e vertical, vêm da página de identidade visual da IS e ficam em `sgis/static/sgis/marca/`, sem edição.
- O cabeçalho usa a horizontal, com `width` e `height` não menores que 101 × 29 px. O login usa a vertical, não menor que 83 × 54 px (decisão 7.13).
- `alt="Incubadora Social UFSM"` nas duas.
- O quadrado com "SGIS" sai.

---

## 3. Layout comum (3.1, 3.5.6)

`base.html` passa a ter, nesta ordem:

```html
<html lang="pt-BR">
<body>
  <a href="#conteudo" class="pular-para-conteudo">Ir para o conteúdo</a>
  {% include "partials/header.html" %}          <!-- <header> com <nav id="menu" accesskey="2"> -->
  <main id="conteudo" tabindex="-1" accesskey="1" class="{% block largura %}largura-lista{% endblock %}">
    {% block voltar %}{% endblock %}
    {% include "partials/mensagens.html" %}
    {% block content %}{% endblock %}
  </main>
</body>
```

- **Duas larguras** (3.1.2): `largura-lista` (listas e painéis) e `largura-formulario` (formulários). Uma tela escolhe uma das duas pelo bloco `largura`; nenhuma usa largura própria.
- **Atalhos do eMAG** (3.5.7, A-20): `accesskey="1"` no conteúdo e `accesskey="2"` no menu. No Windows, o navegador os aciona com Alt + 1 e Alt + 2, como no portal da UFSM. Um script de poucas linhas no `base.html` faz o mesmo onde o navegador não usa Alt para `accesskey`. O link "Ir para o conteúdo" fica escondido até receber o foco.
- **Um `h1` por página:** cada tela tem um único título principal.
- **Mensagens** (3.3.1, A-05): o `base.html` mostra as mensagens do Django, com `role="status"` (sucesso) ou `role="alert"` (erro). Os templates que hoje mostram mensagens por conta própria deixam de fazer isso, para não aparecerem duas vezes nem sumirem.

### 3.1 Componentes

**Decisão de plano · classes de componente, definidas uma vez.** O `base.html` tem um bloco `<style type="text/tailwindcss">` com `@apply`, que o Tailwind por CDN entende. Ele define as classes abaixo, e as telas usam só essas classes para os elementos do 3.1.3:

| Classe | Elemento |
|---|---|
| `botao-principal`, `botao-secundario`, `botao-perigo` | Ações (3.1.3); altura mínima de 44 px, acima dos 24 px de 3.4.4 |
| `campo`, `campo-erro`, `erro-campo` | Campos e erros (3.3.2) |
| `selo` | Selo de status, sempre com texto |
| `cartao`, `tabela`, `tabela-quadro` | Cartão, tabela e o quadro que rola sozinho no celular (3.4.3) |
| `foco` (aplicado a `a`, `button`, `input`, `select`, `textarea`) | Indicador de foco: contorno de 3 px em `is-azul`, com afastamento (3.5.2) |

- Texto de leitura com pelo menos 14 px (3.5.5). O `text-xs` (12 px) fica só para datas e contagens secundárias.

---

## 4. Navegação (3.2)

### 4.1 Destinos por papel

```python
# sgis/navegacao.py
MENU = {
    'is': [('Início', 'home', 'inicio'), ('Contas', 'contas', 'contas'),
           ('Empreendimentos', 'empreendimentos:lista', 'empreendimentos'),
           ('Trilhas', 'trilhas:todas', 'trilhas'), ('Inscrições', 'trilhas:inscricoes', 'inscricoes')],
    'professor': [('Minhas trilhas', 'trilhas:minhas', 'trilhas')],
    'empreendedor': [('Minhas trilhas', 'trilhas:inscritas', 'trilhas'),
                     ('Meu empreendimento', 'empreendimentos:perfil', 'empreendimento')],
    'admin': [],
}
AREA_POR_ROTA = {...}   # nome da rota -> área, para marcar o item atual
```

- As features seguintes acrescentam seus destinos aqui: F5 ("Minhas atividades", "Fila de validação"), F6 ("Painel"), F9 ("Estatísticas"), F10 ("Banners").
- "Nova trilha" sai do menu e fica na tela de trilhas (3.2.1).
- O context processor `sgis.context_processors.navegacao` entrega ao cabeçalho os itens do papel e a área atual, a partir de `request.resolver_match`. A rota sem área conhecida não marca nenhum item.
- O item atual tem `aria-current="page"` e um estilo próprio (A-02).

### 4.2 Celular (3.4.1)

**Decisão de plano · menu recolhível com `<details>`.** Abaixo de 768 px, o menu, "Minha conta" e "Sair" ficam dentro de um `<details>` com o `<summary>` "Menu". Funciona sem JavaScript e pelo teclado. Acima de 768 px, aparecem em linha.

### 4.3 Caminho de volta (3.2.3)

- O bloco `voltar` recebe um `{% include "partials/voltar.html" with url=... rotulo=... %}` com o destino explícito de cada tela: a área de onde veio, e não o Início (A-03).
- No detalhe da trilha, o destino depende do papel: "Minhas trilhas" (empreendedor e professor) ou "Trilhas" (IS).

### 4.4 Sair por POST (3.2.5, A-04)

- `logout_view` passa a aceitar só POST (`@require_POST`); um GET responde 405 e a sessão continua.
- No cabeçalho, "Sair" é um `<form method="post">` com `{% csrf_token %}` e um botão.

---

## 5. Formulários e mensagens (3.3.2, 3.5.4, 3.7.1)

**Decisão de plano · um único modelo de campo.** `FORM_RENDERER = 'django.forms.renderers.TemplatesSetting'` e os modelos em `sgis/templates/django/forms/`:

- `field.html`: rótulo ligado ao campo, o campo, a ajuda e o erro. Com erro, o campo recebe `aria-invalid="true"`, `aria-describedby` apontando para o erro e a classe `campo-erro`.
- `widgets/select.html`: a opção vazia sem texto em inglês.
- `partials/erros_formulario.html`: no topo do form com erro, "Corrija os campos destacados", com `role="alert"`.

Os templates que hoje montam cada campo à mão passam a usar `{{ form.campo.as_field_group }}`, salvo onde o layout pede outra disposição; aí usam o mesmo modelo por `{% include %}`.

**"- Select an option -"** (3.7.1, A-17): o texto não está no código do projeto. A T3 acha a origem (widget, atributo ou navegador) e a troca por "Escolha uma opção", e o teste de A-17 procura o texto em inglês nas telas com seleção.

---

## 6. Selos (3.1.4, 3.5.3)

```python
# sgis/interface.py
SELOS = {
    ('inscricao', 'ativa'): ('Ativa', 'sucesso'),
    ('inscricao', 'pausada'): ('Pausada', 'aviso'),
    ...  # trilha, conta, empreendimento, contato; F5 acrescenta execução
}
```

- A tag `{% selo objeto %}` (em `sgis/templatetags/interface.py`) acha o texto e o tom pelo tipo e pelo status do objeto, e desenha o `partials/selo.html`. Para inscrição, usa `rotulo_status` (F4, 11.2) quando existir.
- O mesmo status tem o mesmo selo em todas as telas (3.1.4, A-13).
- Os tons (`sucesso`, `aviso`, `neutro`, `perigo`, `destaque`) usam texto escuro sobre fundo claro, com contraste de pelo menos 4,5 : 1, conferido pelo teste da seção 2.1.

---

## 7. Confirmação única (3.3.3, A-07)

**Decisão de plano · a confirmação é uma página, não um `confirm()` do navegador.** É o padrão que a F4 (desistência) e a F5 já usam: funciona sem JavaScript, no celular e no leitor de tela, e é testável.

- `partials/confirmacao.html`: título com a ação, "O que vai acontecer", "O que não poderá ser desfeito", o botão nomeado com a ação (`botao-perigo` ou `botao-principal`) e "Voltar".
- Para cada ação de 3.3.3, o GET da rota da ação mostra a confirmação, e o POST a executa. As rotas que hoje só aceitam POST ganham o GET; a lógica da ação não muda.

| Ação | Rota | Situação hoje |
|---|---|---|
| Arquivar trilha | `trilhas:acao` (arquivar) | `confirm()` no navegador |
| Apagar e arquivar atividade | `trilhas:atividade_apagar`, `trilhas:atividade_arquivar` | `confirm()` |
| Concluir e cancelar inscrição | `trilhas:alterar_inscricao` | `confirm()` |
| Desistir | `trilhas:desistir` (F4 T8) | Já nasce no padrão |
| Avançar etapa | `trilhas:etapa_avancar` | Botão direto |
| Remover contato | `empreendimentos:contato_remover` | Página própria; passa ao padrão |
| IS em trilha alheia (TRL-07) | `confirmacao_is.html` | Página própria; passa ao padrão, mantendo a checagem no servidor |

- Pausar e reativar não estão na lista de 3.3.3 e continuam sem confirmação.
- Botões perigosos ficam separados das ações comuns por espaço e posição (3.3.4).

---

## 8. Listas (3.6, 3.8)

- `sgis/paginacao.py`: `paginar(request, queryset, por_pagina=20)` devolve a página e a querystring dos filtros sem o parâmetro `pagina`.
- `partials/paginacao.html`: "Página 2 de 3 · 45 encontrados", "Anterior" e "Próxima", dentro de um `<nav aria-label="Paginação">`.
- Listas paginadas: contas, empreendimentos, todas as trilhas (IS), minhas trilhas (professor) e inscrições. As listas novas da F5 a F10 usam o mesmo auxiliar.
- `partials/lista_vazia.html`: recebe o motivo (sem cadastros ou sem resultados para o filtro) e, quando o papel pode resolver, a ação ("Crie a primeira", "Limpar filtros") (A-16).

---

## 9. Telas e vocabulário

| Tela | Mudança além do layout e dos componentes |
|---|---|
| `usuarios/home.html` | Sai o aviso "em fase de implantação"; ficam os atalhos para as áreas da IS (decisão 7.10) |
| `empreendimentos/lista.html` | Botão "Novo empreendimento" (decisão 7.3) |
| `usuarios/criar_usuario.html`, `editar_conta.html` | Rótulo "Papel" no lugar de "Perfil" (decisão 7.4) |
| `trilhas/trilhas_inscritas.html`, `trilhas/detalhe.html` | O empreendedor não vê o estado da trilha, só o da inscrição (decisão 7.5) |
| `usuarios/login.html` | Marca vertical; layout de formulário |
| `403.html`, `404.html` | Layout comum |

Todas as telas do projeto passam pelo layout. As que já seguem o padrão em parte (selos da F2 a F4) só trocam as classes.

---

## 10. Testes

Arquivo novo `sgis/test_f11.py`, com o ID no nome (Art. 6.2).

| Critério | Teste |
|---|---|
| A-01 | `test_a01_toda_tela_autenticada_usa_o_layout_comum` (percorre as rotas GET de cada papel e procura o cabeçalho, o `main#conteudo` e a área de mensagens) |
| A-02 | `test_a02_menu_so_com_destinos_do_papel_e_um_item_atual` |
| A-03 | `test_a03_voltar_leva_a_area_de_origem` |
| A-04 | `test_a04_sair_por_get_nao_encerra_a_sessao`, `test_a04_sair_por_post_encerra` |
| A-05 | `test_a05_mensagem_aparece_na_tela_seguinte` (uma ação de cada app) |
| A-06 | `test_a06_form_com_erro_avisa_no_topo_e_marca_o_campo` |
| A-07 | `test_a07_cada_acao_de_3_3_3_tem_confirmacao_e_desistir_nao_muda_nada` |
| A-11, A-19 | `test_a11_contraste_dos_pares_de_cor`, `test_a19_cores_claras_fora_de_texto_e_foco`, `test_cores_do_base_iguais_as_de_interface` |
| A-13 | `test_a13_todo_selo_tem_texto` (todas as entradas de `SELOS`) |
| A-14 | `test_a14_campos_com_rotulo_e_botoes_de_icone_com_nome` |
| A-15 | `test_a15_lista_paginada_mantem_o_filtro` |
| A-16 | `test_a16_lista_vazia_explica_e_oferece_limpar_filtros` |
| A-17 | `test_a17_nenhuma_tela_mostra_select_an_option` |
| A-18 | `test_a18_marca_oficial_no_cabecalho_e_no_login_com_tamanho_minimo` |
| A-20 | `test_a20_atalhos_e_link_ir_para_o_conteudo` |

**Roteiro manual, registrado no PR** (critérios que dependem de navegador real): A-08, A-09 e A-10 em 360 px, e A-12 só com o teclado, no Chrome e no Firefox, com a lista de telas da seção 9. Não entra dependência de teste de navegador.

**Verificação final:** `python manage.py test` e `python manage.py makemigrations --check --dry-run` sem erros.

---

## 11. Riscos

| Risco | Mitigação |
|---|---|
| Uma tela ficar de fora do layout | A-01 percorre todas as rotas GET de cada papel |
| Mensagens aparecerem duas vezes durante a transição | Na T3, todas as telas deixam de mostrar mensagens por conta própria no mesmo PR |
| Conflito com as telas que a F3 T8–T9, a F4 T8 e a F5 estão mudando | A T1 e a T3 entram cedo; as tarefas das outras features já usam as classes novas. Quem mergear depois ajusta as classes |
| Arquivos da marca com licença de uso incerta | São os arquivos oficiais, publicados pela própria IS para uso; ficam sem edição (3.9.2) |
