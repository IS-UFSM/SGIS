# F7 · Prontuário — spec

**Estado:** aprovado · **Data:** 2026-11-30
**Spec mãe:** [`SGIS_SPEC_MVP_v0.4.md`](../SGIS_SPEC_MVP_v0.4.md), seção 5 (F7), seções 6, 7, 8 e 9 (J-7) · **Constituição:** [`00-constituicao.md`](../00-constituicao.md) · **Depende de:** [`F2-empreendimentos`](../F2-empreendimentos/spec.md) (perfil do empreendimento) e [`F4-inscricao`](../F4-inscricao/spec.md) (quem atende)

---

## 1. Objetivo

Registrar, no perfil de cada empreendimento, o que já foi trabalhado com ele: um **prontuário** de notas escritas pela IS e pelos professores que o atendem. Assim, quem chega para acompanhar o empreendimento sabe o que já aconteceu, e o próprio empreendimento vê o que foi registrado sobre ele.

## 2. Requisitos cobertos

| ID | Prior. | Resumo |
|---|---|---|
| PRN-01 | M | Cada empreendimento tem um prontuário: notas com texto, autor e data, da mais recente para a mais antiga |
| PRN-02 | M | Escrevem a IS e os professores que atendem o empreendimento |
| PRN-03 | M | Veem a IS, os professores que atendem e o próprio empreendedor |
| PRN-04 | M | Notas não são editadas nem apagadas; só acrescentadas [ASSUMIDO na spec mãe] |
| RN-03 | — | "Professor que atende": dono de trilha em que o empreendimento está ou esteve inscrito |
| RN-11 | — | O prontuário nunca é apagado |
| TXT-01, RN-19 | — | O texto da nota é texto formatado, limpo no servidor |

## 3. Regras

### 3.1 Nota
1. Uma **nota** tem: **texto** (obrigatório, texto formatado), **autor** e **data**.
2. O autor e a data são definidos pelo sistema, nunca pelo formulário (Constituição, Art. 3.4).
3. O texto é editado com o mini editor e limpo no servidor antes de gravar e de exibir (TXT-01, RN-19).
4. Uma nota sem texto, ou só com espaços e marcações vazias, é recusada.
5. Não há tamanho máximo de nota (decisão 7.4).

### 3.2 Só acrescentar (PRN-04, RN-11)
1. Uma nota, depois de gravada, **não é editada nem apagada** por ninguém, nem pelo autor.
2. Para corrigir algo, escreve-se uma **nota nova**.

### 3.3 Quem escreve (PRN-02)
1. A **IS**, em qualquer empreendimento.
2. Um **professor**, nos empreendimentos que **atende** (RN-03): os que estão ou estiveram inscritos em alguma trilha dele, em qualquer status da inscrição.
3. O empreendedor e o admin **não** escrevem.

### 3.4 Quem lê (PRN-03)
1. A **IS**: o prontuário de todos os empreendimentos.
2. O **professor**: dos empreendimentos que atende.
3. A **conta do empreendimento**: o do **próprio** empreendimento.
4. O **admin**: nenhum (RN-16).
5. Quem não pode ler recebe 403, pela lista e pelo endereço direto, e nenhuma nota é exibida (Constituição, Art. 3.3).

### 3.5 Tela
1. O prontuário é uma **seção do perfil do empreendimento** (F2, 3.5.2). Mostra as notas da mais recente para a mais antiga, cada uma com o nome do autor, o papel dele e a data.
2. Para quem pode escrever, a seção tem a caixa de nova nota no topo, com o aviso de que a conta do empreendimento também lê o prontuário (decisão 7.1).
3. Cada nota mostra o nome e o papel do autor, também para o empreendedor (decisão 7.3).
4. Empreendimento **desativado**: o prontuário continua visível para quem o via. Ninguém escreve nele até a reativação (decisão 7.2).
5. Com muitas notas, a lista é paginada (RNF-06).

## 4. Critérios de aceite

- **A-01 (PRN-01, PRN-02, J-7):** *Dado* o professor X, que atende A, *quando* escreve uma nota no prontuário de A, *então* ela aparece no topo, com o texto, o nome de X e a data.
- **A-02 (PRN-03, J-7):** *Dado* uma nota no prontuário de A, *então* a IS, a conta de A e os outros professores que atendem A a veem. *Dado* o professor Z, que não atende A, *então* recebe 403 no perfil e não vê a nota.
- **A-03 (PRN-02):** *Dado* o professor Z, que não atende A, *quando* tenta escrever no prontuário de A, inclusive enviando o formulário à mão, *então* o acesso é negado e nada é gravado.
- **A-04 (PRN-02):** *Dado* a conta de A ou o admin, *quando* tenta escrever no prontuário de A, *então* o acesso é negado.
- **A-05 (RN-03):** *Dado* o professor X, cuja trilha teve A inscrito numa inscrição já concluída ou cancelada, *então* X continua lendo e escrevendo no prontuário de A.
- **A-06 (PRN-04, RN-11):** *Dado* uma nota gravada, *então* não existe tela nem rota para editá-la ou apagá-la, e uma requisição forjada para isso não muda nada.
- **A-07 (PRN-01):** *Dado* três notas escritas em dias diferentes, *então* o prontuário as mostra da mais recente para a mais antiga.
- **A-08 (3.1.2):** *Dado* um formulário de nota enviado com autor ou data forjados, *então* esses valores são ignorados, e a nota fica com quem enviou e a data do envio.
- **A-09 (TXT-01, RN-19):** *Dado* uma nota com negrito, um link e um `<script>`, *então* quem lê vê o negrito e o link, e o `<script>` foi removido antes de gravar.
- **A-10 (3.1.4):** *Dado* uma nota vazia, *quando* é enviada, *então* o sistema recusa.
- **A-11 (3.5.4):** *Dado* A desativado, *quando* a IS ou um professor que atende A tenta escrever no prontuário, *então* o sistema recusa, e as notas continuam visíveis.
- **A-12 (3.1.5):** *Dado* uma nota com 20.000 caracteres, *quando* é enviada, *então* é gravada inteira.

## 5. Fora de escopo

- Editar, apagar ou ocultar notas (PRN-04).
- Notas privadas, visíveis só para a IS ou só para professores: todas as notas são vistas por quem lê o prontuário (PRN-03). Ver a dúvida 7.1.
- Anexos nas notas.
- Notificação de nota nova.
- Busca no texto das notas.

## 6. Situação atual

- Não existe prontuário.
- O perfil do empreendimento (F2) já tem o lugar reservado para a seção (spec da F2, 3.5.2) e a regra de quem o vê (EMP-05), que é a mesma de PRN-03.
- A função que diz quais empreendimentos um professor atende já existe em `trilhas/regras.py` (`empreendimentos_atendidos`).

## 7. Dúvidas abertas

| # | Pergunta | Proposta |
|---|---|---|
| 7.1 | Como o empreendedor lê todas as notas (PRN-03), a equipe precisa de um lugar para anotações internas? | **Decidido** (2026-11-30): não no MVP. A tela avisa, junto da caixa de nova nota, que a conta do empreendimento também lê o prontuário |
| 7.2 | Com o empreendimento desativado, ainda se pode escrever no prontuário? | **Decidido** (2026-11-30): não. Fica só para leitura até a reativação |
| 7.3 | O nome do autor aparece para o empreendedor, ou só o papel ("Professor", "Incubadora Social")? | **Decidido** (2026-11-30): o nome e o papel |
| 7.4 | Há um tamanho máximo de nota? | **Decidido** (2026-11-30): não há limite |
