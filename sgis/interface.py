"""F11: cores da interface, num lugar só.

Os mesmos valores estão no `tailwind.config` do `base.html`; um teste confere que os dois
não se separam (plan, seção 2.1).
"""

# Cores institucionais da Incubadora Social (spec 3.9.3) e os cinzas do texto.
CORES = {
    'is-azul': '#00008F',           # ações, links e foco (decisão 7.14)
    'is-roxo': '#4000FF',           # destaque e item atual do menu
    'is-verde': '#127D09',          # sucesso
    'is-vermelho': '#FF0000',       # só bordas e ícones (3.9.4)
    'is-vermelho-texto': '#C00000',  # tom do vermelho para texto e botão perigoso (plan 2.1)
    'is-laranja': '#FF330D',        # só bordas e ícones
    'is-rosa': '#FF26FF',           # só bordas e ícones
    # Cores claras: só fundos e decoração, nunca texto, borda de campo ou foco (3.9.4).
    # Valores tirados da marca oficial em `sgis/static/sgis/marca/`.
    'is-amarelo': '#FFEF00',
    'is-amarelo-verde': '#99BE11',
    'is-azul-claro': '#56ACDE',
    # Cinzas (os do Tailwind) usados em texto, fundo e borda de campo.
    'texto': '#1E293B',             # slate-800
    'texto-secundario': '#475569',  # slate-600
    'texto-discreto': '#64748B',    # slate-500, também a borda dos campos
    'fundo': '#F8FAFC',             # slate-50
    'branco': '#FFFFFF',
}

CORES_CLARAS = {'is-amarelo', 'is-amarelo-verde', 'is-azul-claro'}

# Pares de cor usados nos componentes (A-11): (frente, fundo, contraste mínimo).
PARES_TEXTO = [
    ('texto', 'branco', 4.5),
    ('texto', 'fundo', 4.5),
    ('texto-secundario', 'branco', 4.5),
    ('texto-secundario', 'fundo', 4.5),
    ('texto-discreto', 'branco', 4.5),
    ('is-azul', 'branco', 4.5),        # links
    ('branco', 'is-azul', 4.5),        # botão principal
    ('branco', 'is-roxo', 4.5),        # botão principal ao passar o mouse
    ('is-roxo', 'branco', 4.5),        # item atual do menu
    ('is-verde', 'branco', 4.5),
    ('is-vermelho-texto', 'branco', 4.5),  # erro
    ('branco', 'is-vermelho-texto', 4.5),  # botão perigoso
]
PARES_GRANDES = [   # bordas de campo, ícones e foco: 3 : 1
    ('texto-discreto', 'branco', 3),
    ('texto-discreto', 'fundo', 3),
    ('is-azul', 'fundo', 3),
    ('is-vermelho', 'branco', 3),
    ('is-laranja', 'branco', 3),
    ('is-rosa', 'branco', 3),
]


def _luminancia(cor):
    canais = [int(cor[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    lineares = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in canais]
    return 0.2126 * lineares[0] + 0.7152 * lineares[1] + 0.0722 * lineares[2]


def contraste(frente, fundo):
    """Razão de contraste do WCAG entre duas cores `#RRGGBB`."""
    claro, escuro = sorted((_luminancia(frente), _luminancia(fundo)), reverse=True)
    return (claro + 0.05) / (escuro + 0.05)
