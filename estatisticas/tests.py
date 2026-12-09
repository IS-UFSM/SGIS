"""Testes da F9 · Estatísticas da IS (specs/F9-estatisticas/). Cada teste cita o critério que cobre."""

from datetime import timedelta

from django.test import TestCase
from django.utils.html import escape
from django.utils import timezone

from empreendimentos.models import Empreendimento
from trilhas import regras, regras_execucao
from trilhas.models import AtividadeTrilha, Execucao, HistoricoExecucao, Inscricao, Trilha
from usuarios.models import Usuario

from . import calculos


def criar_usuario(email, papel, ativo=True):
    usuario = Usuario.objects.create_user(email, email.split('@')[0], 'senha-forte-123', papel=papel)
    if not ativo:
        Usuario.objects.filter(pk=usuario.pk).update(is_active=False)
    return usuario


class Base(TestCase):
    """A IS, um professor com uma trilha publicada e as trilhas de etapa da migração."""

    def setUp(self):
        self.hoje = timezone.localdate()
        # A pré-incubação da migração em rascunho: nenhuma inscrição automática (INS-02).
        Trilha.objects.exclude(etapa='').update(status=Trilha.Status.RASCUNHO)
        self.is_ = criar_usuario('is@ufsm.br', Usuario.Papel.IS)
        self.professor = criar_usuario('prof@ufsm.br', Usuario.Papel.PROFESSOR)

    def trilha(self, titulo='Precificação', dono=None, atividades=('Um',), **extra):
        dono = dono or self.professor
        trilha = Trilha.objects.create(titulo=titulo, usuario_criador=dono)
        for nome in atividades:
            regras.acrescentar_atividade(trilha, dono, {'titulo': nome, **extra})
        regras.publicar(trilha, dono)
        trilha.refresh_from_db()
        return trilha

    def empreendimento(self, nome, **extra):
        conta = criar_usuario(f'{nome.lower().replace(" ", "")}@emp.com', Usuario.Papel.EMPREENDEDOR)
        return Empreendimento.objects.create(nome=nome, tipo='Artesanato', representante=conta, **extra)

    def inscrever(self, empreendimento, trilha):
        return regras.inscrever(empreendimento, trilha, self.is_)

    def etapa(self, empreendimento, etapa, status=Inscricao.Status.ATIVA):
        return Inscricao.objects.create(
            empreendimento=empreendimento, trilha=Trilha.objects.get(etapa=etapa), status=status,
        )


class ContasTests(Base):
    def test_a01_contas_por_papel_e_situacao_sem_admin(self):
        """A-01 (EST-01): 2 professores ativos, 1 desativado e 3 empreendedores; o admin não entra."""
        criar_usuario('prof2@ufsm.br', Usuario.Papel.PROFESSOR)
        criar_usuario('prof3@ufsm.br', Usuario.Papel.PROFESSOR, ativo=False)
        for numero in range(3):
            criar_usuario(f'emp{numero}@emp.com', Usuario.Papel.EMPREENDEDOR)
        criar_usuario('admin@ufsm.br', Usuario.Papel.ADMIN)

        linhas = {rotulo: (ativas.valor, desativadas.valor) for rotulo, ativas, desativadas in calculos.contas()}
        contas_is = Usuario.objects.filter(papel=Usuario.Papel.IS).count()  # a da migração usuarios/0002 e a do setUp
        self.assertEqual(linhas, {
            'Incubadora Social': (contas_is, 0), 'Professor': (2, 1), 'Empreendedor': (3, 0),
        })
        self.assertNotIn('Administrador', linhas)


class EmpreendimentosTests(Base):
    def test_a02_empreendimentos_por_etapa_concluidos_e_desativado_fora(self):
        """A-02 (EST-01): um em cada etapa, um sem etapa, um que concluiu e um desativado."""
        etapa = Trilha.Etapa
        self.etapa(self.empreendimento('Pré'), etapa.PRE_INCUBACAO)
        self.etapa(self.empreendimento('Inc'), etapa.INCUBACAO, Inscricao.Status.PAUSADA)
        self.etapa(self.empreendimento('Des'), etapa.DESINCUBACAO)
        self.empreendimento('Sem')
        concluiu = self.empreendimento('Concluiu')
        self.etapa(concluiu, etapa.DESINCUBACAO, Inscricao.Status.CONCLUIDA)
        fora = self.empreendimento('Fora', desativado_em=timezone.now())
        self.etapa(fora, etapa.INCUBACAO)

        numeros = calculos.empreendimentos()
        self.assertEqual([n.valor for n in numeros['situacao']], [5, 1])
        self.assertEqual(
            {n.rotulo: n.valor for n in numeros['por_etapa']},
            {'Pré-incubação': 1, 'Incubação': 1, 'Desincubação': 1, 'Sem etapa': 2},
        )
        self.assertEqual(numeros['concluiram'].valor, 1)

    def test_incubacao_concluida_em_consulta_igual_a_funcao(self):
        """Plano, seção 3: `anotar_incubacao_concluida` diz o mesmo que `incubacao_concluida`."""
        etapa, status = Trilha.Etapa, Inscricao.Status
        casos = {
            'Nada': [],
            'Concluiu': [(etapa.INCUBACAO, status.CONCLUIDA), (etapa.DESINCUBACAO, status.CONCLUIDA)],
            'Em andamento': [(etapa.DESINCUBACAO, status.ATIVA)],
            'Pausada': [(etapa.DESINCUBACAO, status.PAUSADA)],
            'Cancelada': [(etapa.DESINCUBACAO, status.CANCELADA)],
            'Voltou': [(etapa.DESINCUBACAO, status.CONCLUIDA), (etapa.INCUBACAO, status.CONCLUIDA)],
            'Só incubação': [(etapa.INCUBACAO, status.CONCLUIDA)],
        }
        for nome, inscricoes in casos.items():
            empreendimento = self.empreendimento(nome)
            for etapa_, status_ in inscricoes:
                self.etapa(empreendimento, etapa_, status_)

        anotados = regras.anotar_incubacao_concluida(Empreendimento.objects.all())
        for empreendimento in anotados:
            with self.subTest(empreendimento=empreendimento.nome):
                self.assertEqual(
                    empreendimento.incubacao_concluida, regras.incubacao_concluida(empreendimento),
                )
        self.assertEqual([e.nome for e in anotados if e.incubacao_concluida], ['Concluiu'])


class InscricoesTests(Base):
    def test_a03_inscricoes_por_trilha_com_desistencia_separada(self):
        """A-03 (EST-01): 1 ativa, 1 pausada, 1 cancelada pela IS e 1 desistência."""
        trilha = self.trilha()
        self.inscrever(self.empreendimento('Ativa'), trilha)
        regras.alterar_status(self.inscrever(self.empreendimento('Pausada'), trilha), self.is_, 'pausar')
        regras.alterar_status(self.inscrever(self.empreendimento('Cancelada'), trilha), self.is_, 'cancelar')
        desiste = self.inscrever(self.empreendimento('Desiste'), trilha)
        regras.desistir(desiste, desiste.empreendimento.representante)

        linhas = {t.pk: {n.rotulo: n.valor for n in numeros} for t, numeros in calculos.inscricoes()}
        self.assertEqual(linhas[trilha.pk], {
            'Ativas': 1, 'Pausadas': 1, 'Concluídas': 0, 'Canceladas pela IS': 1, 'Desistências': 1,
        })


class AtividadesTests(Base):
    def setUp(self):
        super().setUp()
        self.trilha_ = self.trilha(atividades=('A', 'B', 'C', 'D'))
        self.inscricao = self.inscrever(self.empreendimento('Doces'), self.trilha_)

    def execucoes(self, inscricao=None):
        return list((inscricao or self.inscricao).execucoes.order_by('atividade__ordem'))

    def test_a04_execucoes_por_status_atrasadas_e_taxa(self):
        """A-04 (EST-01): uma em cada status, duas atrasadas e a taxa de 3.1.1."""
        pendente, aguardando, devolvida, concluida = self.execucoes()
        for execucao, status in ((aguardando, 'aguardando'), (devolvida, 'devolvida'), (concluida, 'concluida')):
            Execucao.objects.filter(pk=execucao.pk).update(status=status)
        ontem = self.hoje - timedelta(days=1)
        Execucao.objects.filter(pk__in=[pendente.pk, devolvida.pk, concluida.pk]).update(prazo=ontem)

        numeros = calculos.atividades()
        self.assertEqual([n.valor for n in numeros['por_status']], [1, 1, 1, 1])
        self.assertEqual(numeros['atrasadas'].valor, 2)  # a concluída não atrasa
        self.assertEqual(numeros['taxa'].valor, '25%')

    def test_a04_pausada_nao_atrasa_e_concluida_ou_cancelada_fica_fora(self):
        """3.1.1 e 3.1.2 (RN-07; decisão 7.1): só ativas e pausadas; pausada sem atraso."""
        Execucao.objects.filter(inscricao=self.inscricao).update(prazo=self.hoje - timedelta(days=1))
        regras.alterar_status(self.inscricao, self.is_, 'pausar')
        outra = self.inscrever(self.empreendimento('Horta'), self.trilha_)
        outra.execucoes.update(status=Execucao.Status.CONCLUIDA)
        regras.alterar_status(outra, self.is_, 'concluir')

        numeros = calculos.atividades()
        self.assertEqual(numeros['atrasadas'].valor, 0)
        self.assertEqual(numeros['taxa'].valor, '0%')
        self.assertEqual(sum(n.valor for n in numeros['por_status']), 4)

    def test_a06_oculta_e_arquivada_fora_da_taxa(self):
        """A-06 (3.1.1): a execução oculta e a de atividade arquivada não entram na taxa."""
        oculta, arquivada, concluida, pendente = self.execucoes()
        Execucao.objects.filter(pk=oculta.pk).update(liberada_em=None)
        AtividadeTrilha.objects.filter(pk=arquivada.atividade_id).update(arquivada_em=timezone.now())
        Execucao.objects.filter(pk=concluida.pk).update(status=Execucao.Status.CONCLUIDA)

        numeros = calculos.atividades()
        self.assertEqual(numeros['taxa'].valor, '50%')  # 1 de 2
        self.assertEqual(sum(n.valor for n in numeros['por_status']), 2)

    def test_a10_explicacao_da_taxa_diz_o_que_entra_e_o_que_fica_fora(self):
        """A-10 (3.4.1): obrigatórias, ativas e pausadas; ocultas e arquivadas de fora."""
        explicacao = calculos.atividades()['taxa'].explicacao
        for trecho in ('obrigatórias', 'ativas e pausadas', 'ocultas', 'arquivadas',
                       'momento em que a página foi aberta'):
            with self.subTest(trecho=trecho):
                self.assertIn(trecho, explicacao)


class FilaTests(Base):
    def test_a05_fila_com_total_e_mais_antiga_em_dias(self):
        """A-05 (EST-01): três aguardando, a mais antiga marcada há 9 dias."""
        trilha = self.trilha(atividades=('A', 'B', 'C'))
        inscricao = self.inscrever(self.empreendimento('Doces'), trilha)
        for execucao, dias in zip(inscricao.execucoes.all(), (9, 3, 1)):
            regras_execucao.executar(execucao, inscricao.empreendimento.representante, 'marcar')
            execucao.historico.filter(acao=HistoricoExecucao.Acao.MARCADA).update(
                em=timezone.now() - timedelta(days=dias),
            )

        numeros = calculos.fila()
        self.assertEqual(numeros['total'].valor, 3)
        self.assertEqual(numeros['mais_antiga'].valor, '9 dias')


class SemDadoTests(Base):
    def test_sem_dado_mostra_traco(self):
        """Plano, seção 2: sem obrigatória e sem fila, traço, e a explicação diz por quê."""
        taxa = calculos.atividades()['taxa']
        antiga = calculos.fila()['mais_antiga']
        self.assertEqual((taxa.valor, antiga.valor), ('—', '—'))
        self.assertIn(calculos.EXPLICA_TAXA_SEM_DADO, taxa.explicacao)
        self.assertIn(calculos.EXPLICA_FILA_VAZIA, antiga.explicacao)
        self.assertEqual(calculos.fila()['total'].valor, 0)


class PainelTests(Base):
    """T2: a tela do painel (3.1.4, 3.4, 3.5, 3.6)."""

    url = '/estatisticas/'

    def entrar(self, usuario):
        self.client.force_login(usuario)

    def test_a07_painel_nega_professor_empreendedor_e_admin(self):
        """A-07 (3.5): só a IS abre o painel; os outros papéis recebem 403."""
        negados = (
            self.professor,
            self.empreendimento('Doces').representante,
            criar_usuario('admin@ufsm.br', Usuario.Papel.ADMIN),
        )
        for usuario in negados:
            with self.subTest(papel=usuario.papel):
                self.entrar(usuario)
                self.assertEqual(self.client.get(self.url).status_code, 403)
        self.entrar(self.is_)
        self.assertEqual(self.client.get(self.url).status_code, 200)

    def test_a09_todo_numero_tem_como_e_calculado_em_details(self):
        """A-09 (3.4.2): cada número tem "Como é calculado" em <details>, que abre pelo teclado."""
        self.inscrever(self.empreendimento('Doces'), self.trilha())
        self.entrar(self.is_)
        html = self.client.get(self.url).content.decode()
        numeros = [
            *(n for _, ativas, desativadas in calculos.contas() for n in (ativas, desativadas)),
            *calculos.empreendimentos()['situacao'], *calculos.empreendimentos()['por_etapa'],
            calculos.empreendimentos()['concluiram'],
            *calculos.atividades()['por_status'], calculos.atividades()['atrasadas'],
            calculos.atividades()['taxa'], calculos.fila()['total'], calculos.fila()['mais_antiga'],
        ]
        explicacoes_em_details = ''.join(
            trecho.split('</details>')[0] for trecho in html.split('<details')[1:]
        )
        for numero in numeros:
            with self.subTest(numero=numero.rotulo):
                self.assertIn(escape(numero.explicacao), explicacoes_em_details)
        # Na tabela de inscrições, uma explicação por coluna (plano, seção 5).
        for texto in calculos.EXPLICA_INSCRICOES.values():
            self.assertIn(escape(texto), explicacoes_em_details)
        self.assertGreaterEqual(html.count('<summary'), len(numeros) + 1)
        self.assertIn('Como é calculado</summary>', html)

    def test_numeros_levam_as_listas_filtradas(self):
        """3.1.4: os números levam às listas já filtradas."""
        self.etapa(self.empreendimento('Inc'), Trilha.Etapa.INCUBACAO)
        self.entrar(self.is_)
        resposta = self.client.get(self.url)
        for href in (
            '/usuarios/?papel=professor&amp;status=ativa',
            '/empreendimentos/?situacao=ativos&amp;etapa=incubacao',
            '/empreendimentos/?situacao=ativos&amp;etapa=sem',
            '/empreendimentos/?situacao=desativados',
            '/trilhas/validacao/',
        ):
            with self.subTest(href=href):
                self.assertContains(resposta, f'href="{href}"')
        # O link de Incubação abre a lista com esse mesmo número.
        lista = self.client.get('/empreendimentos/', {'situacao': 'ativos', 'etapa': 'incubacao'})
        self.assertEqual(lista.context['pagina'].paginator.count, 1)

    def test_painel_usa_numero_fixo_de_consultas(self):
        """3.6 (plano, seção 6): o número de consultas não cresce com os dados."""
        self.entrar(self.is_)

        def popular(quantos, prefixo):
            for numero in range(quantos):
                trilha = self.trilha(f'{prefixo} {numero}', atividades=('A', 'B'))
                inscricao = self.inscrever(self.empreendimento(f'{prefixo} {numero}'), trilha)
                regras_execucao.executar(inscricao.execucoes.first(), inscricao.empreendimento.representante, 'marcar')
                self.etapa(inscricao.empreendimento, Trilha.Etapa.INCUBACAO)

        popular(1, 'Um')
        self.client.get(self.url)  # aquece a sessão
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        with CaptureQueriesContext(connection) as poucos:
            self.client.get(self.url)
        popular(10, 'Dez')
        with CaptureQueriesContext(connection) as muitos:
            self.client.get(self.url)
        self.assertEqual(len(poucos), len(muitos))


class ProfessoresTests(Base):
    """T3: quadro por professor (EST-02, 3.2)."""

    def marcar(self, inscricao, quantas):
        for execucao in list(inscricao.execucoes.order_by('pk'))[:quantas]:
            regras_execucao.executar(execucao, inscricao.empreendimento.representante, 'marcar')

    def test_a08_quadro_por_professor_ordenado_por_aguardando(self):
        """A-08 (EST-02): X com 2 publicadas, 3 atendidos e 4 aguardando vem antes de Y, com 1."""
        x = criar_usuario('x@ufsm.br', Usuario.Papel.PROFESSOR)
        x.nome = 'Zeca'  # por nome viria depois de Ana
        x.save()
        y = criar_usuario('y@ufsm.br', Usuario.Papel.PROFESSOR)
        y.nome = 'Ana'
        y.save()
        criar_usuario('inativo@ufsm.br', Usuario.Papel.PROFESSOR, ativo=False)
        t1 = self.trilha('Um', dono=x, atividades=('A', 'B', 'C'))
        t2 = self.trilha('Dois', dono=x, atividades=('D',))
        Trilha.objects.create(titulo='Rascunho', usuario_criador=x)
        a, b, c = (self.empreendimento(nome) for nome in ('Aa', 'Bb', 'Cc'))
        self.marcar(self.inscrever(a, t1), 3)
        self.marcar(self.inscrever(b, t2), 1)
        self.inscrever(c, t1)
        self.inscrever(a, t2)  # A conta uma vez só
        self.marcar(self.inscrever(self.empreendimento('Dd'), self.trilha('Três', dono=y)), 1)

        linhas = {linha.professor.email: linha for linha in calculos.por_professor()}
        self.assertNotIn('inativo@ufsm.br', linhas)
        rascunho, publicadas, arquivadas, atendidos, aguardando, antiga = linhas['x@ufsm.br'].valores
        self.assertEqual((rascunho, publicadas, arquivadas, atendidos, aguardando, antiga),
                         (1, 2, 0, 3, 4, '0 dias'))
        ordem = [linha.professor.email for linha in calculos.por_professor()]
        self.assertLess(ordem.index('x@ufsm.br'), ordem.index('y@ufsm.br'))

    def test_atendidos_igual_a_regra_da_f3(self):
        """Plano, seção 3: os atendidos do quadro são os de `regras.empreendimentos_atendidos` (RN-03)."""
        trilha = self.trilha(atividades=('A',))
        outra = self.trilha('Outra', atividades=('B',))
        for nome in ('Aa', 'Bb'):
            inscricao = self.inscrever(self.empreendimento(nome), trilha)
            self.inscrever(inscricao.empreendimento, outra)
        cancelada = self.inscrever(self.empreendimento('Cc'), outra)
        regras.alterar_status(cancelada, self.is_, 'cancelar')
        self.etapa(self.empreendimento('Só etapa'), Trilha.Etapa.INCUBACAO)

        for linha in calculos.por_professor():
            with self.subTest(professor=linha.professor.email):
                self.assertEqual(
                    linha.valores[3], regras.empreendimentos_atendidos(linha.professor).count(),
                )

    def test_quadro_aparece_no_painel_com_explicacao_por_coluna(self):
        """3.2 e 3.4: o quadro está no painel, com "Como é calculado" de cada coluna."""
        self.client.force_login(self.is_)
        html = self.client.get('/estatisticas/').content.decode()
        self.assertIn('Por professor', html)
        for rotulo, explicacao in calculos.colunas_professor():
            with self.subTest(coluna=rotulo):
                self.assertIn(escape(explicacao), html)


class GraficosTests(Base):
    """T4: gráficos (EST-03, 3.3; plano, seção 7)."""

    def test_graficos_mostram_os_mesmos_numeros_em_texto(self):
        """EST-03 (3.3.1): cada barra traz, em texto, o mesmo número do quadro ao lado."""
        self.etapa(self.empreendimento('Inc 1'), Trilha.Etapa.INCUBACAO)
        self.etapa(self.empreendimento('Inc 2'), Trilha.Etapa.INCUBACAO)
        self.etapa(self.empreendimento('Pré'), Trilha.Etapa.PRE_INCUBACAO)
        self.inscrever(self.empreendimento('Doces'), self.trilha(atividades=('A', 'B')))
        self.client.force_login(self.is_)
        resposta = self.client.get('/estatisticas/')

        for chave, numeros in (('barras_etapa', calculos.empreendimentos()['por_etapa']),
                               ('barras_status', calculos.atividades()['por_status'])):
            barras = resposta.context[chave]
            with self.subTest(grafico=chave):
                self.assertEqual([(n.rotulo, n.valor) for n, _ in barras],
                                 [(n.rotulo, n.valor) for n in numeros])
                self.assertEqual(max(largura for _, largura in barras), 100)
        incubacao = dict((n.rotulo, largura) for n, largura in resposta.context['barras_etapa'])
        self.assertEqual(incubacao['Pré-incubação'], 50)
        self.assertContains(resposta, '<figcaption', count=2)
        self.assertContains(resposta, 'font-semibold tabular-nums text-slate-900">2</span>')

    def test_sem_dados_as_barras_ficam_vazias(self):
        """Plano, seção 7: sem nenhum dado, nenhuma divisão por zero."""
        self.client.force_login(self.is_)
        resposta = self.client.get('/estatisticas/')
        self.assertEqual({largura for _, largura in resposta.context['barras_status']}, {0})
