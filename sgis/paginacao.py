"""F11 · listas paginadas (spec 3.6; plan, seção 8)."""
from django.core.paginator import Paginator

POR_PAGINA = 20  # decisão 7.2


def paginar(request, itens, por_pagina=POR_PAGINA):
    """Devolve a página pedida em `?pagina=` e a querystring dos filtros, sem a página, para
    os links de "Anterior" e "Próxima" manterem o filtro (3.6.2)."""
    pagina = Paginator(itens, por_pagina).get_page(request.GET.get('pagina'))
    parametros = request.GET.copy()
    parametros.pop('pagina', None)
    return pagina, parametros.urlencode()
