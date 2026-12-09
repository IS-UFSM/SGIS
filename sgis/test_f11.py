"""F11 · Interface: testes da T1 a T6 (layout, navegação, componentes, confirmação, listas e vocabulário)."""
import re
from html.parser import HTMLParser
import struct

from django.conf import settings
from django.contrib.staticfiles import finders
from django.test import TestCase
from django.urls import get_resolver, reverse
from django.utils.html import escape

from empreendimentos.models import Empreendimento
from trilhas.models import Trilha
from usuarios.models import Usuario

from .interface import CORES, CORES_CLARAS, PARES_GRANDES, PARES_TEXTO, contraste
from .navegacao import AREA_POR_ROTA, MENU
from .tests import percorrer_rotas

SENHA = 'senha-forte-123'
ROTAS_FORA_DO_LAYOUT = {'logout', 'saude', 'robots', 'admin_login'}


def criar_usuario(email, papel):
    return Usuario.objects.create_user(email, email.split('@')[0].title(), SENHA, papel=papel)


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.is_ = criar_usuario('f11-is@teste.com', Usuario.Papel.IS)
        cls.professor = criar_usuario('f11-prof@teste.com', Usuario.Papel.PROFESSOR)
        cls.empreendedor = criar_usuario('f11-emp@teste.com', Usuario.Papel.EMPREENDEDOR)
        cls.empreendimento = Empreendimento.objects.create(
            nome='Doces da Vila', tipo='Alimentação', representante=cls.empreendedor)
        cls.trilha = Trilha.objects.create(titulo='Finanças', usuario_criador=cls.professor)

    def entrar(self, usuario):
        self.client.force_login(usuario)


class LayoutTests(Base):
    """T1: estrutura única, cores, fonte e marca da IS."""

    def test_a01_toda_tela_autenticada_usa_o_layout_comum(self):
        """A-01 (3.1.1): cabeçalho, conteúdo e mensagens em toda tela HTML, de todo papel."""
        rotas = [
            (nome, caminho) for nome, caminho in percorrer_rotas(get_resolver().url_patterns)
            if nome and not nome.startswith('admin') and nome not in ROTAS_FORA_DO_LAYOUT
        ]
        for usuario in (self.is_, self.professor, self.empreendedor):
            self.entrar(usuario)
            for nome, caminho in rotas:
                resposta = self.client.get(caminho)
                if resposta.status_code not in (200, 403, 404):
                    continue
                if 'text/html' not in resposta.get('Content-Type', ''):
                    continue
                with self.subTest(papel=usuario.papel, rota=nome, status=resposta.status_code):
                    html = resposta.content.decode()
                    self.assertIn('<header', html)
                    self.assertIn('id="conteudo"', html)
                    self.assertIn('id="mensagens"', html)
                    self.assertEqual(html.count('<main'), 1)
                    self.assertIn('lang="pt-BR"', html)

    def test_largura_e_uma_das_duas(self):
        """3.1.2: a tela escolhe só entre a largura de lista e a de formulário."""
        self.entrar(self.is_)
        lista = self.client.get(reverse('empreendimentos:lista')).content.decode()
        formulario = self.client.get(reverse('criar_usuario')).content.decode()
        self.assertRegex(lista, r'<main id="conteudo"[^>]*class="largura-lista"')
        self.assertRegex(formulario, r'<main id="conteudo"[^>]*class="largura-formulario"')

    def test_mensagem_aparece_uma_vez_no_layout(self):
        """3.3.1: a mensagem vem da área do layout, sem repetir na tela."""
        self.entrar(self.is_)
        resposta = self.client.post(
            reverse('alterar_conta', args=[self.professor.pk, 'desativar']), follow=True)
        html = resposta.content.decode()
        mensagens = list(resposta.context['messages'])
        self.assertTrue(mensagens)
        self.assertEqual(html.count(escape(str(mensagens[0]))), 1)

    def test_a11_contraste_dos_pares_de_cor(self):
        """A-11 (3.5.1): texto com 4,5 : 1; bordas, ícones e foco com 3 : 1."""
        for frente, fundo, minimo in PARES_TEXTO + PARES_GRANDES:
            with self.subTest(frente=frente, fundo=fundo):
                self.assertGreaterEqual(round(contraste(CORES[frente], CORES[fundo]), 1), minimo)

    def test_a19_cores_claras_fora_de_texto_e_foco(self):
        """A-19 (3.9.3, 3.9.4): cores claras nunca em texto, borda ou foco."""
        usadas = {cor for frente, fundo, _ in PARES_TEXTO + PARES_GRANDES for cor in (frente, fundo)}
        self.assertFalse(usadas & CORES_CLARAS)
        with open(settings.BASE_DIR / 'sgis' / 'templates' / 'base.html', encoding='utf-8') as arquivo:
            base = arquivo.read()
        for cor in CORES_CLARAS:
            for prefixo in ('text-', 'border-', 'outline-', 'ring-'):
                self.assertNotIn(prefixo + cor, base)
        self.assertNotIn('brand', base)

    def test_cores_do_base_iguais_as_de_interface(self):
        """Plan 2.1: o tailwind.config e sgis/interface.py têm os mesmos valores."""
        with open(settings.BASE_DIR / 'sgis' / 'templates' / 'base.html', encoding='utf-8') as arquivo:
            base = arquivo.read()
        do_base = dict(re.findall(r"'(is-[a-z-]+)': '(#[0-9A-Fa-f]{6})'", base))
        do_python = {nome: cor for nome, cor in CORES.items() if nome.startswith('is-')}
        self.assertEqual(do_base, do_python)

    def test_fonte_servida_pelo_sistema_com_licenca(self):
        """Plan 2.2: Open Sans em sgis/static, sem CDN, com a licença."""
        for peso in (400, 600, 700):
            self.assertTrue(finders.find(f'sgis/fontes/open-sans-latin-{peso}-normal.woff2'))
        self.assertTrue(finders.find('sgis/fontes/OFL.txt'))

    def test_a18_marca_oficial_no_cabecalho_e_no_login_com_tamanho_minimo(self):
        """A-18 (3.9.2): marca oficial, sem distorção e acima do mínimo digital."""
        casos = [
            ('marca-is-horizontal.png', (101, 29), self.is_, reverse('home')),
            ('marca-is-vertical.png', (83, 54), None, reverse('login')),
        ]
        for arquivo, (minimo_l, minimo_a), usuario, url in casos:
            with self.subTest(arquivo=arquivo):
                with open(finders.find(f'sgis/marca/{arquivo}'), 'rb') as imagem:
                    cabecalho = imagem.read(24)
                largura_real, altura_real = struct.unpack('>II', cabecalho[16:24])
                if usuario:
                    self.entrar(usuario)
                else:
                    self.client.logout()
                html = self.client.get(url).content.decode()
                tag = re.search(rf'<img src="[^"]*{arquivo}"[^>]*>', html, re.S).group(0)
                self.assertIn('alt="Incubadora Social UFSM"', tag)
                largura = int(re.search(r'width="(\d+)"', tag).group(1))
                altura = int(re.search(r'height="(\d+)"', tag).group(1))
                self.assertGreaterEqual(largura, minimo_l)
                self.assertGreaterEqual(altura, minimo_a)
                # sem distorção: a proporção da tela é a do arquivo
                self.assertAlmostEqual(largura / altura, largura_real / altura_real, delta=0.02)
        self.assertNotIn('>SGIS<', html)


class NavegacaoTests(Base):
    """T2: menu por papel, área atual, voltar, Sair e atalhos."""

    def itens_do_menu(self, html):
        nav = re.search(r'<nav id="menu".*?</nav>', html, re.S).group(0)
        return re.findall(r'<a href="([^"]+)"([^>]*)>\s*([^<]+?)\s*</a>', nav)

    def test_a02_menu_so_com_destinos_do_papel_e_um_item_atual(self):
        """A-02 (3.2.1, 3.2.2): só os destinos do papel, um item atual com aria-current."""
        casos = [
            (self.is_, reverse('trilhas:todas'), 'Trilhas'),
            (self.professor, reverse('trilhas:minhas'), 'Minhas trilhas'),
            (self.empreendedor, reverse('trilhas:inscritas'), 'Minhas trilhas'),
        ]
        for usuario, url, atual in casos:
            with self.subTest(papel=usuario.papel):
                self.entrar(usuario)
                itens = self.itens_do_menu(self.client.get(url).content.decode())
                rotulos = [rotulo for _, _, rotulo in itens if rotulo != 'Minha conta']
                self.assertEqual(rotulos, [rotulo for rotulo, _, _ in MENU[usuario.papel]])
                marcados = [rotulo for _, atributos, rotulo in itens if 'aria-current="page"' in atributos]
                self.assertEqual(marcados, [atual])
                self.assertNotIn('Nova trilha', rotulos)

    def test_a02_area_sem_item_nao_marca_nada(self):
        """3.2.2: uma rota sem área conhecida não marca nenhum item."""
        self.entrar(self.is_)
        resposta = self.client.get('/nao-existe/')  # 404 fora de qualquer rota
        nav = re.search(r'<nav id="menu".*?</nav>', resposta.content.decode(), re.S).group(0)
        self.assertNotIn('aria-current', nav)

    def test_toda_area_do_menu_tem_rota_no_mapa(self):
        """Plan 4.1: cada destino do menu marca a própria área."""
        for itens in MENU.values():
            for _, rota, area in itens:
                with self.subTest(rota=rota):
                    valor = AREA_POR_ROTA[rota]
                    self.assertIn(area, valor.values() if isinstance(valor, dict) else [valor])

    def test_a03_voltar_leva_a_area_de_origem(self):
        """A-03 (3.2.3): o detalhe e o formulário de trilha voltam à lista do papel, não ao Início."""
        casos = [
            (self.empreendedor, reverse('trilhas:detalhe', args=[self.trilha.pk]), reverse('trilhas:inscritas')),
            (self.is_, reverse('trilhas:detalhe', args=[self.trilha.pk]), reverse('trilhas:todas')),
            (self.is_, reverse('trilhas:criar'), reverse('trilhas:todas')),
            (self.professor, reverse('trilhas:criar'), reverse('trilhas:minhas')),
            (self.is_, reverse('criar_usuario'), reverse('contas')),
        ]
        from trilhas.models import Inscricao
        Inscricao.objects.get_or_create(empreendimento=self.empreendimento, trilha=self.trilha)
        self.trilha.status = Trilha.Status.PUBLICADA
        self.trilha.save()
        for usuario, url, destino in casos:
            with self.subTest(papel=usuario.papel, url=url):
                self.entrar(usuario)
                resposta = self.client.get(url)
                self.assertEqual(resposta.status_code, 200)
                html = resposta.content.decode()
                inicio_main = html.index('id="conteudo"')
                voltar = re.search(r'<a href="([^"]+)"[^>]*>\s*<span aria-hidden="true">&larr;</span>', html[inicio_main:])
                self.assertIsNotNone(voltar)
                self.assertEqual(voltar.group(1), destino)

    def test_a04_sair_por_get_nao_encerra_a_sessao(self):
        """A-04 (3.2.5, RNF-01): abrir o endereço de saída não encerra a sessão."""
        self.entrar(self.empreendedor)
        resposta = self.client.get(reverse('logout'))
        self.assertEqual(resposta.status_code, 405)
        self.assertIn('_auth_user_id', self.client.session)

    def test_a04_sair_por_post_encerra(self):
        """A-04: o botão Sair envia um formulário e encerra a sessão."""
        self.entrar(self.empreendedor)
        html = self.client.get(reverse('trilhas:inscritas')).content.decode()
        self.assertRegex(html, r'<form method="post" action="%s">\s*<input type="hidden" name="csrfmiddlewaretoken"'
                         % re.escape(reverse('logout')))
        self.assertNotRegex(html, r'<a [^>]*href="%s"' % re.escape(reverse('logout')))
        resposta = self.client.post(reverse('logout'))
        self.assertRedirects(resposta, reverse('login'))
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_menu_recolhivel_no_celular_com_conta_e_sair(self):
        """3.4.1, 3.2.4: no celular, o menu, Minha conta e Sair ficam num <details>."""
        self.entrar(self.empreendedor)
        html = self.client.get(reverse('trilhas:inscritas')).content.decode()
        details = re.search(r'<details data-menu.*?</details>', html, re.S).group(0)
        self.assertIn('Menu', details)
        self.assertIn('Minha conta', details)
        self.assertIn(reverse('logout'), details)
        self.assertIn(reverse('empreendimentos:perfil', args=[self.empreendimento.pk]), details)

    def test_a20_atalhos_e_link_ir_para_o_conteudo(self):
        """A-20 (3.5.7): Alt + 1 no conteúdo, Alt + 2 no menu e o link "Ir para o conteúdo"."""
        self.entrar(self.is_)
        html = self.client.get(reverse('home')).content.decode()
        self.assertRegex(html, r'<a href="#conteudo" class="pular-para-conteudo">Ir para o conteúdo</a>')
        self.assertRegex(html, r'<main id="conteudo" tabindex="-1" accesskey="1"')
        self.assertRegex(html, r'<nav id="menu"[^>]*accesskey="2"')
        self.assertIn("evento.key === '2'", html)
        # o link vem antes do cabeçalho, como primeiro item do teclado
        self.assertLess(html.index('Ir para o conteúdo'), html.index('<header'))


class _Formularios(HTMLParser):
    """Junta os campos, os rótulos e os botões de uma página (A-14)."""

    def __init__(self):
        super().__init__()
        self.campos, self.rotulos, self.botoes = [], set(), []
        self._dentro_label = 0
        self._botao = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'label':
            self._dentro_label += 1
            if attrs.get('for'):
                self.rotulos.add(attrs['for'])
        elif tag in ('input', 'select', 'textarea'):
            tipo = attrs.get('type', 'text')
            if tipo not in ('hidden', 'submit', 'button') and 'hidden' not in attrs:
                self.campos.append((attrs.get('id'), attrs.get('aria-label'), self._dentro_label > 0))
        elif tag == 'button':
            self._botao = {'aria-label': attrs.get('aria-label'), 'texto': ''}

    def handle_endtag(self, tag):
        if tag == 'label':
            self._dentro_label -= 1
        elif tag == 'button' and self._botao is not None:
            self.botoes.append(self._botao)
            self._botao = None

    def handle_data(self, data):
        if self._botao is not None:
            self._botao['texto'] += data.strip()


def paginas_html(cliente, usuario):
    """As telas GET que respondem 200 em HTML para o usuário."""
    cliente.force_login(usuario)
    for nome, caminho in percorrer_rotas(get_resolver().url_patterns):
        if not nome or nome.startswith('admin') or nome in ROTAS_FORA_DO_LAYOUT:
            continue
        resposta = cliente.get(caminho)
        if resposta.status_code == 200 and 'text/html' in resposta.get('Content-Type', ''):
            yield nome, resposta.content.decode()


class ComponentesTests(Base):
    """T3: formulários, mensagens e selos (3.1.3, 3.1.4, 3.3.1, 3.3.2, 3.5.3, 3.5.4, 3.7.1)."""

    def test_a05_mensagem_aparece_na_tela_seguinte(self):
        """A-05 (3.3.1): uma ação de cada app; a mensagem aparece na tela para onde ela leva."""
        from banners.models import Banner
        banner = Banner.objects.create(imagem=b'\x89PNG\r\n\x1a\n', imagem_tipo='image/png', titulo='Aviso',
                                       texto_alternativo='Aviso', criado_por=self.is_, para_is=True)
        acoes = [
            (self.professor, reverse('trilhas:acao', args=[self.trilha.pk, 'arquivar'])),
            (self.is_, reverse('alterar_conta', args=[self.professor.pk, 'desativar'])),
            (self.is_, reverse('empreendimentos:situacao', args=[self.empreendimento.pk, 'desativar'])),
            (self.is_, reverse('banners:acao', args=[banner.pk, 'desativar'])),
        ]
        for usuario, url in acoes:
            self.entrar(usuario)
            with self.subTest(url=url):
                resposta = self.client.post(url, follow=True)
                mensagens = [str(m) for m in resposta.context['messages']]
                self.assertTrue(mensagens, 'a ação não gerou mensagem')
                html = resposta.content.decode()
                self.assertIn('id="mensagens"', html)
                self.assertIn(escape(mensagens[0]), html)

    def test_a06_form_com_erro_avisa_no_topo_e_marca_o_campo(self):
        """A-06 (3.3.2): aviso no topo, erro junto ao campo, campo destacado; nada é salvo."""
        self.entrar(self.is_)
        contas = Usuario.objects.count()
        resposta = self.client.post(reverse('criar_usuario'), {'email': '', 'nome': ''})
        html = resposta.content.decode()
        self.assertEqual(resposta.status_code, 200)
        self.assertIn('Corrija os campos destacados.', html)
        self.assertIn('role="alert"', html)
        self.assertRegex(html, r'<input[^>]*aria-invalid="true"[^>]*>')
        self.assertRegex(html, r'<input[^>]*aria-describedby="id_email_erro[^>]*>')
        self.assertRegex(html, r'<input[^>]*class="[^"]*campo-erro[^"]*"[^>]*id="id_email"')
        self.assertIn('id="id_email_erro"', html)
        self.assertEqual(Usuario.objects.count(), contas)

    def test_a13_todo_selo_tem_texto(self):
        """A-13 (3.5.3): todo selo tem texto, e o tom tem contraste AA (3.5.1)."""
        from django.template import Context, Template

        from .interface import SELOS, TONS
        for (tipo, status), (texto, tom) in SELOS.items():
            with self.subTest(tipo=tipo, status=status):
                self.assertTrue(texto.strip())
                html = Template('{% load interface %}{% selo tipo status %}').render(
                    Context({'tipo': tipo, 'status': status}))
                self.assertIn(f'>{texto}</span>', html)
                self.assertIn('class="selo ', html)
        for nome, tom in TONS.items():
            with self.subTest(tom=nome):
                self.assertGreaterEqual(contraste(tom['texto'], tom['fundo']), 4.5)

    def test_a13_mesmo_status_mesmo_selo_em_telas_diferentes(self):
        """3.1.4: "Ativo" do empreendimento é o mesmo selo na lista e no perfil."""
        from .interface import TONS
        self.entrar(self.is_)
        selo = f'<span class="selo {TONS["sucesso"]["classes"]}">Ativo</span>'
        self.assertContains(self.client.get(reverse('empreendimentos:lista')), selo)
        self.assertContains(self.client.get(reverse('empreendimentos:perfil', args=[self.empreendimento.pk])), selo)

    def test_a14_campos_com_rotulo_e_botoes_de_icone_com_nome(self):
        """A-14 (3.5.4): em toda tela, todo campo tem rótulo e todo botão tem nome."""
        for usuario in (self.is_, self.professor, self.empreendedor):
            for nome, html in paginas_html(self.client, usuario):
                leitor = _Formularios()
                leitor.feed(html)
                for id_campo, aria, dentro in leitor.campos:
                    with self.subTest(papel=usuario.papel, rota=nome, campo=id_campo):
                        self.assertTrue(dentro or aria or (id_campo and id_campo in leitor.rotulos))
                for botao in leitor.botoes:
                    with self.subTest(papel=usuario.papel, rota=nome, botao=botao):
                        self.assertTrue(botao['texto'] or botao['aria-label'])

    def test_a17_nenhuma_tela_mostra_select_an_option(self):
        """A-17 (3.7.1): a opção vazia está em português em toda tela."""
        vistos = 0
        for usuario in (self.is_, self.professor, self.empreendedor):
            for nome, html in paginas_html(self.client, usuario):
                with self.subTest(papel=usuario.papel, rota=nome):
                    self.assertNotIn('Select an option', html)
                vistos += 'Escolha uma opção' in html
        self.assertTrue(vistos, 'nenhuma tela com a opção vazia em português')


class ConfirmacaoTests(Base):
    """T4: confirmação única (3.3.3, 3.3.4; plan, seção 7)."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        from empreendimentos.models import Contato
        from trilhas import regras
        from trilhas.models import AtividadeTrilha, Inscricao

        # Trilha do professor, publicada, com uma atividade: arquivar atividade.
        AtividadeTrilha.objects.create(trilha=cls.trilha, titulo='Planilha', ordem=1, dias_apos_inscricao=7)
        regras.publicar(cls.trilha, cls.professor)
        cls.atividade_publicada = cls.trilha.atividades.get()
        # Outra trilha do professor, em rascunho: apagar atividade.
        cls.rascunho = Trilha.objects.create(titulo='Rascunho', usuario_criador=cls.professor)
        cls.atividade_rascunho = AtividadeTrilha.objects.create(
            trilha=cls.rascunho, titulo='Esboço', ordem=1, dias_apos_inscricao=7)
        # Trilha publicada sem inscrição: arquivar trilha.
        cls.sem_inscricao = Trilha.objects.create(titulo='Vendas', usuario_criador=cls.professor)
        AtividadeTrilha.objects.create(trilha=cls.sem_inscricao, titulo='Vitrine', ordem=1, dias_apos_inscricao=7)
        regras.publicar(cls.sem_inscricao, cls.professor)
        # Inscrição ativa: concluir, cancelar e desistir.
        cls.inscricao = regras.inscrever(cls.empreendimento, cls.trilha, cls.is_)
        # Etapa: a pré-incubação publicada inscreve o empreendimento novo.
        pre = Trilha.objects.get(etapa='pre_incubacao')
        if pre.status != Trilha.Status.PUBLICADA:
            AtividadeTrilha.objects.create(trilha=pre, titulo='Diagnóstico', ordem=1, dias_apos_inscricao=7)
            regras.publicar(pre, cls.is_)
        cls.etapa = Inscricao.objects.get(empreendimento=cls.empreendimento, trilha=pre)
        cls.contato = Contato.objects.create(empreendimento=cls.empreendimento, nome='Rosa',
                                             email='rosa@exemplo.com', telefone='55 99999-0000')

    def casos(self):
        """(nome, quem, rota, botão, como saber que nada mudou)."""
        from empreendimentos.models import Contato
        from trilhas.models import AtividadeTrilha, Inscricao

        inscricao = lambda: Inscricao.objects.get(pk=self.inscricao.pk).status  # noqa: E731
        return [
            ('arquivar trilha', self.professor, reverse('trilhas:acao', args=[self.sem_inscricao.pk, 'arquivar']),
             'Arquivar trilha', lambda: Trilha.objects.get(pk=self.sem_inscricao.pk).status),
            ('apagar atividade', self.professor, reverse('trilhas:atividade_apagar', args=[self.atividade_rascunho.pk]),
             'Apagar atividade', lambda: AtividadeTrilha.objects.filter(pk=self.atividade_rascunho.pk).exists()),
            ('arquivar atividade', self.professor,
             reverse('trilhas:atividade_arquivar', args=[self.atividade_publicada.pk]),
             'Arquivar atividade', lambda: AtividadeTrilha.objects.get(pk=self.atividade_publicada.pk).arquivada_em),
            ('concluir inscrição', self.is_, reverse('trilhas:alterar_inscricao', args=[self.inscricao.pk, 'concluir']),
             'Concluir inscrição', inscricao),
            ('cancelar inscrição', self.is_, reverse('trilhas:alterar_inscricao', args=[self.inscricao.pk, 'cancelar']),
             'Cancelar inscrição', inscricao),
            ('desistir', self.empreendedor, reverse('trilhas:desistir', args=[self.inscricao.pk]),
             'Desistir da trilha', inscricao),
            ('avançar etapa', self.is_, reverse('trilhas:etapa_avancar', args=[self.empreendimento.pk]),
             'Avançar para Incubação', lambda: Inscricao.objects.get(pk=self.etapa.pk).status),
            ('remover contato', self.is_,
             reverse('empreendimentos:contato_remover', args=[self.empreendimento.pk, self.contato.pk]),
             'Remover contato', lambda: Contato.objects.filter(pk=self.contato.pk).exists()),
        ]

    def test_a07_cada_acao_de_3_3_3_tem_confirmacao_e_desistir_nao_muda_nada(self):
        """A-07 (3.3.3): o GET mostra o que acontece, o que não se desfaz e o botão com o nome
        da ação; voltar (não enviar) não muda nada."""
        for nome, usuario, url, botao, estado in self.casos():
            self.entrar(usuario)
            antes = estado()
            with self.subTest(acao=nome):
                resposta = self.client.get(url)
                self.assertEqual(resposta.status_code, 200)
                self.assertTemplateUsed(resposta, 'partials/confirmacao.html')
                self.assertContains(resposta, 'O que vai acontecer')
                self.assertContains(resposta, 'O que não poderá ser desfeito')
                self.assertContains(resposta, f'cursor-pointer">{botao}</button>')
                self.assertContains(resposta, '>Voltar</a>')
                self.assertNotContains(resposta, '>OK<')
                self.assertEqual(estado(), antes)

    def test_a07_confirmar_executa(self):
        """A-07: o botão da confirmação faz a ação (um caso por app)."""
        from empreendimentos.models import Contato
        self.entrar(self.professor)
        self.client.post(reverse('trilhas:acao', args=[self.sem_inscricao.pk, 'arquivar']))
        self.assertEqual(Trilha.objects.get(pk=self.sem_inscricao.pk).status, Trilha.Status.ARQUIVADA)
        self.entrar(self.is_)
        self.client.post(reverse('empreendimentos:contato_remover', args=[self.empreendimento.pk, self.contato.pk]))
        self.assertFalse(Contato.objects.filter(pk=self.contato.pk).exists())

    def test_nenhum_confirm_do_navegador(self):
        """Plan 7: sai todo confirm() do navegador."""
        import pathlib
        raiz = pathlib.Path(settings.BASE_DIR)
        for arquivo in raiz.glob('*/templates/**/*.html'):
            with self.subTest(arquivo=str(arquivo.relative_to(raiz))):
                self.assertNotIn('confirm(', arquivo.read_text(encoding='utf-8'))

    def test_a18_is_em_trilha_alheia_ve_o_dono_e_confirma_pelo_padrao(self):
        """3.3.3, TRL-07: a IS vê de quem é a trilha; o POST leva a confirmação do servidor."""
        self.entrar(self.is_)
        resposta = self.client.get(reverse('trilhas:acao', args=[self.sem_inscricao.pk, 'arquivar']))
        self.assertContains(resposta, f'Esta trilha é de {self.professor.nome}')
        self.assertContains(resposta, '<input type="hidden" name="confirmar" value="1">')

    def test_pausar_e_publicar_sem_confirmacao_por_get(self):
        """3.3.3: pausar e publicar não estão na lista; o GET não os mostra nem executa."""
        self.entrar(self.is_)
        self.assertEqual(self.client.get(
            reverse('trilhas:alterar_inscricao', args=[self.inscricao.pk, 'pausar'])).status_code, 405)
        self.entrar(self.professor)
        self.assertEqual(self.client.get(
            reverse('trilhas:acao', args=[self.rascunho.pk, 'publicar'])).status_code, 405)


class ListasTests(Base):
    """T5: paginação e listas vazias (3.6, 3.8; plan, seção 8)."""

    def test_a15_lista_paginada_mantem_o_filtro(self):
        """A-15 (3.6, RNF-06): 45 ativos e o filtro "ativos": 20 por página, o total e 1 de 3;
        a página 2 continua filtrada."""
        from django.utils import timezone
        for numero in range(44):  # com o Doces da Vila, 45 ativos
            dono = criar_usuario(f'f11-lista{numero}@teste.com', Usuario.Papel.EMPREENDEDOR)
            Empreendimento.objects.create(nome=f'Lista {numero:02d}', tipo='Serviços', representante=dono)
        dono = criar_usuario('f11-fora@teste.com', Usuario.Papel.EMPREENDEDOR)
        Empreendimento.objects.create(nome='Desativado', tipo='Serviços', representante=dono,
                                      desativado_em=timezone.now())
        self.entrar(self.is_)
        url = reverse('empreendimentos:lista')
        resposta = self.client.get(url, {'situacao': 'ativos'})
        self.assertEqual(len(resposta.context['empreendimentos']), 20)
        self.assertContains(resposta, 'Página 1 de 3 · 45 encontrados')
        self.assertContains(resposta, 'href="?situacao=ativos&amp;pagina=2"')

        pagina2 = self.client.get(url, {'situacao': 'ativos', 'pagina': 2})
        self.assertContains(pagina2, 'Página 2 de 3 · 45 encontrados')
        self.assertNotContains(pagina2, 'Desativado</a>')
        self.assertTrue(all(e.ativo for e in pagina2.context['empreendimentos']))

    def test_listas_que_crescem_sao_paginadas(self):
        """3.6.1: contas, empreendimentos, trilhas, minhas trilhas e inscrições usam o auxiliar."""
        for usuario, rota in (
            (self.is_, 'contas'), (self.is_, 'empreendimentos:lista'), (self.is_, 'trilhas:todas'),
            (self.professor, 'trilhas:minhas'), (self.is_, 'trilhas:inscricoes'),
        ):
            self.entrar(usuario)
            with self.subTest(rota=rota):
                resposta = self.client.get(reverse(rota))
                self.assertTemplateUsed(resposta, 'partials/paginacao.html')
                self.assertEqual(resposta.context['pagina'].paginator.per_page, 20)

    def test_a16_lista_vazia_explica_e_oferece_limpar_filtros(self):
        """A-16 (3.8): filtro sem resultado diz isso e oferece limpar; sem cadastro, diz o que fazer."""
        self.entrar(self.is_)
        url = reverse('trilhas:todas')
        resposta = self.client.get(url, {'estado': 'arquivada'})
        self.assertContains(resposta, 'Nenhum resultado para os filtros escolhidos.')
        self.assertContains(resposta, f'href="{url}"')
        self.assertContains(resposta, 'Limpar filtros')

        self.entrar(self.professor)
        Trilha.objects.filter(usuario_criador=self.professor).delete()
        resposta = self.client.get(reverse('trilhas:minhas'))
        self.assertContains(resposta, 'Você ainda não criou nenhuma trilha.')
        self.assertContains(resposta, 'Crie a primeira')


class VocabularioTests(Base):
    """T6: vocabulário da spec e Início da IS (3.7.2; decisões 7.3, 7.4, 7.5 e 7.10)."""

    def test_decisao_7_3_novo_empreendimento_na_lista(self):
        """Decisão 7.3: o botão da lista de empreendimentos é "Novo empreendimento"."""
        self.entrar(self.is_)
        resposta = self.client.get(reverse('empreendimentos:lista'))
        self.assertContains(resposta, 'Novo empreendimento')
        self.assertNotContains(resposta, 'Novo empreendedor')

    def test_decisao_7_4_rotulo_papel_no_cadastro(self):
        """Decisão 7.4: o campo `papel` se chama "Papel", não "Perfil"."""
        self.entrar(self.is_)
        resposta = self.client.get(reverse('criar_usuario'))
        self.assertRegex(resposta.content.decode(), r'<label[^>]*>\s*Papel')
        self.assertNotRegex(resposta.content.decode(), r'<label[^>]*>\s*Perfil')

    def test_decisao_7_5_empreendedor_nao_ve_o_estado_da_trilha(self):
        """Decisão 7.5: o empreendedor vê o estado da inscrição, não o da trilha."""
        from trilhas import regras
        from trilhas.models import AtividadeTrilha
        AtividadeTrilha.objects.create(trilha=self.trilha, titulo='Planilha', ordem=1, dias_apos_inscricao=7)
        regras.publicar(self.trilha, self.professor)
        regras.inscrever(self.empreendimento, self.trilha, self.is_)
        self.entrar(self.empreendedor)
        for rota, args in (('trilhas:inscritas', []), ('trilhas:detalhe', [self.trilha.pk])):
            with self.subTest(rota=rota):
                resposta = self.client.get(reverse(rota, args=args))
                self.assertContains(resposta, '>Ativa</span>')        # a inscrição
                self.assertNotContains(resposta, '>Publicada</span>')  # a trilha
        self.entrar(self.professor)
        self.assertContains(self.client.get(reverse('trilhas:detalhe', args=[self.trilha.pk])), '>Publicada</span>')

    def test_decisao_7_10_inicio_da_is_so_com_atalhos(self):
        """Decisão 7.10: sem o aviso de implantação; um atalho para cada área da IS."""
        from usuarios.views import ATALHOS_DA_IS
        self.entrar(self.is_)
        resposta = self.client.get(reverse('home'))
        self.assertNotContains(resposta, 'implantação')
        for rotulo, rota, _ in ATALHOS_DA_IS:
            with self.subTest(atalho=rotulo):
                self.assertContains(resposta, f'href="{reverse(rota)}"')
