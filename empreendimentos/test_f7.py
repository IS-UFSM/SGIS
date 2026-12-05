"""Testes da F7 · Prontuário (specs/F7-prontuario/). Cada teste cita o critério que cobre."""

from django.contrib import admin
from django.core.exceptions import PermissionDenied
from django.test import TestCase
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
