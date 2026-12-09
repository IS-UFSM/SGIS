from django.apps import AppConfig


class SgisConfig(AppConfig):
    name = 'sgis'
    verbose_name = 'SGIS'

    def ready(self):
        # F11, 3.7.1 (A-17): a opção vazia das listas de seleção vem do Django como
        # "- Select an option -", sem tradução pt-BR. O Django manda trocar aqui.
        from django.db.models import fields

        fields.BLANK_CHOICE_LABEL = 'Escolha uma opção'
