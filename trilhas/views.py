from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.http import HttpResponseNotAllowed
from django.views.decorators.http import require_http_methods, require_POST

from banners import regras as regras_banners
from empreendimentos.models import Empreendimento
from sgis.confirmacao import pagina_de_confirmacao
from sgis.paginacao import paginar
from usuarios.decorators import papel_requerido
from usuarios.models import Usuario

from . import regras, regras_execucao, regras_painel
from .forms import (
    AtividadeForm,
    AtividadeTextoForm,
    ComentarioExecucaoForm,
    FiltroAtividadesForm,
    FiltroPainelForm,
    DefinirEtapaForm,
    InscricaoForm,
    InscricaoLoteForm,
    TrilhaForm,
)
from .models import AtividadeTrilha, Execucao, Inscricao, Trilha
from .regras import RegraViolada


@papel_requerido(Usuario.Papel.PROFESSOR)
def minhas_trilhas_view(request):
    """TRL-10 (spec 3.6): as trilhas do professor, as de etapa e as de outros nos empreendimentos que atende."""
    visiveis = regras.trilhas_visiveis(request.user).select_related('usuario_criador')
    # F11, 3.6: as trilhas do próprio professor crescem com o uso; as outras seções, não.
    pagina, parametros = paginar(request, visiveis.filter(usuario_criador=request.user).order_by('-id'))
    return render(request, 'trilhas/minhas_trilhas.html', {
        'minhas': pagina,
        'pagina': pagina,
        'parametros': parametros,
        'de_etapa': visiveis.exclude(etapa='').order_by('id'),
        'de_outros': (
            visiveis.filter(etapa='').exclude(usuario_criador=request.user).order_by('titulo')
        ),
    })


@papel_requerido(Usuario.Papel.PROFESSOR, Usuario.Papel.IS)
def criar_trilha_view(request):
    """A-01, A-03, A-04: professor ou IS cria trilha personalizada; etapa, status e dono vêm do servidor."""
    form = TrilhaForm(request.POST or None)

    if request.method == 'POST' and form.is_valid():
        trilha = form.save(commit=False)
        trilha.usuario_criador = request.user
        trilha.save()
        messages.success(request, f'Trilha "{trilha.titulo}" criada em rascunho.')
        return redirect('trilhas:detalhe', pk=trilha.pk)

    return render(request, 'trilhas/criar_trilha.html', {'form': form})


@login_required
def detalhe_trilha_view(request, pk):
    """TRL-10: dados, estado e atividades da trilha, para quem pode vê-la (senão, 403)."""
    trilha = get_object_or_404(Trilha.objects.select_related('usuario_criador'), pk=pk)
    if not regras.pode_ver(request.user, trilha):
        raise PermissionDenied

    contexto_empreendedor = {}
    if request.user.papel == Usuario.Papel.EMPREENDEDOR:
        # F5 (spec 3.8.1, plano 6): o empreendedor vê as execuções liberadas da inscrição
        # dele, em vez das atividades. Substitui o filtro da decisão 11.8 do plano da F3.
        atividades = []
        inscricao = regras_execucao.inscricao_do_empreendedor(request.user, trilha)
        execucoes = (
            regras_execucao.execucoes_da_inscricao_para_o_empreendimento(inscricao)
            if inscricao else []
        )
        contexto_empreendedor = {
            'visao_empreendedor': True,
            'inscricao': inscricao,
            'progresso': regras_execucao.progresso(inscricao) if inscricao else None,
            'execucoes': [
                (execucao, 'marcar' in regras_execucao.acoes_disponiveis(execucao, request.user))
                for execucao in execucoes
            ],
        }
    else:
        atividades = list(trilha.atividades.all())
    pode_editar = (
        regras.pode_editar(request.user, trilha)
        and trilha.status != Trilha.Status.ARQUIVADA
    )
    return render(request, 'trilhas/detalhe.html', {
        **contexto_empreendedor,
        'trilha': trilha,
        'ativas': [a for a in atividades if a.arquivada_em is None],
        'arquivadas': [a for a in atividades if a.arquivada_em is not None],
        'inscricao_pausada': regras.inscricao_pausada_do_empreendedor(request.user, trilha),
        'pode_editar': pode_editar,
        # F5 (EXE-12, plano 6): só o dono libera, e só há o que liberar depois de publicar.
        'pode_liberar': (regras.e_dono(request.user, trilha)
                         and trilha.status != Trilha.Status.RASCUNHO),
        'exige_confirmacao': regras.exige_confirmacao(request.user, trilha),
        'pode_publicar': pode_editar and trilha.status == Trilha.Status.RASCUNHO,
        'pode_arquivar': (
            pode_editar and not trilha.e_de_etapa
            and trilha.status == Trilha.Status.PUBLICADA
        ),
    })


def _falta_confirmacao(request, trilha):
    """A-18 (spec 3.3.5, decisão 7.7): a IS só altera trilha de professor depois de confirmar."""
    return (
        request.method == 'POST'
        and regras.exige_confirmacao(request.user, trilha)
        and request.POST.get('confirmar') != '1'
    )


def _confirmar_na_trilha(request, trilha, *, titulo, acontece, irreversivel, botao, perigo=True):
    """F11, 3.3.3: confirmação de uma ação sobre a trilha. Se a IS mexe na trilha de um
    professor (A-18, TRL-07), a página diz de quem é a trilha e o POST leva `confirmar=1`,
    que o servidor continua exigindo."""
    alheia = regras.exige_confirmacao(request.user, trilha)
    return pagina_de_confirmacao(
        request, modelo='trilhas/confirmar_acao.html',
        titulo=titulo, acontece=acontece, irreversivel=irreversivel, botao=botao, perigo=perigo,
        aviso=(
            f'Esta trilha é de {trilha.usuario_criador.nome}. Você está alterando como '
            'Incubadora Social; o professor continua sendo o dono.'
        ) if alheia else '',
        ocultos=[('confirmar', '1')] if alheia else [],
        voltar_url=reverse('trilhas:detalhe', args=[trilha.pk]), voltar_rotulo=trilha.titulo,
    )


@login_required
def editar_trilha_view(request, pk):
    """TRL-06, TRL-07: título e descrição, pelo dono ou pela IS (A-14, A-16, A-17, A-19)."""
    trilha = get_object_or_404(Trilha, pk=pk)
    try:
        regras.exigir_edicao(request.user, trilha)
    except RegraViolada as erro:
        messages.error(request, str(erro))
        return redirect('trilhas:detalhe', pk=trilha.pk)

    form = TrilhaForm(request.POST or None, instance=trilha)
    falta_confirmacao = _falta_confirmacao(request, trilha)
    if request.method == 'POST' and form.is_valid() and not falta_confirmacao:
        form.save()
        messages.success(request, 'Trilha atualizada.')
        return redirect('trilhas:detalhe', pk=trilha.pk)

    return render(request, 'trilhas/criar_trilha.html', {
        'form': form,
        'trilha': trilha,
        'exige_confirmacao': regras.exige_confirmacao(request.user, trilha),
        'confirmacao_faltando': falta_confirmacao,
    })


# Ações de estado da trilha: nome da rota -> (função de regras.py, mensagem de sucesso).
ACOES_TRILHA = {
    'publicar': (regras.publicar, 'Trilha publicada.'),
    'arquivar': (regras.arquivar, 'Trilha arquivada.'),
}

# F11, 3.3.3: o texto da confirmação de cada ação. Só arquivar está na lista de 3.3.3; publicar
# só pede confirmação quando a IS altera a trilha de um professor (A-18).
CONFIRMACOES_TRILHA = {
    'publicar': {
        'titulo': 'Publicar trilha',
        'acontece': 'A trilha "{titulo}" fica publicada, e a IS pode inscrever empreendimentos nela.',
        'irreversivel': 'A trilha publicada não volta a ser rascunho; depois disso, atividades só são arquivadas.',
        'botao': 'Publicar trilha', 'perigo': False,
    },
    'arquivar': {
        'titulo': 'Arquivar trilha',
        'acontece': 'A trilha "{titulo}" é arquivada e não poderá mais ser alterada.',
        'irreversivel': 'O arquivamento não pode ser desfeito.',
        'botao': 'Arquivar trilha', 'perigo': True,
    },
}


def _confirmar_acao_trilha(request, trilha, acao):
    textos = dict(CONFIRMACOES_TRILHA[acao])
    textos['acontece'] = textos['acontece'].format(titulo=trilha.titulo)
    return _confirmar_na_trilha(request, trilha, **textos)


@require_http_methods(['GET', 'POST'])
@login_required
def acao_trilha_view(request, pk, acao):
    """TRL-05: publicar (A-09, A-10) ou arquivar (A-03, A-15) a trilha. F11, 3.3.3: o GET de
    arquivar mostra a confirmação."""
    trilha = get_object_or_404(Trilha.objects.select_related('usuario_criador'), pk=pk)
    funcao, sucesso = ACOES_TRILHA[acao]
    if request.method == 'GET':
        if acao != 'arquivar':
            return HttpResponseNotAllowed(['POST'])
        try:
            regras.exigir_edicao(request.user, trilha)
        except RegraViolada as erro:
            messages.error(request, str(erro))
            return redirect('trilhas:detalhe', pk=trilha.pk)
        return _confirmar_acao_trilha(request, trilha, acao)
    if _falta_confirmacao(request, trilha):
        return _confirmar_acao_trilha(request, trilha, acao)
    try:
        funcao(trilha, request.user)
    except RegraViolada as erro:
        messages.error(request, str(erro))
    else:
        messages.success(request, sucesso)
    return redirect('trilhas:detalhe', pk=trilha.pk)


@login_required
def criar_atividade_view(request, pk):
    """TRL-04, TRL-06: nova atividade no fim da trilha, em rascunho ou publicada (A-05 a A-08, A-12)."""
    trilha = get_object_or_404(Trilha, pk=pk)
    try:
        regras.exigir_edicao(request.user, trilha)
    except RegraViolada as erro:
        messages.error(request, str(erro))
        return redirect('trilhas:detalhe', pk=trilha.pk)

    form = AtividadeForm(request.POST or None)
    falta_confirmacao = _falta_confirmacao(request, trilha)
    if request.method == 'POST' and form.is_valid() and not falta_confirmacao:
        try:
            regras.acrescentar_atividade(trilha, request.user, form.cleaned_data)
        except RegraViolada as erro:
            messages.error(request, str(erro))
        else:
            messages.success(request, 'Atividade acrescentada.')
        return redirect('trilhas:detalhe', pk=trilha.pk)

    return render(request, 'trilhas/atividade_form.html', {
        'form': form,
        'trilha': trilha,
        'exige_confirmacao': regras.exige_confirmacao(request.user, trilha),
        'confirmacao_faltando': falta_confirmacao,
    })


@login_required
def editar_atividade_view(request, pk):
    """TRL-06: em rascunho, tudo; com a trilha publicada, só os textos (A-11)."""
    atividade = get_object_or_404(AtividadeTrilha.objects.select_related('trilha'), pk=pk)
    trilha = atividade.trilha
    try:
        regras.exigir_edicao(request.user, trilha)
    except RegraViolada as erro:
        messages.error(request, str(erro))
        return redirect('trilhas:detalhe', pk=trilha.pk)

    classe = AtividadeForm if trilha.status == Trilha.Status.RASCUNHO else AtividadeTextoForm
    form = classe(request.POST or None, instance=atividade)
    falta_confirmacao = _falta_confirmacao(request, trilha)
    if request.method == 'POST' and form.is_valid() and not falta_confirmacao:
        form.save()
        messages.success(request, 'Atividade atualizada.')
        return redirect('trilhas:detalhe', pk=trilha.pk)

    return render(request, 'trilhas/atividade_form.html', {
        'form': form,
        'trilha': trilha,
        'atividade': atividade,
        'exige_confirmacao': regras.exige_confirmacao(request.user, trilha),
        'confirmacao_faltando': falta_confirmacao,
    })


# Ações sobre uma atividade: nome -> (função de regras.py, mensagem de sucesso, descrição).
ACOES_ATIVIDADE = {
    'apagar': (regras.apagar_atividade, 'Atividade apagada.', 'apagar a atividade'),
    'arquivar': (regras.arquivar_atividade, 'Atividade arquivada.', 'arquivar a atividade'),
}

# F11, 3.3.3: textos da confirmação de apagar e arquivar atividade.
CONFIRMACOES_ATIVIDADE = {
    'apagar': {
        'titulo': 'Apagar atividade',
        'acontece': 'A atividade "{atividade}" é apagada da trilha "{trilha}".',
        'irreversivel': 'A atividade apagada não pode ser recuperada.',
        'botao': 'Apagar atividade',
    },
    'arquivar': {
        'titulo': 'Arquivar atividade',
        'acontece': 'A atividade "{atividade}" sai da trilha "{trilha}", mas continua no histórico de quem já a fez.',
        'irreversivel': 'O arquivamento não pode ser desfeito.',
        'botao': 'Arquivar atividade',
    },
}


@require_http_methods(['GET', 'POST'])
@login_required
def acao_atividade_view(request, pk, acao):
    """RN-10: apagar só em rascunho; depois disso, arquivar (A-13). F11, 3.3.3: o GET confirma."""
    atividade = get_object_or_404(AtividadeTrilha.objects.select_related('trilha'), pk=pk)
    trilha = atividade.trilha
    funcao, sucesso, descricao = ACOES_ATIVIDADE[acao]
    if request.method == 'GET' or _falta_confirmacao(request, trilha):
        if request.method == 'GET':
            try:
                regras.exigir_edicao(request.user, trilha)
            except RegraViolada as erro:
                messages.error(request, str(erro))
                return redirect('trilhas:detalhe', pk=trilha.pk)
        textos = dict(CONFIRMACOES_ATIVIDADE[acao])
        textos['acontece'] = textos['acontece'].format(atividade=atividade.titulo, trilha=trilha.titulo)
        return _confirmar_na_trilha(request, trilha, **textos)
    try:
        funcao(atividade, request.user)
    except RegraViolada as erro:
        messages.error(request, str(erro))
    else:
        messages.success(request, sucesso)
    return redirect('trilhas:detalhe', pk=trilha.pk)


@require_POST
@login_required
def mover_atividade_view(request, pk, direcao):
    """TRL-08: sobe ou desce a atividade na trilha, só em rascunho (A-23)."""
    atividade = get_object_or_404(AtividadeTrilha.objects.select_related('trilha'), pk=pk)
    trilha = atividade.trilha
    if _falta_confirmacao(request, trilha):
        sentido = 'para cima' if direcao == 'cima' else 'para baixo'
        return _confirmar_na_trilha(
            request, trilha, titulo='Mover atividade',
            acontece=f'A atividade "{atividade.titulo}" vai {sentido} na trilha "{trilha.titulo}".',
            irreversivel='Nada: a ordem pode ser trocada de novo.', botao='Mover atividade', perigo=False,
        )
    try:
        regras.mover_atividade(atividade, request.user, direcao)
    except RegraViolada as erro:
        messages.error(request, str(erro))
    return redirect('trilhas:detalhe', pk=trilha.pk)


# Filtro por tipo na lista de todas as trilhas: valor do parâmetro -> (rótulo, filtro).
FILTROS_TIPO = {
    'etapa': ('De etapa', ~Q(etapa='')),
    'personalizada': ('Personalizadas', Q(etapa='')),
}


@papel_requerido(Usuario.Papel.IS)
def todas_trilhas_view(request):
    """TRL-10: IS vê todas as trilhas, com filtros por tipo e por estado."""
    trilhas = Trilha.objects.select_related('usuario_criador').order_by('-id')

    tipo = request.GET.get('tipo', '')
    if tipo in FILTROS_TIPO:
        trilhas = trilhas.filter(FILTROS_TIPO[tipo][1])
    else:
        tipo = ''

    estado = request.GET.get('estado', '')
    if estado in Trilha.Status.values:
        trilhas = trilhas.filter(status=estado)
    else:
        estado = ''

    pagina, parametros = paginar(request, trilhas)  # F11, 3.6
    return render(request, 'trilhas/todas_trilhas.html', {
        'trilhas': pagina,
        'pagina': pagina,
        'parametros': parametros,
        'filtrado': bool(tipo or estado),
        'tipos': [(valor, rotulo) for valor, (rotulo, _) in FILTROS_TIPO.items()],
        'tipo_atual': tipo,
        'estados': Trilha.Status.choices,
        'estado_atual': estado,
    })


@papel_requerido(Usuario.Papel.IS)
def inscricoes_view(request):
    """INS-01: IS lista as inscrições e inscreve empreendimentos em trilhas personalizadas."""
    form = InscricaoForm(request.POST or None)

    if request.method == 'POST' and form.is_valid():
        try:
            inscricao = regras.inscrever(
                form.cleaned_data['empreendimento'], form.cleaned_data['trilha'], request.user,
            )
        except RegraViolada as erro:
            messages.error(request, str(erro))
        else:
            messages.success(
                request,
                f'{inscricao.empreendimento} inscrito na trilha "{inscricao.trilha}".',
            )
        return redirect('trilhas:inscricoes')

    inscricoes = (
        Inscricao.objects
        .select_related('empreendimento', 'trilha', 'inscrito_por')
        .order_by('-inscrito_em')
    )
    pagina, parametros = paginar(request, inscricoes)  # F11, 3.6
    return render(request, 'trilhas/inscricoes.html', {
        'form': form,
        'inscricoes': pagina,
        'pagina': pagina,
        'parametros': parametros,
    })


def _quantos(numero, palavra):
    return f'{numero} {palavra}{"" if numero == 1 else "s"}'


@papel_requerido(Usuario.Papel.IS)
def inscricoes_lote_view(request):
    """INS-10 (spec 3.8): inscreve vários empreendimentos numa trilha e conta os ignorados (A-19)."""
    form = InscricaoLoteForm(request.POST or None)

    if request.method == 'POST' and form.is_valid():
        try:
            inscritos, ignorados = regras.inscrever_em_lote(
                form.cleaned_data['trilha'], form.cleaned_data['empreendimentos'], request.user,
            )
        except RegraViolada as erro:
            messages.error(request, str(erro))
        else:
            messages.success(
                request,
                f'{_quantos(len(inscritos), "inscrito")}, {_quantos(len(ignorados), "ignorado")} '
                f'na trilha "{form.cleaned_data["trilha"]}".',
            )
        return redirect('trilhas:inscricoes_lote')

    marcados = {str(valor) for valor in form['empreendimentos'].value() or []}
    return render(request, 'trilhas/inscricoes_lote.html', {
        'form': form,
        # A tela lista só os ativos (A-11 da F2); o campo aceita todos (plano, seção 5).
        'ativos': Empreendimento.objects.filter(desativado_em__isnull=True).order_by('nome'),
        'marcados': marcados,
    })


# F11, 3.3.3: concluir e cancelar inscrição pedem confirmação; pausar e reativar, não.
CONFIRMACOES_INSCRICAO = {
    'concluir': {
        'titulo': 'Concluir inscrição',
        'acontece': 'A inscrição de {empreendimento} na trilha "{trilha}" fica concluída.',
        'irreversivel': 'A inscrição concluída não volta a ficar ativa.',
        'botao': 'Concluir inscrição', 'perigo': False,
    },
    'cancelar': {
        'titulo': 'Cancelar inscrição',
        'acontece': 'A inscrição de {empreendimento} na trilha "{trilha}" é cancelada. O histórico é mantido.',
        'irreversivel': 'A inscrição cancelada não volta a ficar ativa.',
        'botao': 'Cancelar inscrição', 'perigo': True,
        'campos': [('motivo', 'Motivo (opcional)')],
    },
}


@require_http_methods(['GET', 'POST'])
@papel_requerido(Usuario.Papel.IS)
def alterar_inscricao_view(request, pk, acao):
    """INS-06: IS pausa, reativa, cancela ou conclui uma inscrição. O registro nunca é apagado.
    F11, 3.3.3: o GET de concluir e de cancelar mostra a confirmação."""
    inscricao = get_object_or_404(Inscricao.objects.select_related('trilha', 'empreendimento'), pk=pk)
    if request.method == 'GET':
        if acao not in CONFIRMACOES_INSCRICAO:
            return HttpResponseNotAllowed(['POST'])
        if inscricao.status not in regras.TRANSICOES_INSCRICAO[acao][0]:
            messages.error(request, f'A inscrição está {inscricao.rotulo_status.lower()}; não é possível {acao}.')
            return redirect('trilhas:inscricoes')
        textos = dict(CONFIRMACOES_INSCRICAO[acao])
        textos['acontece'] = textos['acontece'].format(
            empreendimento=inscricao.empreendimento.nome, trilha=inscricao.trilha.titulo)
        return pagina_de_confirmacao(
            request, voltar_url=reverse('trilhas:inscricoes'), voltar_rotulo='Inscrições', **textos)
    try:
        regras.alterar_status(inscricao, request.user, acao, request.POST.get('motivo', ''))
    except RegraViolada as erro:
        messages.error(request, str(erro))
    else:
        messages.success(
            request, f'Inscrição {inscricao} atualizada: {inscricao.get_status_display()}.',
        )
    return redirect('trilhas:inscricoes')


# Etapa do empreendimento (F4, 3.4 e 3.5a). Até a F2, a entrada é pela tela de inscrições (7.9).

@papel_requerido(Usuario.Papel.IS)
def etapa_view(request, pk):
    """INS-03, INS-05, INS-11: etapa atual, próxima etapa e as ações disponíveis (A-08, A-13b)."""
    empreendimento = get_object_or_404(Empreendimento, pk=pk)
    inscricao = regras.inscricao_de_etapa(empreendimento)
    proxima = regras.proxima_etapa(inscricao.trilha.etapa) if inscricao else None
    trilha_proxima = Trilha.objects.filter(etapa=proxima).first() if proxima else None
    return render(request, 'trilhas/etapa.html', {
        'empreendimento': empreendimento,
        'inscricao': inscricao,
        'proxima': Trilha.Etapa(proxima).label if proxima else None,
        'trilha_proxima': trilha_proxima,
        'proxima_publicada': (
            trilha_proxima is not None and trilha_proxima.status == Trilha.Status.PUBLICADA
        ),
        'incubacao_concluida': regras.incubacao_concluida(empreendimento),
        'form': DefinirEtapaForm() if inscricao is None else None,
    })


def _confirmar_avanco(request, empreendimento):
    """F11, 3.3.3: avançar etapa pede confirmação, que diz de qual etapa para qual."""
    inscricao = regras.inscricao_de_etapa(empreendimento)
    if inscricao is None:
        messages.error(request, 'O empreendimento está sem etapa; não há o que avançar.')
        return redirect('trilhas:etapa', pk=empreendimento.pk)
    atual = inscricao.trilha.get_etapa_display()
    proxima = regras.proxima_etapa(inscricao.trilha.etapa)
    if proxima:
        rotulo = Trilha.Etapa(proxima).label
        titulo = f'Avançar para {rotulo}'
        acontece = f'A {atual} de {empreendimento.nome} é concluída, e ele é inscrito na {rotulo}.'
    else:
        titulo = 'Encerrar a incubação'
        acontece = f'A {atual} de {empreendimento.nome} é concluída, e a incubação é encerrada.'
    return pagina_de_confirmacao(
        request, titulo=titulo, acontece=acontece, botao=titulo, perigo=False,
        irreversivel='A etapa concluída não volta a ficar ativa.',
        ocultos=[('etapa_esperada', inscricao.trilha.etapa)],
        voltar_url=reverse('trilhas:etapa', args=[empreendimento.pk]), voltar_rotulo='Etapa do empreendimento',
    )


@require_http_methods(['GET', 'POST'])
@papel_requerido(Usuario.Papel.IS)
def etapa_avancar_view(request, pk):
    """INS-03, INS-04, INS-11: avança para a etapa seguinte (A-08 a A-12, A-12b). F11, 3.3.3:
    o GET mostra a confirmação."""
    empreendimento = get_object_or_404(Empreendimento, pk=pk)
    if request.method == 'GET':
        return _confirmar_avanco(request, empreendimento)
    try:
        nova = regras.avancar_etapa(
            empreendimento, request.user, request.POST.get('etapa_esperada', ''),
        )
    except RegraViolada as erro:
        messages.error(request, str(erro))
    else:
        if nova is None:
            messages.success(request, f'Incubação de {empreendimento} concluída.')
        else:
            messages.success(request, f'{empreendimento} avançou para "{nova.trilha}".')
    return redirect('trilhas:etapa', pk=empreendimento.pk)


@require_POST
@papel_requerido(Usuario.Papel.IS)
def etapa_definir_view(request, pk):
    """3.5a: define a etapa de quem está sem etapa ativa ou pausada (A-12b, A-13b)."""
    empreendimento = get_object_or_404(Empreendimento, pk=pk)
    form = DefinirEtapaForm(request.POST)
    if not form.is_valid():
        messages.error(request, 'Escolha uma etapa válida.')
        return redirect('trilhas:etapa', pk=empreendimento.pk)
    try:
        nova = regras.definir_etapa(empreendimento, form.cleaned_data['etapa'], request.user)
    except RegraViolada as erro:
        messages.error(request, str(erro))
    else:
        messages.success(request, f'{empreendimento} inscrito em "{nova.trilha}".')
    return redirect('trilhas:etapa', pk=empreendimento.pk)


@papel_requerido(Usuario.Papel.EMPREENDEDOR)
def trilhas_inscritas_view(request):
    """INS-09: empreendedor vê inscrições do próprio empreendimento, sem as canceladas."""
    inscricoes = regras_execucao.anotar_progresso(
        Inscricao.objects
        .filter(
            empreendimento__representante=request.user,
            empreendimento__desativado_em__isnull=True,
        )
        .exclude(status=Inscricao.Status.CANCELADA)
        .select_related('empreendimento', 'trilha')
        .order_by('empreendimento__nome', '-inscrito_em')
    )
    inscricoes = list(inscricoes)
    for inscricao in inscricoes:  # F4 T8 (plano 11.6): o botão só onde pode desistir
        inscricao.pode_desistir = regras.pode_desistir(request.user, inscricao)
    return render(request, 'trilhas/trilhas_inscritas.html', {
        'inscricoes': inscricoes,
        'inscricoes_atuais': [i for i in inscricoes if i.status in regras.STATUS_EM_ANDAMENTO],
        'historico': [i for i in inscricoes if i.status == Inscricao.Status.CONCLUIDA],
    })


# F5 · Execuções (specs/F5-execucao/spec.md, 3.3 e 3.8; plano, seção 6)

def _execucao(pk):
    return get_object_or_404(
        Execucao.objects.select_related(
            'atividade', 'inscricao__empreendimento', 'inscricao__trilha__usuario_criador',
        ),
        pk=pk,
    )


# Ação -> (rótulo do botão, mensagem de sucesso, rótulo do texto ou None, para onde volta).
ACOES_EXECUCAO = {
    'marcar': ('Marcar como concluída', 'Atividade marcada como concluída.', None, 'trilha'),
    'desfazer': ('Desfazer a marcação', 'Marcação desfeita.', None, 'trilha'),
    'validar': ('Validar', 'Atividade validada.', None, 'fila'),
    'devolver': ('Devolver', 'Atividade devolvida ao empreendimento.', 'Comentário', 'fila'),
    'reabrir': ('Reabrir', 'Atividade reaberta.', 'Motivo', 'execucao'),
}


@login_required
def execucao_view(request, pk):
    """Spec 3.8.5: atividade, status, prazo e histórico da execução, para quem a vê."""
    execucao = _execucao(pk)
    regras_execucao.exigir_visao(request.user, execucao)
    return render(request, 'trilhas/execucao.html', {
        'execucao': execucao,
        'historico': execucao.historico.select_related('autor'),
        'acoes': [
            (acao, ACOES_EXECUCAO[acao][0])
            for acao in regras_execucao.acoes_disponiveis(execucao, request.user)
        ],
    })


@login_required
def execucao_acao_view(request, pk, acao):
    """EXE-04, EXE-06 (A-04 a A-13): GET mostra a confirmação ou o form; POST executa."""
    execucao = _execucao(pk)
    rotulo, sucesso, rotulo_texto, volta = ACOES_EXECUCAO[acao]
    form = None
    if rotulo_texto:
        form = ComentarioExecucaoForm(request.POST or None, rotulo=rotulo_texto)
    try:
        regras_execucao.verificar(execucao, request.user, acao)
        if request.method == 'POST' and (form is None or form.is_valid()):
            texto = form.cleaned_data['texto'] if form else ''
            regras_execucao.executar(execucao, request.user, acao, texto)
            messages.success(request, sucesso)
            if volta == 'fila':
                return redirect('trilhas:fila_validacao')
            if volta == 'execucao':
                return redirect('trilhas:execucao', pk=execucao.pk)
            return redirect('trilhas:detalhe', pk=execucao.inscricao.trilha_id)
    except RegraViolada as erro:
        messages.error(request, str(erro))
        return redirect('trilhas:execucao', pk=execucao.pk)
    return render(request, 'trilhas/execucao_acao.html', {
        'execucao': execucao, 'acao': acao, 'rotulo': rotulo, 'form': form,
    })


@papel_requerido(Usuario.Papel.PROFESSOR, Usuario.Papel.IS)
def fila_validacao_view(request):
    """EXE-11 (A-26): as execuções aguardando validação nas trilhas do dono, paginadas."""
    fila = regras_execucao.fila_validacao(request.user)
    # F6 (3.2.4): do painel, a fila de uma inscrição; a de trilha de outro dono é ignorada.
    inscricao = regras_execucao.inscricao_do_filtro_da_fila(request.user, request.GET.get('inscricao'))
    if inscricao:
        fila = fila.filter(inscricao=inscricao)
    pagina, parametros = paginar(request, fila)  # F11, 3.6
    return render(request, 'trilhas/fila_validacao.html', {
        'pagina': pagina,
        'parametros': parametros,
        'inscricao_filtrada': inscricao,
    })


@papel_requerido(Usuario.Papel.EMPREENDEDOR)
def minhas_atividades_view(request):
    """EXE-10 (A-25): as atividades liberadas do empreendimento, com filtro e paginadas."""
    form = FiltroAtividadesForm(request.GET or None)
    filtro = form.cleaned_data['filtro'] if form.is_valid() else ''
    pagina, parametros = paginar(request, regras_execucao.minhas_atividades(request.user, filtro))  # F11
    return render(request, 'trilhas/minhas_atividades.html', {
        'form': form, 'filtro': filtro, 'pagina': pagina, 'parametros': parametros,
    })


@papel_requerido(Usuario.Papel.PROFESSOR, Usuario.Papel.IS)
def liberacao_view(request, pk):
    """EXE-12 (spec 3.6; plano 6): o dono vê as inscrições e as atividades ocultas de cada uma."""
    trilha = get_object_or_404(Trilha, pk=pk)
    if not regras.e_dono(request.user, trilha):
        raise PermissionDenied  # A-16
    return render(request, 'trilhas/liberacao.html', {
        'trilha': trilha,
        'inscricoes': regras_execucao.ocultas_por_inscricao(trilha),
    })


@papel_requerido(Usuario.Papel.PROFESSOR, Usuario.Papel.IS)
@require_POST
def execucao_liberar_view(request, pk):
    """EXE-12, RN-17 (A-15 a A-18): libera a execução oculta para uma inscrição."""
    execucao = get_object_or_404(
        Execucao.objects.select_related('atividade', 'inscricao__trilha', 'inscricao__empreendimento'),
        pk=pk,
    )
    try:
        regras_execucao.liberar(execucao, request.user)
    except RegraViolada as erro:
        messages.error(request, str(erro))
    else:
        messages.success(
            request,
            f'"{execucao.atividade.titulo}" liberada para {execucao.inscricao.empreendimento}.',
        )
    return redirect('trilhas:liberacao', pk=execucao.inscricao.trilha_id)


@papel_requerido(Usuario.Papel.EMPREENDEDOR)
def desistir_view(request, pk):
    """INS-12 (spec 3.9; plano 11.5): GET confirma, POST desiste. Outra conta: 403 (A-23)."""
    inscricao = get_object_or_404(
        Inscricao.objects.select_related('empreendimento', 'trilha'), pk=pk,
    )
    if inscricao.empreendimento.representante_id != request.user.pk:
        raise PermissionDenied
    try:
        if request.method == 'POST':
            regras.desistir(inscricao, request.user)
            messages.success(request, f'Você desistiu da trilha "{inscricao.trilha}".')
            return redirect('trilhas:inscritas')
        if not regras.pode_desistir(request.user, inscricao):
            raise RegraViolada(
                'Não é possível desistir de uma trilha de etapa.' if inscricao.trilha.e_de_etapa
                else 'Só é possível desistir de uma inscrição ativa.'
            )
    except RegraViolada as erro:
        messages.error(request, str(erro))
        return redirect('trilhas:inscritas')
    return pagina_de_confirmacao(
        request, modelo='trilhas/desistir.html', titulo='Desistir da trilha',
        acontece=(
            f'{inscricao.empreendimento.nome} vai desistir da trilha "{inscricao.trilha.titulo}". '
            'A inscrição fica cancelada, a trilha sai de "Trilhas em andamento" e a Incubadora '
            'Social vê que foi uma desistência.'
        ),
        irreversivel='Não é possível desfazer a desistência.', botao='Desistir da trilha',
        voltar_url=reverse('trilhas:inscritas'), voltar_rotulo='Minhas trilhas',
    )


@papel_requerido(Usuario.Papel.PROFESSOR)
def painel_view(request):
    """PRO-01, PRO-02, PRO-03 (F6, plano 3): os empreendimentos que o professor atende, com a
    situação, paginados. A IS, o empreendedor e o admin recebem 403 (A-08)."""
    form = FiltroPainelForm(request.GET or None, professor=request.user)
    filtros = form.cleaned_data if form.is_valid() else {}
    itens = regras_painel.painel(
        request.user,
        situacao=filtros.get('situacao') or None,
        trilha=filtros.get('trilha'),
        desativados=bool(filtros.get('desativados')),
    )
    filtrado = any(filtros.values())
    pagina, parametros = paginar(request, itens)  # F11, 3.6
    return render(request, 'trilhas/painel.html', {
        'banners': regras_banners.banners_do_inicio(request.user),  # F10, BAN-03
        'form': form,
        'pagina': pagina,
        'filtrado': filtrado,
        'parametros': parametros,
    })
