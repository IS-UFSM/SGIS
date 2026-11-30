# F10 · Banners — plan

**Estado:** aprovado · **Data:** 2026-11-30 (aprovado pelo responsável na conversa de trabalho, Constituição 9.2)
**Spec:** [`spec.md`](spec.md) (aprovada) · **Constituição:** [`../00-constituicao.md`](../00-constituicao.md) · **Depende de:** F1 (Início por papel); para a aparência, F11 T1 a T3

Como implementar os banners e o Início de cada papel. Nenhuma regra nova: onde este plano precisa de uma decisão técnica, ela está marcada como **Decisão de plano**.

---

## 1. Visão geral

| Camada | Arquivo | O que muda |
|---|---|---|
| App | `banners/` (**novo**) | Model, regras, forms, views, templates e testes dos banners |
| Model | `banners/models.py` | `Banner`, com a imagem no banco |
| Migração | `banners/migrations/0001_initial.py` | `CreateModel`; reversa automática |
| Regras | `banners/regras.py` | Quem gerencia, quem vê cada banner, validação da imagem |
| Início | `usuarios/views.py`, `usuarios/templates/usuarios/` | Início próprio do empreendedor e do professor, com o carrossel (decisão 7.2) |
| Carrossel | `banners/templates/banners/_carrossel.html` | Lista de banners que vira carrossel acessível com um script pequeno |
| Navegação | `sgis/navegacao.py` (F11) | "Banners" no menu da IS |
| Configuração | `sgis/settings.py`, `sgis/urls.py`, `AGENTS.md` | App novo e suas rotas |
| Testes | `banners/tests.py` | A-01 a A-15 e a jornada J-11 |

**Nenhuma dependência nova.** O tipo da imagem é conferido pelos primeiros bytes do arquivo, sem Pillow (seção 3.2).

**Decisão de plano · app próprio.** Banners não têm relação com trilhas nem com empreendimentos; um app `banners` mantém cada assunto no seu lugar, como `usuarios`, `empreendimentos` e `trilhas`.

---

## 2. Model `Banner`

```python
class Banner(models.Model):
    """Banner do Início (BAN-01). Não é apagado; é desativado (BAN-04, decisão 7.5)."""

    imagem = models.BinaryField('imagem')                           # BAN-02: no banco
    imagem_tipo = models.CharField('tipo da imagem', max_length=20) # image/png ou image/jpeg
    titulo = models.CharField('título', max_length=120)
    texto_alternativo = models.CharField('texto alternativo', max_length=250)
    link = models.URLField('link', blank=True)                      # só http e https (3.1.3)
    ordem = models.PositiveIntegerField('ordem', default=1)
    para_empreendedores = models.BooleanField('mostrar para empreendedores', default=False)
    para_professores = models.BooleanField('mostrar para professores', default=False)
    para_is = models.BooleanField('mostrar para a IS', default=False)
    criado_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                   related_name='banners_criados')
    criado_em = models.DateTimeField('criado em', auto_now_add=True)
    desativado_em = models.DateTimeField('desativado em', null=True, blank=True)  # vazio = ativo

    class Meta:
        ordering = ['ordem', 'id']
        constraints = [
            models.CheckConstraint(                                 # BAN-06: pelo menos um público
                condition=Q(para_empreendedores=True) | Q(para_professores=True) | Q(para_is=True),
                name='banner_com_publico',
            ),
        ]
```

- Sem legenda nem texto formatado (decisão 7.1).
- `criado_por` vem do servidor (Art. 3.4).
- **Decisão de plano · ordem empatada.** Dois banners com a mesma ordem aparecem pelo mais antigo primeiro (`id`). A IS não precisa renumerar todos ao inserir um.
- O model não é registrado no `/admin/` (RN-16).

---

## 3. Regras (`banners/regras.py`)

### 3.1 Quem

```python
PUBLICO_POR_PAPEL = {'empreendedor': 'para_empreendedores', 'professor': 'para_professores', 'is': 'para_is'}

def exigir_gestao(usuario): ...          # só a IS; senão PermissionDenied (A-15)
def banners_do_inicio(usuario): ...      # ativos, do papel, na ordem (BAN-03, BAN-06); admin: nenhum (RN-16)
def pode_ver_imagem(usuario, banner): ...# IS: todos (gestão); outros: só os que o Início deles mostra (3.2.2)
def desativar(banner, usuario): ...
def reativar(banner, usuario): ...
```

### 3.2 Imagem (BAN-01, 3.1.2)

```python
TAMANHO_MAXIMO = 1024 * 1024
ASSINATURAS = {b'\x89PNG\r\n\x1a\n': 'image/png', b'\xff\xd8\xff': 'image/jpeg'}

def ler_imagem(arquivo): ...   # devolve (bytes, tipo) ou levanta ValidationError
```

- Recusa arquivo acima de 1 MB e arquivo cujos primeiros bytes não são de PNG nem de JPEG, qualquer que seja a extensão (A-03).
- **Decisão de plano · sem Pillow.** A spec pede conferir o conteúdo, não as medidas. A assinatura do arquivo basta, e evita uma dependência que só serviria para isso. As medidas recomendadas (1200 × 400 px, decisão 7.3) aparecem como dica no formulário, sem conferência.

---

## 4. Forms (`banners/forms.py`)

| Form | Campos |
|---|---|
| `BannerForm` | `imagem` (`FileField`; obrigatório ao cadastrar, opcional ao editar: sem arquivo novo, a imagem fica), `titulo`, `texto_alternativo`, `link`, `ordem`, `para_empreendedores`, `para_professores`, `para_is` |

- `clean_imagem` usa `regras.ler_imagem`.
- `clean` exige pelo menos um público (A-04); a restrição do banco garante de novo.
- `link` com `URLValidator(schemes=['http', 'https'])` (A-05).
- Texto de ajuda da imagem: "JPG ou PNG, até 1 MB. Recomendado: 1200 × 400 px."
- O form usa `enctype="multipart/form-data"`.

---

## 5. Rotas e views

| Rota | Nome | Método | Quem | O que faz | Critérios |
|---|---|---|---|---|---|
| `banners/` | `banners:lista` | GET | IS | Todos os banners, na ordem, com miniatura, título, público e situação | A-01, A-10, A-15 |
| `banners/novo/` | `banners:criar` | GET/POST | IS | Cadastro | A-01 a A-05 |
| `banners/<pk>/editar/` | `banners:editar` | GET/POST | IS | Edição, inclusive da ordem | A-09, A-15 |
| `banners/<pk>/<desativar\|reativar>/` | `banners:acao` | POST | IS | `regras.desativar` ou `regras.reativar` | A-10 |
| `banners/<pk>/imagem/` | `banners:imagem` | GET | Quem pode ver | Devolve os bytes com o tipo gravado | A-06, A-07 |
| `/` (Início) | `home` | GET | IS, professor, empreendedor | Início de cada papel com o carrossel | A-08, A-09, A-11, A-12 |

- As rotas de gestão usam `@papel_requerido(Usuario.Papel.IS)`.
- A imagem: `@login_required` (A-07, visitante vai para o login); `pode_ver_imagem` falso → 403; resposta com `Content-Type` gravado, `Cache-Control: private, max-age=3600` e `X-Content-Type-Options: nosniff`.
- Desativar e reativar não estão na lista de confirmações da F11 (3.3.3) e não pedem confirmação.

### 5.1 Início por papel (3.5.4, decisão 7.2)

| Papel | Início |
|---|---|
| IS | `usuarios/home.html` atual (atalhos, F11 T6), com o carrossel no topo |
| Empreendedor | `usuarios/inicio_empreendedor.html` (**novo**): carrossel e atalhos para "Minhas trilhas", "Meu empreendimento" e, quando a F5 T6 existir, "Minhas atividades" |
| Professor | `usuarios/inicio_professor.html` (**novo**): carrossel e atalho para "Minhas trilhas". Quando a F6 T2 entrar, o Início do professor passa a ser o painel, que inclui o mesmo carrossel no topo |
| Admin | Sem mudança: vai para o `/admin/`, sem banners (A-12) |

**Decisão de plano · o carrossel é um `include`.** `{% include "banners/_carrossel.html" with banners=... %}` entra em qualquer Início. A view do Início passa `regras.banners_do_inicio(request.user)`; sem banners, o include não desenha nada (A-11).

---

## 6. Carrossel acessível (BAN-05, 3.6)

**Sem JavaScript** (3.6.6): o include desenha uma `<ul>` com os banners um abaixo do outro, cada um com a imagem (`alt` = texto alternativo), o título e, se houver, o link (abre em nova aba, `rel="noopener noreferrer"`).

**Com JavaScript:** um script de poucas linhas, no próprio include, sem biblioteca:

- mostra um banner por vez e acrescenta os botões "Anterior", "Próximo" e "Pausar"/"Continuar", com nome acessível, alcançáveis pelo Tab (A-13);
- uma região `aria-live="polite"` anuncia "Banner 2 de 4" ao trocar;
- troca automática a cada **6 segundos** (decisão 7.4);
- a troca para ao passar o mouse, ao receber foco dentro do carrossel e ao usar qualquer botão; o botão de pausa a mantém parada (A-14);
- com `prefers-reduced-motion: reduce`, não há troca automática (3.6.5);
- com um banner só, não há botões nem troca (3.5.3).

O teste automatizado confere a marcação (botões, nomes, `alt`, `aria-live`) e o comportamento sem JavaScript. O comportamento com JavaScript entra no roteiro manual do PR (teclado, leitor de tela e movimento reduzido), como na F11.

---

## 7. Templates

| Template | Conteúdo |
|---|---|
| `banners/lista.html` | Lista da IS: miniatura (pela rota da imagem), título, público em texto, situação com selo de texto, ordem e ações |
| `banners/form.html` | Cadastro e edição, com a imagem atual na edição e a dica de medidas |
| `banners/_carrossel.html` | Carrossel da seção 6 |
| `usuarios/inicio_empreendedor.html`, `usuarios/inicio_professor.html` | Inícios novos (5.1) |

---

## 8. Outros ajustes

- **`sgis/settings.py`:** `banners` em `INSTALLED_APPS`. `DATA_UPLOAD_MAX_MEMORY_SIZE` e `FILE_UPLOAD_MAX_MEMORY_SIZE` ficam no padrão do Django (2,5 MB), acima do limite de 1 MB da regra.
- **`sgis/urls.py`:** `path('banners/', include('banners.urls'))`.
- **`AGENTS.md`:** acrescentar `banners/` na tabela de estrutura.
- **`popular_banco`:** dois banners de exemplo, um para todos e um só para empreendedores, com imagens PNG pequenas geradas em memória.
- **Teste "toda rota exige login" (F0):** passa a cobrir as rotas novas sem mudança, porque percorre as rotas registradas.

---

## 9. Testes

Arquivo `banners/tests.py`, com o ID no nome (Art. 6.2). As imagens de teste são bytes montados no próprio teste (cabeçalho PNG ou JPEG mais preenchimento), sem arquivos no repositório.

| Critério | Teste |
|---|---|
| A-01 | `test_a01_is_cadastra_banner_ativo_que_aparece_na_lista` |
| A-02 | `test_a02_sem_titulo_alt_ou_imagem_recusa` |
| A-03 | `test_a03_recusa_mais_de_1mb_gif_e_texto_renomeado` |
| A-04 | `test_a04_sem_publico_recusa` |
| A-05 | `test_a05_link_javascript_ou_sem_http_recusado` |
| A-06 | `test_a06_imagem_no_banco_e_servida_pelo_sistema` |
| A-07 | `test_a07_imagem_exige_login_e_nega_quem_nao_e_publico` |
| A-08 | `test_a08_banner_so_de_empreendedores_aparece_so_para_eles` |
| A-09 | `test_a09_carrossel_na_ordem_definida` |
| A-10 | `test_a10_desativar_some_do_carrossel_e_fica_na_lista_reativar_volta` |
| A-11 | `test_a11_sem_banner_para_o_papel_nao_ha_carrossel` |
| A-12 | `test_a12_admin_nao_ve_banners` |
| A-13 | `test_a13_marcacao_acessivel_do_carrossel` (botões com nome, `alt`, `aria-live`) |
| A-14 | Roteiro manual do PR; o teste confere que o script de pausa está presente só com mais de um banner |
| A-15 | `test_a15_professor_empreendedor_e_admin_nao_gerenciam` (lista, cadastro, edição, ações e POST forjado) |
| 3.6.6 | `test_sem_javascript_banners_em_lista` |
| 5.1 | `test_inicio_de_cada_papel` |
| J-11 | `test_j11_is_publica_banner_e_empreendedor_ve` |

**Verificação final:** `python manage.py test` e `python manage.py makemigrations --check --dry-run` sem erros.

---

## 10. Riscos

| Risco | Mitigação |
|---|---|
| Imagens enchendo o PostgreSQL gratuito do Render (1 GB) | Limite de 1 MB por banner; banners são poucos. A IS vê a lista inteira e pode reaproveitar banners desativados |
| Arquivo malicioso com cabeçalho de imagem | A imagem é servida com o tipo gravado e `nosniff`, e só para quem está logado; o navegador a trata como imagem |
| Conflito com a F6 no Início do professor | A F6 T2 troca o Início do professor pelo painel e inclui o carrossel; quem entrar depois ajusta (5.1) |
