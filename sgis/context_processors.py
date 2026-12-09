from .navegacao import area_atual, itens_do_menu


def navegacao(request):
    """F11, 3.2: entrega ao cabeçalho os destinos do papel e a área atual."""
    usuario = getattr(request, 'user', None)
    if usuario is None or not usuario.is_authenticated:
        return {}
    return {'menu_itens': itens_do_menu(usuario), 'menu_area': area_atual(request)}
