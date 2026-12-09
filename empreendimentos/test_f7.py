"""Testes da F7 · Prontuário (specs/F7-prontuario/). Cada teste cita o critério que cobre."""

from django.contrib import admin
from django.core.exceptions import PermissionDenied
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from sgis.excecoes import RegraViolada
from trilhas.models import Inscricao, Trilha
from usuarios.models import Usuario

from . import regras
from .forms import NotaForm
from .models import Empreendimento, NotaProntuario


def criar_conta(email, papel=Usuario.Papel.EMPREENDEDOR):
    return Usuario.objects.create_user(email, email.split('@')[0], 'senha-forte-123', papel=papel)


class ProntuarioBaseTests(TestCase):
    """Cenário: IS, o professor X (atende A), o professor Z (não atende), a conta de A e o admin."""

    def setUp(self):
        self.is_user = criar_conta('is@ufsm.br', Usuario.Papel.IS)
        self.prof_x = criar_conta('x@ufsm.br', Usuario.Papel.PROFESSOR)
        self.prof_z = criar_conta('z@ufsm.br', Usuario.Papel.PROFESSOR)
        self.admin_user = criar_conta('admin@ufsm.br', Usuario.Papel.ADMIN)
        self.conta_a = criar_conta('conta@atelie.com')
        self.a = Empreendimento.objects.create(
            nome='Ateliê', tipo=Empreendimento.Tipo.COLETIVO, representante=self.conta_a,
        )
        self.trilha_x = Trilha.objects.create(
            titulo='Precificação', usuario_criador=self.prof_x, status=Trilha.Status.PUBLICADA,
        )
        self.inscricao = Inscricao.objects.create(empreendimento=self.a, trilha=self.trilha_x)

    def notas(self):
        return NotaProntuario.objects.filter(empreendimento=self.a)


class QuemEscreveTests(ProntuarioBaseTests):
    def test_is_e_professor_que_atende_escrevem(self):
        """PRN-02 (3.3.1 e 3.3.2): a IS e o professor que atende gravam a nota."""
        for usuario in (self.is_user, self.prof_x):
            with self.subTest(usuario=usuario.email):
                nota = regras.escrever_nota(self.a, usuario, '<p>Conversamos sobre preços.</p>')
                self.assertEqual(nota.autor, usuario)
        self.assertEqual(self.notas().count(), 2)

    def test_a03_professor_que_nao_atende_nao_escreve_nem_forjando(self):
        """A-03 (PRN-02): o professor Z, que não atende A, recebe 403, e nada é gravado."""
        self.assertFalse(regras.pode_escrever_prontuario(self.prof_z, self.a))
        with self.assertRaises(PermissionDenied):
            regras.escrever_nota(self.a, self.prof_z, '<p>Forjada</p>')
        self.assertFalse(self.notas().exists())

    def test_a04_conta_do_empreendimento_e_admin_nao_escrevem(self):
        """A-04 (PRN-02, 3.3.3): a conta de A e o admin recebem 403."""
        for usuario in (self.conta_a, self.admin_user):
            with self.subTest(usuario=usuario.email):
                self.assertFalse(regras.pode_escrever_prontuario(usuario, self.a))
                with self.assertRaises(PermissionDenied):
                    regras.escrever_nota(self.a, usuario, '<p>Não pode</p>')
        self.assertFalse(self.notas().exists())

    def test_a05_professor_de_inscricao_encerrada_continua_lendo_e_escrevendo(self):
        """A-05 (RN-03): com a inscrição concluída ou cancelada, X continua lendo e escrevendo."""
        for status in (Inscricao.Status.CONCLUIDA, Inscricao.Status.CANCELADA):
            with self.subTest(status=status):
                Inscricao.objects.filter(pk=self.inscricao.pk).update(status=status)
                self.assertTrue(regras.pode_ler_prontuario(self.prof_x, self.a))
                regras.escrever_nota(self.a, self.prof_x, f'<p>Depois de {status}.</p>')
        self.assertEqual(self.notas().count(), 2)


class QuemLeTests(ProntuarioBaseTests):
    def test_quem_le_o_prontuario(self):
        """PRN-03 (3.4): IS, professor que atende e a própria conta leem; Z e o admin, não."""
        for usuario, pode in (
            (self.is_user, True), (self.prof_x, True), (self.conta_a, True),
            (self.prof_z, False), (self.admin_user, False),
        ):
            with self.subTest(usuario=usuario.email):
                self.assertEqual(regras.pode_ler_prontuario(usuario, self.a), pode)


class NotaTests(ProntuarioBaseTests):
    def test_a08_autor_e_data_forjados_sao_ignorados(self):
        """A-08 (3.1.2, Art. 3.4): o form só tem o texto; autor e data vêm do servidor."""
        form = NotaForm({
            'texto': '<p>Visita ao ateliê.</p>',
            'autor': self.prof_z.pk,
            'criada_em': '2020-01-01T00:00',
            'empreendimento': 999,
        })
        self.assertTrue(form.is_valid())
        self.assertEqual(set(form.cleaned_data), {'texto'})

        antes = timezone.now()
        nota = regras.escrever_nota(self.a, self.prof_x, form.cleaned_data['texto'])
        self.assertEqual(nota.autor, self.prof_x)
        self.assertEqual(nota.empreendimento, self.a)
        self.assertGreaterEqual(nota.criada_em, antes)

    def test_a09_texto_formatado_e_limpo_antes_de_gravar(self):
        """A-09 (TXT-01, RN-19): negrito e link ficam; `<script>` e `onclick` somem."""
        nota = regras.escrever_nota(
            self.a, self.prof_x,
            '<p onclick="x()"><strong>Atenção</strong> ao <a href="https://www.ufsm.br/">edital</a>.</p>'
            '<script>alert(1)</script>',
        )
        self.assertIn('<strong>Atenção</strong>', nota.texto)
        self.assertIn('href="https://www.ufsm.br/"', nota.texto)
        self.assertNotIn('script', nota.texto)
        self.assertNotIn('onclick', nota.texto)

    def test_a10_nota_vazia_e_recusada(self):
        """A-10 (3.1.4): vazia, só espaços ou só marcações vazias: o form e a regra recusam."""
        for vazio in ('', '   ', '<p> </p>', '<div><br></div>', '<p>&nbsp;</p>'):
            with self.subTest(texto=vazio):
                form = NotaForm({'texto': vazio})
                self.assertFalse(form.is_valid())
                self.assertTrue(form.has_error('texto', 'vazio'))
                with self.assertRaises(RegraViolada):
                    regras.escrever_nota(self.a, self.prof_x, vazio)
        self.assertFalse(self.notas().exists())

    def test_a11_empreendimento_desativado_nao_recebe_nota_e_notas_continuam_visiveis(self):
        """A-11 (3.5.4, decisão 7.2): desativado, ninguém escreve; quem lia continua lendo."""
        regras.escrever_nota(self.a, self.prof_x, '<p>Antes da desativação.</p>')
        regras.desativar(self.a, self.is_user)
        self.a.refresh_from_db()
        for usuario in (self.is_user, self.prof_x):
            with self.subTest(usuario=usuario.email):
                with self.assertRaises(RegraViolada):
                    regras.escrever_nota(self.a, usuario, '<p>Depois.</p>')
        self.assertEqual(self.notas().count(), 1)
        for usuario in (self.is_user, self.prof_x, self.conta_a):
            with self.subTest(le=usuario.email):
                self.assertTrue(regras.pode_ler_prontuario(usuario, self.a))

    def test_a12_nota_longa_e_gravada_inteira(self):
        """A-12 (3.1.5, decisão 7.4): uma nota de 20.000 caracteres é gravada inteira."""
        corpo = 'a' * 20000
        form = NotaForm({'texto': f'<p>{corpo}</p>'})
        self.assertTrue(form.is_valid())
        nota = regras.escrever_nota(self.a, self.prof_x, form.cleaned_data['texto'])
        nota.refresh_from_db()
        self.assertEqual(nota.texto, f'<p>{corpo}</p>')

    def test_notas_da_mais_recente_para_a_mais_antiga_e_fora_do_admin(self):
        """PRN-01 e RN-16: a ordem padrão é da mais recente; o model não está no /admin/."""
        primeira = regras.escrever_nota(self.a, self.prof_x, '<p>Primeira</p>')
        segunda = regras.escrever_nota(self.a, self.is_user, '<p>Segunda</p>')
        NotaProntuario.objects.filter(pk=primeira.pk).update(
            criada_em=timezone.now() - timezone.timedelta(days=1),
        )
        self.assertEqual(list(self.notas()), [segunda, primeira])
        self.assertNotIn(NotaProntuario, admin.site._registry)


class ProntuarioTelaTests(ProntuarioBaseTests):
    """F7 T2: o prontuário no perfil e a rota de nova nota."""

    def setUp(self):
        super().setUp()
        self.perfil = reverse('empreendimentos:perfil', args=[self.a.pk])
        self.criar = reverse('empreendimentos:nota_criar', args=[self.a.pk])

    def postar(self, usuario, texto, **extra):
        self.client.force_login(usuario)
        return self.client.post(self.criar, {'texto': texto, **extra})

    def test_a01_professor_que_atende_escreve_e_nota_aparece_no_topo(self):
        """A-01 (PRN-01, PRN-02): X registra a nota; ela aparece no topo, com autor, papel e data."""
        regras.escrever_nota(self.a, self.is_user, '<p>Nota antiga</p>')
        NotaProntuario.objects.update(criada_em=timezone.now() - timezone.timedelta(days=2))
        resposta = self.postar(self.prof_x, '<p>Nota nova</p>')
        self.assertRedirects(resposta, self.perfil + '#prontuario', fetch_redirect_response=False)
        pagina = self.client.get(self.perfil)
        notas = list(pagina.context['notas'])
        self.assertEqual(notas[0].texto, '<p>Nota nova</p>')
        self.assertEqual(notas[0].autor, self.prof_x)
        self.assertContains(pagina, self.prof_x.nome)
        self.assertContains(pagina, 'Professor')

    def test_a02_is_conta_e_professores_que_atendem_leem_e_outro_professor_recebe_403(self):
        """A-02 (PRN-03): IS, X e a conta de A veem as notas; Z e o admin recebem 403."""
        regras.escrever_nota(self.a, self.prof_x, '<p>Visita feita</p>')
        for usuario in (self.is_user, self.prof_x, self.conta_a):
            with self.subTest(usuario=usuario.email):
                self.client.force_login(usuario)
                self.assertContains(self.client.get(self.perfil), 'Visita feita')
        for usuario in (self.prof_z, self.admin_user):
            with self.subTest(negado=usuario.email):
                self.client.force_login(usuario)
                self.assertEqual(self.client.get(self.perfil).status_code, 403)

    def test_a03_professor_que_nao_atende_nao_escreve_nem_forjando(self):
        """A-03 (PRN-02), pela rota: o POST forjado de Z recebe 403 e nada é gravado."""
        self.assertEqual(self.postar(self.prof_z, '<p>Forjada</p>').status_code, 403)
        self.assertFalse(self.notas().exists())

    def test_a04_conta_do_empreendimento_e_admin_nao_escrevem(self):
        """A-04 (PRN-02), pela rota: a conta de A e o admin recebem 403; a conta não vê a caixa."""
        for usuario in (self.conta_a, self.admin_user):
            with self.subTest(usuario=usuario.email):
                self.assertEqual(self.postar(usuario, '<p>Não pode</p>').status_code, 403)
        self.assertFalse(self.notas().exists())
        self.client.force_login(self.conta_a)
        self.assertNotContains(self.client.get(self.perfil), 'Registrar nota')

    def test_a06_nao_ha_rota_para_editar_ou_apagar_nota(self):
        """A-06 (PRN-04, RN-11): não há rota de editar nem de apagar; GET na rota de criar não muda nada."""
        nota = regras.escrever_nota(self.a, self.prof_x, '<p>Original</p>')
        self.client.force_login(self.is_user)
        for sufixo in (f'notas/{nota.pk}/', f'notas/{nota.pk}/editar/', f'notas/{nota.pk}/apagar/',
                       f'notas/{nota.pk}/remover/'):
            with self.subTest(rota=sufixo):
                resposta = self.client.post(f'/empreendimentos/{self.a.pk}/{sufixo}', {'texto': 'x'})
                self.assertEqual(resposta.status_code, 404)
        self.assertEqual(self.client.get(self.criar).status_code, 405)
        nota.refresh_from_db()
        self.assertEqual(nota.texto, '<p>Original</p>')
        self.assertEqual(self.notas().count(), 1)
        self.assertFalse(any(f.name.startswith('atualizada') or f.name.startswith('editada')
                             for f in NotaProntuario._meta.get_fields()))

    def test_a07_notas_da_mais_recente_para_a_mais_antiga(self):
        """A-07 (PRN-01): a tela lista da mais recente para a mais antiga, 20 por página em ?notas=."""
        agora = timezone.now()
        for dia in range(22):
            nota = regras.escrever_nota(self.a, self.prof_x, f'<p>Nota {dia}</p>')
            NotaProntuario.objects.filter(pk=nota.pk).update(criada_em=agora - timezone.timedelta(days=dia))
        self.client.force_login(self.conta_a)
        primeira = list(self.client.get(self.perfil).context['notas'])
        self.assertEqual(len(primeira), 20)
        self.assertEqual(primeira[0].texto, '<p>Nota 0</p>')
        self.assertEqual(primeira[-1].texto, '<p>Nota 19</p>')
        segunda = list(self.client.get(self.perfil, {'notas': 2}).context['notas'])
        self.assertEqual([n.texto for n in segunda], ['<p>Nota 20</p>', '<p>Nota 21</p>'])

    def test_a09_nota_formatada_e_limpa(self):
        """A-09 (TXT-01, RN-19), pela rota: a formatação fica; `<script>` some na gravação e na tela."""
        self.postar(self.prof_x, '<p><strong>Forte</strong></p><script>alert(1)</script>')
        nota = self.notas().get()
        self.assertIn('<strong>Forte</strong>', nota.texto)
        self.assertNotIn('script', nota.texto)
        self.assertContains(self.client.get(self.perfil), '<strong>Forte</strong>', html=False)

    def test_a10_nota_vazia_pela_rota_mostra_o_erro_no_campo(self):
        """A-10 (3.1.4), pela rota: nada é gravado e o perfil volta com o erro no campo."""
        resposta = self.postar(self.prof_x, '<p> </p>')
        self.assertEqual(resposta.status_code, 400)
        self.assertTrue(resposta.context['nota_form'].has_error('texto', 'vazio'))
        self.assertFalse(self.notas().exists())

    def test_a11_desativado_esconde_a_caixa_e_recusa_pela_rota(self):
        """A-11 (decisão 7.2), pela tela: sem caixa, com aviso de só leitura; o POST não grava."""
        regras.escrever_nota(self.a, self.prof_x, '<p>Antes</p>')
        regras.desativar(self.a, self.is_user)
        resposta = self.postar(self.prof_x, '<p>Depois</p>')
        self.assertEqual(resposta.status_code, 302)
        self.assertEqual(self.notas().count(), 1)
        pagina = self.client.get(self.perfil)
        self.assertNotContains(pagina, 'Registrar nota')
        self.assertContains(pagina, 'só para leitura')
        self.assertContains(pagina, 'Antes')

    def test_aviso_de_que_a_conta_le_o_prontuario(self):
        """Decisão 7.1: quem escreve vê o aviso de que a conta do empreendimento lê o prontuário."""
        self.client.force_login(self.prof_x)
        self.assertContains(self.client.get(self.perfil), 'A conta do empreendimento também lê o prontuário.')

    def test_j7_prontuario_professor_escreve_e_empreendimento_le(self):
        """J-7: o professor registra o que trabalhou; a conta do empreendimento lê, sem poder escrever."""
        self.postar(self.prof_x, '<p>Trabalhamos a planilha de custos.</p>')
        self.client.force_login(self.conta_a)
        pagina = self.client.get(self.perfil)
        self.assertContains(pagina, 'Trabalhamos a planilha de custos.')
        self.assertNotContains(pagina, 'Registrar nota')
