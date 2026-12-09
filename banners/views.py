from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_GET

from . import regras
from .models import Banner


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
