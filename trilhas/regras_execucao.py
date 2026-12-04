"""Regras das execuções: prazo, transições, liberação e consultas.

F5 · Execução e validação (specs/F5-execucao/spec.md, seção 3; plano, seção 4). As views
só chamam estas funções. Falta de permissão (quem) levanta `PermissionDenied`, que vira
403; execução oculta, para o empreendimento, levanta `Http404` (A-07); condição não
atendida (quando) levanta `RegraViolada`, cuja mensagem é mostrada ao usuário.
"""

from datetime import timedelta

from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import Http404
from django.utils import timezone

from sgis.excecoes import RegraViolada
from usuarios.models import Usuario

from . import regras
from .models import Execucao, HistoricoExecucao, Inscricao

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
}

# Linha do histórico gravada por cada ação (3.4).
ACAO_HISTORICO = {
    'marcar': HistoricoExecucao.Acao.MARCADA,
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
    _, destino, _, _, _ = TRANSICOES_EXECUCAO[acao]
    if acao == 'marcar' and not execucao.atividade.exige_validacao:
        destino = Execucao.Status.CONCLUIDA  # 3.3, A-05
    execucao.status = destino
    execucao.save(update_fields=['status'])
    HistoricoExecucao.objects.create(
        execucao=execucao, acao=ACAO_HISTORICO[acao], autor=usuario, texto=texto,
    )
    return execucao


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
        inscricao.execucoes
        .filter(liberada_em__isnull=False, atividade__arquivada_em__isnull=True)
        .select_related('atividade')
    )
