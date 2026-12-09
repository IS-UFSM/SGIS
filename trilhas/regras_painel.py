"""Regras do painel do professor (F6; specs/F6-professor/plan.md, seção 2).

Tudo aqui é calculado, nunca gravado (Constituição, Art. 4.3).
"""

from dataclasses import dataclass, field
from datetime import datetime, time, timedelta

from django.db import models
from django.db.models import Count, Exists, OuterRef, Prefetch, Q
from django.utils import timezone

from . import regras
from .models import Execucao, HistoricoExecucao, Inscricao, Trilha
from .regras_execucao import consideradas, filtro_atrasadas


class Situacao(models.TextChoices):  # na ordem do painel (3.4.1)
    ATENCAO = 'atencao', 'Atenção'
    EM_DIA = 'em_dia', 'Em dia'
    SEM_ATIVIDADES = 'sem_atividades', 'Sem atividades'
    CONCLUIDO = 'concluido', 'Concluído'


DIAS_ATENCAO = 7  # pendência 6 da spec mãe; decisão 7.4
ORDEM_SITUACAO = {valor: posicao for posicao, valor in enumerate(Situacao.values)}

# Contagens de cada inscrição (plano 2.2), com zero quando não há execução.
CONTAGENS = (
    'obrigatorias', 'obrigatorias_concluidas', 'aguardando', 'atrasadas',
    'nao_concluidas', 'devolvidas_antigas', 'consideradas',
)


def _inicio_do_limite(hoje):
    """Devolvida há mais de 7 dias (3.3.1): a última devolução tem data local anterior a
    hoje menos 7 dias. Devolvida há 8 dias entra; há 7 ou menos, não (A-03)."""
    limite = hoje - timedelta(days=DIAS_ATENCAO)
    return timezone.make_aware(datetime.combine(limite, time.min))


def numeros_por_inscricao(professor, hoje=None):
    """PRO-01 (plano 2.2): uma consulta; para cada inscrição nas trilhas do professor, as
    contagens das execuções consideradas (F5). Devolve {inscricao_id: {contagem: n}}."""
    hoje = hoje or timezone.localdate()
    # Com o status Devolvida, a última linha do histórico é a devolução: basta não haver
    # devolução recente para a execução estar devolvida há mais de 7 dias.
    devolucao_recente = HistoricoExecucao.objects.filter(
        execucao=OuterRef('pk'),
        acao=HistoricoExecucao.Acao.DEVOLVIDA,
        em__gte=_inicio_do_limite(hoje),
    )
    obrigatoria = Q(atividade__obrigatoria=True)
    linhas = (
        consideradas(Execucao.objects.filter(inscricao__trilha__usuario_criador=professor))
        .order_by()
        .values('inscricao')
        .annotate(
            obrigatorias=Count('pk', filter=obrigatoria),
            obrigatorias_concluidas=Count(
                'pk', filter=obrigatoria & Q(status=Execucao.Status.CONCLUIDA),
            ),
            aguardando=Count('pk', filter=Q(status=Execucao.Status.AGUARDANDO)),
            atrasadas=Count('pk', filter=filtro_atrasadas(hoje)),
            nao_concluidas=Count('pk', filter=~Q(status=Execucao.Status.CONCLUIDA)),
            devolvidas_antigas=Count(
                'pk', filter=Q(status=Execucao.Status.DEVOLVIDA) & ~Q(Exists(devolucao_recente)),
            ),
            consideradas=Count('pk'),
        )
    )
    return {linha.pop('inscricao'): linha for linha in linhas}


def zeros():
    return dict.fromkeys(CONTAGENS, 0)


def situacao(inscricoes_com_numeros):
    """PRO-02 (spec 3.3; plano 2.1): a situação a partir das inscrições do empreendimento
    nas trilhas do professor, cada uma com os seus números. A ordem das regras é a do plano."""
    andamento = [
        numeros for inscricao, numeros in inscricoes_com_numeros
        if inscricao.status in regras.STATUS_EM_ANDAMENTO
    ]
    if not andamento:
        return Situacao.CONCLUIDO  # todas as inscrições terminaram
    if any(n['atrasadas'] or n['devolvidas_antigas'] for n in andamento):
        return Situacao.ATENCAO
    if any(n['nao_concluidas'] for n in andamento):
        return Situacao.EM_DIA
    if not any(n['consideradas'] for n in andamento):
        return Situacao.SEM_ATIVIDADES
    return Situacao.CONCLUIDO


_calcular_situacao = situacao  # `painel` recebe um parâmetro com o mesmo nome


@dataclass
class ItemPainel:
    """Um empreendimento no painel: as inscrições nas trilhas do professor e a situação."""

    empreendimento: object
    inscricoes: list = field(default_factory=list)  # [(inscricao, numeros)]
    situacao: str = Situacao.CONCLUIDO

    @property
    def rotulo_situacao(self):
        return Situacao(self.situacao).label

    @property
    def rotulo_etapa(self):
        """A etapa atual (INS-05), anotada na consulta por `regras.anotar_etapa_atual`."""
        etapa = self.empreendimento.etapa_atual
        return Trilha.Etapa(etapa).label if etapa else 'Sem etapa'


def painel(professor, situacao=None, trilha=None, desativados=False, hoje=None):
    """PRO-01, PRO-02, PRO-03 (plano 2.3): os empreendimentos que o professor atende, com
    as inscrições nas trilhas dele e a situação, por situação e nome.

    Três consultas (empreendimentos, inscrições pré-carregadas e números), qualquer que
    seja o número de empreendimentos. Os filtros: situação, uma trilha do professor e
    "desativados" (decisão 7.3), que mostra só os desativados.
    """
    empreendimentos = regras.empreendimentos_atendidos(professor)
    if desativados:
        empreendimentos = empreendimentos.filter(desativado_em__isnull=False)  # decisão 7.3
    else:
        empreendimentos = empreendimentos.filter(desativado_em__isnull=True)
    if trilha is not None:
        empreendimentos = empreendimentos.filter(inscricoes__trilha=trilha)
    empreendimentos = regras.anotar_etapa_atual(empreendimentos).prefetch_related(Prefetch(
        'inscricoes',
        queryset=(
            Inscricao.objects.filter(trilha__usuario_criador=professor)
            .select_related('trilha', 'empreendimento')
            .order_by('trilha__titulo', '-inscrito_em')
        ),
        to_attr='inscricoes_do_professor',
    ))
    numeros = numeros_por_inscricao(professor, hoje)

    itens = []
    for empreendimento in empreendimentos:
        com_numeros = [
            (inscricao, numeros.get(inscricao.pk, zeros()))
            for inscricao in empreendimento.inscricoes_do_professor
        ]
        item = ItemPainel(empreendimento, com_numeros, _calcular_situacao(com_numeros))
        if situacao and item.situacao != situacao:
            continue
        itens.append(item)
    itens.sort(key=lambda item: (ORDEM_SITUACAO[item.situacao], item.empreendimento.nome.lower()))
    return itens
