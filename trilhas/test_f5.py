"""Testes da F5 · Execução e validação (specs/F5-execucao/). Cada teste cita o critério que cobre."""

from datetime import date, datetime, timedelta
from unittest import mock

from django.contrib import admin
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone

from empreendimentos.models import Empreendimento
from sgis.excecoes import RegraViolada
from usuarios.models import Usuario

from . import regras, regras_execucao, urls
from .models import AtividadeTrilha, Execucao, HistoricoExecucao, Inscricao, Trilha
from .regras_execucao import calcular_prazo


def criar_usuario(email, papel):
    return Usuario.objects.create_user(email, email.split('@')[0], 'senha-forte-123', papel=papel)


def no_dia(dia):
    """Meio-dia do dia `dia` de dezembro de 2026, no fuso do projeto."""
    return timezone.make_aware(datetime(2026, 12, dia, 12, 0))


class ExecucoesBaseTests(TestCase):
    """Cenário: IS, o professor X com uma trilha publicada e os empreendimentos A, B e C."""

    def setUp(self):
        self.is_user = criar_usuario('is@ufsm.br', Usuario.Papel.IS)
        self.prof_x = criar_usuario('x@ufsm.br', Usuario.Papel.PROFESSOR)
        self.a = self.empreendimento('A')
        self.b = self.empreendimento('B')
        self.c = self.empreendimento('C')
        self.trilha = Trilha.objects.create(titulo='Precificação', usuario_criador=self.prof_x)

    def empreendimento(self, nome):
        conta = criar_usuario(f'{nome.lower()}@emp.com', Usuario.Papel.EMPREENDEDOR)
        return Empreendimento.objects.create(nome=nome, tipo='Artesanato', representante=conta)

    def atividade(self, titulo, trilha=None, **extra):
        trilha = trilha or self.trilha
        dono = self.is_user if trilha.e_de_etapa else trilha.usuario_criador
        return regras.acrescentar_atividade(trilha, dono, {'titulo': titulo, **extra})

    def publicar(self, trilha=None):
        trilha = trilha or self.trilha
        dono = self.is_user if trilha.e_de_etapa else trilha.usuario_criador
        regras.publicar(trilha, dono)
        trilha.refresh_from_db()
        return trilha

    def inscrever(self, empreendimento, trilha=None):
        return regras.inscrever(empreendimento, trilha or self.trilha, self.is_user)


class CriacaoDasExecucoesTests(ExecucoesBaseTests):
    def test_a01_inscricao_cria_execucoes_das_atividades_ativas(self):
        """A-01 (EXE-01, J-4): uma execução Pendente por atividade ativa; a arquivada fica de fora."""
        primeira, segunda, terceira, arquivada = (
            self.atividade(titulo) for titulo in ('Um', 'Dois', 'Três', 'Velha')
        )
        self.publicar()
        regras.arquivar_atividade(arquivada, self.prof_x)

        inscricao = self.inscrever(self.a)
        execucoes = inscricao.execucoes.all()
        self.assertEqual([e.atividade for e in execucoes], [primeira, segunda, terceira])
        self.assertTrue(all(e.status == Execucao.Status.PENDENTE for e in execucoes))

    def test_a02_atividade_nova_cria_execucoes_so_para_ativas_e_pausadas(self):
        """A-02 (EXE-01): A ativa e B pausada ganham a execução; C cancelada, não."""
        self.atividade('Primeira')
        self.publicar()
        ativa, pausada, cancelada = (self.inscrever(e) for e in (self.a, self.b, self.c))
        regras.alterar_status(pausada, self.is_user, 'pausar')
        regras.alterar_status(cancelada, self.is_user, 'cancelar')

        nova = self.atividade('Acrescentada')
        self.assertEqual(
            set(nova.execucoes.values_list('inscricao', flat=True)), {ativa.pk, pausada.pk},
        )
        self.assertEqual(nova.execucoes.get(inscricao=ativa).status, Execucao.Status.PENDENTE)

    def test_atividade_em_rascunho_nao_cria_execucoes(self):
        """EXE-01 (3.1.2): só a atividade acrescentada a trilha publicada gera execuções."""
        atividade = self.atividade('Rascunho')
        self.assertFalse(atividade.execucoes.exists())

    def test_a03_atividade_oculta_nasce_oculta_e_nao_aparece(self):
        """A-03 (EXE-01, EXE-12, J-9): só as visíveis nascem liberadas; as outras, ocultas e sem prazo.

        A tela do empreendedor é da T2; aqui, só a criação.
        """
        for titulo, visivel in (('Um', True), ('Dois', True), ('Três', False), ('Quatro', False)):
            self.atividade(titulo, visivel_desde_inscricao=visivel, dias_apos_inscricao=10)
        self.publicar()

        inscricao = self.inscrever(self.a)
        execucoes = list(inscricao.execucoes.all())
        self.assertEqual(len(execucoes), 4)
        self.assertEqual([e.liberada for e in execucoes], [True, True, False, False])
        for oculta in execucoes[2:]:
            self.assertIsNone(oculta.liberada_em)
            self.assertIsNone(oculta.prazo)
        self.assertFalse(HistoricoExecucao.objects.exists())  # nascer não grava histórico (plano 2.2)

        # A tela (T2): a conta do empreendimento vê só as liberadas, nem o título das ocultas.
        self.client.force_login(self.a.representante)
        pagina = self.client.get(reverse('trilhas:detalhe', args=[self.trilha.pk]))
        self.assertContains(pagina, 'Um')
        self.assertContains(pagina, 'Dois')
        self.assertNotContains(pagina, 'Três')
        self.assertNotContains(pagina, 'Quatro')
        # Quem é dono vê todas as atividades.
        self.client.force_login(self.prof_x)
        self.assertContains(self.client.get(reverse('trilhas:detalhe', args=[self.trilha.pk])), 'Quatro')

    def test_execucao_unica_por_inscricao_e_atividade(self):
        """3.1.1: o banco recusa uma segunda execução do mesmo par."""
        atividade = self.atividade('Um')
        self.publicar()
        inscricao = self.inscrever(self.a)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Execucao.objects.create(inscricao=inscricao, atividade=atividade)

    def test_execucoes_nao_estao_no_admin(self):
        """RN-16 (plano, 2.2): execuções e histórico não aparecem no /admin/."""
        self.assertNotIn(Execucao, admin.site._registry)
        self.assertNotIn(HistoricoExecucao, admin.site._registry)


class CenarioDeExecucao(ExecucoesBaseTests):
    """Atividades com e sem validação e uma oculta, na trilha do professor X; A e B inscritos."""

    def setUp(self):
        super().setUp()
        self.com_validacao = self.atividade('Com validação')
        self.sem_validacao = self.atividade('Sem validação', exige_validacao=False)
        self.oculta = self.atividade('Escondida', visivel_desde_inscricao=False)
        self.publicar()
        self.inscricao = self.inscrever(self.a)
        self.inscricao_b = self.inscrever(self.b)
        self.conta_a = self.a.representante

    def execucao(self, atividade, inscricao=None):
        return (inscricao or self.inscricao).execucoes.get(atividade=atividade)

    def url(self, execucao, acao=None):
        if acao:
            return reverse('trilhas:execucao_acao', args=[execucao.pk, acao])
        return reverse('trilhas:execucao', args=[execucao.pk])

    def marcar(self, execucao, usuario=None):
        self.client.force_login(usuario or self.conta_a)
        return self.client.post(self.url(execucao, 'marcar'))

    def acao(self, execucao, acao, usuario, **dados):
        self.client.force_login(usuario)
        return self.client.post(self.url(execucao, acao), dados)


class MarcarTests(CenarioDeExecucao):
    """T2: a conta do empreendimento marca como concluída (EXE-03, EXE-04, EXE-08, RN-05)."""

    def test_a04_marcar_com_validacao_fica_aguardando_e_progresso_nao_muda(self):
        """A-04 (EXE-04, J-5, RN-06): pede confirmação; fica Aguardando validação; o progresso não muda."""
        execucao = self.execucao(self.com_validacao)
        self.client.force_login(self.conta_a)
        confirmacao = self.client.get(self.url(execucao, 'marcar'))
        self.assertContains(confirmacao, 'Marcar como concluída')
        execucao.refresh_from_db()
        self.assertEqual(execucao.status, Execucao.Status.PENDENTE)  # o GET não muda nada

        resposta = self.marcar(execucao)
        self.assertRedirects(resposta, reverse('trilhas:detalhe', args=[self.trilha.pk]))
        execucao.refresh_from_db()
        self.assertEqual(execucao.status, Execucao.Status.AGUARDANDO)
        linha = execucao.historico.get()
        self.assertEqual((linha.acao, linha.autor), (HistoricoExecucao.Acao.MARCADA, self.conta_a))
        self.assertEqual(regras_execucao.progresso(self.inscricao), (0, 2))

    def test_a05_marcar_sem_validacao_conclui_e_progresso_sobe(self):
        """A-05 (EXE-04, 3.3, EXE-09): sem validação, a marcação conclui e o progresso sobe."""
        execucao = self.execucao(self.sem_validacao)
        self.assertEqual(regras_execucao.progresso(self.inscricao), (0, 2))
        self.marcar(execucao)
        self.assertEqual(regras_execucao.progresso(self.inscricao), (1, 2))
        execucao.refresh_from_db()
        self.assertEqual(execucao.status, Execucao.Status.CONCLUIDA)
        self.assertEqual(execucao.historico.get().acao, HistoricoExecucao.Acao.MARCADA)

    def test_a09_desfazer_volta_a_pendente_e_concluida_nao_desfaz(self):
        """A-09 (EXE-05, S): Aguardando validação volta a Pendente, com confirmação e histórico;
        Concluída não tem como desfazer; outra conta recebe 403."""
        execucao = self.execucao(self.com_validacao)
        self.marcar(execucao)
        self.client.force_login(self.conta_a)
        self.assertContains(self.client.get(self.url(execucao)), self.url(execucao, 'desfazer'))
        confirmacao = self.client.get(self.url(execucao, 'desfazer'))
        self.assertContains(confirmacao, 'Desfazer a marcação')
        execucao.refresh_from_db()
        self.assertEqual(execucao.status, Execucao.Status.AGUARDANDO)  # o GET não muda nada

        self.assertEqual(self.acao(execucao, 'desfazer', self.b.representante).status_code, 403)
        resposta = self.acao(execucao, 'desfazer', self.conta_a)
        self.assertRedirects(resposta, reverse('trilhas:detalhe', args=[self.trilha.pk]))
        execucao.refresh_from_db()
        self.assertEqual(execucao.status, Execucao.Status.PENDENTE)
        self.assertEqual(execucao.historico.last().acao, HistoricoExecucao.Acao.DESFEITA)
        self.assertFalse(regras_execucao.fila_validacao(self.prof_x).filter(pk=execucao.pk).exists())

        concluida = self.execucao(self.sem_validacao)
        self.marcar(concluida)
        resposta = self.acao(concluida, 'desfazer', self.conta_a)
        self.assertRedirects(resposta, self.url(concluida))
        concluida.refresh_from_db()
        self.assertEqual(concluida.status, Execucao.Status.CONCLUIDA)
        self.client.force_login(self.conta_a)
        self.assertNotContains(self.client.get(self.url(concluida)), self.url(concluida, 'desfazer'))

    def test_a06_inscricao_pausada_sem_botao_e_marcacao_forjada_recusada(self):
        """A-06 (EXE-04, INS-08): pausada, o empreendedor vê as atividades e não marca."""
        execucao = self.execucao(self.com_validacao)
        regras.alterar_status(self.inscricao, self.is_user, 'pausar')
        self.client.force_login(self.conta_a)
        pagina = self.client.get(reverse('trilhas:detalhe', args=[self.trilha.pk]))
        self.assertContains(pagina, 'Com validação')
        self.assertContains(pagina, 'está pausada')
        self.assertNotContains(pagina, self.url(execucao, 'marcar'))

        resposta = self.marcar(execucao)
        self.assertRedirects(resposta, self.url(execucao))
        execucao.refresh_from_db()
        self.assertEqual(execucao.status, Execucao.Status.PENDENTE)
        self.assertFalse(execucao.historico.exists())

    def test_a07_execucao_oculta_por_endereco_direto_da_404_sem_titulo(self):
        """A-07 (EXE-12, J-9): para o empreendimento, a execução oculta não existe."""
        execucao = self.execucao(self.oculta)
        self.client.force_login(self.conta_a)
        for metodo, url in (
            ('get', self.url(execucao)),
            ('get', self.url(execucao, 'marcar')),
            ('post', self.url(execucao, 'marcar')),
        ):
            with self.subTest(metodo=metodo, url=url):
                resposta = getattr(self.client, metodo)(url)
                self.assertEqual(resposta.status_code, 404)
                self.assertNotContains(resposta, 'Escondida', status_code=404)
        execucao.refresh_from_db()
        self.assertEqual(execucao.status, Execucao.Status.PENDENTE)

    def test_a08_so_a_conta_do_empreendimento_marca(self):
        """A-08 (RN-05): a IS, o professor dono e a conta de B recebem 403; nada muda."""
        execucao = self.execucao(self.com_validacao)
        admin_user = criar_usuario('admin@ufsm.br', Usuario.Papel.ADMIN)
        for usuario in (self.is_user, self.prof_x, self.b.representante, admin_user):
            with self.subTest(usuario=usuario.email):
                self.assertEqual(self.marcar(execucao, usuario).status_code, 403)
                self.assertEqual(self.client.get(self.url(execucao, 'marcar')).status_code, 403)
        execucao.refresh_from_db()
        self.assertEqual(execucao.status, Execucao.Status.PENDENTE)
        self.assertFalse(execucao.historico.exists())

        # Ver a execução: a conta de B e o admin não veem; a IS e o dono, sim (spec 3.9).
        for usuario, esperado in (
            (self.b.representante, 403), (admin_user, 403), (self.is_user, 200), (self.prof_x, 200),
        ):
            with self.subTest(ver=usuario.email):
                self.client.force_login(usuario)
                self.assertEqual(self.client.get(self.url(execucao)).status_code, esperado)

    def test_marcar_duas_vezes_grava_uma_linha(self):
        """Plano 4.2: o segundo envio é recusado pelo status; o histórico tem uma linha só."""
        execucao = self.execucao(self.com_validacao)
        self.marcar(execucao)
        self.marcar(execucao)
        execucao.refresh_from_db()
        self.assertEqual(execucao.status, Execucao.Status.AGUARDANDO)
        self.assertEqual(execucao.historico.count(), 1)

    def test_a27_execucao_de_atividade_arquivada_nao_muda(self):
        """A-27 (3.1.6, decisão 7.8): marcar a execução de atividade arquivada é recusado.

        Validar, devolver, reabrir, desfazer e liberar têm os próprios testes de A-27.
        """
        execucao = self.execucao(self.com_validacao)
        regras.arquivar_atividade(self.com_validacao, self.prof_x)
        self.marcar(execucao)
        execucao.refresh_from_db()
        self.assertEqual(execucao.status, Execucao.Status.PENDENTE)
        self.assertFalse(execucao.historico.exists())
        # Sai também da lista do empreendedor (3.1.6).
        pagina = self.client.get(reverse('trilhas:detalhe', args=[self.trilha.pk]))
        self.assertNotContains(pagina, 'Com validação')

    def test_detalhe_mostra_botao_so_para_o_que_pode_marcar(self):
        """Spec 3.8.1: o botão aparece nas pendentes; não na que já aguarda validação."""
        pendente = self.execucao(self.sem_validacao)
        aguardando = self.execucao(self.com_validacao)
        self.marcar(aguardando)
        pagina = self.client.get(reverse('trilhas:detalhe', args=[self.trilha.pk]))
        self.assertContains(pagina, self.url(pendente, 'marcar'))
        self.assertNotContains(pagina, self.url(aguardando, 'marcar'))
        self.assertContains(pagina, 'Aguardando validação')


class ValidarDevolverTests(CenarioDeExecucao):
    """T3: o dono valida ou devolve, com comentário (EXE-06, EXE-08, RN-04, TXT-01)."""

    def aguardando(self, inscricao=None):
        execucao = self.execucao(self.com_validacao, inscricao)
        regras_execucao.executar(execucao, execucao.inscricao.empreendimento.representante, 'marcar')
        execucao.refresh_from_db()
        return execucao

    def test_a10_devolver_exige_comentario_e_ciclo_ate_concluir(self):
        """A-10 (EXE-06, J-5): sem comentário, recusa; com ele, Devolvida e A vê o comentário."""
        execucao = self.aguardando()
        for vazio in ('', '<p> </p>', '<div><br></div>'):
            with self.subTest(texto=vazio):
                resposta = self.acao(execucao, 'devolver', self.prof_x, texto=vazio)
                self.assertEqual(resposta.status_code, 200)
                self.assertTrue(resposta.context['form'].has_error('texto', 'vazio'))
        with self.assertRaises(RegraViolada):  # o POST forjado também é recusado pela regra
            regras_execucao.executar(execucao, self.prof_x, 'devolver', '<p>&nbsp;</p>')
        execucao.refresh_from_db()
        self.assertEqual(execucao.status, Execucao.Status.AGUARDANDO)

        resposta = self.acao(execucao, 'devolver', self.prof_x, texto='<p>Falta a planilha.</p>')
        self.assertRedirects(resposta, reverse('trilhas:fila_validacao'))
        execucao.refresh_from_db()
        self.assertEqual(execucao.status, Execucao.Status.DEVOLVIDA)
        self.client.force_login(self.conta_a)
        pagina = self.client.get(reverse('trilhas:detalhe', args=[self.trilha.pk]))
        self.assertContains(pagina, 'Falta a planilha.')
        self.assertContains(pagina, self.url(execucao, 'marcar'))  # devolvida pode ser marcada

        self.marcar(execucao)
        self.acao(execucao, 'validar', self.prof_x)
        execucao.refresh_from_db()
        self.assertEqual(execucao.status, Execucao.Status.CONCLUIDA)  # o progresso é da T5

    def test_a11_so_o_dono_valida_devolve_e_reabre(self):
        """A-11 (RN-04): outro professor, a IS na trilha de professor e a conta de A: 403
        para validar, devolver e reabrir."""
        execucao = self.aguardando()
        concluida = self.execucao(self.sem_validacao)
        regras_execucao.executar(concluida, self.conta_a, 'marcar')
        prof_y = criar_usuario('y@ufsm.br', Usuario.Papel.PROFESSOR)
        for usuario in (prof_y, self.is_user, self.conta_a):
            for alvo, acao in ((execucao, 'validar'), (execucao, 'devolver'), (concluida, 'reabrir')):
                with self.subTest(usuario=usuario.email, acao=acao):
                    self.assertEqual(
                        self.acao(alvo, acao, usuario, texto='<p>Ok</p>').status_code, 403,
                    )
                    self.assertEqual(self.client.get(self.url(alvo, acao)).status_code, 403)
        execucao.refresh_from_db()
        concluida.refresh_from_db()
        self.assertEqual(execucao.status, Execucao.Status.AGUARDANDO)
        self.assertEqual(execucao.historico.count(), 1)
        self.assertEqual(concluida.status, Execucao.Status.CONCLUIDA)

    def test_a12_reabrir_exige_motivo_e_volta_a_pendente(self):
        """A-12 (EXE-07, S): sem motivo, recusa; com motivo, Pendente, e A vê o motivo."""
        execucao = self.aguardando()
        self.acao(execucao, 'validar', self.prof_x)
        for vazio in ('', '<p> </p>'):
            with self.subTest(texto=vazio):
                resposta = self.acao(execucao, 'reabrir', self.prof_x, texto=vazio)
                self.assertEqual(resposta.status_code, 200)
                self.assertTrue(resposta.context['form'].has_error('texto'))
        with self.assertRaises(RegraViolada):
            regras_execucao.executar(execucao, self.prof_x, 'reabrir', '<p> </p>')
        execucao.refresh_from_db()
        self.assertEqual(execucao.status, Execucao.Status.CONCLUIDA)

        resposta = self.acao(execucao, 'reabrir', self.prof_x, texto='<p>Falta a <strong>planilha</strong>.</p>')
        self.assertRedirects(resposta, self.url(execucao))
        execucao.refresh_from_db()
        self.assertEqual(execucao.status, Execucao.Status.PENDENTE)
        linha = execucao.historico.last()
        self.assertEqual((linha.acao, linha.autor), (HistoricoExecucao.Acao.REABERTA, self.prof_x))
        self.client.force_login(self.conta_a)
        pagina = self.client.get(self.url(execucao))
        self.assertContains(pagina, '<strong>planilha</strong>', html=False)
        self.assertContains(pagina, self.url(execucao, 'marcar'))

    def test_a12b_valida_com_pausada_e_recusa_com_encerrada(self):
        """A-12b (3.3.3): valida com a inscrição pausada; concluída ou cancelada, recusa."""
        pausada = self.aguardando()
        regras.alterar_status(self.inscricao, self.is_user, 'pausar')
        self.acao(pausada, 'validar', self.prof_x)
        pausada.refresh_from_db()
        self.assertEqual(pausada.status, Execucao.Status.CONCLUIDA)

        for acao_inscricao in ('cancelar', 'concluir'):
            with self.subTest(inscricao=acao_inscricao):
                inscricao = self.inscrever(self.c) if acao_inscricao == 'concluir' else self.inscricao_b
                execucao = self.aguardando(inscricao)
                regras.alterar_status(inscricao, self.is_user, acao_inscricao)
                for acao in ('validar', 'devolver'):
                    resposta = self.acao(execucao, acao, self.prof_x, texto='<p>Ok</p>')
                    self.assertRedirects(resposta, self.url(execucao))
                execucao.refresh_from_db()
                self.assertEqual(execucao.status, Execucao.Status.AGUARDANDO)

    def test_a27_reabrir_e_desfazer_de_atividade_arquivada_sao_recusados(self):
        """A-27 (decisão 7.8) e A-12b (3.3.3): reabrir com atividade arquivada ou inscrição
        encerrada é recusado; desfazer com atividade arquivada também."""
        concluida = self.aguardando()
        self.acao(concluida, 'validar', self.prof_x)
        aguardando = self.execucao(self.com_validacao, self.inscricao_b)
        regras_execucao.executar(aguardando, self.b.representante, 'marcar')
        regras.arquivar_atividade(self.com_validacao, self.prof_x)
        with self.assertRaises(RegraViolada):
            regras_execucao.executar(concluida, self.prof_x, 'reabrir', '<p>Motivo</p>')
        with self.assertRaises(RegraViolada):
            regras_execucao.executar(aguardando, self.b.representante, 'desfazer')

        sem_validacao = self.execucao(self.sem_validacao)
        regras_execucao.executar(sem_validacao, self.conta_a, 'marcar')
        regras.alterar_status(self.inscricao, self.is_user, 'cancelar')
        with self.assertRaises(RegraViolada):
            regras_execucao.executar(sem_validacao, self.prof_x, 'reabrir', '<p>Motivo</p>')
        for execucao, status in ((concluida, Execucao.Status.CONCLUIDA),
                                 (aguardando, Execucao.Status.AGUARDANDO),
                                 (sem_validacao, Execucao.Status.CONCLUIDA)):
            execucao.refresh_from_db()
            self.assertEqual(execucao.status, status)

    def test_a13_comentario_formatado_e_limpo(self):
        """A-13 (TXT-01, RN-19): o negrito chega à conta de A; o `<script>` some antes de gravar."""
        execucao = self.aguardando()
        self.acao(execucao, 'devolver', self.prof_x,
                  texto='<p><strong>Refaça</strong> a conta.</p><script>alert(1)</script>')
        linha = execucao.historico.get(acao=HistoricoExecucao.Acao.DEVOLVIDA)
        self.assertIn('<strong>Refaça</strong>', linha.texto)
        self.assertNotIn('script', linha.texto)
        self.client.force_login(self.conta_a)
        pagina = self.client.get(self.url(execucao))
        self.assertContains(pagina, '<strong>Refaça</strong>')
        self.assertNotContains(pagina, 'alert(1)')

    def test_a14_historico_em_ordem_sem_rota_de_edicao(self):
        """A-14 (EXE-08, RN-11): as quatro ações em ordem, com autor e comentário; nenhuma
        rota edita ou apaga o histórico."""
        execucao = self.execucao(self.com_validacao)
        self.marcar(execucao)
        self.acao(execucao, 'devolver', self.prof_x, texto='<p>Falta o anexo.</p>')
        self.marcar(execucao)
        self.acao(execucao, 'validar', self.prof_x)

        linhas = list(execucao.historico.all())
        A = HistoricoExecucao.Acao
        self.assertEqual([l.acao for l in linhas], [A.MARCADA, A.DEVOLVIDA, A.MARCADA, A.VALIDADA])
        self.assertEqual(
            [l.autor for l in linhas], [self.conta_a, self.prof_x, self.conta_a, self.prof_x],
        )
        self.assertIn('Falta o anexo.', linhas[1].texto)
        pagina = self.client.get(self.url(execucao))
        self.assertContains(pagina, 'Falta o anexo.')
        self.assertContains(pagina, 'Validada')

        for padrao in urls.urlpatterns:
            with self.subTest(rota=str(padrao.pattern)):
                self.assertNotIn('historico', str(padrao.pattern))
                self.assertNotIn('historico', padrao.name or '')

    def test_a26_fila_do_dono_em_ordem_e_fila_da_is(self):
        """A-26 (EXE-11): X vê as duas da trilha dele, da mais antiga para a mais nova, e
        nenhuma de outro professor; a IS vê só as de etapa e as personalizadas dela."""
        with mock.patch('django.utils.timezone.now', return_value=no_dia(3)):
            mais_nova = self.aguardando()
        with mock.patch('django.utils.timezone.now', return_value=no_dia(2)):
            mais_antiga = self.aguardando(self.inscricao_b)

        prof_y = criar_usuario('y@ufsm.br', Usuario.Papel.PROFESSOR)
        trilha_y = Trilha.objects.create(titulo='Do Y', usuario_criador=prof_y)
        self.atividade('Do Y', trilha=trilha_y)
        self.publicar(trilha_y)
        da_y = self.inscrever(self.a, trilha_y).execucoes.get()
        regras_execucao.executar(da_y, self.conta_a, 'marcar')

        trilha_is = Trilha.objects.create(titulo='Da IS', usuario_criador=self.is_user)
        self.atividade('Da IS', trilha=trilha_is)
        self.publicar(trilha_is)
        da_is = self.inscrever(self.a, trilha_is).execucoes.get()
        regras_execucao.executar(da_is, self.conta_a, 'marcar')

        pre = Trilha.objects.get(etapa=Trilha.Etapa.PRE_INCUBACAO)
        de_etapa = self.atividade('Da etapa', trilha=pre).execucoes.get(inscricao__empreendimento=self.a)
        regras_execucao.executar(de_etapa, self.conta_a, 'marcar')

        self.client.force_login(self.prof_x)
        fila = self.client.get(reverse('trilhas:fila_validacao'))
        self.assertEqual(list(fila.context['pagina']), [mais_antiga, mais_nova])

        self.client.force_login(self.is_user)
        fila = self.client.get(reverse('trilhas:fila_validacao'))
        self.assertCountEqual(list(fila.context['pagina']), [da_is, de_etapa])

    def test_fila_nega_empreendedor_e_admin(self):
        """EXE-11 (Art. 6.3): só professor e IS abrem a fila."""
        admin_user = criar_usuario('admin@ufsm.br', Usuario.Papel.ADMIN)
        for usuario in (self.conta_a, admin_user):
            with self.subTest(usuario=usuario.email):
                self.client.force_login(usuario)
                self.assertEqual(self.client.get(reverse('trilhas:fila_validacao')).status_code, 403)

    def test_j5_marcar_devolver_marcar_validar(self):
        """J-5 (spec mãe, seção 9): o ciclo completo pelas telas, a partir da fila."""
        execucao = self.execucao(self.com_validacao)
        self.client.force_login(self.conta_a)
        self.client.get(self.url(execucao, 'marcar'))
        self.client.post(self.url(execucao, 'marcar'))

        self.client.force_login(self.prof_x)
        fila = self.client.get(reverse('trilhas:fila_validacao'))
        self.assertContains(fila, self.url(execucao, 'devolver'))
        self.assertContains(self.client.get(self.url(execucao, 'devolver')), '<trix-editor')
        self.client.post(self.url(execucao, 'devolver'), {'texto': '<p>Inclua o preço final.</p>'})

        self.client.force_login(self.conta_a)
        self.assertContains(
            self.client.get(reverse('trilhas:detalhe', args=[self.trilha.pk])), 'Inclua o preço final.',
        )
        self.client.post(self.url(execucao, 'marcar'))

        self.client.force_login(self.prof_x)
        self.client.post(self.url(execucao, 'validar'))
        execucao.refresh_from_db()
        self.assertEqual(execucao.status, Execucao.Status.CONCLUIDA)
        self.assertNotContains(
            self.client.get(reverse('trilhas:fila_validacao')), self.url(execucao, 'validar'),
        )


class PrazoTests(ExecucoesBaseTests):
    def test_a19_prazo_em_dias_conta_da_disponibilidade(self):
        """A-19 (EXE-02, 3.7.2): da inscrição, ou da criação da atividade, se for depois."""
        with mock.patch('django.utils.timezone.now', return_value=no_dia(1) - timedelta(days=3)):
            self.atividade('Antes', dias_apos_inscricao=10)
            self.publicar()
        with mock.patch('django.utils.timezone.now', return_value=no_dia(1)):
            inscricao = self.inscrever(self.a)
        with mock.patch('django.utils.timezone.now', return_value=no_dia(5)):
            depois = self.atividade('Depois', dias_apos_inscricao=10)

        self.assertEqual(inscricao.execucoes.get(atividade__titulo='Antes').prazo, date(2026, 12, 11))
        self.assertEqual(depois.execucoes.get(inscricao=inscricao).prazo, date(2026, 12, 15))

    def test_prazo_fixo_e_sem_prazo(self):
        """EXE-02 (3.7.1): prazo fixo é a própria data; sem prazo, a execução não tem prazo."""
        fixo = self.atividade('Fixo', prazo_fixo=date(2027, 1, 20))
        livre = self.atividade('Livre')
        self.publicar()
        inscricao = self.inscrever(self.a)
        self.assertEqual(inscricao.execucoes.get(atividade=fixo).prazo, date(2027, 1, 20))
        self.assertIsNone(inscricao.execucoes.get(atividade=livre).prazo)

    def test_calcular_prazo_usa_a_data_local(self):
        """Plano 4.4: os dias contam da data local de disponibilidade."""
        atividade = AtividadeTrilha(titulo='X', dias_apos_inscricao=2)
        self.assertEqual(calcular_prazo(atividade, no_dia(1)), date(2026, 12, 3))


class AtrasoEPausaTests(ExecucoesBaseTests):
    """T4: atrasada é calculada, e a reativação adia o prazo em dias (EXE-02, RN-07, INS-08)."""

    def setUp(self):
        super().setUp()
        with mock.patch('django.utils.timezone.now', return_value=no_dia(1)):
            self.em_dias = self.atividade('Em dias', dias_apos_inscricao=10)
            self.fixa = self.atividade('Fixa', prazo_fixo=date(2026, 12, 10))
            self.publicar()
            self.inscricao = self.inscrever(self.a)

    def execucao(self, atividade):
        return self.inscricao.execucoes.select_related('inscricao').get(atividade=atividade)

    def no(self, dia):
        return mock.patch('django.utils.timezone.now', return_value=no_dia(dia))

    def atrasadas_pelo_filtro(self):
        return set(Execucao.objects.filter(regras_execucao.filtro_atrasadas()))

    def test_a20_atrasada_calculada_e_some_ao_concluir(self):
        """A-20 (EXE-03, RN-07): prazo vencido aparece atrasada; concluída deixa de estar."""
        execucao = self.execucao(self.em_dias)  # prazo no dia 11
        with self.no(11):
            self.assertFalse(execucao.atrasada)  # o dia do prazo ainda está em dia (plano 4.4)
        with self.no(12):
            self.assertTrue(execucao.atrasada)
            self.client.force_login(self.a.representante)
            pagina = self.client.get(reverse('trilhas:detalhe', args=[self.trilha.pk]))
            self.assertContains(pagina, 'Atrasada')
            self.assertContains(self.client.get(reverse('trilhas:execucao', args=[execucao.pk])), 'Atrasada')
            Execucao.objects.filter(pk=execucao.pk).update(status=Execucao.Status.CONCLUIDA)
            self.assertFalse(self.execucao(self.em_dias).atrasada)
        self.assertNotIn('atrasada', [campo.name for campo in Execucao._meta.get_fields()])

    def test_a20_propriedade_e_filtro_de_atraso_concordam(self):
        """A-20 (plano 4.4): a propriedade e o `Q` dizem a mesma coisa, em vários dias e status."""
        oculta = self.atividade('Oculta', visivel_desde_inscricao=False, dias_apos_inscricao=1)
        sem_prazo = self.atividade('Sem prazo')
        aguardando = self.execucao(self.fixa)
        Execucao.objects.filter(pk=aguardando.pk).update(status=Execucao.Status.AGUARDANDO)
        for dia in (5, 11, 12, 20):
            for pausada in (False, True):
                with self.subTest(dia=dia, pausada=pausada), self.no(dia):
                    Inscricao.objects.filter(pk=self.inscricao.pk).update(
                        status=Inscricao.Status.PAUSADA if pausada else Inscricao.Status.ATIVA,
                    )
                    pela_propriedade = {
                        e for e in Execucao.objects.select_related('inscricao') if e.atrasada
                    }
                    self.assertEqual(pela_propriedade, self.atrasadas_pelo_filtro())
                    if dia == 20 and not pausada:
                        self.assertEqual(
                            {e.atividade for e in pela_propriedade}, {self.em_dias, self.fixa},
                        )
        self.assertTrue(oculta.execucoes.exists() and sem_prazo.execucoes.exists())

    def test_a21_reativar_adia_prazo_em_dias_e_soma_pausas(self):
        """A-21 (INS-08, F4 A-18b): 5 dias de pausa adiam 5 dias; pausas de 3 e 4 somam 7."""
        with self.no(2):
            regras.alterar_status(self.inscricao, self.is_user, 'pausar')
        with self.no(7):
            regras.alterar_status(self.inscricao, self.is_user, 'reativar')
        execucao = self.execucao(self.em_dias)
        self.assertEqual(execucao.prazo, date(2026, 12, 16))  # dia 11 + 5
        self.assertEqual(execucao.dias_adiados, 5)

        outra = self.inscrever(self.b)  # inscrita no dia de hoje real; só conta o adiamento
        prazo_inicial = outra.execucoes.get(atividade=self.em_dias).prazo
        for inicio, fim in ((10, 13), (15, 19)):
            with self.no(inicio):
                regras.alterar_status(outra, self.is_user, 'pausar')
            with self.no(fim):
                regras.alterar_status(outra, self.is_user, 'reativar')
        execucao_b = outra.execucoes.get(atividade=self.em_dias)
        self.assertEqual(execucao_b.prazo, prazo_inicial + timedelta(days=7))
        self.assertEqual(execucao_b.dias_adiados, 7)

    def test_a21_pausada_nao_fica_atrasada(self):
        """A-21 (INS-08): durante a pausa, nada fica atrasado."""
        with self.no(5):
            regras.alterar_status(self.inscricao, self.is_user, 'pausar')
        with self.no(30):
            self.assertFalse(self.execucao(self.em_dias).atrasada)
            self.assertFalse(self.execucao(self.fixa).atrasada)
            self.assertEqual(self.atrasadas_pelo_filtro(), set())

    def test_a21b_prazo_fixo_nao_e_adiado(self):
        """A-21b (3.7.5, decisão 7.2): prazo fixo no dia 10, pausa do dia 5 ao 12. O prazo
        continua no dia 10; na pausa não aparece atrasada; depois de reativar, aparece."""
        with self.no(5):
            regras.alterar_status(self.inscricao, self.is_user, 'pausar')
        with self.no(11):
            self.assertFalse(self.execucao(self.fixa).atrasada)
        with self.no(12):
            regras.alterar_status(self.inscricao, self.is_user, 'reativar')
            fixa = self.execucao(self.fixa)
            self.assertEqual(fixa.prazo, date(2026, 12, 10))
            self.assertEqual(fixa.dias_adiados, 0)
            self.assertTrue(fixa.atrasada)

    def test_concluida_nao_e_adiada_e_mesmo_dia_adia_zero(self):
        """Plano 4.3: só as não concluídas são adiadas; pausar e reativar no mesmo dia adia 0."""
        Execucao.objects.filter(inscricao=self.inscricao, atividade=self.em_dias).update(
            status=Execucao.Status.CONCLUIDA,
        )
        with self.no(3):
            regras.alterar_status(self.inscricao, self.is_user, 'pausar')
            regras.alterar_status(self.inscricao, self.is_user, 'reativar')
        with self.no(4):
            regras.alterar_status(self.inscricao, self.is_user, 'pausar')
        with self.no(9):
            regras.alterar_status(self.inscricao, self.is_user, 'reativar')
        self.assertEqual(self.execucao(self.em_dias).prazo, date(2026, 12, 11))


class MinhasAtividadesTests(ExecucoesBaseTests):
    """T6: a conta do empreendimento vê as suas atividades liberadas, com filtros (EXE-10)."""

    def setUp(self):
        super().setUp()
        self.url = reverse('trilhas:minhas_atividades')
        # Datas relativas ao dia real: o relógio falso nas requisições derruba a sessão.
        hoje = timezone.localdate()
        self.vence_dia_5 = self.atividade('Vence dia 5', prazo_fixo=hoje - timedelta(days=5))
        self.vence_dia_3 = self.atividade('Vence dia 3', prazo_fixo=hoje - timedelta(days=7))
        self.sem_prazo = self.atividade('Sem prazo')
        self.futura = self.atividade('Vence no ano que vem', prazo_fixo=hoje + timedelta(days=200))
        self.oculta = self.atividade('Ainda escondida', visivel_desde_inscricao=False, prazo_fixo=hoje - timedelta(days=9))
        self.publicar()
        self.outra = Trilha.objects.create(titulo='Outra', usuario_criador=self.prof_x)
        self.da_outra = self.atividade('Da outra trilha', trilha=self.outra, prazo_fixo=hoje - timedelta(days=6))
        self.publicar(self.outra)
        self.inscricao = self.inscrever(self.a)
        self.inscrever(self.a, self.outra)
        self.inscrever(self.b)  # as de B nunca aparecem para A
        self.client.force_login(self.a.representante)

    def titulos(self, filtro=''):
        resposta = self.client.get(self.url, {'filtro': filtro} if filtro else {})
        self.assertEqual(resposta.status_code, 200)
        return [e.atividade.titulo for e in resposta.context['pagina']]

    def test_a25_minhas_atividades_filtra_atrasadas_ordena_e_isola(self):
        """A-25 (EXE-10): Atrasadas mostra só as liberadas e atrasadas de A, por prazo; nada de B."""
        self.assertEqual(self.titulos('atrasadas'), ['Vence dia 3', 'Da outra trilha', 'Vence dia 5'])
        todas = self.titulos()
        self.assertEqual(todas[-1], 'Sem prazo')  # sem prazo por último
        self.assertNotIn('Ainda escondida', todas)
        self.assertEqual(len(todas), 5)  # nenhuma execução de B
        pagina = self.client.get(self.url)
        self.assertNotContains(pagina, 'Ainda escondida')

    def test_filtros_por_status_e_inscricoes_em_andamento(self):
        """EXE-10 (spec 3.8.2): Pendentes, Devolvidas, Concluídas; inscrição encerrada sai."""
        Execucao.objects.filter(inscricao=self.inscricao, atividade=self.vence_dia_5).update(
            status=Execucao.Status.DEVOLVIDA,
        )
        Execucao.objects.filter(inscricao=self.inscricao, atividade=self.futura).update(
            status=Execucao.Status.CONCLUIDA,
        )
        self.assertEqual(self.titulos('devolvidas'), ['Vence dia 5'])
        self.assertEqual(self.titulos('concluidas'), ['Vence no ano que vem'])
        self.assertNotIn('Vence dia 5', self.titulos('pendentes'))

        regras.alterar_status(self.inscricao, self.is_user, 'pausar')  # pausada continua na lista
        self.assertIn('Vence dia 3', self.titulos())
        regras.alterar_status(self.inscricao, self.is_user, 'cancelar')
        self.assertEqual(self.titulos(), ['Da outra trilha'])

    def test_atividade_arquivada_sai_da_lista(self):
        """3.1.6 e decisão 7.4: a execução de atividade arquivada sai de "Minhas atividades"."""
        regras.arquivar_atividade(self.vence_dia_3, self.prof_x)
        self.assertNotIn('Vence dia 3', self.titulos())

    def test_rotas_da_f5_negam_admin_e_papeis_errados(self):
        """Art. 6.3: "Minhas atividades" é só da conta do empreendimento (a parte da T6)."""
        admin_user = criar_usuario('admin@ufsm.br', Usuario.Papel.ADMIN)
        for usuario in (self.is_user, self.prof_x, admin_user):
            with self.subTest(usuario=usuario.email):
                self.client.force_login(usuario)
                self.assertEqual(self.client.get(self.url).status_code, 403)


class CaminhosDeInscricaoTests(ExecucoesBaseTests):
    """EXE-01: todos os caminhos em que uma inscrição nasce criam as execuções (plano, 4.1)."""

    def setUp(self):
        super().setUp()
        self.atividade('Personalizada')
        self.publicar()
        self.etapas = {}
        for etapa in regras.ETAPAS_EM_ORDEM:
            trilha = Trilha.objects.get(etapa=etapa)
            self.atividade(f'De {etapa}', trilha=trilha)
            if trilha.status == Trilha.Status.RASCUNHO:
                self.publicar(trilha)
            self.etapas[etapa] = trilha

    def assert_tem_execucao(self, inscricao):
        titulos = list(inscricao.execucoes.values_list('atividade__titulo', flat=True))
        self.assertIn(inscricao.trilha.atividades.last().titulo, titulos)

    def test_inscrever(self):
        self.assert_tem_execucao(self.inscrever(self.a))

    def test_inscrever_em_lote(self):
        inscritos, _ = regras.inscrever_em_lote(self.trilha, [self.a, self.b], self.is_user)
        for inscricao in inscritos:
            with self.subTest(inscricao=inscricao):
                self.assert_tem_execucao(inscricao)

    def test_pre_incubacao_automatica(self):
        """INS-02: o empreendimento novo entra na Pré-incubação já com as execuções."""
        novo = self.empreendimento('Novo')
        inscricao = novo.inscricoes.get(trilha=self.etapas[Trilha.Etapa.PRE_INCUBACAO])
        self.assert_tem_execucao(inscricao)

    def test_avancar_etapa(self):
        nova = regras.avancar_etapa(self.a, self.is_user, Trilha.Etapa.PRE_INCUBACAO)
        self.assertEqual(nova.trilha, self.etapas[Trilha.Etapa.INCUBACAO])
        self.assert_tem_execucao(nova)

    def test_definir_etapa(self):
        atual = regras.inscricao_de_etapa(self.a)
        regras.alterar_status(atual, self.is_user, 'cancelar')
        nova = regras.definir_etapa(self.a, Trilha.Etapa.INCUBACAO, self.is_user)
        self.assert_tem_execucao(nova)

    def test_publicar_pre_incubacao_inscreve_pendentes_com_execucoes(self):
        """INS-02 (3.3.2): quem ficou sem etapa entra ao publicar, já com as execuções."""
        pre = self.etapas[Trilha.Etapa.PRE_INCUBACAO]
        Trilha.objects.filter(pk=pre.pk).update(status=Trilha.Status.RASCUNHO)
        sem_etapa = Empreendimento.objects.create(
            nome='Sem etapa', tipo='Moda',
            representante=criar_usuario('sem@emp.com', Usuario.Papel.EMPREENDEDOR),
        )
        self.assertFalse(sem_etapa.inscricoes.exists())
        pre.refresh_from_db()
        self.publicar(pre)
        self.assert_tem_execucao(sem_etapa.inscricoes.get(trilha=pre))


class ProgressoTests(ExecucoesBaseTests):
    """T5: o progresso de cada inscrição, calculado (EXE-09, RN-06, RN-17)."""

    def concluir(self, execucao):
        Execucao.objects.filter(pk=execucao.pk).update(status=Execucao.Status.CONCLUIDA)

    def anotado(self, inscricao):
        anotada = regras_execucao.anotar_progresso(Inscricao.objects.filter(pk=inscricao.pk)).get()
        return (anotada.progresso_concluidas, anotada.progresso_total)

    def test_a22_progresso_ignora_ocultas_e_muda_ao_liberar(self):
        """A-22 (EXE-09, J-9): 4 obrigatórias, 2 ocultas; concluir uma liberada dá 1 de 2;
        liberar uma oculta passa a 1 de 3."""
        for titulo, visivel in (('Um', True), ('Dois', True), ('Três', False), ('Quatro', False)):
            self.atividade(titulo, visivel_desde_inscricao=visivel)
        self.atividade('Opcional', obrigatoria=False)
        self.publicar()
        inscricao = self.inscrever(self.a)
        execucoes = list(inscricao.execucoes.order_by('atividade__ordem'))
        self.concluir(execucoes[0])
        self.concluir(execucoes[4])  # opcional concluída não conta
        self.assertEqual(regras_execucao.progresso(inscricao), (1, 2))
        self.assertEqual(self.anotado(inscricao), (1, 2))

        self.client.force_login(self.a.representante)
        self.assertContains(self.client.get(reverse('trilhas:detalhe', args=[self.trilha.pk])),
                            '1 de 2 obrigatórias (50%)')

        regras_execucao.liberar(execucoes[2], self.prof_x)
        self.assertEqual(regras_execucao.progresso(inscricao), (1, 3))
        self.assertEqual(self.anotado(inscricao), (1, 3))

    def test_a23_atividade_arquivada_sai_do_progresso_e_execucao_fica(self):
        """A-23 (EXE-09, 3.5.2): a obrigatória concluída arquivada sai da conta; a execução fica."""
        um, dois = self.atividade('Um'), self.atividade('Dois')
        self.publicar()
        inscricao = self.inscrever(self.a)
        execucao = inscricao.execucoes.get(atividade=um)
        self.concluir(execucao)
        self.assertEqual(regras_execucao.progresso(inscricao), (1, 2))
        regras.arquivar_atividade(um, self.prof_x)
        self.assertEqual(regras_execucao.progresso(inscricao), (0, 1))
        self.assertEqual(self.anotado(inscricao), (0, 1))
        self.assertTrue(Execucao.objects.filter(pk=execucao.pk).exists())

    def test_a24_sem_obrigatoria_mostra_sem_atividades_obrigatorias(self):
        """A-24 (3.5.4, decisão 7.5): sem obrigatória na conta, nem 0% nem 100%."""
        self.atividade('Opcional', obrigatoria=False)
        self.atividade('Oculta', visivel_desde_inscricao=False)
        self.publicar()
        inscricao = self.inscrever(self.a)
        self.assertIsNone(regras_execucao.progresso(inscricao))
        self.assertEqual(self.anotado(inscricao), (0, 0))
        self.client.force_login(self.a.representante)
        for url in (reverse('trilhas:detalhe', args=[self.trilha.pk]), reverse('trilhas:inscritas')):
            with self.subTest(url=url):
                pagina = self.client.get(url)
                self.assertContains(pagina, 'sem atividades obrigatórias')
                self.assertNotContains(pagina, '0%')

    def test_progresso_em_minhas_trilhas(self):
        """EXE-09 (plano 6): "Minhas trilhas" mostra o progresso de cada inscrição, em texto."""
        um = self.atividade('Um')
        self.atividade('Dois')
        self.publicar()
        inscricao = self.inscrever(self.a)
        self.concluir(inscricao.execucoes.get(atividade=um))
        self.client.force_login(self.a.representante)
        self.assertContains(self.client.get(reverse('trilhas:inscritas')), '1 de 2 obrigatórias (50%)')


class LiberacaoTests(ExecucoesBaseTests):
    """T7: o dono libera uma atividade oculta para uma inscrição de cada vez (EXE-12, RN-17)."""

    def setUp(self):
        super().setUp()
        self.atividade('Um')
        self.atividade('Dois')
        self.terceira = self.atividade('Terceira oculta', visivel_desde_inscricao=False,
                                       dias_apos_inscricao=10)
        self.publicar()
        self.inscricao_a = self.inscrever(self.a)
        self.inscricao_b = self.inscrever(self.b)
        self.oculta_a = self.inscricao_a.execucoes.get(atividade=self.terceira)
        self.oculta_b = self.inscricao_b.execucoes.get(atividade=self.terceira)

    def liberar(self, execucao, usuario):
        self.client.force_login(usuario)
        return self.client.post(reverse('trilhas:execucao_liberar', args=[execucao.pk]))

    def detalhe_como(self, empreendimento):
        self.client.force_login(empreendimento.representante)
        return self.client.get(reverse('trilhas:detalhe', args=[self.trilha.pk]))

    def test_a15_liberar_para_um_nao_libera_para_outro_e_prazo_conta_da_liberacao(self):
        """A-15 (EXE-12, J-9): liberada para A, A a vê com prazo da liberação; B continua sem vê-la."""
        resposta = self.liberar(self.oculta_a, self.prof_x)
        self.assertRedirects(resposta, reverse('trilhas:liberacao', args=[self.trilha.pk]))
        self.oculta_a.refresh_from_db()
        self.oculta_b.refresh_from_db()
        self.assertTrue(self.oculta_a.liberada)
        self.assertEqual(self.oculta_a.prazo, timezone.localdate() + timedelta(days=10))
        self.assertEqual(self.oculta_a.historico.get().acao, HistoricoExecucao.Acao.LIBERADA)
        self.assertFalse(self.oculta_b.liberada)
        self.assertIsNone(self.oculta_b.prazo)
        self.assertContains(self.detalhe_como(self.a), 'Terceira oculta')
        self.assertNotContains(self.detalhe_como(self.b), 'Terceira oculta')

    def test_a16_so_o_dono_libera(self):
        """A-16 (EXE-12, RN-17): outro professor e a IS numa trilha de professor recebem 403."""
        prof_y = criar_usuario('y@ufsm.br', Usuario.Papel.PROFESSOR)
        for usuario in (prof_y, self.is_user, self.a.representante):
            with self.subTest(usuario=usuario.email):
                self.assertEqual(self.liberar(self.oculta_a, usuario).status_code, 403)
                self.client.force_login(usuario)
                self.assertEqual(
                    self.client.get(reverse('trilhas:liberacao', args=[self.trilha.pk])).status_code, 403,
                )
        self.oculta_a.refresh_from_db()
        self.assertFalse(self.oculta_a.liberada)
        with self.assertRaises(PermissionDenied):
            regras_execucao.liberar(self.oculta_a, self.is_user)

    def test_a17_liberada_nao_volta_a_oculta(self):
        """A-17 (3.6.4): liberar de novo é recusado; não existe rota de ocultar."""
        regras_execucao.liberar(self.oculta_a, self.prof_x)
        with self.assertRaises(RegraViolada):
            regras_execucao.liberar(self.oculta_a, self.prof_x)
        self.assertEqual(self.oculta_a.historico.count(), 1)
        self.client.force_login(self.prof_x)
        resposta = self.client.post(f'/trilhas/execucoes/{self.oculta_a.pk}/ocultar/')
        self.assertEqual(resposta.status_code, 404)
        self.oculta_a.refresh_from_db()
        self.assertTrue(self.oculta_a.liberada)
        pagina = self.client.get(reverse('trilhas:liberacao', args=[self.trilha.pk]))
        self.assertNotContains(pagina, reverse('trilhas:execucao_liberar', args=[self.oculta_a.pk]))

    def test_a18_nao_libera_com_inscricao_pausada(self):
        """A-18 (3.6.5, decisão 7.1): pausada, o dono não libera; a tela não mostra o botão."""
        regras.alterar_status(self.inscricao_a, self.is_user, 'pausar')
        resposta = self.liberar(self.oculta_a, self.prof_x)
        self.assertEqual(resposta.status_code, 302)
        self.oculta_a.refresh_from_db()
        self.assertFalse(self.oculta_a.liberada)
        pagina = self.client.get(reverse('trilhas:liberacao', args=[self.trilha.pk]))
        self.assertContains(pagina, 'está pausada')
        self.assertNotContains(pagina, reverse('trilhas:execucao_liberar', args=[self.oculta_a.pk]))
        self.assertContains(pagina, reverse('trilhas:execucao_liberar', args=[self.oculta_b.pk]))

    def test_liberar_atividade_arquivada_e_recusado(self):
        """A-27 (decisão 7.8): a execução de atividade arquivada não é liberada."""
        regras.arquivar_atividade(self.terceira, self.prof_x)
        with self.assertRaises(RegraViolada):
            regras_execucao.liberar(self.oculta_a, self.prof_x)

    def test_j9_liberacao_por_empreendimento(self):
        """J-9: o dono vê a tela, libera para A pelo link do detalhe, e o progresso de A muda."""
        self.client.force_login(self.prof_x)
        detalhe = self.client.get(reverse('trilhas:detalhe', args=[self.trilha.pk]))
        self.assertContains(detalhe, reverse('trilhas:liberacao', args=[self.trilha.pk]))
        tela = self.client.get(reverse('trilhas:liberacao', args=[self.trilha.pk]))
        self.assertContains(tela, 'A')
        self.assertContains(tela, 'Terceira oculta')
        self.assertEqual(regras_execucao.progresso(self.inscricao_a), (0, 2))
        self.liberar(self.oculta_a, self.prof_x)
        self.assertEqual(regras_execucao.progresso(self.inscricao_a), (0, 3))
        self.assertEqual(regras_execucao.progresso(self.inscricao_b), (0, 2))
        self.client.force_login(self.a.representante)
        self.assertNotContains(
            self.client.get(reverse('trilhas:detalhe', args=[self.trilha.pk])), 'Liberar atividades',
        )


class MigracaoDasExecucoesTests(TransactionTestCase):
    """F5 · T1: a 0015 cria as execuções das inscrições em andamento (plano, seção 3)."""

    serialized_rollback = True  # as trilhas de etapa vêm das migrações (ver test_f3)

    antes = [('trilhas', '0014_execucao')]
    depois = [('trilhas', '0015_execucoes_existentes')]

    def migrar(self, alvo):
        executor = MigrationExecutor(connection)
        executor.loader.build_graph()
        executor.migrate(alvo)
        return executor.loader.project_state(alvo).apps

    def tearDown(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())

    def test_migracao_cria_execucoes_das_inscricoes_em_andamento(self):
        apps = self.migrar(self.antes)
        Trilha_ = apps.get_model('trilhas', 'Trilha')
        Atividade = apps.get_model('trilhas', 'AtividadeTrilha')
        Inscricao_ = apps.get_model('trilhas', 'Inscricao')

        professor = criar_usuario('p@ufsm.br', Usuario.Papel.PROFESSOR)
        trilha = Trilha_.objects.create(
            titulo='T', usuario_criador_id=professor.pk, status='publicada',
        )
        visivel = Atividade.objects.create(trilha=trilha, titulo='V', ordem=1, dias_apos_inscricao=10)
        oculta = Atividade.objects.create(
            trilha=trilha, titulo='O', ordem=2, visivel_desde_inscricao=False,
        )
        Atividade.objects.create(trilha=trilha, titulo='Arq', ordem=3, arquivada_em=timezone.now())
        inscricoes = {}
        for status in ('ativa', 'pausada', 'concluida', 'cancelada'):
            conta = criar_usuario(f'{status}@emp.com', Usuario.Papel.EMPREENDEDOR)
            # Model de hoje (a tabela não mudou), sem o sinal da Pré-incubação.
            [empreendimento] = Empreendimento.objects.bulk_create([
                Empreendimento(nome=status, tipo='Moda', representante=conta),
            ])
            inscricoes[status] = Inscricao_.objects.create(
                empreendimento_id=empreendimento.pk, trilha=trilha, status=status,
            )
        Inscricao_.objects.filter(pk=inscricoes['ativa'].pk).update(inscrito_em=no_dia(1))

        apps = self.migrar(self.depois)
        Execucao_ = apps.get_model('trilhas', 'Execucao')
        for status in ('ativa', 'pausada'):
            with self.subTest(status=status):
                execucoes = Execucao_.objects.filter(inscricao_id=inscricoes[status].pk)
                self.assertEqual(
                    set(execucoes.values_list('atividade_id', flat=True)), {visivel.pk, oculta.pk},
                )
                self.assertTrue(all(e.status == 'pendente' for e in execucoes))
                self.assertIsNone(execucoes.get(atividade_id=oculta.pk).liberada_em)
                self.assertIsNone(execucoes.get(atividade_id=oculta.pk).prazo)
        for status in ('concluida', 'cancelada'):
            with self.subTest(status=status):
                self.assertFalse(Execucao_.objects.filter(inscricao_id=inscricoes[status].pk).exists())

        # Liberada na data mais recente entre a inscrição e a criação da atividade (3.7.2).
        da_ativa = Execucao_.objects.get(inscricao_id=inscricoes['ativa'].pk, atividade_id=visivel.pk)
        atividade = Atividade.objects.get(pk=visivel.pk)
        self.assertEqual(da_ativa.liberada_em, max(no_dia(1), atividade.criada_em))
        self.assertEqual(
            da_ativa.prazo, timezone.localdate(da_ativa.liberada_em) + timedelta(days=10),
        )

        # A reversa apaga as execuções, mas recusa se alguma já tiver histórico.
        HistoricoExecucao_ = apps.get_model('trilhas', 'HistoricoExecucao')
        linha = HistoricoExecucao_.objects.create(
            execucao=da_ativa, acao='marcada', autor_id=conta.pk,
        )
        with self.assertRaises(RuntimeError):
            self.migrar(self.antes)
        linha.delete()
        apps = self.migrar(self.antes)
        self.assertFalse(apps.get_model('trilhas', 'Execucao').objects.exists())
