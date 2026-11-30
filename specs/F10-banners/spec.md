# F10 · Banners — spec

**Estado:** aprovado · **Data:** 2026-11-30
**Spec mãe:** [`SGIS_SPEC_MVP_v0.4.md`](../SGIS_SPEC_MVP_v0.4.md), seção 5 (F10), seções 6, 8, 9 (J-11) e 10 · **Constituição:** [`00-constituicao.md`](../00-constituicao.md) · **Depende de:** [`F1-acesso`](../F1-acesso/spec.md) (página inicial por papel)

---

## 1. Objetivo

Dar à IS um jeito de comunicar avisos, eventos e oportunidades a quem usa o sistema: **banners** com imagem, exibidos num carrossel no **Início** de cada papel. A IS escolhe para quais papéis cada banner aparece e mantém os banners sem depender de ninguém.

## 2. Requisitos cobertos

| ID | Prior. | Resumo |
|---|---|---|
| BAN-01 | M | A IS cadastra e edita banners: imagem, título, texto alternativo, link opcional e ordem |
| BAN-02 | M | A imagem é enviada pela interface e guardada no banco de dados |
| BAN-03 | M | O Início de cada papel mostra um carrossel com os banners ativos destinados a ele |
| BAN-04 | M | A IS desativa e reativa banners |
| BAN-05 | M | O carrossel é acessível |
| BAN-06 | M | Público do banner: uma flag por papel, pelo menos uma marcada |
| RN-16 | — | O admin não vê banners |

## 3. Regras

### 3.1 Dados do banner
1. Campos:
   - **imagem** (obrigatória): JPG ou PNG, até **1 MB**;
   - **título** (obrigatório);
   - **texto alternativo** (obrigatório): descreve a imagem para quem usa leitor de tela;
   - **link** (opcional): endereço que abre ao clicar no banner;
   - **ordem**: posição no carrossel;
   - **público**: mostrar para empreendedores, para professores e para a IS (3.3).
2. Um arquivo que não é JPG nem PNG, ou que passa de 1 MB, é recusado. O sistema confere o **conteúdo** do arquivo, e não só a extensão do nome. [ASSUMIDO]
3. O link aceita só endereços `http` e `https`. Ele abre em nova aba.
4. O banner **não tem** legenda nem outro texto além do título e do texto alternativo, e não usa o mini editor (decisão 7.1).

### 3.2 Imagem no banco (BAN-02)
1. A imagem enviada é guardada **no banco de dados**, com o tipo dela, porque o disco do servidor no Render é apagado a cada implantação.
2. A imagem é servida por um endereço do próprio sistema, que exige login como qualquer outra rota (ACE-00). Quem não pode ver o banner não pode baixar a imagem dele.

### 3.3 Público (BAN-06)
1. Cada banner tem uma flag por papel: **empreendedores**, **professores** e **IS**. É obrigatório marcar **pelo menos uma**.
2. O banner só aparece para os papéis marcados.
3. O **admin** não vê banners (RN-16).

### 3.4 Ativo e desativado (BAN-04)
1. Todo banner nasce **ativo**.
2. A IS **desativa** e **reativa**. Banner desativado não aparece no carrossel, mas continua na lista da IS.
3. Banner não é apagado (decisão 7.5).
4. Não há data de início nem de fim: o banner fica no ar até a IS desativá-lo (BAN-03).

### 3.5 Carrossel no Início (BAN-03)
1. Depois do login, o **Início** de cada papel (empreendedor, professor e IS) mostra um **carrossel horizontal** com os banners **ativos** destinados a esse papel, **na ordem** definida.
2. Sem nenhum banner para o papel, o carrossel não aparece, e o Início mostra o resto do seu conteúdo.
3. Com um único banner, ele aparece sem os controles de troca.
4. O Início passa a existir também para o professor e o empreendedor, que hoje vão direto para as trilhas (F1). O conteúdo do Início além dos banners é definido pelas features de cada papel. As próximas atividades e devoluções do empreendedor ficaram fora da F5 (decisão 7.10 da F5) e dependem de uma revisão de spec. (decisão 7.2)

### 3.6 Acessibilidade do carrossel (BAN-05)
1. O carrossel tem botões de **anterior**, **próximo** e **pausa**, com nome acessível.
2. Funciona **só pelo teclado**.
3. A troca automática **para** quando o usuário interage com o carrossel (passar o mouse, focar pelo teclado ou usar um botão), e o botão de pausa a mantém parada.
4. Cada imagem tem o **texto alternativo** cadastrado. O carrossel informa a leitores de tela qual banner está visível ("2 de 4").
5. Quem pediu ao sistema operacional para reduzir animações não vê a troca automática. [ASSUMIDO: WCAG 2.2, referência de RNF-05]
6. Os banners também funcionam **sem JavaScript**: aparecem um abaixo do outro. [ASSUMIDO]

### 3.7 Tela de banners da IS
1. Lista de todos os banners, ativos e desativados, na ordem, com a miniatura, o título, o público e a situação de cada um.
2. A partir dela, a IS cadastra, edita, desativa, reativa e muda a ordem.

### 3.8 Quem pode

| Ação | Empreendedor | Professor | IS | Admin |
|---|---|---|---|---|
| Cadastrar, editar, desativar, reativar | — | — | ✔ | — |
| Ver no Início | os destinados ao papel | os destinados ao papel | os destinados ao papel | — |

## 4. Critérios de aceite

**Cadastro**
- **A-01 (BAN-01):** *Dado* a IS, *quando* cadastra um banner com imagem PNG de 500 KB, título, texto alternativo, link e público, *então* ele é salvo, ativo, e aparece na lista de banners.
- **A-02 (BAN-01):** *Dado* um banner sem título, sem texto alternativo ou sem imagem, *quando* a IS salva, *então* o sistema recusa e nada é salvo.
- **A-03 (BAN-01):** *Dado* uma imagem de 1,5 MB, um arquivo GIF ou um arquivo de texto renomeado para `.png`, *quando* a IS envia, *então* o sistema recusa.
- **A-04 (BAN-06):** *Dado* um banner sem nenhuma flag de público marcada, *quando* a IS salva, *então* o sistema recusa.
- **A-05 (3.1.3):** *Dado* um link `javascript:` ou sem `http`/`https`, *quando* a IS salva, *então* o sistema recusa.

**Imagem no banco**
- **A-06 (BAN-02):** *Dado* um banner cadastrado, *então* a imagem está no banco, com o tipo, e é exibida pelo endereço do sistema, sem arquivo em disco.
- **A-07 (3.2.2):** *Dado* um visitante sem sessão, *quando* abre o endereço da imagem, *então* vai para o login. *Dado* um professor, *quando* abre o endereço da imagem de um banner só para empreendedores, *então* recebe 403.

**Carrossel**
- **A-08 (BAN-03, BAN-06, J-11):** *Dado* um banner ativo só para empreendedores, *quando* um empreendedor abre o Início, *então* o banner aparece no carrossel. *Quando* um professor abre o Início, *então* não aparece.
- **A-09 (BAN-03):** *Dado* três banners ativos para a IS, com ordens 2, 1 e 3, *quando* a IS abre o Início, *então* eles aparecem na ordem 1, 2, 3.
- **A-10 (BAN-04, J-11):** *Quando* a IS desativa o banner, *então* ele some do carrossel e continua na lista. *Quando* reativa, *então* volta.
- **A-11 (3.5.2):** *Dado* nenhum banner para o papel, *então* o Início não mostra o carrossel.
- **A-12 (RN-16):** *Dado* o admin, *então* ele não vê banners em nenhuma tela.

**Acessibilidade**
- **A-13 (BAN-05):** *Dado* o carrossel com dois banners, *então* há botões de anterior, próximo e pausa com nome acessível, todos alcançáveis pelo Tab, e cada imagem tem o texto alternativo cadastrado.
- **A-14 (BAN-05):** *Dado* a troca automática ligada, *quando* o usuário foca um controle do carrossel ou aperta pausa, *então* a troca para.

**Permissões**
- **A-15 (J-11):** *Dado* um professor ou empreendedor, *quando* tenta abrir o cadastro, a edição ou a lista de banners, ou enviar o formulário, *então* o acesso é negado. *Dado* o admin, *então* também.

## 5. Fora de escopo

- Data de início e fim de exibição (BAN-03: não há).
- Banner para um empreendimento ou professor específico: o público é por papel.
- Estatísticas de cliques.
- Recorte ou redimensionamento da imagem pelo sistema. A IS envia a imagem já no tamanho certo; as medidas recomendadas aparecem na tela de cadastro (dúvida 7.3).
- O resto do conteúdo do Início de cada papel (próximas atividades, devoluções): F5 e F6.

## 6. Situação atual

- Não existem banners.
- O Início existe só para a IS (`usuarios/home.html`), com um aviso de "sistema em fase de implantação" e atalhos. O professor e o empreendedor são redirecionados direto para as trilhas (F1).
- Não há envio de arquivos em nenhuma tela do sistema.

## 7. Dúvidas abertas

| # | Pergunta | Proposta |
|---|---|---|
| 7.1 | O banner tem uma **legenda**, além do título? É uma frase ou um parágrafo curto exibido junto da imagem, com negrito e links, por exemplo: "Inscrições abertas até 15/12. **Leia o edital.**" A spec mãe cita "texto dos banners" em TXT-01, mas BAN-01 não lista esse campo | **Decidido** (2026-11-30): não. O banner é só imagem, título, texto alternativo e link, e TXT-01 deixa de citar os banners |
| 7.2 | O professor e o empreendedor passam a ter um Início próprio (3.5.4)? | **Decidido** (2026-11-30): sim, com o carrossel e, depois, o conteúdo da F5 e da F6 |
| 7.3 | Quais as medidas recomendadas da imagem? | **Decidido** (2026-11-30): 1200 × 400 px, como dica, sem recusar outras medidas |
| 7.4 | Quanto tempo cada banner fica na tela na troca automática? | **Decidido** (2026-11-30): 6 segundos |
| 7.5 | Banner desativado pode ser apagado de vez? | **Decidido** (2026-11-30): não; só desativado |
