"""Testes da F6 · Visão do professor (specs/F6-professor/). Cada teste cita o critério que cobre."""

from datetime import timedelta

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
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
