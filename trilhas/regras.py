"""Regras das trilhas e das inscrições: quem pode e quando pode.

F3 · Trilhas (specs/F3-trilhas/spec.md, seção 3) e F4 · Inscrição e etapas
(specs/F4-inscricao/spec.md, seção 3). As views só chamam estas funções. Falta de permissão (quem) levanta `PermissionDenied`,
que vira 403; condição de estado não atendida (quando) levanta `RegraViolada`, cuja
mensagem é mostrada ao usuário.
"""

from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import BooleanField, Case, Exists, Max, OuterRef, Q, Subquery, Value, When
from django.db.models.lookups import Exact
from django.utils import timezone

from empreendimentos.models import Empreendimento
from sgis.excecoes import RegraViolada
from usuarios.models import Usuario

from . import regras_execucao
from .models import AtividadeTrilha, Execucao, Inscricao, Trilha

# Campos de atividade que podem mudar em cada estado da trilha (spec 3.5).
CAMPOS_ATIVIDADE = (
    'titulo', 'descricao', 'obrigatoria', 'exige_validacao',
    'visivel_desde_inscricao', 'prazo_fixo', 'dias_apos_inscricao',
)
CAMPOS_TEXTO_ATIVIDADE = ('titulo', 'descricao')


# Quem é quem

def e_is(usuario):
    return usuario.is_authenticated and usuario.papel == Usuario.Papel.IS


def e_dono(usuario, trilha):
    """TRL-01: a dona da trilha de etapa é a IS (papel); a da personalizada, quem a criou."""
    if trilha.e_de_etapa:
        return e_is(usuario)
    return usuario.is_authenticated and trilha.usuario_criador_id == usuario.pk


def empreendimentos_atendidos(professor):
    """Vocabulário da spec mãe: inscritos, em qualquer status, em trilhas do professor."""
    return Empreendimento.objects.filter(
        inscricoes__trilha__usuario_criador=professor,
    ).distinct()


# Ver

def trilhas_visiveis(usuario):
    """TRL-10 (spec 3.6): as trilhas que cada papel pode ver."""
    if not usuario.is_authenticated:
        return Trilha.objects.none()

    if usuario.papel == Usuario.Papel.IS:
        return Trilha.objects.all()

    if usuario.papel == Usuario.Papel.PROFESSOR:
        de_outros = (
            Q(etapa='')
            & Q(status__in=[Trilha.Status.PUBLICADA, Trilha.Status.ARQUIVADA])
            & Q(inscricoes__empreendimento__in=empreendimentos_atendidos(usuario))
        )
        return Trilha.objects.filter(
            Q(usuario_criador=usuario) | ~Q(etapa='') | de_outros,
        ).distinct()

    if usuario.papel == Usuario.Papel.EMPREENDEDOR:
        return (
            Trilha.objects
            .filter(inscricoes__empreendimento__representante=usuario)
            .exclude(status=Trilha.Status.RASCUNHO)
            .distinct()
        )

    return Trilha.objects.none()  # admin: RN-16


def pode_ver(usuario, trilha):
    """TRL-10."""
    return trilhas_visiveis(usuario).filter(pk=trilha.pk).exists()


def inscricao_pausada_do_empreendedor(usuario, trilha):
    """INS-08 (spec 3.6): identifica a pausa da inscrição do próprio empreendimento."""
    if not usuario.is_authenticated or usuario.papel != Usuario.Papel.EMPREENDEDOR:
        return False
    return Inscricao.objects.filter(
        empreendimento__representante=usuario,
        empreendimento__desativado_em__isnull=True,
        trilha=trilha,
        status=Inscricao.Status.PAUSADA,
    ).exists()


# Editar

def pode_editar(usuario, trilha):
    """TRL-07 (spec 3.3): o dono e a IS. Nunca outro professor, empreendedor ou admin."""
    return e_dono(usuario, trilha) or e_is(usuario)


def exige_confirmacao(usuario, trilha):
    """TRL-07 (spec 3.3.5, decisão 7.7): a IS confirma antes de alterar trilha de professor."""
    return (
        e_is(usuario)
        and not trilha.e_de_etapa
        and trilha.usuario_criador.papel == Usuario.Papel.PROFESSOR
    )


def exigir_edicao(usuario, trilha):
    """TRL-07 e A-14: quem não pode editar recebe 403; trilha arquivada não muda."""
    if not pode_editar(usuario, trilha):
        raise PermissionDenied
    if trilha.status == Trilha.Status.ARQUIVADA:
        raise RegraViolada('Trilha arquivada não pode ser alterada.')  # A-14


# Estados

@transaction.atomic
def publicar(trilha, usuario):
    """TRL-05: rascunho → publicada, com pelo menos uma atividade ativa (A-09, A-10).

    Publicar a Pré-incubação inscreve nela, na mesma transação, quem ficou sem etapa
    enquanto ela estava em rascunho (INS-02, 3.3.2).
    """
    exigir_edicao(usuario, trilha)
    if trilha.status != Trilha.Status.RASCUNHO:
        raise RegraViolada('Só uma trilha em rascunho pode ser publicada.')
    if not trilha.atividades.filter(arquivada_em__isnull=True).exists():
        raise RegraViolada('Acrescente pelo menos uma atividade antes de publicar.')
    trilha.status = Trilha.Status.PUBLICADA
    trilha.publicada_em = timezone.now()
    trilha.save(update_fields=['status', 'publicada_em'])
    if trilha.etapa == Trilha.Etapa.PRE_INCUBACAO:
        inscrever_pendentes_na_pre_incubacao()


def arquivar(trilha, usuario):
    """TRL-05: publicada → arquivada; só personalizada e sem inscrição ativa ou pausada (A-03, A-15)."""
    exigir_edicao(usuario, trilha)
    if trilha.e_de_etapa:
        raise RegraViolada('Trilhas de etapa não podem ser arquivadas.')
    if trilha.status != Trilha.Status.PUBLICADA:
        raise RegraViolada('Só uma trilha publicada pode ser arquivada.')
    if trilha.inscricoes.filter(
        status__in=[Inscricao.Status.ATIVA, Inscricao.Status.PAUSADA],
    ).exists():
        raise RegraViolada(
            'A trilha tem inscrições ativas ou pausadas. '
            'Peça à IS para concluí-las ou cancelá-las antes de arquivar.'
        )
    trilha.status = Trilha.Status.ARQUIVADA
    trilha.arquivada_em = timezone.now()
    trilha.save(update_fields=['status', 'arquivada_em'])


# Atividades

def campos_editaveis(trilha):
    """TRL-06 (spec 3.5): em rascunho, todos; publicada, só os textos; arquivada, nenhum (A-11)."""
    if trilha.status == Trilha.Status.RASCUNHO:
        return CAMPOS_ATIVIDADE
    if trilha.status == Trilha.Status.PUBLICADA:
        return CAMPOS_TEXTO_ATIVIDADE
    return ()


@transaction.atomic
def acrescentar_atividade(trilha, usuario, dados):
    """TRL-04, TRL-06: atividade nova entra no fim, em rascunho ou publicada (A-08, A-12).

    Na trilha publicada, os inscritos ganham a execução dela (F5, EXE-01).
    """
    exigir_edicao(usuario, trilha)
    ultima = trilha.atividades.aggregate(maior=Max('ordem'))['maior'] or 0
    campos = {campo: valor for campo, valor in dados.items() if campo in CAMPOS_ATIVIDADE}
    atividade = AtividadeTrilha.objects.create(trilha=trilha, ordem=ultima + 1, **campos)
    if trilha.status == Trilha.Status.PUBLICADA:
        criar_execucoes_da_atividade(atividade)
    return atividade


def apagar_atividade(atividade, usuario):
    """RN-10: só se apaga atividade de trilha em rascunho; depois disso, só arquivar (A-13)."""
    exigir_edicao(usuario, atividade.trilha)
    if atividade.trilha.status != Trilha.Status.RASCUNHO:
        raise RegraViolada('Atividade de trilha publicada não pode ser apagada; arquive-a.')
    atividade.delete()


def arquivar_atividade(atividade, usuario):
    """RN-10: atividade arquivada sai da trilha, mas continua no histórico de quem a fez."""
    exigir_edicao(usuario, atividade.trilha)
    if atividade.arquivada_em is not None:
        raise RegraViolada('Esta atividade já está arquivada.')
    atividade.arquivada_em = timezone.now()
    atividade.save(update_fields=['arquivada_em'])


@transaction.atomic
def mover_atividade(atividade, usuario, direcao):
    """TRL-08: troca a atividade de lugar com a vizinha, só em rascunho (A-23)."""
    trilha = atividade.trilha
    exigir_edicao(usuario, trilha)
    if trilha.status != Trilha.Status.RASCUNHO:
        raise RegraViolada('A ordem só pode ser mudada enquanto a trilha está em rascunho.')

    ativas = trilha.atividades.filter(arquivada_em__isnull=True)
    if direcao == 'cima':
        vizinha = ativas.filter(ordem__lt=atividade.ordem).order_by('-ordem').first()
    elif direcao == 'baixo':
        vizinha = ativas.filter(ordem__gt=atividade.ordem).order_by('ordem').first()
    else:
        raise ValueError(f'Direção inválida: {direcao}')

    if vizinha is None:
        return  # já é a primeira (ou a última)
    atividade.ordem, vizinha.ordem = vizinha.ordem, atividade.ordem
    atividade.save(update_fields=['ordem'])
    vizinha.save(update_fields=['ordem'])


# F4 · Inscrição e etapas

ETAPAS_EM_ORDEM = (Trilha.Etapa.PRE_INCUBACAO, Trilha.Etapa.INCUBACAO, Trilha.Etapa.DESINCUBACAO)
STATUS_EM_ANDAMENTO = (Inscricao.Status.ATIVA, Inscricao.Status.PAUSADA)


# Consultas: a etapa é sempre calculada, nunca gravada (INS-05)

def trilhas_inscriviveis():
    """INS-01 (spec 3.1.2): só trilhas personalizadas publicadas recebem inscrição à mão."""
    return Trilha.objects.filter(etapa='', status=Trilha.Status.PUBLICADA)


def inscricao_de_etapa(empreendimento):
    """3.2.2: a inscrição ativa ou pausada em trilha de etapa, ou None."""
    return (
        empreendimento.inscricoes
        .exclude(trilha__etapa='')
        .filter(status__in=STATUS_EM_ANDAMENTO)
        .select_related('trilha')
        .first()
    )


def etapa_atual(empreendimento):
    """INS-05 e A-16: a etapa dessa inscrição; None é "sem etapa". Pausada conta como etapa."""
    inscricao = inscricao_de_etapa(empreendimento)
    return inscricao.trilha.etapa if inscricao else None


def anotar_etapa_atual(empreendimentos):
    """INS-05 na lista da F2 (A-07): a mesma etapa de `etapa_atual`, calculada na consulta.

    Acrescenta `etapa_atual` a cada empreendimento, nula quando está sem etapa, sem uma
    consulta por linha e sem gravar nada.
    """
    etapa = (
        Inscricao.objects
        .filter(empreendimento=OuterRef('pk'), status__in=STATUS_EM_ANDAMENTO)
        .exclude(trilha__etapa='')
        .values('trilha__etapa')[:1]
    )
    return empreendimentos.annotate(etapa_atual=Subquery(etapa))


def incubacao_concluida(empreendimento):
    """INS-11 (3.4.6): sem etapa, e a inscrição de etapa mais recente é a Desincubação concluída."""
    if inscricao_de_etapa(empreendimento) is not None:
        return False
    ultima = (
        empreendimento.inscricoes
        .exclude(trilha__etapa='')
        .select_related('trilha')
        .order_by('-inscrito_em', '-pk')
        .first()
    )
    return (
        ultima is not None
        and ultima.trilha.etapa == Trilha.Etapa.DESINCUBACAO
        and ultima.status == Inscricao.Status.CONCLUIDA
    )


def anotar_incubacao_concluida(empreendimentos):
    """F9 (plano, seção 3): a regra de `incubacao_concluida`, calculada na consulta.

    Acrescenta `incubacao_concluida` a cada empreendimento: sem inscrição de etapa em andamento,
    e a inscrição de etapa mais recente é a Desincubação concluída.
    """
    de_etapa = Inscricao.objects.filter(empreendimento=OuterRef('pk')).exclude(trilha__etapa='')
    ultima = de_etapa.order_by('-inscrito_em', '-pk')
    return empreendimentos.annotate(
        incubacao_concluida=Case(
            When(
                Q(~Exists(de_etapa.filter(status__in=STATUS_EM_ANDAMENTO)))
                & Q(Exact(Subquery(ultima.values('trilha__etapa')[:1]), Trilha.Etapa.DESINCUBACAO))
                & Q(Exact(Subquery(ultima.values('status')[:1]), Inscricao.Status.CONCLUIDA)),
                then=Value(True),
            ),
            default=Value(False),
            output_field=BooleanField(),
        ),
    )


def proxima_etapa(etapa):
    """3.4.2: a etapa seguinte, ou None a partir da Desincubação."""
    posicao = ETAPAS_EM_ORDEM.index(etapa)
    return ETAPAS_EM_ORDEM[posicao + 1] if posicao + 1 < len(ETAPAS_EM_ORDEM) else None


# Inscrever

@transaction.atomic
def _criar_inscricao(empreendimento, trilha, inscrito_por):
    """Único ponto em que uma inscrição nasce (plano da F4, seção 4).

    Cria junto as execuções das atividades (F5, EXE-01). `inscrito_por` vazio é a
    inscrição automática (3.3.3).
    """
    inscricao = Inscricao.objects.create(
        empreendimento=empreendimento, trilha=trilha, inscrito_por=inscrito_por,
    )
    criar_execucoes_da_inscricao(inscricao)
    return inscricao


# F5 · Execuções (specs/F5-execucao/spec.md, 3.1; plano, 4.1)

def _nova_execucao(inscricao, atividade, agora):
    """3.1.3 e 3.7: liberada, com prazo, se a atividade é visível desde a inscrição;
    senão, oculta e sem prazo. Toda execução nasce Pendente (3.1.4)."""
    if atividade.visivel_desde_inscricao:
        return Execucao(
            inscricao=inscricao, atividade=atividade, liberada_em=agora,
            prazo=regras_execucao.calcular_prazo(atividade, agora),
        )
    return Execucao(inscricao=inscricao, atividade=atividade)


def criar_execucoes_da_inscricao(inscricao):
    """EXE-01 (3.1.2): uma execução para cada atividade não arquivada da trilha (A-01)."""
    agora = timezone.now()
    atividades = inscricao.trilha.atividades.filter(arquivada_em__isnull=True)
    Execucao.objects.bulk_create(
        [_nova_execucao(inscricao, atividade, agora) for atividade in atividades],
    )


def criar_execucoes_da_atividade(atividade):
    """EXE-01 (3.1.2): atividade nova de trilha publicada ganha uma execução em cada
    inscrição ativa ou pausada (A-02)."""
    agora = timezone.now()
    inscricoes = atividade.trilha.inscricoes.filter(status__in=STATUS_EM_ANDAMENTO)
    Execucao.objects.bulk_create(
        [_nova_execucao(inscricao, atividade, agora) for inscricao in inscricoes],
    )


def inscrever(empreendimento, trilha, usuario):
    """INS-01, INS-07 (spec 3.1): a IS inscreve um empreendimento ativo numa trilha
    personalizada publicada, sem duplicar uma inscrição ativa ou pausada (A-02, A-03, A-13)."""
    if not e_is(usuario):
        raise PermissionDenied
    if empreendimento.desativado_em is not None:
        raise RegraViolada('Empreendimento desativado não pode ser inscrito.')
    if not trilhas_inscriviveis().filter(pk=trilha.pk).exists():
        raise RegraViolada('Escolha uma trilha personalizada publicada.')
    if empreendimento.inscricoes.filter(trilha=trilha, status__in=STATUS_EM_ANDAMENTO).exists():
        raise RegraViolada('Este empreendimento já está inscrito nesta trilha.')
    return _criar_inscricao(empreendimento, trilha, usuario)


def trilha_pre_incubacao():
    """A trilha de etapa Pré-incubação, ou None se ela não existe."""
    return Trilha.objects.filter(etapa=Trilha.Etapa.PRE_INCUBACAO).first()


def inscrever_na_pre_incubacao(empreendimento):
    """INS-02 (3.3.1, 3.3.3): o empreendimento novo entra na Pré-incubação, sem autor (A-05).

    Só se ela estiver publicada; senão, ele fica sem etapa até a publicação (A-06).
    Devolve a inscrição nova, ou None.
    """
    trilha = trilha_pre_incubacao()
    if trilha is None or trilha.status != Trilha.Status.PUBLICADA:
        return None
    return _criar_inscricao(empreendimento, trilha, None)


def inscrever_pendentes_na_pre_incubacao():
    """INS-02 (3.3.2): ao publicar a Pré-incubação, inscreve os ativos que nunca tiveram etapa.

    Quem já passou por alguma etapa, em qualquer status, fica de fora: assim, quem
    concluiu a incubação não é reinscrito (A-07). Devolve as inscrições novas.
    """
    trilha = trilha_pre_incubacao()
    if trilha is None or trilha.status != Trilha.Status.PUBLICADA:
        return []
    pendentes = Empreendimento.objects.filter(desativado_em__isnull=True).exclude(
        pk__in=Inscricao.objects.exclude(trilha__etapa='').values('empreendimento'),
    )
    return [_criar_inscricao(empreendimento, trilha, None) for empreendimento in pendentes]


def aviso_pre_incubacao():
    """3.3.2 e A-06: o aviso à IS quando a Pré-incubação não está publicada, ou None."""
    trilha = trilha_pre_incubacao()
    if trilha is not None and trilha.status == Trilha.Status.PUBLICADA:
        return None
    nome = trilha.titulo if trilha else Trilha.Etapa.PRE_INCUBACAO.label
    return (
        f'A trilha "{nome}" não está publicada: o empreendimento ficará sem etapa '
        'e será inscrito nela quando ela for publicada.'
    )


@transaction.atomic
def inscrever_em_lote(trilha, empreendimentos, usuario):
    """INS-10 (spec 3.8): inscreve vários de uma vez numa trilha personalizada publicada.

    Os já inscritos (ativa ou pausada) e os desativados são ignorados, sem invalidar o
    lote (A-19). Devolve as listas (inscritos, ignorados).
    """
    if not e_is(usuario):
        raise PermissionDenied
    if not trilhas_inscriviveis().filter(pk=trilha.pk).exists():
        raise RegraViolada('Escolha uma trilha personalizada publicada.')
    em_andamento = set(
        trilha.inscricoes.filter(status__in=STATUS_EM_ANDAMENTO)
        .values_list('empreendimento_id', flat=True)
    )
    inscritos, ignorados = [], []
    for empreendimento in empreendimentos:
        if not empreendimento.ativo or empreendimento.pk in em_andamento:
            ignorados.append(empreendimento)
            continue
        inscritos.append(_criar_inscricao(empreendimento, trilha, usuario))
        em_andamento.add(empreendimento.pk)
    return inscritos, ignorados


# Etapas

def _travar(empreendimento):
    """Trava a linha do empreendimento até o fim da transação (INS-04, plano seção 4).

    Dois envios ao mesmo tempo esperam um pelo outro, e o segundo já vê a inscrição criada
    pelo primeiro. No SQLite o Django ignora o `select_for_update`.
    """
    return Empreendimento.objects.select_for_update().get(pk=empreendimento.pk)


def _trilha_publicada_da_etapa(etapa):
    """3.4.4 e 3.5a.1: a trilha da etapa, que precisa estar publicada."""
    trilha = Trilha.objects.filter(etapa=etapa).first()
    if trilha is None or trilha.status != Trilha.Status.PUBLICADA:
        nome = trilha.titulo if trilha else Trilha.Etapa(etapa).label
        raise RegraViolada(f'A trilha "{nome}" precisa ser publicada antes.')
    return trilha


@transaction.atomic
def avancar_etapa(empreendimento, usuario, etapa_esperada):
    """INS-03, INS-04, INS-11, RN-09 (spec 3.4): conclui a etapa atual e inscreve na seguinte.

    Todas as recusas vêm antes da primeira escrita (A-10). `etapa_esperada` é a etapa
    que a tela mostrava: um segundo clique não avança de novo. Na Desincubação, só
    conclui: a incubação está encerrada (A-12). Devolve a inscrição nova, ou None.
    """
    if not e_is(usuario):
        raise PermissionDenied
    empreendimento = _travar(empreendimento)
    if not empreendimento.ativo:
        raise RegraViolada('Empreendimento desativado não avança de etapa.')  # 3.4.7
    inscricao = inscricao_de_etapa(empreendimento)
    if inscricao is None:
        raise RegraViolada('O empreendimento está sem etapa; não há o que avançar.')
    etapa = inscricao.trilha.etapa
    if etapa != etapa_esperada:
        raise RegraViolada('A etapa mudou desde que a tela foi aberta. Confira e tente de novo.')
    if inscricao.status == Inscricao.Status.PAUSADA:
        raise RegraViolada('A inscrição na etapa atual está pausada. Reative-a antes de avançar.')
    proxima = proxima_etapa(etapa)
    trilha_proxima = _trilha_publicada_da_etapa(proxima) if proxima else None

    inscricao.status = Inscricao.Status.CONCLUIDA
    inscricao.concluido_em = timezone.now()
    inscricao.save(update_fields=['status', 'concluido_em'])
    if trilha_proxima is None:
        return None
    return _criar_inscricao(empreendimento, trilha_proxima, usuario)


@transaction.atomic
def definir_etapa(empreendimento, etapa, usuario):
    """3.5a e decisão 7.3: a IS corrige a etapa de quem está sem etapa ativa ou pausada (A-13b)."""
    if not e_is(usuario):
        raise PermissionDenied
    empreendimento = _travar(empreendimento)
    if not empreendimento.ativo:
        raise RegraViolada('Empreendimento desativado não tem a etapa definida.')  # 3.5a.3
    if inscricao_de_etapa(empreendimento) is not None:
        raise RegraViolada(
            'O empreendimento já tem uma etapa. Para corrigi-la, cancele a inscrição atual antes.'
        )
    if etapa not in ETAPAS_EM_ORDEM:
        raise RegraViolada('Escolha uma etapa válida.')
    trilha = _trilha_publicada_da_etapa(etapa)
    return _criar_inscricao(empreendimento, trilha, usuario)


# Status

# Transições permitidas (spec 3.5): ação -> (status de origem, status de destino, campo da data).
TRANSICOES_INSCRICAO = {
    'pausar': ({Inscricao.Status.ATIVA}, Inscricao.Status.PAUSADA, 'pausado_em'),
    'reativar': ({Inscricao.Status.PAUSADA}, Inscricao.Status.ATIVA, 'reativado_em'),
    'cancelar': (
        {Inscricao.Status.ATIVA, Inscricao.Status.PAUSADA},
        Inscricao.Status.CANCELADA,
        'cancelado_em',
    ),
    'concluir': ({Inscricao.Status.ATIVA}, Inscricao.Status.CONCLUIDA, 'concluido_em'),
    'desistir': ({Inscricao.Status.ATIVA}, Inscricao.Status.CANCELADA, 'cancelado_em'),  # 3.9.1
}
ACOES_COM_MOTIVO = ('pausar', 'cancelar')  # tabela de 3.5


@transaction.atomic
def alterar_status(inscricao, usuario, acao, motivo=''):
    """INS-06 (spec 3.5): só a IS muda o status; concluída e cancelada não voltam (A-14, A-15).

    Concluir à mão só vale em trilha personalizada; na de etapa, a conclusão vem do
    avanço (A-13c). Cada inscrição guarda a data mais recente de cada mudança e um único
    motivo (3.5.4).
    """
    if not e_is(usuario):
        raise PermissionDenied
    origens, destino, campo_data = TRANSICOES_INSCRICAO[acao]
    if inscricao.status not in origens:
        raise RegraViolada('Esta ação não é permitida para o status atual.')
    if acao == 'desistir':
        raise PermissionDenied  # desistir é só da conta do empreendimento (INS-12)
    if acao == 'concluir' and inscricao.trilha.e_de_etapa:
        raise RegraViolada(
            'A inscrição numa trilha de etapa só é concluída ao avançar a etapa.'
        )

    agora = timezone.now()
    if acao == 'reativar' and inscricao.pausado_em:
        # F5 (spec 3.7.4; plano 4.3): o prazo em dias é adiado pelos dias da pausa.
        regras_execucao.adiar_prazos(inscricao, inscricao.pausado_em, agora)
    inscricao.status = destino
    setattr(inscricao, campo_data, agora)
    campos = ['status', campo_data]
    if acao == 'cancelar':
        inscricao.cancelado_por = usuario  # 3.5.5: a IS
        campos.append('cancelado_por')
    motivo = motivo.strip()
    if acao in ACOES_COM_MOTIVO and motivo:
        inscricao.motivo = motivo
        campos.append('motivo')
    inscricao.save(update_fields=campos)


def pode_desistir(usuario, inscricao):
    """INS-12, RN-18 (spec 3.9; plano 11.4): a conta do empreendimento, em trilha
    personalizada, com a inscrição ativa. Os templates usam para mostrar o botão."""
    origens = TRANSICOES_INSCRICAO['desistir'][0]
    return (
        usuario.is_authenticated
        and usuario.papel == Usuario.Papel.EMPREENDEDOR
        and inscricao.empreendimento.representante_id == usuario.pk
        and not inscricao.trilha.e_de_etapa
        and inscricao.status in origens
    )


def desistir(inscricao, usuario):
    """INS-12 (spec 3.9): a conta do empreendimento desiste; a inscrição fica cancelada,
    com quem cancelou. Recusa: outra conta (A-23), trilha de etapa (A-22, RN-18) e status
    fora das origens (A-24). O motivo não muda (3.9.3)."""
    if not (
        usuario.is_authenticated
        and usuario.papel == Usuario.Papel.EMPREENDEDOR
        and inscricao.empreendimento.representante_id == usuario.pk
    ):
        raise PermissionDenied
    if inscricao.trilha.e_de_etapa:
        raise RegraViolada('Não é possível desistir de uma trilha de etapa.')
    origens, destino, campo_data = TRANSICOES_INSCRICAO['desistir']
    if inscricao.status not in origens:
        raise RegraViolada('Só é possível desistir de uma inscrição ativa.')
    inscricao.status = destino
    setattr(inscricao, campo_data, timezone.now())
    inscricao.cancelado_por = usuario
    inscricao.save(update_fields=['status', campo_data, 'cancelado_por'])
    return inscricao
