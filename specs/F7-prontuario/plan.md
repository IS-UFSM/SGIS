# F7 · Prontuário — plan

**Estado:** aprovado · **Data:** 2026-11-30 (aprovado pelo responsável na conversa de trabalho, Constituição 9.2)
**Spec:** [`spec.md`](spec.md) (aprovada) · **Constituição:** [`../00-constituicao.md`](../00-constituicao.md) · **Depende de:** F2 (perfil do empreendimento) e F4 (quem atende); para a aparência, F11 T1 e T3

Como implementar o prontuário no perfil do empreendimento. Nenhuma regra nova: onde este plano precisa de uma decisão técnica, ela está marcada como **Decisão de plano**.

---

## 1. Visão geral

| Camada | Arquivo | O que muda |
|---|---|---|
| Model | `empreendimentos/models.py` | Novo `NotaProntuario` |
| Migração | `empreendimentos/migrations/0010_nota_prontuario.py` | `CreateModel`; reversa automática |
| Regras | `empreendimentos/regras.py` | Quem escreve e quem lê; gravar a nota |
| Texto | `sgis/texto.py` | `texto_vazio`, se a F5 ainda não o tiver criado |
| Form | `empreendimentos/forms.py` | `NotaForm` |
| Views e URLs | `empreendimentos/views.py`, `empreendimentos/urls.py` | Perfil com as notas; rota para gravar a nota |
| Template | `empreendimentos/perfil.html`, `empreendimentos/_prontuario.html` (**novo**) | Seção do prontuário |
| Testes | `empreendimentos/test_f7.py` (**novo**) | A-01 a A-12 e o trecho da J-7 que é do prontuário |

**Nenhuma dependência nova.**

---

## 2. Model `NotaProntuario`

```python
class NotaProntuario(models.Model):
    """Nota do prontuário (PRN-01). Só é acrescentada; nunca editada nem apagada (PRN-04, RN-11)."""

    empreendimento = models.ForeignKey(Empreendimento, on_delete=models.PROTECT,
                                       related_name='notas', verbose_name='empreendimento')
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                              related_name='notas_prontuario', verbose_name='autor')
    texto = models.TextField('texto')                       # HTML limpo (TXT-01), sem limite (7.4)
    criada_em = models.DateTimeField('criada em', auto_now_add=True)

    class Meta:
        ordering = ['-criada_em', '-id']                     # mais recente primeiro (PRN-01)
```

- Sem campo de atualização: nenhuma tela, rota, regra ou form muda uma nota depois de gravada (A-06).
- O model não é registrado no `/admin/` (RN-16, F0).
- **Decisão de plano · o papel do autor é o atual.** A tela mostra o papel que a conta do autor tem hoje. Papéis não mudam no sistema (F1), então não é preciso guardar uma cópia na nota.

---

## 3. Regras (`empreendimentos/regras.py`)

```python
def pode_ler_prontuario(usuario, empreendimento):      # PRN-03 (3.4)
    return pode_ver(usuario, empreendimento)

def pode_escrever_prontuario(usuario, empreendimento): # PRN-02 (3.3) e decisão 7.2
    ...

def escrever_nota(empreendimento, usuario, texto): ...
```

- **Ler** é a mesma regra de ver o perfil (EMP-05), que já é a de PRN-03: IS, professores que atendem, a própria conta; admin, nenhum.
- **Escrever:** a IS, em qualquer empreendimento; o professor, se o empreendimento está em `regras_trilhas.empreendimentos_atendidos(professor)`, que inclui inscrições em qualquer status (A-05). Nunca a conta do empreendimento nem o admin (A-04).
- **`escrever_nota`** recusa nesta ordem:
  1. quem não pode escrever → `PermissionDenied` (A-03, A-04);
  2. empreendimento desativado → `RegraViolada` (decisão 7.2; A-11);
  3. texto vazio depois da limpeza (`texto_vazio`) → `RegraViolada` (A-10).

  Se passar, cria a nota com `autor=usuario` e o texto limpo. O autor e a data vêm do servidor (Art. 3.4; A-08).

---

## 4. Form `NotaForm`

- Um campo: `texto` (`TextoFormatadoField`, obrigatório, sem `max_length`; decisão 7.4).
- O form não tem autor, data nem empreendimento: campos forjados no POST são ignorados (A-08).

---

## 5. Rotas e views

| Rota | Nome | Método | Quem | O que faz | Critérios |
|---|---|---|---|---|---|
| `empreendimentos/<pk>/` | `perfil` | GET | Quem vê o perfil | Passa a mostrar a seção do prontuário, paginada (20 por página, `?notas=` como parâmetro da página), e o `NotaForm` para quem pode escrever | A-01, A-02, A-07 |
| `empreendimentos/<pk>/notas/` | `nota_criar` | POST | IS e professor que atende | `regras.escrever_nota`; volta ao perfil, na seção do prontuário, com mensagem | A-01, A-03, A-04, A-08 a A-11 |

- Não existe rota de editar nem de apagar nota (A-06).
- Com erro no texto, a view mostra o perfil de novo com o erro no campo, sem perder o que foi escrito.
- **Decisão de plano · o parâmetro da página das notas é `notas`.** O perfil pode ganhar outras listas paginadas; um nome próprio evita que uma troque a página da outra.

---

## 6. Template

`empreendimentos/_prontuario.html`, incluído no perfil, depois das trilhas:

- Título "Prontuário".
- Para quem escreve: a caixa de nova nota no topo, com o aviso "A conta do empreendimento também lê o prontuário." (decisão 7.1) e o botão "Registrar nota". Com o empreendimento desativado, a caixa não aparece, e um aviso diz que o prontuário está só para leitura (decisão 7.2).
- As notas, da mais recente para a mais antiga: o texto com `texto_formatado`, o nome do autor, o papel dele ("Professor", "Incubadora Social") e a data (decisão 7.3).
- Lista vazia: "Nenhuma nota registrada." e, para quem escreve, "Registre a primeira acima."
- Paginação no padrão da F11.

---

## 7. Testes

Arquivo novo `empreendimentos/test_f7.py`, com o ID no nome (Art. 6.2).

| Critério | Teste |
|---|---|
| A-01 | `test_a01_professor_que_atende_escreve_e_nota_aparece_no_topo` |
| A-02 | `test_a02_is_conta_e_professores_que_atendem_leem_e_outro_professor_recebe_403` |
| A-03 | `test_a03_professor_que_nao_atende_nao_escreve_nem_forjando` |
| A-04 | `test_a04_conta_do_empreendimento_e_admin_nao_escrevem` |
| A-05 | `test_a05_professor_de_inscricao_encerrada_continua_lendo_e_escrevendo` |
| A-06 | `test_a06_nao_ha_rota_para_editar_ou_apagar_nota` (inclui POST forjado para rotas inexistentes e o `update_fields` ausente) |
| A-07 | `test_a07_notas_da_mais_recente_para_a_mais_antiga` |
| A-08 | `test_a08_autor_e_data_forjados_sao_ignorados` |
| A-09 | `test_a09_nota_formatada_e_limpa` |
| A-10 | `test_a10_nota_vazia_e_recusada` (vazia, só espaços, só `<p></p>`) |
| A-11 | `test_a11_empreendimento_desativado_nao_recebe_nota_e_notas_continuam_visiveis` |
| A-12 | `test_a12_nota_longa_e_gravada_inteira` |
| 7.1 | `test_aviso_de_que_a_conta_le_o_prontuario` |
| J-7 | `test_j7_prontuario_professor_escreve_e_empreendimento_le` |

**Verificação final:** `python manage.py test` e `python manage.py makemigrations --check --dry-run` sem erros.

---

## 8. Riscos

| Risco | Mitigação |
|---|---|
| Um professor que deixa de atender continuar escrevendo | Não acontece: "atende" inclui inscrições encerradas (RN-03), e é isso que a spec quer (A-05) |
| Perfil lento com muitas notas | Paginação de 20 e `select_related('autor')` |
| A F5 e a F7 criarem `texto_vazio` ao mesmo tempo | Quem entrar depois usa a função que já está na `main` |
