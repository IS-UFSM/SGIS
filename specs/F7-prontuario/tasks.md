# F7 · Prontuário — tasks

**Estado:** aprovado · **Data:** 2026-11-30 (aprovado pelo responsável na conversa de trabalho, Constituição 9.2)
**Spec:** [`spec.md`](spec.md) (aprovada) · **Plano:** [`plan.md`](plan.md) (aprovado)

Cada tarefa cabe num PR e vira uma issue no GitHub. O título da issue é o título da tarefa; o corpo é o bloco da tarefa. Toda tarefa termina com `python manage.py test` e `python manage.py makemigrations --check --dry-run` sem erros.

**Tamanho:** P (algumas horas) · M (1 a 2 dias).

| Tarefa | Issue | Entrada na `main` |
|---|---|---|
| T1 · Nota do prontuário e suas regras | #97 | — |
| T2 · Prontuário no perfil do empreendimento | #98 | — |

---

## Ordem e dependências

```text
T1 ─▶ T2
```

- A F7 não depende da F5 nem da F6 e pode começar já.
- **T2** usa as classes e a paginação da F11 (T1 e T5) se elas já estiverem na `main`; senão, usa as atuais e é ajustada depois.

---

## T1 · Nota do prontuário e suas regras

**Branch:** `feat/f7-notas` · **Tamanho:** P · **Depende de:** —

**Objetivo:** guardar notas que só se acrescentam, com autor e data do servidor, escritas por quem a spec permite (PRN-01, PRN-02, PRN-04, RN-11, TXT-01). [`plan.md`](plan.md), seções 2 a 4.

**Fazer:**
- [ ] Model `NotaProntuario` e a migração `0010_nota_prontuario`.
- [ ] `pode_ler_prontuario`, `pode_escrever_prontuario` e `escrever_nota` em `empreendimentos/regras.py`.
- [ ] `texto_vazio` em `sgis/texto.py`, se ainda não existir.
- [ ] `NotaForm`.

**Testes novos:**
- [ ] `test_a03_professor_que_nao_atende_nao_escreve_nem_forjando` (na regra)
- [ ] `test_a04_conta_do_empreendimento_e_admin_nao_escrevem` (na regra)
- [ ] `test_a05_professor_de_inscricao_encerrada_continua_lendo_e_escrevendo`
- [ ] `test_a08_autor_e_data_forjados_sao_ignorados`
- [ ] `test_a10_nota_vazia_e_recusada`
- [ ] `test_a11_empreendimento_desativado_nao_recebe_nota_e_notas_continuam_visiveis` (na regra)
- [ ] `test_a12_nota_longa_e_gravada_inteira`

---

## T2 · Prontuário no perfil do empreendimento

**Branch:** `feat/f7-prontuario-perfil` · **Tamanho:** M · **Depende de:** T1

**Objetivo:** no perfil, a IS e os professores registram o que foi trabalhado, e todos que veem o perfil leem o histórico, da nota mais recente para a mais antiga (PRN-01 a PRN-03, J-7). [`plan.md`](plan.md), seções 5 e 6.

**Fazer:**
- [ ] Rota `empreendimentos/<pk>/notas/` (POST).
- [ ] Perfil com as notas paginadas (`?notas=`) e o `NotaForm` para quem escreve.
- [ ] `empreendimentos/_prontuario.html`, com o aviso de 7.1, o nome e o papel do autor e o aviso de "só leitura" para desativado.

**Testes novos:**
- [ ] `test_a01_professor_que_atende_escreve_e_nota_aparece_no_topo`
- [ ] `test_a02_is_conta_e_professores_que_atendem_leem_e_outro_professor_recebe_403`
- [ ] `test_a03_professor_que_nao_atende_nao_escreve_nem_forjando` (pela rota)
- [ ] `test_a04_conta_do_empreendimento_e_admin_nao_escrevem` (pela rota)
- [ ] `test_a06_nao_ha_rota_para_editar_ou_apagar_nota`
- [ ] `test_a07_notas_da_mais_recente_para_a_mais_antiga`
- [ ] `test_a09_nota_formatada_e_limpa`
- [ ] `test_aviso_de_que_a_conta_le_o_prontuario`
- [ ] `test_j7_prontuario_professor_escreve_e_empreendimento_le`
