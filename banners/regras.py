"""Regras dos banners: quem gerencia, quem vê e qual imagem é aceita.

F10 · Banners (specs/F10-banners/spec.md, seção 3). As views só chamam estas funções.
Falta de permissão vira `PermissionDenied` (403).
"""

from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone

from usuarios.models import Usuario

from .models import Banner

# BAN-06: o campo de público de cada papel. O admin não tem (RN-16).
PUBLICO_POR_PAPEL = {
    Usuario.Papel.EMPREENDEDOR: 'para_empreendedores',
    Usuario.Papel.PROFESSOR: 'para_professores',
    Usuario.Papel.IS: 'para_is',
}

# 3.1.1 e 3.1.2: só JPG e PNG, até 1 MB, conferidos pelo conteúdo do arquivo.
TAMANHO_MAXIMO = 1024 * 1024
ASSINATURAS = {
    b'\x89PNG\r\n\x1a\n': 'image/png',
    b'\xff\xd8\xff': 'image/jpeg',
}


def e_is(usuario):
    return usuario.is_authenticated and usuario.papel == Usuario.Papel.IS


def exigir_gestao(usuario):
    """3.8: só a IS cadastra, edita, desativa e reativa; os demais recebem 403 (A-15)."""
    if not e_is(usuario):
        raise PermissionDenied


def banners_do_inicio(usuario):
    """BAN-03, BAN-06: os ativos destinados ao papel, na ordem. Admin: nenhum (RN-16)."""
    campo = PUBLICO_POR_PAPEL.get(getattr(usuario, 'papel', None))
    if not usuario.is_authenticated or campo is None:
        return Banner.objects.none()
    return Banner.objects.filter(desativado_em__isnull=True, **{campo: True})


def pode_ver_imagem(usuario, banner):
    """3.2.2: a IS vê todas (gestão); os demais, só as que o Início deles mostra (A-07)."""
    if e_is(usuario):
        return True
    return banners_do_inicio(usuario).filter(pk=banner.pk).exists()


def ler_imagem(arquivo):
    """3.1.2: devolve (bytes, tipo) de um JPG ou PNG de até 1 MB; senão, ValidationError (A-03).

    O tipo vem dos primeiros bytes do arquivo, e não do nome nem do que o navegador informa.
    """
    if arquivo.size > TAMANHO_MAXIMO:
        raise ValidationError('A imagem passa de 1 MB.', code='grande_demais')
    dados = arquivo.read()
    if len(dados) > TAMANHO_MAXIMO:
        raise ValidationError('A imagem passa de 1 MB.', code='grande_demais')
    for assinatura, tipo in ASSINATURAS.items():
        if dados.startswith(assinatura):
            return dados, tipo
    raise ValidationError('Envie uma imagem JPG ou PNG.', code='tipo_invalido')


def desativar(banner, usuario):
    """BAN-04 (3.4.2): sai do carrossel e continua na lista da IS. Nada é apagado."""
    exigir_gestao(usuario)
    if banner.desativado_em is None:
        banner.desativado_em = timezone.now()
        banner.save(update_fields=['desativado_em'])


def reativar(banner, usuario):
    """BAN-04: volta ao carrossel, na mesma ordem."""
    exigir_gestao(usuario)
    if banner.desativado_em is not None:
        banner.desativado_em = None
        banner.save(update_fields=['desativado_em'])


def salvar(form, usuario):
    """BAN-01: grava o cadastro ou a edição; quem criou vem do servidor (Constituição 3.4)."""
    exigir_gestao(usuario)
    banner = form.save(commit=False)
    if banner.pk is None:
        banner.criado_por = usuario
    banner.save()
    return banner
