"""Conversão de pranchas DXF em PDF vetorial de alta definição para impressão técnica."""

from __future__ import annotations

from pathlib import Path
from typing import Final

import ezdxf
from ezdxf import bbox
from ezdxf.addons.drawing import Frontend, RenderContext
from ezdxf.addons.drawing.config import (
    BackgroundPolicy,
    ColorPolicy,
    Configuration,
    LinePolicy,
)
from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
from matplotlib import pyplot as plt

# Paleta CTB em RGB (0xRRGGBB) para fundo branco de impressão técnica em papel.
_PRINT_LAYER_RGB: Final[dict[str, int]] = {
    "ESTRUTURA": 0x0F172A,
    "TABELAS": 0x0F172A,
    "TEXTO": 0x111827,
    "DETALHES": 0x0369A1,
    "PERFIS": 0x15803D,
    "COTAS": 0xB91C1C,
    "CARIMBO": 0x1E3A8A,
    "AUXILIAR": 0x475569,
    "LINHA_OCULTA": 0x64748B,
    "EIXO": 0x64748B,
}

# Mapeamento ACI -> RGB escuro para blocos (ex.: blocos de cotas *D...) e cores diretas.
_ACI_DARK_RGB: Final[dict[int, int]] = {
    1: 0xB91C1C,  # vermelho -> bordô nítido
    2: 0x111827,  # amarelo -> quase preto (textos de cota em fundo branco)
    3: 0x15803D,  # verde -> verde escuro
    4: 0x0369A1,  # ciano -> azul petróleo
    5: 0x1E3A8A,  # azul -> azul marinho
    6: 0x6D28D9,  # magenta -> roxo escuro
    7: 0x0F172A,  # branco/preto -> grafite escuro
    8: 0x475569,  # cinza escuro -> slate médio
    9: 0x64748B,  # cinza claro -> slate legível
}

# Largura padrão ISO A1 em polegadas (841 mm = 33.11 in), mantendo proporção exata da prancha.
_A1_WIDTH_IN: Final = 33.11
_MIN_HEIGHT_IN: Final = 12.0


def _apply_print_ctb_palette(doc: ezdxf.document.Drawing) -> None:
    """Aplica paleta escura nos layers, dimstyles e blocos em memória para papel branco."""
    for layer in doc.layers:
        rgb_hex = _PRINT_LAYER_RGB.get(layer.dxf.name.upper())
        if rgb_hex is None:
            aci = abs(int(layer.color))
            rgb_hex = _ACI_DARK_RGB.get(aci)
        if rgb_hex is not None:
            layer.rgb = ((rgb_hex >> 16) & 0xFF, (rgb_hex >> 8) & 0xFF, rgb_hex & 0xFF)

    for dimstyle in doc.dimstyles:
        if hasattr(dimstyle.dxf, "dimclrt") and int(dimstyle.dxf.dimclrt) == 2:
            dimstyle.dxf.dimclrt = 250  # cinza escuro / grafite

    for layout_or_block in (doc.modelspace(), *doc.blocks):
        for ent in layout_or_block:
            color = getattr(ent.dxf, "color", 256)
            if color in _ACI_DARK_RGB:
                rgb_hex = _ACI_DARK_RGB[color]
                ent.rgb = ((rgb_hex >> 16) & 0xFF, (rgb_hex >> 8) & 0xFF, rgb_hex & 0xFF)


def dxf_to_pdf(dxf_path: Path, pdf_path: Path | None = None) -> Path:
    """Renderiza um arquivo DXF como prancha PDF vetorial proporcional em fundo branco."""
    target_pdf = pdf_path if pdf_path is not None else dxf_path.with_suffix(".pdf")
    target_pdf.parent.mkdir(parents=True, exist_ok=True)

    doc = ezdxf.filemanagement.readfile(str(dxf_path))
    _apply_print_ctb_palette(doc)
    msp = doc.modelspace()

    ext = bbox.extents(msp, fast=True)
    if ext.has_data:
        min_x, min_y = float(ext.extmin.x), float(ext.extmin.y)
        max_x, max_y = float(ext.extmax.x), float(ext.extmax.y)
    else:
        min_x, min_y, max_x, max_y = -1200.0, -5600.0, 18550.0, 3650.0

    span_x = max(1000.0, max_x - min_x)
    span_y = max(1000.0, max_y - min_y)
    pad_x = span_x * 0.015
    pad_y = span_y * 0.015
    total_w = span_x + 2.0 * pad_x
    total_h = span_y + 2.0 * pad_y

    aspect = total_w / total_h
    fig_w = _A1_WIDTH_IN
    fig_h = max(_MIN_HEIGHT_IN, round(fig_w / max(aspect, 0.5), 2))

    fig = plt.figure(figsize=(fig_w, fig_h), facecolor="white")
    ax = fig.add_axes([0.0, 0.0, 1.0, 1.0], facecolor="white")
    ctx = RenderContext(doc)
    cfg = Configuration(
        background_policy=BackgroundPolicy.WHITE,
        color_policy=ColorPolicy.COLOR,
        line_policy=LinePolicy.ACCURATE,
        lineweight_scaling=0.85,
        min_lineweight=0.24,
    )
    out = MatplotlibBackend(ax)
    Frontend(ctx, out, config=cfg).draw_layout(msp, finalize=True)

    ax.set_xlim(min_x - pad_x, max_x + pad_x)
    ax.set_ylim(min_y - pad_y, max_y + pad_y)
    ax.set_aspect("equal", adjustable="box")
    ax.axis("off")
    # Garante dimensões físicas reais A1 após o finalize() do backend Matplotlib.
    fig.set_size_inches(fig_w, fig_h, forward=True)

    fig.savefig(str(target_pdf), format="pdf", facecolor="white")
    plt.close(fig)
    return target_pdf
