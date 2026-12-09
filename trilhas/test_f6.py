"""Testes da F6 · Visão do professor (specs/F6-professor/). Cada teste cita o critério que cobre."""

from datetime import timedelta

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from empreendimentos import regras as regras_empreendimentos
from empreendimentos.models import Empreendimento
from usuarios.models import Usuario

from . import regras, regras_execucao, regras_painel
from .models import Execucao, HistoricoExecucao, Trilha
from .regras_painel import Situacao


def criar_usuario(email, papel):
    return Usuario.objects.create_user(email, email.split('@')[0], 'senha-forte-123', papel=papel)


class PainelBaseTests(TestCase):
    """Cenário: IS, o professor X com duas trilhas publicadas e o professor Y com uma."""

    def setUp(self):
        self.hoje = timezone.localdate()
        self.is_user = criar_usuario('is@ufsm.br', Usuario.Papel.IS)
        self.prof_x = criar_usuario('x@ufsm.br', Usuario.Papel.PROFESSOR)
        self.prof_y = criar_usuario('y@ufsm.br', Usuario.Papel.PROFESSOR)
        self.trilha_x = self.trilha('Precificação', self.prof_x, atividades=('Um', 'Dois'))
        self.outra_x = self.trilha('Vendas', self.prof_x, atividades=('Três',))
        self.trilha_y = self.trilha('Marketing', self.prof_y, atividades=('Quatro',))

    def trilha(self, titulo, dono, atividades=(), **extra):
        trilha = Trilha.objects.create(titulo=titulo, usuario_criador=dono)
        for nome in atividades:
            regras.acrescentar_atividade(trilha, dono, {'titulo': nome, **extra})
        regras.publicar(trilha, dono)
        trilha.refresh_from_db()
        return trilha

    def empreendimento(self, nome):
        conta = criar_usuario(f'{nome.lower()}@emp.com', Usuario.Papel.EMPREENDEDOR)
        return Empreendimento.objects.create(nome=nome, tipo='Artesanato', representante=conta)

    def inscrever(self, empreendimento, trilha):
        return regras.inscrever(empreendimento, trilha, self.is_user)

    def atrasar(self, execucao):
        Execucao.objects.filter(pk=execucao.pk).update(prazo=self.hoje - timedelta(days=1))

    def concluir_todas(self, inscricao):
        inscricao.execucoes.update(status=Execucao.Status.CONCLUIDA)

    def devolver_ha(self, execucao, dias):
        """Marca, devolve e põe a data da devolução `dias` dias atrás."""
        regras_execucao.executar(execucao, execucao.inscricao.empreendimento.representante, 'marcar')
        regras_execucao.executar(execucao, execucao.inscricao.trilha.usuario_criador, 'devolver',
                                 '<p>Falta a planilha.</p>')
        execucao.historico.filter(acao=HistoricoExecucao.Acao.DEVOLVIDA).update(
            em=timezone.now() - timedelta(days=dias),
        )

    def itens(self, **filtros):
        return regras_painel.painel(self.prof_x, **filtros)

    def situacoes(self, **filtros):
        return [(item.empreendimento.nome, item.situacao) for item in self.itens(**filtros)]


class SituacaoTests(PainelBaseTests):
    def test_a02_atencao_vem_antes_de_em_dia(self):
        """A-02 (PRO-02, J-6): A com atraso aparece primeiro, como Atenção; B, Em dia."""
        b = self.empreendimento('B')  # por nome viria antes de "Zeta"
        a = self.empreendimento('Zeta')
        self.inscrever(b, self.trilha_x)
        inscricao_a = self.inscrever(a, self.trilha_x)
        self.atrasar(inscricao_a.execucoes.first())
        self.assertEqual(self.situacoes(), [('Zeta', Situacao.ATENCAO), ('B', Situacao.EM_DIA)])

    def test_a03_devolvida_ha_8_dias_e_atencao_e_ha_6_nao(self):
        """A-03 (PRO-02, 3.3.1): devolvida há 8 dias põe em Atenção; há 6 ou 7, não."""
        for dias, esperada in ((8, Situacao.ATENCAO), (7, Situacao.EM_DIA), (6, Situacao.EM_DIA)):
            with self.subTest(dias=dias):
                empreendimento = self.empreendimento(f'Dev{dias}')
                inscricao = self.inscrever(empreendimento, self.trilha_x)
                self.devolver_ha(inscricao.execucoes.first(), dias)
                situacoes = dict(self.situacoes())
                self.assertEqual(situacoes[empreendimento.nome], esperada)

    def test_a04_tudo_concluido_e_concluido_e_tudo_oculto_e_sem_atividades(self):
        """A-04 (PRO-02): todas as liberadas concluídas: Concluído; todas ocultas: Sem atividades."""
        a = self.empreendimento('A')
        b = self.empreendimento('B')
        self.concluir_todas(self.inscrever(a, self.trilha_x))
        oculta = self.trilha('Oculta', self.prof_x, atividades=('Escondida',),
                             visivel_desde_inscricao=False)
        self.inscrever(b, oculta)
        self.assertEqual(self.situacoes(), [('B', Situacao.SEM_ATIVIDADES), ('A', Situacao.CONCLUIDO)])

    def test_a07_atraso_em_trilha_de_outro_professor_nao_conta(self):
        """A-07 (3.2.3, decisão 7.1): o atraso na trilha de Y não muda a situação no painel de X."""
        a = self.empreendimento('A')
        self.inscrever(a, self.trilha_x)
        inscricao_y = self.inscrever(a, self.trilha_y)
        self.atrasar(inscricao_y.execucoes.first())
        item, = self.itens()
        self.assertEqual(item.situacao, Situacao.EM_DIA)
        self.assertEqual([i.trilha for i, _ in item.inscricoes], [self.trilha_x])
        self.assertEqual(regras_painel.painel(self.prof_y)[0].situacao, Situacao.ATENCAO)

    def test_todas_as_inscricoes_terminadas_e_concluido(self):
        """Plano 2.1: sem inscrição ativa ou pausada nas trilhas do professor, Concluído,
        mesmo com execução atrasada ou pendente na inscrição encerrada."""
        a = self.empreendimento('A')
        inscricao = self.inscrever(a, self.trilha_x)
        self.atrasar(inscricao.execucoes.first())
        regras.alterar_status(inscricao, self.is_user, 'cancelar')
        self.assertEqual(self.situacoes(), [('A', Situacao.CONCLUIDO)])

    def test_pausada_nao_fica_em_atencao_pelo_atraso(self):
        """3.3 e RN-07: na inscrição pausada, nada fica atrasado; ela continua Em dia."""
        a = self.empreendimento('A')
        inscricao = self.inscrever(a, self.trilha_x)
        self.atrasar(inscricao.execucoes.first())
        regras.alterar_status(inscricao, self.is_user, 'pausar')
        self.assertEqual(self.situacoes(), [('A', Situacao.EM_DIA)])


class NumerosTests(PainelBaseTests):
    def test_numeros_por_inscricao(self):
        """PRO-01 (plano 2.2): progresso, aguardando validação e atrasadas de cada inscrição."""
        a = self.empreendimento('A')
        inscricao = self.inscrever(a, self.trilha_x)
        um, dois = inscricao.execucoes.all()
        regras_execucao.executar(um, a.representante, 'marcar')
        self.atrasar(dois)
        item, = self.itens()
        (_, numeros), = item.inscricoes
        self.assertEqual(numeros['obrigatorias'], 2)
        self.assertEqual(numeros['obrigatorias_concluidas'], 0)
        self.assertEqual(numeros['aguardando'], 1)
        self.assertEqual(numeros['atrasadas'], 1)
        self.assertEqual(regras_execucao.progresso(inscricao),
                         (numeros['obrigatorias_concluidas'], numeros['obrigatorias']))

    def test_inscricao_sem_execucao_aparece_com_zeros(self):
        """Plano 2.2: a inscrição sem execução nenhuma aparece, com zeros."""
        # Sem atividade não se publica; a trilha nasce publicada direto no banco.
        vazia = Trilha.objects.create(titulo='Vazia', usuario_criador=self.prof_x,
                                      status=Trilha.Status.PUBLICADA)
        a = self.empreendimento('A')
        self.inscrever(a, vazia)
        item, = self.itens()
        (_, numeros), = item.inscricoes
        self.assertEqual(numeros, regras_painel.zeros())
        self.assertEqual(item.situacao, Situacao.SEM_ATIVIDADES)


class FiltrosTests(PainelBaseTests):
    def test_desativado_so_aparece_com_o_filtro(self):
        """3.1.3, decisão 7.3: o desativado sai da lista e aparece só com "desativados"."""
        ativo = self.empreendimento('Ativo')
        desativado = self.empreendimento('Desativado')
        for empreendimento in (ativo, desativado):
            self.inscrever(empreendimento, self.trilha_x)
        regras_empreendimentos.desativar(desativado, self.is_user)
        self.assertEqual([n for n, _ in self.situacoes()], ['Ativo'])
        self.assertEqual([n for n, _ in self.situacoes(desativados=True)], ['Desativado'])

    def test_filtros_por_situacao_e_trilha_e_ordem_por_nome_no_grupo(self):
        """3.4: ordem Atenção, Em dia, Sem atividades, Concluído e, no grupo, por nome;
        filtros por situação e por trilha do professor."""
        nomes = ('Delta', 'alfa', 'Charlie', 'Bravo', 'Echo')
        delta, alfa, charlie, bravo, echo = (self.empreendimento(n) for n in nomes)
        self.inscrever(delta, self.trilha_x)
        self.inscrever(alfa, self.trilha_x)
        self.atrasar(self.inscrever(charlie, self.outra_x).execucoes.first())
        self.atrasar(self.inscrever(bravo, self.trilha_x).execucoes.first())
        self.concluir_todas(self.inscrever(echo, self.outra_x))
        self.assertEqual(self.situacoes(), [
            ('Bravo', Situacao.ATENCAO), ('Charlie', Situacao.ATENCAO),
            ('alfa', Situacao.EM_DIA), ('Delta', Situacao.EM_DIA),
            ('Echo', Situacao.CONCLUIDO),
        ])
        self.assertEqual([n for n, _ in self.situacoes(situacao=Situacao.EM_DIA)], ['alfa', 'Delta'])
        self.assertEqual([n for n, _ in self.situacoes(trilha=self.outra_x)], ['Charlie', 'Echo'])
        self.assertEqual(
            [n for n, _ in self.situacoes(trilha=self.trilha_x, situacao=Situacao.ATENCAO)], ['Bravo'],
        )

    def test_painel_usa_numero_fixo_de_consultas(self):
        """Plano 2.3: o número de consultas não cresce com o número de empreendimentos."""
        def contar():
            with CaptureQueriesContext(connection) as consultas:
                itens = self.itens()
                for item in itens:  # o que a tela lê de cada um
                    item.rotulo_situacao
                    for inscricao, _ in item.inscricoes:
                        inscricao.rotulo_status, inscricao.trilha.titulo
            return len(itens), len(consultas)

        self.inscrever(self.empreendimento('E0'), self.trilha_x)
        um, consultas_com_um = contar()
        for n in range(1, 10):
            empreendimento = self.empreendimento(f'E{n}')
            self.inscrever(empreendimento, self.trilha_x)
            self.inscrever(empreendimento, self.outra_x)
        dez, consultas_com_dez = contar()
        self.assertEqual((um, dez), (1, 10))
        self.assertEqual(consultas_com_um, consultas_com_dez)
        self.assertLessEqual(consultas_com_dez, 3)


class PainelTelaTests(PainelBaseTests):
    """T2: a tela do painel, o Início do professor e quem é negado."""

    def abrir(self, usuario=None, **filtros):
        self.client.force_login(usuario or self.prof_x)
        return self.client.get(reverse('trilhas:painel'), filtros)

    def test_a01_painel_mostra_atendidos_com_progresso_aguardando_e_atrasadas(self):
        """A-01 (PRO-01, J-6): A e B, cada um com as trilhas de X, o progresso, quantas
        aguardam validação (com link para a fila) e quantas estão atrasadas."""
        a, b = self.empreendimento('A'), self.empreendimento('B')
        inscricao_a = self.inscrever(a, self.trilha_x)
        self.inscrever(b, self.outra_x)
        um, dois = inscricao_a.execucoes.all()
        regras_execucao.executar(um, a.representante, 'marcar')
        self.atrasar(dois)
        pagina = self.abrir()
        self.assertContains(pagina, reverse('empreendimentos:perfil', args=[a.pk]))
        self.assertContains(pagina, reverse('empreendimentos:perfil', args=[b.pk]))
        self.assertContains(pagina, 'Precificação')
        self.assertContains(pagina, 'Vendas')
        self.assertContains(pagina, '0 de 2 obrigatórias')
        self.assertContains(pagina, '1 aguardando validação')
        self.assertContains(pagina, f"{reverse('trilhas:fila_validacao')}?inscricao={inscricao_a.pk}")
        self.assertContains(pagina, '1 atrasada')

    def test_a05_inscricao_concluida_continua_no_painel_e_perfil_abre(self):
        """A-05 (PRO-03, J-6): com a inscrição concluída, A continua no painel, em leitura,
        e X abre o perfil de A."""
        a = self.empreendimento('A')
        inscricao = self.inscrever(a, self.trilha_x)
        self.concluir_todas(inscricao)
        regras.alterar_status(inscricao, self.is_user, 'concluir')
        pagina = self.abrir()
        self.assertContains(pagina, 'Concluída')
        self.assertNotContains(pagina, 'aguardando validação')
        self.assertEqual(
            self.client.get(reverse('empreendimentos:perfil', args=[a.pk])).status_code, 200,
        )

    def test_a06_professor_que_nao_atende_nao_ve_e_recebe_403_no_perfil(self):
        """A-06 (RN-03): Z não vê A no painel e recebe 403 no perfil de A."""
        a = self.empreendimento('Ateliê')
        self.inscrever(a, self.trilha_x)
        prof_z = criar_usuario('z@ufsm.br', Usuario.Papel.PROFESSOR)
        pagina = self.abrir(prof_z)
        self.assertNotContains(pagina, 'Ateliê')
        self.assertContains(pagina, 'Nenhum empreendimento inscrito nas suas trilhas.')
        self.assertEqual(
            self.client.get(reverse('empreendimentos:perfil', args=[a.pk])).status_code, 403,
        )

    def test_a08_painel_nega_is_empreendedor_e_admin(self):
        """A-08 (3.5): a IS, a conta de um empreendimento e o admin recebem 403."""
        a = self.empreendimento('A')
        admin_user = criar_usuario('admin@ufsm.br', Usuario.Papel.ADMIN)
        for usuario in (self.is_user, a.representante, admin_user):
            with self.subTest(usuario=usuario.email):
                self.assertEqual(self.abrir(usuario).status_code, 403)

    def test_a09_situacao_escrita_em_texto(self):
        """A-09 (3.3.2, RNF-05): cada empreendimento tem a situação escrita."""
        atencao, em_dia = self.empreendimento('A'), self.empreendimento('B')
        self.atrasar(self.inscrever(atencao, self.trilha_x).execucoes.first())
        self.inscrever(em_dia, self.trilha_x)
        pagina = self.abrir().content.decode()
        self.assertIn('>Atenção</span>', pagina)
        self.assertIn('>Em dia</span>', pagina)
        self.assertLess(pagina.index('>Atenção</span>'), pagina.index('>Em dia</span>'))

    def test_filtros_pela_tela(self):
        """3.4.2: os filtros por GET; trilha de outro professor é recusada pelo form."""
        a, b = self.empreendimento('Alfa'), self.empreendimento('Bravo')
        self.inscrever(a, self.trilha_x)
        self.inscrever(b, self.outra_x)
        pagina = self.abrir(trilha=self.outra_x.pk)
        self.assertNotContains(pagina, 'Alfa')
        self.assertContains(pagina, 'Bravo')
        self.assertContains(pagina, 'Limpar filtros')
        self.assertContains(self.abrir(situacao='atencao'), 'Nenhum resultado para os filtros escolhidos.')  # F11, A-16
        pagina = self.abrir(trilha=self.trilha_y.pk)
        self.assertTrue(pagina.context['form'].has_error('trilha'))

    def test_inicio_do_professor_leva_ao_painel(self):
        """Decisão 7.2: o Início do professor é o painel, e "Painel" está no menu."""
        self.client.force_login(self.prof_x)
        self.assertRedirects(self.client.get(reverse('home')), reverse('trilhas:painel'))
        self.assertContains(self.abrir(), f'href="{reverse("trilhas:painel")}"')

    def test_j6_professor_acompanha_pelo_painel(self):
        """J-6: X entra, cai no painel, vê A em Atenção, segue para a fila e para o perfil."""
        a = self.empreendimento('A')
        inscricao = self.inscrever(a, self.trilha_x)
        um, dois = inscricao.execucoes.all()
        regras_execucao.executar(um, a.representante, 'marcar')
        self.atrasar(dois)
        self.client.force_login(self.prof_x)
        pagina = self.client.get(reverse('home'), follow=True)
        self.assertEqual(pagina.request['PATH_INFO'], reverse('trilhas:painel'))
        self.assertContains(pagina, 'Atenção')
        fila = self.client.get(reverse('trilhas:fila_validacao'), {'inscricao': inscricao.pk})
        self.assertEqual(fila.status_code, 200)
        self.assertContains(fila, 'Um')
        self.assertEqual(
            self.client.get(reverse('empreendimentos:perfil', args=[a.pk])).status_code, 200,
        )


class FilaFiltradaTests(PainelBaseTests):
    """T3: a fila de validação filtrada por inscrição (spec 3.2.4)."""

    def test_fila_filtrada_por_inscricao_e_filtro_de_outro_dono_ignorado(self):
        """3.2.4: com ?inscricao=, só as de A, com "Ver toda a fila"; a inscrição de trilha
        de outro dono, inexistente ou inválida é ignorada e a fila vem inteira."""
        a, b = self.empreendimento('Alfa'), self.empreendimento('Bravo')
        inscricao_a = self.inscrever(a, self.trilha_x)
        inscricao_b = self.inscrever(b, self.trilha_x)
        inscricao_y = self.inscrever(a, self.trilha_y)
        for inscricao, empreendimento in ((inscricao_a, a), (inscricao_b, b), (inscricao_y, a)):
            regras_execucao.executar(inscricao.execucoes.first(), empreendimento.representante, 'marcar')

        self.client.force_login(self.prof_x)
        url = reverse('trilhas:fila_validacao')
        filtrada = self.client.get(url, {'inscricao': inscricao_a.pk})
        self.assertEqual([e.inscricao for e in filtrada.context['pagina']], [inscricao_a])
        self.assertContains(filtrada, 'Ver toda a fila')
        self.assertContains(filtrada, 'Mostrando só')

        for valor in (inscricao_y.pk, 999999, 'abc', ''):
            with self.subTest(inscricao=valor):
                inteira = self.client.get(url, {'inscricao': valor})
                self.assertEqual(
                    {e.inscricao for e in inteira.context['pagina']}, {inscricao_a, inscricao_b},
                )
                self.assertNotContains(inteira, 'Ver toda a fila')

        # Y, dono da outra trilha, não vê as de X nem pelo filtro.
        self.client.force_login(self.prof_y)
        da_y = self.client.get(url, {'inscricao': inscricao_a.pk})
        self.assertEqual([e.inscricao for e in da_y.context['pagina']], [inscricao_y])
