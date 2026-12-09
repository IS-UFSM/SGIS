from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from usuarios.decorators import papel_requerido
from usuarios.models import Usuario

from . import regras
from .forms import BannerForm
from .models import Banner

ACOES = {
    'desativar': (regras.desativar, 'Banner "{}" desativado. Ele saiu do Início e continua nesta lista.'),
    'reativar': (regras.reativar, 'Banner "{}" reativado. Ele voltou ao Início.'),
}


@papel_requerido(Usuario.Papel.IS)
def lista_view(request):
    """3.7.1: todos os banners, ativos e desativados, na ordem (A-01, A-10)."""
    return render(request, 'banners/lista.html', {'banners': Banner.objects.defer('imagem')})


def _formulario(request, banner=None):
    form = BannerForm(request.POST or None, request.FILES or None, instance=banner)
    if request.method == 'POST' and form.is_valid():
        salvo = regras.salvar(form, request.user)
        messages.success(request, f'Banner "{salvo.titulo}" salvo.')
        return redirect('banners:lista')
    return render(request, 'banners/form.html', {'form': form, 'banner': banner})


@papel_requerido(Usuario.Papel.IS)
def criar_view(request):
    """BAN-01: a IS cadastra um banner, que nasce ativo (3.4.1; A-01 a A-05)."""
    return _formulario(request)


@papel_requerido(Usuario.Papel.IS)
def editar_view(request, pk):
    """BAN-01: a IS edita, inclusive a ordem; sem imagem nova, a atual fica."""
    return _formulario(request, get_object_or_404(Banner, pk=pk))


@require_POST
@papel_requerido(Usuario.Papel.IS)
def acao_view(request, pk, acao):
    """BAN-04: desativar e reativar, sempre por POST (A-10)."""
    banner = get_object_or_404(Banner.objects.defer('imagem'), pk=pk)
    funcao, sucesso = ACOES[acao]
    funcao(banner, request.user)
    messages.success(request, sucesso.format(banner.titulo))
    return redirect('banners:lista')


@require_GET
def imagem_view(request, pk):
    """BAN-02, 3.2.2: serve a imagem guardada no banco, só para quem pode vê-la (A-06, A-07).

    O login é exigido pelo middleware, como em toda rota (ACE-00).
    """
    banner = get_object_or_404(Banner, pk=pk)
    if not regras.pode_ver_imagem(request.user, banner):
        raise PermissionDenied
    resposta = HttpResponse(bytes(banner.imagem), content_type=banner.imagem_tipo)
    resposta['Cache-Control'] = 'private, max-age=3600'
    resposta['X-Content-Type-Options'] = 'nosniff'
    return resposta
