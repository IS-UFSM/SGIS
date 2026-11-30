# Diagnóstico: interface (UI/UX)

**Base:** branch `feat/f2-t7-contatos` em `ef8b72c` (2026-11-25) · Documento informativo, não precisa de aprovação.

Entrada para o `spec.md` e o `plan.md` de uma futura feature de interface. Os requisitos de referência são da spec mãe: **RNF-04** (mobile), **RNF-05** (acessibilidade), **RNF-06** (desempenho e listas paginadas) e a **seção 10** (telas).

**Como foi feito:** banco de teste separado com `popular_banco`. Percorri as telas com as contas IS, professor e empreendedor em 1280 × 800 e em 375 × 812 (celular). Também li os 30 templates (1.870 linhas) e os `forms.py`.

**Legenda de gravidade:** 🔴 quebra um requisito **M** ou impede o uso · 🟠 atrapalha em várias telas · 🟡 acabamento

---

## 1. Resumo

O visual de cada tela isolada é razoável: cartões brancos, a cor da marca, formulários com rótulo e erro junto ao campo. O problema é o **conjunto**. Não há layout base nem componentes, então cada template refaz tudo à mão. A largura, a navegação, o "voltar" e as mensagens mudam de tela para tela. No celular, o cabeçalho quebra a página. Isso explica a sensação de que "está horrível": não há uma tela feia em particular, e sim nenhuma coerência entre elas.

## 2. Problemas

### 🔴 2.1 Cabeçalho estoura a largura no celular (RNF-04)

- **O que acontece:** o cabeçalho põe todos os links numa linha só e não tem menu recolhível.
  - Em 375 px, a página tem **484 px** de largura com o empreendedor e **654 px** com a IS.
  - "Minha conta" e "Sair" ficam fora da tela, e a página inteira rola na horizontal.
- **Onde:** `sgis/templates/partials/header.html`.
- **Agravante:** RNF-04 exige que as telas do **empreendedor** funcionem no celular, e é justamente esse o público mais provável de usar o telefone.

### 🔴 2.2 "- Select an option -" em inglês (RNF-07)

- **O que acontece:** os selects de **Inscrições** mostram a opção vazia em inglês.
- **Causa:** é o `BLANK_CHOICE_LABEL` do Django, que não tem tradução pt-BR nesta versão.
- **Onde:** `trilhas/templates/trilhas/inscricoes.html`, que recebe o select dos forms de `trilhas/forms.py`.

### 🔴 2.3 Foco do teclado quase invisível (RNF-05)

- **Nos campos:** o foco é `focus:ring-brand/10`, um anel de 10 % de opacidade, quase invisível. Está em `usuarios/forms.py:9` e `trilhas/forms.py:10`, com a mesma string copiada nos dois arquivos.
- **Nos links e botões:** não há estilo de foco próprio, só o contorno padrão do navegador. Em todos os templates aparecem só 7 classes `focus:`.

### 🟠 2.4 Não existe layout base nem componentes

- **Estrutura da página:** o `base.html` só tem o `<head>`. Os 24 templates que o estendem incluem o cabeçalho cada um por conta própria (23 `{% include 'partials/header.html' %}`) e montam o próprio `<main>`.
- **Botões:** há **19 variações** de `class` para o botão principal (`bg-brand`).
- **Selos de status** (Ativa, Publicada, Personalizada, Etapa…): são escritos à mão em cada tela, com cores diferentes para coisas do mesmo tipo.
- **Consequência:** qualquer ajuste visual precisa ser repetido em dezenas de lugares, e as telas novas das features F3/F4 vão copiar a inconsistência.

### 🟠 2.5 Largura da página muda de tela para tela

- **O que acontece:** cada tela escolhe a própria largura máxima: `max-w-2xl` (7×), `3xl` (5×), `4xl` (8×), `5xl` (2×), `6xl` (2×) e `md` (1×).
- **Efeito:** passando de Usuários para Empreendimentos e depois para Trilhas, o conteúdo "pula" de lado e de tamanho.

### 🟠 2.6 Navegação sem orientação

- **Sem página atual marcada:** nenhum link do menu indica em que página você está. Não há `aria-current` em nenhum template.
- **"Voltar" inconsistente:** às vezes é "← Início", às vezes "← Empreendimentos" ou "← Inscrições", às vezes não existe.
  - "← Início" do detalhe de trilha (`trilhas/templates/trilhas/detalhe.html:9`) leva o empreendedor para a home, não para "Minhas trilhas".
  - "Nova trilha" (`trilhas/templates/trilhas/criar_trilha.html:12`) também volta para Início.
- **Menu da IS:** mistura destinos ("Trilhas", "Inscrições") com uma ação ("Nova trilha"). A ação já existe como botão dentro de "Trilhas".
- **Nome do usuário:** aparece no menu com a mesma aparência dos links, mas não é clicável.

### 🟠 2.7 Mensagens de sucesso e erro só em algumas telas

- **O que acontece:** `messages` é exibido em 9 templates, cada um à sua maneira. Nos outros, uma mensagem gerada pela view só aparece na próxima tela que a exibir.
- **Onde corrigir:** isso deveria estar no layout base.

### 🟠 2.8 Ações perigosas pouco protegidas e espremidas

- **Em Inscrições:** cada cartão tem um campo "Motivo (opcional)" solto, seguido de "Pausar" e "Cancelar" lado a lado. No celular, "Cancelar" cai para a linha de baixo.
- **Confirmações:** as ações irreversíveis (arquivar trilha, apagar atividade, concluir ou cancelar inscrição, avançar etapa) usam `confirm()` do navegador, em 7 lugares. Já a confirmação das alterações da IS em trilha alheia usa um partial próprio (`partials/confirmacao_is.html`). São dois padrões para a mesma necessidade.

### 🟠 2.9 Tabela de Empreendimentos no celular

- **O que acontece:** a tabela rola na horizontal dentro do cartão. As colunas "Etapa atual", "Situação" e o link "Etapa" só aparecem rolando.
- **Também no desktop:** o link "Etapa" fica colado na borda direita.
- **Onde:** `empreendimentos/templates/empreendimentos/lista.html:42` e `:72`.
- **Peso:** a tela é da IS, então pesa menos para RNF-04, mas vale o mesmo padrão (cartões no celular).

### 🟠 2.10 Texto pequeno e cinza demais

- **Tamanho:** `text-xs` aparece **91 vezes**. Datas, metadados, rótulos de filtro e até botões ("Editar", "Remover", "Sair") ficam em 12 px.
- **Contraste:** `text-slate-400` em texto aparece 10 vezes e fica abaixo do contraste mínimo do WCAG AA sobre branco.

### 🟡 2.11 Acabamentos

- **Início da IS:** é um aviso de "sistema em fase de implantação" com quatro botões (`usuarios/templates/usuarios/home.html:19`). A seção 10 prevê banners. Para o professor e o empreendedor, o início redireciona direto para as trilhas.
- **Logo duplicado:** um quadrado "SGIS" ao lado do texto "SGIS".
- **Selo de papel no cabeçalho:** "INCUBADORA SOCIAL" em caixa alta e com uma cor por papel. Ocupa espaço sem ajudar a pessoa a fazer algo.
- **Estados vazios:** as listas vazias têm pouca orientação sobre o que fazer a seguir.
- **Paginação:** não há em nenhuma lista (RNF-06). Ainda não dói com dados fictícios, mas o padrão precisa existir antes de as listas crescerem.

## 3. Achados que tocam a spec, não só o visual

Estes não são ajustes de aparência. Para cada um é preciso decidir se a regra muda, e essa decisão é sua.

1. **"+ Novo empreendedor"** na lista de Empreendimentos (`lista.html:15`): a tela é de empreendimentos, mas o botão fala em "empreendedor". `[Confirmar]` Qual é o rótulo certo, segundo o vocabulário da seção 2?
2. **"Perfil"** como rótulo do campo `papel` no cadastro de usuário (`usuarios/forms.py:80`): a spec chama isso de **papel**, e "perfil" já é o nome da tela do empreendimento.
3. **O empreendedor vê o estado "Publicada"** da trilha. É um estado interno de gestão. `[Confirmar]` Deve aparecer para ele?
4. **Sair por GET** (`/logout/` por link, `usuarios/views.py:49`): qualquer página ou imagem pode deslogar o usuário. É segurança, não UI, mas a correção (um botão com POST) passa pelo cabeçalho.

## 4. O que já funciona e vale manter

- Cor da marca definida num lugar só (`tailwind.config` no `base.html`).
- Formulários com rótulo, asterisco de obrigatório e erro abaixo do campo.
- Os filtros em "pílulas" de Usuários, Empreendimentos e Trilhas.
- Botão de mostrar senha com `aria-label` e `aria-pressed` (`usuarios/_campo_senha.html`).
- Páginas 403 e 404 próprias, em português.
- O mini editor (TXT-01) já tem estilo de foco visível. É o único elemento com isso.

## 5. Sugestão de ordem para a feature de interface

1. **Layout base:** cabeçalho responsivo com menu recolhível, página atual marcada, saída por POST e `<main>` com largura padrão. Mensagens também no `base.html`. Resolve 2.1, 2.5, 2.6, 2.7 e parte do 3.4.
2. **Componentes** (partials + uma string de classes por tipo): botão (principal, secundário, perigo), campo, selo de status com texto, cartão, confirmação, estado vazio e paginação. Resolve 2.3, 2.4, 2.8 e 2.10.
3. **Telas do empreendedor** no celular (RNF-04).
4. **Telas da IS**, depois as **do professor**.
5. Tradução do rótulo vazio dos selects (2.2): pode ser um `fix/` isolado, porque não muda regra.
