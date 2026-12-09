"""F10 · Banners — T1: banner com imagem no banco (BAN-01, BAN-02, BAN-06, RN-16)."""
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from usuarios.models import Usuario

from .forms import BannerForm
from .models import Banner

SENHA = 'senha-forte-123'


def png(tamanho=500 * 1024):
    """Bytes que começam como PNG, do tamanho pedido."""
    cabecalho = b'\x89PNG\r\n\x1a\n'
    return cabecalho + b'\x00' * (tamanho - len(cabecalho))


def jpeg(tamanho=1000):
    return b'\xff\xd8\xff\xe0' + b'\x00' * (tamanho - 4)


def arquivo(nome, dados, tipo='image/png'):
    return SimpleUploadedFile(nome, dados, content_type=tipo)


def dados_validos(**extra):
    dados = {
        'titulo': 'Feira de economia solidária',
        'texto_alternativo': 'Cartaz da feira, com a data 15/12',
        'link': 'https://www.ufsm.br/',
        'ordem': 1,
        'para_empreendedores': 'on',
    }
    dados.update(extra)
    return dados


def criar_usuario(email, papel):
    return Usuario.objects.create_user(email, email.split('@')[0], SENHA, papel=papel)


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.is_ = criar_usuario('f10-is@teste.com', Usuario.Papel.IS)
        cls.professor = criar_usuario('f10-prof@teste.com', Usuario.Papel.PROFESSOR)
        cls.empreendedor = criar_usuario('f10-emp@teste.com', Usuario.Papel.EMPREENDEDOR)
        cls.admin = criar_usuario('f10-admin@teste.com', Usuario.Papel.ADMIN)

    def criar_banner(self, **campos):
        padrao = {
            'imagem': png(2000), 'imagem_tipo': 'image/png', 'titulo': 'Aviso',
            'texto_alternativo': 'Aviso', 'criado_por': self.is_,
        }
        padrao.update(campos)
        if not any(padrao.get(c) for c in ('para_empreendedores', 'para_professores', 'para_is')):
            padrao['para_empreendedores'] = True
        return Banner.objects.create(**padrao)


class FormularioTests(Base):
    def form(self, dados=None, imagem=None, instancia=None):
        arquivos = {'imagem': imagem} if imagem is not None else {}
        return BannerForm(dados or dados_validos(), arquivos, instance=instancia)

    def test_a01_png_de_500kb_e_aceito_com_o_tipo(self):
        """A-01 (BAN-01): imagem PNG de 500 KB, título, alt, link e público são aceitos."""
        form = self.form(imagem=arquivo('feira.png', png()))
        self.assertTrue(form.is_valid(), form.errors)
        banner = form.save(commit=False)
        banner.criado_por = self.is_
        banner.save()
        banner.refresh_from_db()
        self.assertEqual(banner.imagem_tipo, 'image/png')
        self.assertEqual(len(bytes(banner.imagem)), 500 * 1024)
        self.assertTrue(banner.ativo)

    def test_jpeg_e_aceito(self):
        """3.1.1: JPG também é aceito."""
        form = self.form(imagem=arquivo('foto.jpg', jpeg(), 'image/jpeg'))
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.save(commit=False).imagem_tipo, 'image/jpeg')

    def test_a02_sem_imagem_titulo_ou_alt_recusa(self):
        """A-02 (BAN-01): imagem, título e texto alternativo são obrigatórios."""
        self.assertTrue(self.form().has_error('imagem', 'required'))
        for campo in ('titulo', 'texto_alternativo'):
            with self.subTest(campo=campo):
                form = self.form(dados_validos(**{campo: ''}), arquivo('a.png', png(1000)))
                self.assertTrue(form.has_error(campo, 'required'))

    def test_a03_recusa_mais_de_1mb_gif_e_texto_renomeado(self):
        """A-03 (3.1.2): 1,5 MB, GIF e texto com nome .png são recusados pelo conteúdo."""
        casos = {
            'grande_demais': arquivo('grande.png', png(int(1.5 * 1024 * 1024))),
            'gif': arquivo('anima.gif', b'GIF89a' + b'\x00' * 100, 'image/gif'),
            'texto': arquivo('falso.png', b'isto nao e uma imagem', 'image/png'),
        }
        codigos = {'grande_demais': 'grande_demais', 'gif': 'tipo_invalido', 'texto': 'tipo_invalido'}
        for caso, envio in casos.items():
            with self.subTest(caso=caso):
                form = self.form(imagem=envio)
                self.assertFalse(form.is_valid())
                self.assertTrue(form.has_error('imagem', codigos[caso]))

    def test_exatamente_1mb_e_aceito(self):
        """3.1.1: o limite é até 1 MB, inclusive."""
        self.assertTrue(self.form(imagem=arquivo('limite.png', png(1024 * 1024))).is_valid())

    def test_a04_sem_publico_recusa(self):
        """A-04 (BAN-06): sem nenhum público marcado, o form recusa."""
        dados = dados_validos()
        del dados['para_empreendedores']
        form = self.form(dados, arquivo('a.png', png(1000)))
        self.assertFalse(form.is_valid())
        self.assertTrue(form.has_error('__all__', 'sem_publico'))

    def test_a04_banco_tambem_exige_publico(self):
        """A-04 (BAN-06): a restrição do banco garante de novo."""
        with self.assertRaises(IntegrityError), transaction.atomic():
            Banner.objects.create(imagem=png(100), imagem_tipo='image/png', titulo='X',
                                  texto_alternativo='X', criado_por=self.is_)

    def test_a05_link_javascript_ou_sem_http_recusado(self):
        """A-05 (3.1.3): javascript:, ftp: e endereço sem http/https são recusados."""
        for link in ('javascript:alert(1)', 'ftp://arquivos.ufsm.br/', 'www.ufsm.br'):
            with self.subTest(link=link):
                form = self.form(dados_validos(link=link), arquivo('a.png', png(1000)))
                self.assertFalse(form.is_valid())
                self.assertTrue(form.has_error('link'))

    def test_link_http_e_vazio_aceitos(self):
        """3.1.1 e 3.1.3: o link é opcional, e http também vale."""
        for link in ('', 'http://www.ufsm.br/'):
            with self.subTest(link=link):
                self.assertTrue(self.form(dados_validos(link=link), arquivo('a.png', png(1000))).is_valid())

    def test_editar_sem_imagem_nova_mantem_a_atual(self):
        """Plan 4: ao editar, sem arquivo novo, a imagem fica."""
        banner = self.criar_banner(imagem=jpeg(), imagem_tipo='image/jpeg')
        form = self.form(dados_validos(titulo='Novo título'), instancia=banner)
        self.assertTrue(form.is_valid(), form.errors)
        form.save()
        banner.refresh_from_db()
        self.assertEqual(banner.titulo, 'Novo título')
        self.assertEqual(bytes(banner.imagem), jpeg())
        self.assertEqual(banner.imagem_tipo, 'image/jpeg')

    def test_form_nao_tem_campos_do_servidor(self):
        """Constituição 3.4: quem criou e a situação não vêm do formulário."""
        for campo in ('criado_por', 'criado_em', 'desativado_em', 'imagem_tipo'):
            self.assertNotIn(campo, BannerForm().fields)


class ImagemTests(Base):
    def url(self, banner):
        return reverse('banners:imagem', args=[banner.pk])

    def test_a06_imagem_no_banco_e_servida_pelo_sistema(self):
        """A-06 (BAN-02): a imagem sai do banco, com o tipo gravado, pelo endereço do sistema."""
        banner = self.criar_banner(imagem=jpeg(), imagem_tipo='image/jpeg', para_empreendedores=True)
        self.client.force_login(self.empreendedor)
        resposta = self.client.get(self.url(banner))
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta['Content-Type'], 'image/jpeg')
        self.assertEqual(resposta['X-Content-Type-Options'], 'nosniff')
        self.assertEqual(resposta.content, jpeg())

    def test_a07_imagem_exige_login_e_nega_quem_nao_e_publico(self):
        """A-07 (3.2.2): sem sessão vai ao login; professor não vê banner só de empreendedores."""
        banner = self.criar_banner(para_empreendedores=True)
        resposta = self.client.get(self.url(banner))
        self.assertRedirects(resposta, f"{reverse('login')}?next={self.url(banner)}",
                             fetch_redirect_response=False)

        for usuario in (self.professor, self.admin):
            with self.subTest(papel=usuario.papel):
                self.client.force_login(usuario)
                self.assertEqual(self.client.get(self.url(banner)).status_code, 403)

    def test_desativado_so_a_is_ve_a_imagem(self):
        """3.4.2 e 3.7.1: o desativado sai do Início, mas a IS ainda vê a miniatura na lista."""
        from django.utils import timezone
        banner = self.criar_banner(para_empreendedores=True, para_is=True,
                                   desativado_em=timezone.now())
        self.client.force_login(self.empreendedor)
        self.assertEqual(self.client.get(self.url(banner)).status_code, 403)
        self.client.force_login(self.is_)
        self.assertEqual(self.client.get(self.url(banner)).status_code, 200)

    def test_imagem_so_por_get(self):
        """A rota da imagem não aceita envio."""
        banner = self.criar_banner()
        self.client.force_login(self.is_)
        self.assertEqual(self.client.post(self.url(banner)).status_code, 405)


class RegrasTests(Base):
    def test_a08_banners_do_inicio_por_papel_ativos_e_na_ordem(self):
        """BAN-03, BAN-06, RN-16: cada papel vê só os ativos destinados a ele, na ordem."""
        from django.utils import timezone

        from . import regras
        terceiro = self.criar_banner(titulo='C', ordem=3, para_is=True)
        primeiro = self.criar_banner(titulo='A', ordem=1, para_is=True, para_professores=True)
        segundo = self.criar_banner(titulo='B', ordem=2, para_is=True)
        self.criar_banner(titulo='Fora', ordem=1, para_is=True, desativado_em=timezone.now())
        so_emp = self.criar_banner(titulo='Emp', para_empreendedores=True)

        self.assertEqual(list(regras.banners_do_inicio(self.is_)), [primeiro, segundo, terceiro])
        self.assertEqual(list(regras.banners_do_inicio(self.professor)), [primeiro])
        self.assertEqual(list(regras.banners_do_inicio(self.empreendedor)), [so_emp])
        self.assertEqual(list(regras.banners_do_inicio(self.admin)), [])

    def test_a15_so_a_is_gerencia(self):
        """A-15 (3.8): só a IS passa por exigir_gestao."""
        from django.core.exceptions import PermissionDenied

        from . import regras
        regras.exigir_gestao(self.is_)
        for usuario in (self.professor, self.empreendedor, self.admin):
            with self.subTest(papel=usuario.papel), self.assertRaises(PermissionDenied):
                regras.exigir_gestao(usuario)


class GestaoTests(Base):
    """F10 T2: tela de banners da IS (BAN-01, BAN-04, 3.7, J-11)."""

    def setUp(self):
        self.client.force_login(self.is_)

    def test_a01_is_cadastra_banner_ativo_que_aparece_na_lista(self):
        """A-01 (BAN-01): a IS cadastra pela tela; o banner nasce ativo, dela, e entra na lista."""
        dados = dados_validos(imagem=arquivo('feira.png', png()))
        resposta = self.client.post(reverse('banners:criar'), dados)
        self.assertRedirects(resposta, reverse('banners:lista'))
        banner = Banner.objects.get()
        self.assertTrue(banner.ativo)
        self.assertEqual(banner.criado_por, self.is_)
        lista = self.client.get(reverse('banners:lista'))
        self.assertContains(lista, 'Feira de economia solidária')
        self.assertContains(lista, reverse('banners:imagem', args=[banner.pk]))

    def test_a02_sem_titulo_alt_ou_imagem_recusa(self):
        """A-02 (BAN-01): pela tela, sem imagem, título ou alt, nada é salvo."""
        casos = {
            'imagem': dados_validos(),
            'titulo': dados_validos(titulo='', imagem=arquivo('a.png', png(1000))),
            'texto_alternativo': dados_validos(texto_alternativo='', imagem=arquivo('a.png', png(1000))),
        }
        for campo, dados in casos.items():
            with self.subTest(campo=campo):
                resposta = self.client.post(reverse('banners:criar'), dados)
                self.assertEqual(resposta.status_code, 200)
                self.assertTrue(resposta.context['form'].has_error(campo, 'required'))
        self.assertFalse(Banner.objects.exists())

    def test_cadastro_mostra_a_dica_de_medidas(self):
        """Decisão 7.3: o form diz o formato, o limite e a medida recomendada."""
        self.assertContains(self.client.get(reverse('banners:criar')), '1200 × 400 px')

    def test_editar_muda_a_ordem_e_mantem_quem_criou(self):
        """BAN-01, 3.7.2: a IS edita, inclusive a ordem; quem criou não muda."""
        outra_is = criar_usuario('f10-is2@teste.com', Usuario.Papel.IS)
        banner = self.criar_banner(criado_por=outra_is)
        resposta = self.client.post(reverse('banners:editar', args=[banner.pk]), dados_validos(ordem=5))
        self.assertRedirects(resposta, reverse('banners:lista'))
        banner.refresh_from_db()
        self.assertEqual(banner.ordem, 5)
        self.assertEqual(banner.criado_por, outra_is)

    def test_a10_desativar_some_do_carrossel_e_fica_na_lista_reativar_volta(self):
        """A-10 (BAN-04): desativado sai do Início e fica na lista; reativado volta."""
        banner = self.criar_banner(titulo='Aviso da IS', para_is=True)
        url_imagem = reverse('banners:imagem', args=[banner.pk])

        self.client.post(reverse('banners:acao', args=[banner.pk, 'desativar']))
        banner.refresh_from_db()
        self.assertFalse(banner.ativo)
        self.assertContains(self.client.get(reverse('banners:lista')), 'Desativado')
        self.assertNotContains(self.client.get(reverse('home')), url_imagem)

        self.client.post(reverse('banners:acao', args=[banner.pk, 'reativar']))
        banner.refresh_from_db()
        self.assertTrue(banner.ativo)
        self.assertContains(self.client.get(reverse('home')), url_imagem)

    def test_desativar_so_por_post(self):
        """BAN-04: a ação não acontece por GET."""
        banner = self.criar_banner()
        self.assertEqual(self.client.get(reverse('banners:acao', args=[banner.pk, 'desativar'])).status_code, 405)
        banner.refresh_from_db()
        self.assertTrue(banner.ativo)

    def test_banners_no_menu_da_is(self):
        """T2: "Banners" no menu da IS, marcado nas telas de banners."""
        resposta = self.client.get(reverse('banners:lista'))
        self.assertContains(resposta, f'href="{reverse("banners:lista")}"')
        self.assertEqual(resposta.context['menu_area'], 'banners')

    def test_a15_professor_empreendedor_e_admin_nao_gerenciam(self):
        """A-15 (J-11): lista, cadastro, edição, envio e ações negados a quem não é IS."""
        banner = self.criar_banner()
        rotas = [
            ('get', reverse('banners:lista')),
            ('get', reverse('banners:criar')),
            ('post', reverse('banners:criar')),
            ('get', reverse('banners:editar', args=[banner.pk])),
            ('post', reverse('banners:editar', args=[banner.pk])),
            ('post', reverse('banners:acao', args=[banner.pk, 'desativar'])),
        ]
        for usuario in (self.professor, self.empreendedor, self.admin):
            self.client.force_login(usuario)
            for metodo, url in rotas:
                with self.subTest(papel=usuario.papel, metodo=metodo, url=url):
                    self.assertEqual(getattr(self.client, metodo)(url, dados_validos()).status_code, 403)
        banner.refresh_from_db()
        self.assertTrue(banner.ativo)
        self.assertEqual(Banner.objects.count(), 1)


class InicioTests(Base):
    """F10 T3: o Início de cada papel com os banners (BAN-03, BAN-06, RN-16, decisão 7.2)."""

    def inicio(self, usuario):
        self.client.force_login(usuario)
        return self.client.get(reverse('home'), follow=True)

    def imagem(self, banner):
        return reverse('banners:imagem', args=[banner.pk])

    def test_inicio_de_cada_papel(self):
        """3.5.4, plan 5.1: empreendedor tem Início próprio; professor, o painel; admin, o /admin/."""
        self.assertTemplateUsed(self.inicio(self.empreendedor), 'usuarios/inicio_empreendedor.html')
        self.assertTemplateUsed(self.inicio(self.is_), 'usuarios/home.html')
        self.client.force_login(self.professor)
        self.assertRedirects(self.client.get(reverse('home')), reverse('trilhas:painel'))
        self.client.force_login(self.admin)
        self.assertRedirects(self.client.get(reverse('home')),
                             reverse('admin:usuarios_usuario_changelist'), fetch_redirect_response=False)

    def test_a08_banner_so_de_empreendedores_aparece_so_para_eles(self):
        """A-08 (BAN-03, BAN-06): o banner só de empreendedores não aparece para o professor."""
        banner = self.criar_banner(para_empreendedores=True)
        self.assertContains(self.inicio(self.empreendedor), self.imagem(banner))
        self.assertNotContains(self.inicio(self.professor), self.imagem(banner))
        self.assertNotContains(self.inicio(self.is_), self.imagem(banner))

    def test_professor_ve_no_painel(self):
        """BAN-03, plan 5.1: o painel do professor traz os banners dele."""
        banner = self.criar_banner(para_professores=True, texto_alternativo='Cartaz para professores')
        resposta = self.inicio(self.professor)
        self.assertContains(resposta, self.imagem(banner))
        self.assertContains(resposta, 'alt="Cartaz para professores"')

    def test_a09_carrossel_na_ordem_definida(self):
        """A-09 (BAN-03): ordens 2, 1 e 3 aparecem como 1, 2, 3."""
        dois = self.criar_banner(ordem=2, para_is=True)
        um = self.criar_banner(ordem=1, para_is=True)
        tres = self.criar_banner(ordem=3, para_is=True)
        html = self.inicio(self.is_).content.decode()
        posicoes = [html.index(self.imagem(b)) for b in (um, dois, tres)]
        self.assertEqual(posicoes, sorted(posicoes))

    def test_a10_desativado_some_do_inicio(self):
        """A-10 (BAN-04), a parte do carrossel: o desativado não aparece no Início."""
        from django.utils import timezone
        banner = self.criar_banner(para_empreendedores=True, desativado_em=timezone.now())
        self.assertNotContains(self.inicio(self.empreendedor), self.imagem(banner))

    def test_a11_sem_banner_para_o_papel_nao_ha_carrossel(self):
        """A-11 (3.5.2): sem banner para o papel, o Início não desenha a área dos banners."""
        self.criar_banner(para_is=True)
        for usuario in (self.empreendedor, self.professor):
            with self.subTest(papel=usuario.papel):
                resposta = self.inicio(usuario)
                self.assertEqual(resposta.status_code, 200)
                self.assertNotContains(resposta, 'titulo-banners')

    def test_a12_admin_nao_ve_banners(self):
        """A-12 (RN-16): o admin não vê banners nem pelo endereço da imagem."""
        banner = self.criar_banner(para_empreendedores=True, para_professores=True, para_is=True)
        self.client.force_login(self.admin)
        self.assertRedirects(self.client.get(reverse('home')),
                             reverse('admin:usuarios_usuario_changelist'), fetch_redirect_response=False)
        self.assertEqual(self.client.get(self.imagem(banner)).status_code, 403)

    def test_sem_javascript_banners_em_lista(self):
        """3.6.6, plan 6: sem JavaScript, uma lista com imagem, alt, título e link em nova aba."""
        com_link = self.criar_banner(titulo='Edital', texto_alternativo='Cartaz do edital',
                                     link='https://www.ufsm.br/', para_empreendedores=True)
        self.criar_banner(titulo='Feira', ordem=2, para_empreendedores=True)
        resposta = self.inicio(self.empreendedor)
        self.assertContains(resposta, '<ul class="space-y-4" data-slides>')
        self.assertContains(resposta, 'alt="Cartaz do edital"')
        self.assertContains(resposta, 'href="https://www.ufsm.br/" target="_blank" rel="noopener noreferrer"')
        self.assertContains(resposta, '(abre em nova aba)')
        self.assertContains(resposta, 'Feira')
        self.assertContains(resposta, self.imagem(com_link))

    def test_j11_is_publica_banner_e_empreendedor_ve(self):
        """J-11: a IS cadastra pela tela e o empreendedor vê no Início e abre a imagem."""
        self.client.force_login(self.is_)
        self.client.post(reverse('banners:criar'),
                         dados_validos(imagem=arquivo('feira.png', png(2000))))
        banner = Banner.objects.get()
        self.assertContains(self.inicio(self.empreendedor), self.imagem(banner))
        self.assertEqual(self.client.get(self.imagem(banner)).status_code, 200)


class CarrosselTests(Base):
    """F10 T4: carrossel acessível (BAN-05, 3.5.3, 3.6; plan, seção 6)."""

    def inicio(self):
        self.client.force_login(self.empreendedor)
        return self.client.get(reverse('home'))

    def test_a13_marcacao_acessivel_do_carrossel(self):
        """A-13 (BAN-05): anterior, próximo e pausa são botões com nome, a posição é anunciada
        e cada imagem tem o alt cadastrado."""
        self.criar_banner(texto_alternativo='Cartaz da feira', para_empreendedores=True)
        self.criar_banner(texto_alternativo='Cartaz do edital', ordem=2, para_empreendedores=True)
        resposta = self.inicio()
        for trecho in (
            '<button type="button" class="botao-secundario cursor-pointer" data-anterior>',
            '<button type="button" class="botao-secundario cursor-pointer" data-proximo>',
            'aria-label="Pausar a troca dos banners"',
            'aria-live="polite"',
            'aria-label="1 de 2"', 'aria-label="2 de 2"',
            'alt="Cartaz da feira"', 'alt="Cartaz do edital"',
        ):
            with self.subTest(trecho=trecho):
                self.assertContains(resposta, trecho)
        # Os controles nascem escondidos: sem JavaScript, fica a lista (3.6.6).
        self.assertContains(resposta, 'data-controles hidden')

    def test_a14_troca_para_ao_interagir_e_respeita_movimento_reduzido(self):
        """A-14 (BAN-05, 3.6.3, 3.6.5, decisão 7.4): o script para no foco e no mouse, troca a
        cada 6 s e não troca sozinho com movimento reduzido."""
        self.criar_banner(para_empreendedores=True)
        self.criar_banner(ordem=2, para_empreendedores=True)
        html = self.inicio().content.decode()
        for trecho in ("'focusin'", "'mouseenter'", '6000', 'prefers-reduced-motion: reduce'):
            with self.subTest(trecho=trecho):
                self.assertIn(trecho, html)

    def test_a14_um_banner_so_sem_controles_nem_script(self):
        """3.5.3, A-14: com um banner só, ele aparece sem controles e sem troca."""
        self.criar_banner(texto_alternativo='Cartaz único', para_empreendedores=True)
        resposta = self.inicio()
        self.assertContains(resposta, 'alt="Cartaz único"')
        self.assertNotContains(resposta, 'data-controles')
        self.assertNotContains(resposta, 'setInterval')
