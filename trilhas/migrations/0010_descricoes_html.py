"""F3 · T8: as descrições da trilha e da atividade em texto simples viram HTML (TXT-01; plano, 11.3).

Mesmo padrão da `empreendimentos/0007_descricao_html`: `linebreaks(escape(texto))` mantém
as quebras de linha como parágrafos e `<br>`, e a reversa devolve texto simples.
Descrições que já são HTML ficam como estão.
"""

import html
import re

from django.db import migrations
from django.utils.html import escape, linebreaks, strip_tags

TEM_MARCACAO = re.compile(r'</?[a-zA-Z][^>]*>')
MODELS = ('Trilha', 'AtividadeTrilha')


def para_html(apps, schema_editor):
    for nome in MODELS:
        Model = apps.get_model('trilhas', nome)
        for registro in Model.objects.exclude(descricao=''):
            if TEM_MARCACAO.search(registro.descricao):
                continue
            registro.descricao = linebreaks(escape(registro.descricao))
            registro.save(update_fields=['descricao'])


def para_texto(apps, schema_editor):
    for nome in MODELS:
        Model = apps.get_model('trilhas', nome)
        for registro in Model.objects.exclude(descricao=''):
            texto = registro.descricao
            texto = re.sub(r'</p>\s*<p>', '\n\n', texto)
            texto = re.sub(r'<br\s*/?>', '\n', texto)
            texto = re.sub(r'</(div|li)>', '\n', texto)
            registro.descricao = html.unescape(strip_tags(texto)).strip()
            registro.save(update_fields=['descricao'])


class Migration(migrations.Migration):

    dependencies = [
        ('trilhas', '0009_inscricao_concluida'),
    ]

    operations = [
        migrations.RunPython(para_html, para_texto),
    ]
