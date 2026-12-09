"""Regras das execuções: prazo, transições, liberação e consultas.

F5 · Execução e validação (specs/F5-execucao/spec.md, seção 3; plano, seção 4). As views
só chamam estas funções. Falta de permissão (quem) levanta `PermissionDenied`, que vira
403; execução oculta, para o empreendimento, levanta `Http404` (A-07); condição não
atendida (quando) levanta `RegraViolada`, cuja mensagem é mostrada ao usuário.
"""

from datetime import timedelta

from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, F, OuterRef, Q, Subquery
from django.http import Http404
from django.utils import timezone

from sgis.excecoes import RegraViolada
from sgis.texto import limpar_html, texto_vazio
from usuarios.models import Usuario

from . import regras
from .models import Execucao, HistoricoExecucao, Inscricao, Trilha

EMPREENDIMENTO = 'empreendimento'
DONO = 'dono'

# Transições permitidas (spec 3.3): ação -> (status de origem, status de destino, quem,
# status da inscrição, texto obrigatório). `executar` é o único caminho para mudar o status.
TRANSICOES_EXECUCAO = {
    'marcar': (
        {Execucao.Status.PENDENTE, Execucao.Status.DEVOLVIDA},
        Execucao.Status.AGUARDANDO,  # ou Concluída, se a atividade não exige validação
        EMPREENDIMENTO,
        {Inscricao.Status.ATIVA},
        False,
    ),
    'desfazer': (  # EXE-05 (S): enquanto aguarda validação
        {Execucao.Status.AGUARDANDO},
        Execucao.Status.PENDENTE,
        EMPREENDIMENTO,
        {Inscricao.Status.ATIVA},
        False,
    ),
    'validar': (
        {Execucao.Status.AGUARDANDO},
        Execucao.Status.CONCLUIDA,
        DONO,
        {Inscricao.Status.ATIVA, Inscricao.Status.PAUSADA},  # 3.3.3
        False,
    ),
    'devolver': (
        {Execucao.Status.AGUARDANDO},
        Execucao.Status.DEVOLVIDA,
        DONO,
        {Inscricao.Status.ATIVA, Inscricao.Status.PAUSADA},
        True,  # comentário obrigatório (EXE-06)
    ),
    'reabrir': (  # EXE-07 (S): volta a Pendente, com motivo
        {Execucao.Status.CONCLUIDA},
        Execucao.Status.PENDENTE,
        DONO,
        {Inscricao.Status.ATIVA, Inscricao.Status.PAUSADA},
        True,
    ),
}

# Linha do histórico gravada por cada ação (3.4).
ACAO_HISTORICO = {
    'marcar': HistoricoExecucao.Acao.MARCADA,
    'desfazer': HistoricoExecucao.Acao.DESFEITA,
    'validar': HistoricoExecucao.Acao.VALIDADA,
    'devolver': HistoricoExecucao.Acao.DEVOLVIDA,
    'reabrir': HistoricoExecucao.Acao.REABERTA,
}


# Prazo

def calcular_prazo(atividade, disponivel_em):
    """EXE-02 (spec 3.7.1 e 3.7.2): o prazo fixo, se houver; senão, a data em que a
    atividade ficou disponível mais os dias; senão, nenhum."""
    if atividade.prazo_fixo:
        return atividade.prazo_fixo
    if atividade.dias_apos_inscricao:
        return timezone.localdate(disponivel_em) + timedelta(days=atividade.dias_apos_inscricao)
    return None


def filtro_atrasadas(hoje=None):
    """RN-07 (spec 3.2; plano 4.4): o `Q` das execuções atrasadas, para listas, F6 e F9.

    Diz o mesmo que a propriedade `Execucao.atrasada`.
    """
    hoje = hoje or timezone.localdate()
    return (
        Q(liberada_em__isnull=False, prazo__isnull=False, prazo__lt=hoje)
        & ~Q(status=Execucao.Status.CONCLUIDA)
        & ~Q(inscricao__status=Inscricao.Status.PAUSADA)
    )


def adiar_prazos(inscricao, pausada_em, reativada_em):
    """INS-08 e EXE-02 (spec 3.7.4 e 3.7.5): adia o prazo em dias das execuções liberadas
    e não concluídas pelos dias de calendário da pausa (pausar e reativar no mesmo dia adia
    0; plano 4.3). O prazo fixo não é adiado (decisão 7.2). Várias pausas se somam em
    `dias_adiados` (plano 2.1)."""
    dias = (timezone.localdate(reativada_em) - timezone.localdate(pausada_em)).days
    if dias <= 0:
        return
    execucoes = list(
        inscricao.execucoes
        .filter(liberada_em__isnull=False, prazo__isnull=False,
                atividade__prazo_fixo__isnull=True,
                atividade__dias_apos_inscricao__isnull=False)
        .exclude(status=Execucao.Status.CONCLUIDA)
    )
    for execucao in execucoes:
        execucao.prazo += timedelta(days=dias)
        execucao.dias_adiados += dias
    Execucao.objects.bulk_update(execucoes, ['prazo', 'dias_adiados'])


# Quem é quem

def e_conta_do_empreendimento(usuario, execucao):
    """RN-05: a conta do empreendimento da inscrição."""
    return (
        usuario.is_authenticated
        and usuario.papel == Usuario.Papel.EMPREENDEDOR
        and execucao.inscricao.empreendimento.representante_id == usuario.pk
    )


# Ver

def execucoes_visiveis(usuario):
    """Spec 3.9: as execuções que cada papel vê.

    A conta do empreendimento vê só as liberadas das próprias inscrições; o professor, as
    das inscrições das trilhas que vê; a IS, todas; o admin, nenhuma (RN-16).
    """
    if not usuario.is_authenticated:
        return Execucao.objects.none()
    if usuario.papel == Usuario.Papel.IS:
        return Execucao.objects.all()
    if usuario.papel == Usuario.Papel.PROFESSOR:
        return Execucao.objects.filter(inscricao__trilha__in=regras.trilhas_visiveis(usuario))
    if usuario.papel == Usuario.Papel.EMPREENDEDOR:
        return Execucao.objects.filter(
            inscricao__empreendimento__representante=usuario, liberada_em__isnull=False,
        )
    return Execucao.objects.none()


def exigir_visao(usuario, execucao):
    """Plano, seção 6: a execução oculta não existe para o empreendimento (404, sem o
    título, A-07); para os outros, quem não vê a execução recebe 403 (Art. 3.3)."""
    if execucoes_visiveis(usuario).filter(pk=execucao.pk).exists():
        return
    if e_conta_do_empreendimento(usuario, execucao):
        raise Http404
    raise PermissionDenied


# Transições

def verificar(execucao, usuario, acao):
    """Spec 3.3 e plano 4.2: recusa, nesta ordem, por quem, oculta, atividade arquivada,
    inscrição e status. O texto obrigatório é conferido em `executar`."""
    origens, _, quem, status_inscricao, _ = TRANSICOES_EXECUCAO[acao]

    if quem == EMPREENDIMENTO and not e_conta_do_empreendimento(usuario, execucao):
        raise PermissionDenied  # RN-05, A-08
    if quem == DONO and not regras.e_dono(usuario, execucao.inscricao.trilha):
        raise PermissionDenied  # RN-04, A-11
    if quem == EMPREENDIMENTO and not execucao.liberada:
        raise Http404  # A-07: para o empreendimento, a oculta não existe
    if execucao.atividade.arquivada_em is not None:
        raise RegraViolada('A atividade foi arquivada; esta execução não muda mais.')  # A-27
    if execucao.inscricao.status not in status_inscricao:
        if execucao.inscricao.status == Inscricao.Status.PAUSADA:
            raise RegraViolada('A inscrição está pausada.')  # A-06, INS-08
        raise RegraViolada('A inscrição está encerrada; esta execução não muda mais.')
    if execucao.status not in origens:
        raise RegraViolada('Esta ação não é permitida para o status atual.')  # 3.3.5


@transaction.atomic
def executar(execucao, usuario, acao, texto=''):
    """EXE-03, EXE-04, EXE-08: muda o status e grava uma linha no histórico.

    A execução é relida travada (`select_for_update`): dois cliques não marcam duas vezes.
    """
    execucao = (
        Execucao.objects.select_for_update()
        .select_related('atividade', 'inscricao__empreendimento', 'inscricao__trilha')
        .get(pk=execucao.pk)
    )
    verificar(execucao, usuario, acao)
    _, destino, _, _, exige_texto = TRANSICOES_EXECUCAO[acao]
    texto = limpar_html(texto) if exige_texto else ''  # RN-19: limpo antes de gravar
    if exige_texto and texto_vazio(texto):
        raise RegraViolada('Escreva o comentário.' if acao == 'devolver' else 'Escreva o motivo.')  # A-10, A-12
    if acao == 'marcar' and not execucao.atividade.exige_validacao:
        destino = Execucao.Status.CONCLUIDA  # 3.3, A-05
    execucao.status = destino
    execucao.save(update_fields=['status'])
    HistoricoExecucao.objects.create(
        execucao=execucao, acao=ACAO_HISTORICO[acao], autor=usuario, texto=texto,
    )
    return execucao


@transaction.atomic
def liberar(execucao, usuario):
    """EXE-12, RN-17 (spec 3.6; plano 4.2): o dono libera a execução oculta de uma inscrição.

    Recusa, nesta ordem: quem não é dono (A-16), atividade arquivada (A-27), execução já
    liberada, que não volta a oculta (A-17), e inscrição que não está ativa (decisão 7.1, A-18).
    O prazo conta da data da liberação (A-15).
    """
    execucao = (
        Execucao.objects.select_for_update()
        .select_related('atividade', 'inscricao__trilha')
        .get(pk=execucao.pk)
    )
    if not regras.e_dono(usuario, execucao.inscricao.trilha):
        raise PermissionDenied
    if execucao.atividade.arquivada_em is not None:
        raise RegraViolada('A atividade foi arquivada; esta execução não muda mais.')
    if execucao.liberada:
        raise RegraViolada('Esta atividade já está liberada para este empreendimento.')
    if execucao.inscricao.status != Inscricao.Status.ATIVA:
        if execucao.inscricao.status == Inscricao.Status.PAUSADA:
            raise RegraViolada('A inscrição está pausada. Libere depois que a Incubadora Social reativá-la.')
        raise RegraViolada('A inscrição está encerrada; esta execução não muda mais.')
    agora = timezone.now()
    execucao.liberada_em = agora
    execucao.prazo = calcular_prazo(execucao.atividade, agora)
    execucao.save(update_fields=['liberada_em', 'prazo'])
    HistoricoExecucao.objects.create(
        execucao=execucao, acao=HistoricoExecucao.Acao.LIBERADA, autor=usuario,
    )
    return execucao


# Consultas (plano, 4.5)

def consideradas(execucoes):
    """3.1.6 e 3.5.2: só as liberadas, de atividades não arquivadas."""
    return execucoes.filter(liberada_em__isnull=False, atividade__arquivada_em__isnull=True)


def progresso(inscricao):
    """EXE-09 (3.5): `(concluidas, total)` das obrigatórias consideradas; `None` sem obrigatória.

    Aguardando validação ainda não conta (RN-06); ocultas e arquivadas ficam fora (RN-17).
    """
    obrigatorias = consideradas(inscricao.execucoes.all()).filter(atividade__obrigatoria=True)
    total = obrigatorias.count()
    if not total:
        return None
    return obrigatorias.filter(status=Execucao.Status.CONCLUIDA).count(), total


def anotar_progresso(inscricoes):
    """O mesmo cálculo de `progresso`, numa consulta só, para listas (plano 4.5).

    Anota `progresso_concluidas` e `progresso_total` em cada inscrição.
    """
    obrigatoria = Q(
        execucoes__liberada_em__isnull=False,
        execucoes__atividade__arquivada_em__isnull=True,
        execucoes__atividade__obrigatoria=True,
    )
    return inscricoes.annotate(
        progresso_total=Count('execucoes', filter=obrigatoria),
        progresso_concluidas=Count(
            'execucoes', filter=obrigatoria & Q(execucoes__status=Execucao.Status.CONCLUIDA),
        ),
    )


def trilhas_do_dono(usuario):
    """RN-04: as trilhas de que o usuário é dono, no mesmo critério de `regras.e_dono`."""
    if not usuario.is_authenticated:
        return Trilha.objects.none()
    dono = Q(etapa='', usuario_criador=usuario)
    if regras.e_is(usuario):
        dono |= ~Q(etapa='')
    return Trilha.objects.filter(dono)


def _ultima(acao):
    return (
        HistoricoExecucao.objects
        .filter(execucao=OuterRef('pk'), acao=acao)
        .order_by('-em', '-id')
    )


def fila_validacao(usuario):
    """EXE-11 (spec 3.8.3): aguardando validação nas trilhas do dono, da marcação mais
    antiga para a mais nova. Só inscrições ativas ou pausadas, as únicas em que se valida
    (3.3.3). A data da marcação vem do histórico, sem campo novo (plano 4.5)."""
    return (
        consideradas(Execucao.objects)
        .filter(
            status=Execucao.Status.AGUARDANDO,
            inscricao__trilha__in=trilhas_do_dono(usuario),
            inscricao__status__in=regras.STATUS_EM_ANDAMENTO,
        )
        .annotate(marcada_em=Subquery(_ultima(HistoricoExecucao.Acao.MARCADA).values('em')[:1]))
        .select_related('atividade', 'inscricao__empreendimento', 'inscricao__trilha')
        .order_by('marcada_em', 'pk')
    )


def inscricao_do_filtro_da_fila(usuario, valor):
    """F6 (spec 3.2.4; plano 3): a inscrição do filtro `?inscricao=` da fila, se for de
    trilha de que o usuário é dono; senão, None, e o filtro é ignorado."""
    if not str(valor or '').isdigit():
        return None
    return (
        Inscricao.objects
        .filter(pk=int(valor), trilha__in=trilhas_do_dono(usuario))
        .select_related('empreendimento', 'trilha')
        .first()
    )


def acoes_disponiveis(execucao, usuario):
    """As ações que o usuário pode fazer agora na execução, para mostrar os botões."""
    disponiveis = []
    for acao in TRANSICOES_EXECUCAO:
        try:
            verificar(execucao, usuario, acao)
        except (PermissionDenied, Http404, RegraViolada):
            continue
        disponiveis.append(acao)
    return disponiveis


def inscricao_do_empreendedor(usuario, trilha):
    """Plano, seção 6: a inscrição ativa ou pausada do empreendimento na trilha; se não
    houver, a mais recente, em leitura. None para quem não é conta de empreendimento."""
    if not usuario.is_authenticated or usuario.papel != Usuario.Papel.EMPREENDEDOR:
        return None
    inscricoes = Inscricao.objects.filter(trilha=trilha, empreendimento__representante=usuario)
    return (
        inscricoes.filter(status__in=regras.STATUS_EM_ANDAMENTO).first()
        or inscricoes.order_by('-inscrito_em', '-pk').first()
    )


def execucoes_da_inscricao_para_o_empreendimento(inscricao):
    """Spec 3.8.1: as execuções liberadas de atividades não arquivadas, em ordem."""
    return (
        consideradas(inscricao.execucoes)
        .annotate(ultima_devolucao=Subquery(
            _ultima(HistoricoExecucao.Acao.DEVOLVIDA).values('texto')[:1],
        ))
        .select_related('atividade', 'inscricao')
    )


# Filtro de "Minhas atividades" (spec 3.8.2) -> condição.
FILTROS_ATIVIDADES = {
    'pendentes': lambda: Q(status=Execucao.Status.PENDENTE),
    'devolvidas': lambda: Q(status=Execucao.Status.DEVOLVIDA),
    'concluidas': lambda: Q(status=Execucao.Status.CONCLUIDA),
    'atrasadas': filtro_atrasadas,
}


def minhas_atividades(usuario, filtro=''):
    """EXE-10 (spec 3.8.2): as execuções liberadas, de atividades não arquivadas, das
    inscrições ativas e pausadas do empreendimento, por prazo (sem prazo por último)."""
    execucoes = consideradas(Execucao.objects).filter(
        inscricao__empreendimento__representante=usuario,
        inscricao__status__in=regras.STATUS_EM_ANDAMENTO,
    )
    if filtro in FILTROS_ATIVIDADES:
        execucoes = execucoes.filter(FILTROS_ATIVIDADES[filtro]())
    return (
        execucoes
        .select_related('atividade', 'inscricao__trilha')
        .order_by(F('prazo').asc(nulls_last=True), 'inscricao__trilha__titulo', 'atividade__ordem', 'pk')
    )


def ocultas_por_inscricao(trilha):
    """Tela de liberação (plano 4.5): as inscrições ativas e pausadas da trilha e as
    execuções ocultas, de atividades não arquivadas, de cada uma (A-15)."""
    inscricoes = (
        trilha.inscricoes
        .filter(status__in=[Inscricao.Status.ATIVA, Inscricao.Status.PAUSADA])
        .select_related('empreendimento')
        .order_by('empreendimento__nome')
    )
    ocultas = (
        Execucao.objects
        .filter(inscricao__in=inscricoes, liberada_em__isnull=True,
                atividade__arquivada_em__isnull=True)
        .select_related('atividade')
    )
    por_inscricao = {}
    for execucao in ocultas:
        por_inscricao.setdefault(execucao.inscricao_id, []).append(execucao)
    return [(inscricao, por_inscricao.get(inscricao.pk, [])) for inscricao in inscricoes]
