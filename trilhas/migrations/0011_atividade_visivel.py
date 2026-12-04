from django.db import migrations, models


class Migration(migrations.Migration):
    """F3 · T9: "visível desde a inscrição" (TRL-04, spec 3.4.5). As atividades que já
    existem ficam visíveis desde a inscrição, como hoje (spec, seção 6)."""

    dependencies = [
        ('trilhas', '0010_descricoes_html'),
    ]

    operations = [
        migrations.AddField(
            model_name='atividadetrilha',
            name='visivel_desde_inscricao',
            field=models.BooleanField(default=True, verbose_name='visível desde a inscrição'),
        ),
    ]
