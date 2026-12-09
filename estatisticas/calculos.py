"""F9 · os números do painel de estatísticas da IS (spec 3.1 e 3.4; plano, seções 2 e 3).

Cada função calcula um bloco do painel, na hora e com um número fixo de consultas (3.6), e
devolve `Numero`s. A explicação de cada número fica logo acima da função que faz a conta
(3.4.3): quem muda uma vê a outra. Nada aqui é gravado (Art. 4.3).
"""
from dataclasses import dataclass

from urllib.parse import urlencode

from django.db.models import Count, F, Min, Q, Subquery
from django.urls import reverse
from django.utils import timezone

from empreendimentos.models import Empreendimento
from empreendimentos.views import SEM_ETAPA
from trilhas import regras, regras_execucao
from trilhas.models import Execucao, HistoricoExecucao, Inscricao, Trilha
from usuarios.models import Usuario

SEM_DADO = '—'  # decisão de plano: sem dado, traço, e a explicação diz por quê
MOMENTO = 'Números do momento em que a página foi aberta.'


@dataclass(frozen=True)
class Numero:
    rotulo: str
    valor: int | str
    explicacao: str
    link: str = ''  # a lista correspondente, quando existe (3.1.4)


def _explicar(*partes):
    return ' '.join((*partes, MOMENTO))


def _lista(rota, **filtros):
    """3.1.4: a lista correspondente, já filtrada."""
    return f'{reverse(rota)}?{urlencode(filtros)}' if filtros else reverse(rota)


def _dias(numero):
    return f'{numero} dia{"" if numero == 1 else "s"}'


# Contas (EST-01, A-01) -----------------------------------------------------------------

PAPEIS_CONTADOS = (Usuario.Papel.IS, Usuario.Papel.PROFESSOR, Usuario.Papel.EMPREENDEDOR)
PAPEIS_DA_LISTA = (Usuario.Papel.PROFESSOR, Usuario.Papel.EMPREENDEDOR)
EXPLICA_CONTAS = (
    'Contas de {papel} {situacao}. Uma conta do empreendimento é uma só, compartilhada pelas '
    'pessoas dele. O administrador do sistema não entra na contagem.'
)


def contas():
    """[(papel, Numero de ativas, Numero de desativadas)], sem o admin. Uma consulta."""
    contagem = {
        (linha['papel'], linha['is_active']): linha['total']
        for linha in (
            Usuario.objects.filter(papel__in=PAPEIS_CONTADOS)
            .values('papel', 'is_active').annotate(total=Count('pk')).order_by()
        )
    }
    linhas = []
    for papel in PAPEIS_CONTADOS:
        rotulo = papel.label
        linhas.append((rotulo, *(
            Numero(
                f'{rotulo}: {situacao}s',
                contagem.get((papel.value, ativa), 0),
                _explicar(EXPLICA_CONTAS.format(papel=rotulo.lower(), situacao=f'{situacao}s')),
                # A lista de contas só mostra professores e empreendedores (ACE-09).
                _lista('contas', papel=papel.value, status=situacao) if papel in PAPEIS_DA_LISTA else '',
            )
            for ativa, situacao in ((True, 'ativa'), (False, 'desativada'))
        )))
    return linhas


# Empreendimentos (EST-01, A-02) --------------------------------------------------------

EXPLICA_SITUACAO = 'Empreendimentos {situacao}. Um empreendimento desativado sai das demais contagens.'
EXPLICA_ETAPA = (
    'Empreendimentos ativos cuja etapa atual é {etapa}: a etapa da inscrição ativa ou pausada em '
    'trilha de etapa. Desativados não entram.'
)
EXPLICA_SEM_ETAPA = (
    'Empreendimentos ativos sem inscrição ativa ou pausada em trilha de etapa. Inclui os que '
    'concluíram a incubação. Desativados não entram.'
)
EXPLICA_CONCLUIRAM = (
    'Empreendimentos ativos sem etapa atual cuja última inscrição de etapa é a Desincubação, '
    'concluída. Também aparecem em "Sem etapa". Desativados não entram.'
)


def empreendimentos():
    """Ativos e desativados; os ativos por etapa atual e os que concluíram. Duas consultas."""
    situacao = Empreendimento.objects.aggregate(
        ativos=Count('pk', filter=Q(desativado_em__isnull=True)),
        desativados=Count('pk', filter=Q(desativado_em__isnull=False)),
    )
    ativos = regras.anotar_incubacao_concluida(regras.anotar_etapa_atual(
        Empreendimento.objects.filter(desativado_em__isnull=True),
    ))
    por_etapa = ativos.aggregate(
        sem_etapa=Count('pk', filter=Q(etapa_atual__isnull=True)),
        concluiram=Count('pk', filter=Q(incubacao_concluida=True)),
        **{etapa.value: Count('pk', filter=Q(etapa_atual=etapa.value)) for etapa in Trilha.Etapa},
    )
    return {
        'situacao': [
            Numero('Ativos', situacao['ativos'], _explicar(EXPLICA_SITUACAO.format(situacao='ativos')),
                   _lista('empreendimentos:lista', situacao='ativos')),
            Numero('Desativados', situacao['desativados'],
                   _explicar(EXPLICA_SITUACAO.format(situacao='desativados')),
                   _lista('empreendimentos:lista', situacao='desativados')),
        ],
        'por_etapa': [
            *(Numero(etapa.label, por_etapa[etapa.value],
                     _explicar(EXPLICA_ETAPA.format(etapa=etapa.label)),
                     _lista('empreendimentos:lista', situacao='ativos', etapa=etapa.value))
              for etapa in Trilha.Etapa),
            Numero('Sem etapa', por_etapa['sem_etapa'], _explicar(EXPLICA_SEM_ETAPA),
                   _lista('empreendimentos:lista', situacao='ativos', etapa=SEM_ETAPA)),
        ],
        'concluiram': Numero('Concluíram a incubação', por_etapa['concluiram'],
                             _explicar(EXPLICA_CONCLUIRAM)),
    }


# Inscrições (EST-01, A-03) -------------------------------------------------------------

EXPLICA_INSCRICOES = {
    'ativas': 'Inscrições ativas nesta trilha.',
    'pausadas': 'Inscrições pausadas nesta trilha.',
    'concluidas': 'Inscrições concluídas nesta trilha.',
    'canceladas_is': (
        'Inscrições canceladas pela Incubadora Social nesta trilha. Não inclui as desistências.'
    ),
    'desistencias': (
        'Inscrições canceladas pela própria conta do empreendimento (desistência) nesta trilha.'
    ),
}
ROTULOS_INSCRICOES = {
    'ativas': 'Ativas', 'pausadas': 'Pausadas', 'concluidas': 'Concluídas',
    'canceladas_is': 'Canceladas pela IS', 'desistencias': 'Desistências',
}


def inscricoes():
    """[(trilha, [Numero, …])], só trilhas com alguma inscrição. Uma consulta.

    A desistência tem a definição de `Inscricao.foi_desistencia` (F4, seção 11).
    """
    status = Inscricao.Status
    cancelada = Q(inscricoes__status=status.CANCELADA)
    desistencia = cancelada & Q(inscricoes__cancelado_por=F('inscricoes__empreendimento__representante'))
    trilhas = (
        Trilha.objects
        .annotate(
            ativas=Count('inscricoes', filter=Q(inscricoes__status=status.ATIVA)),
            pausadas=Count('inscricoes', filter=Q(inscricoes__status=status.PAUSADA)),
            concluidas=Count('inscricoes', filter=Q(inscricoes__status=status.CONCLUIDA)),
            canceladas=Count('inscricoes', filter=cancelada),
            desistencias=Count('inscricoes', filter=desistencia),
            total=Count('inscricoes'),
        )
        .filter(total__gt=0)
        .order_by('-etapa', 'titulo')  # as de etapa primeiro
    )
    linhas = []
    for trilha in trilhas:
        valores = {
            'ativas': trilha.ativas, 'pausadas': trilha.pausadas, 'concluidas': trilha.concluidas,
            'canceladas_is': trilha.canceladas - trilha.desistencias,
            'desistencias': trilha.desistencias,
        }
        linhas.append((trilha, [
            Numero(ROTULOS_INSCRICOES[chave], valor, _explicar(EXPLICA_INSCRICOES[chave]))
            for chave, valor in valores.items()
        ]))
    return linhas


# Atividades (EST-01, A-04, A-06) -------------------------------------------------------

UNIVERSO = (
    'Contam só as atividades já liberadas e não arquivadas, nas inscrições ativas e pausadas.'
)
EXPLICA_STATUS = 'Atividades com o status "{status}". ' + UNIVERSO
EXPLICA_ATRASADAS = (
    'Atividades com prazo vencido e ainda não concluídas, nas inscrições ativas. Inscrições '
    'pausadas não contam atraso. Não contam atividades ocultas nem arquivadas.'
)
EXPLICA_TAXA = (
    'Atividades obrigatórias concluídas ÷ atividades obrigatórias, nas inscrições ativas e '
    'pausadas. Não contam atividades ocultas nem arquivadas, nem inscrições concluídas ou '
    'canceladas.'
)
EXPLICA_TAXA_SEM_DADO = 'Sem atividade obrigatória liberada nas inscrições ativas e pausadas, não há taxa.'


def atividades(hoje=None):
    """Execuções por status, atrasadas e a taxa de conclusão (3.1.1, 3.1.2). Uma consulta.

    Usa `consideradas` e `filtro_atrasadas` da F5, sem regra própria (plano, seção 3).
    """
    hoje = hoje or timezone.localdate()
    obrigatoria = Q(atividade__obrigatoria=True)
    concluida = Q(status=Execucao.Status.CONCLUIDA)
    totais = (
        regras_execucao.consideradas(Execucao.objects)
        .filter(inscricao__status__in=regras.STATUS_EM_ANDAMENTO)
        .aggregate(
            atrasadas=Count('pk', filter=regras_execucao.filtro_atrasadas(hoje)),
            obrigatorias=Count('pk', filter=obrigatoria),
            obrigatorias_concluidas=Count('pk', filter=obrigatoria & concluida),
            **{s.value: Count('pk', filter=Q(status=s.value)) for s in Execucao.Status},
        )
    )
    if totais['obrigatorias']:
        taxa = Numero('Taxa de conclusão',
                      f'{round(100 * totais["obrigatorias_concluidas"] / totais["obrigatorias"])}%',
                      _explicar(EXPLICA_TAXA))
    else:
        taxa = Numero('Taxa de conclusão', SEM_DADO, _explicar(EXPLICA_TAXA, EXPLICA_TAXA_SEM_DADO))
    return {
        'por_status': [
            Numero(s.label, totais[s.value], _explicar(EXPLICA_STATUS.format(status=s.label)))
            for s in Execucao.Status
        ],
        'atrasadas': Numero('Atrasadas', totais['atrasadas'], _explicar(EXPLICA_ATRASADAS)),
        'taxa': taxa,
    }


# Fila de validação (EST-01, A-05) ------------------------------------------------------

EXPLICA_FILA = (
    'Atividades marcadas como feitas que esperam a validação do dono da trilha, nas inscrições '
    'ativas e pausadas. Não contam atividades ocultas nem arquivadas.'
)
EXPLICA_MAIS_ANTIGA = (
    'Dias desde que o empreendimento marcou como feita a atividade que espera validação há mais '
    'tempo, contados até hoje.'
)
EXPLICA_FILA_VAZIA = 'A fila está vazia.'


def aguardando_validacao():
    """As execuções da fila (EXE-11), de todos os donos, com a data da marcação."""
    return (
        regras_execucao.consideradas(Execucao.objects)
        .filter(status=Execucao.Status.AGUARDANDO, inscricao__status__in=regras.STATUS_EM_ANDAMENTO)
        .annotate(marcada_em=Subquery(
            regras_execucao._ultima(HistoricoExecucao.Acao.MARCADA).values('em')[:1],
        ))
    )


def mais_antiga(marcada_em, hoje=None):
    """A idade, em dias entre datas locais, como o atraso na F5; sem fila, o traço."""
    if marcada_em is None:
        return SEM_DADO
    hoje = hoje or timezone.localdate()
    return _dias((hoje - timezone.localdate(marcada_em)).days)


def fila(hoje=None):
    """O total aguardando validação e a idade da mais antiga. Uma consulta."""
    totais = aguardando_validacao().aggregate(total=Count('pk'), mais_antiga=Min('marcada_em'))
    idade = mais_antiga(totais['mais_antiga'], hoje)
    return {
        'total': Numero('Aguardando validação', totais['total'], _explicar(EXPLICA_FILA),
                        _lista('trilhas:fila_validacao')),
        'mais_antiga': Numero(
            'Mais antiga na fila', idade,
            _explicar(EXPLICA_MAIS_ANTIGA, *([EXPLICA_FILA_VAZIA] if idade == SEM_DADO else [])),
        ),
    }


# Quadro por professor (EST-02, A-08) ---------------------------------------------------

COLUNAS_PROFESSOR = [
    ('Rascunho', 'Trilhas personalizadas do professor ainda em rascunho.'),
    ('Publicadas', 'Trilhas personalizadas do professor publicadas.'),
    ('Arquivadas', 'Trilhas personalizadas do professor arquivadas.'),
    ('Empreendimentos atendidos', (
        'Empreendimentos diferentes inscritos, em qualquer status, nas trilhas do professor. '
        'Desativados também contam.'
    )),
    ('Aguardando validação', (
        'Atividades marcadas como feitas que esperam a validação do professor, nas inscrições '
        'ativas e pausadas das trilhas dele. Não contam atividades ocultas nem arquivadas.'
    )),
    ('Mais antiga', EXPLICA_MAIS_ANTIGA + ' "—" quando nada espera a validação dele.'),
]


@dataclass(frozen=True)
class LinhaProfessor:
    professor: Usuario
    valores: tuple  # na ordem de COLUNAS_PROFESSOR


def colunas_professor():
    return [(rotulo, _explicar('Professores ativos.', texto)) for rotulo, texto in COLUNAS_PROFESSOR]


def por_professor(hoje=None):
    """3.2: uma linha por professor ativo, o que mais espera validação primeiro. Três consultas."""
    status = Trilha.Status
    pessoais = Q(trilhas_criadas__etapa='')
    professores = list(
        Usuario.objects.filter(papel=Usuario.Papel.PROFESSOR, is_active=True)
        .annotate(
            **{s.value: Count('trilhas_criadas', filter=pessoais & Q(trilhas_criadas__status=s.value))
               for s in status},
        )
        .order_by('nome', 'pk')
    )
    # RN-03, a regra de `regras.empreendimentos_atendidos`, contada numa consulta.
    atendidos = dict(
        Usuario.objects.filter(pk__in=[p.pk for p in professores])
        .annotate(total=Count('trilhas_criadas__inscricoes__empreendimento', distinct=True))
        .values_list('pk', 'total')
    )
    # A fila de cada dono (EXE-11): só as trilhas personalizadas são do professor (RN-04).
    fila_por_dono = {
        linha['inscricao__trilha__usuario_criador']: linha
        for linha in (
            aguardando_validacao().filter(inscricao__trilha__etapa='')
            .values('inscricao__trilha__usuario_criador')
            .annotate(total=Count('pk'), mais_antiga=Min('marcada_em'))
            .order_by()
        )
    }
    linhas = []
    for professor in professores:
        fila_ = fila_por_dono.get(professor.pk, {'total': 0, 'mais_antiga': None})
        linhas.append(LinhaProfessor(professor, (
            *(getattr(professor, s.value) for s in status),
            atendidos.get(professor.pk, 0),
            fila_['total'],
            mais_antiga(fila_['mais_antiga'], hoje),
        )))
    linhas.sort(key=lambda linha: -linha.valores[4])  # estável: empate fica por nome
    return linhas
