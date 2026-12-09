"""F11 · formulários iguais em todas as telas (spec 3.3.2, 3.5.4; plan, seção 5).

O renderizador do projeto usa os modelos de `sgis/templates/django/forms/` e um `BoundField`
que marca o campo com erro do mesmo jeito em qualquer tela, inclusive nas que montam o
campo à mão: `aria-invalid`, `aria-describedby` apontando para o erro e a classe `campo-erro`.
"""
from django.forms import BoundField
from django.forms.renderers import TemplatesSetting


class CampoSGIS(BoundField):
    def build_widget_attrs(self, attrs, widget=None):
        attrs = super().build_widget_attrs(attrs, widget)
        widget = widget or self.field.widget
        if self.errors and not widget.is_hidden and self.auto_id:
            descricoes = [f'{self.auto_id}_erro']
            if attrs.get('aria-describedby'):
                descricoes.append(attrs['aria-describedby'])
            attrs['aria-describedby'] = ' '.join(descricoes)
            attrs['aria-invalid'] = 'true'
            classes = attrs.get('class', widget.attrs.get('class', ''))
            if 'campo' in classes.split():
                attrs['class'] = f'{classes} campo-erro'
        return attrs


class Renderizador(TemplatesSetting):
    bound_field_class = CampoSGIS
