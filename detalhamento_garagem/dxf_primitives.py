"""Primitivas compartilhadas de desenho CAD (texto, cotas, balões e barras reais) no DXF."""

from __future__ import annotations

import math

from ezdxf.enums import TextEntityAlignment
from ezdxf.layouts import Modelspace

from detalhamento_garagem.domain import BomGroup, CrossSectionSpec, MemberRole
from detalhamento_garagem.profile_geometry import Point2D, ViewPlane, project_bar_2d


def piece_pos_lookup(bom: tuple[BomGroup, ...]) -> dict[str, str]:
    """Mapeia referência exata de peça (ex.: B19.1) para a posição (ex.: P05)."""
    return {
        ref: group.position
        for group in bom
        for ref in group.member_refs
    }


def pos_lookup(bom: tuple[BomGroup, ...]) -> dict[int, str]:
    """Mapeia ID da barra no RFEM para a marca de posição (ex.: P01)."""
    mapping: dict[int, str] = {}
    for group in bom:
        for ref in group.member_refs:
            raw_id = ref.removeprefix("B").split(".")[0]
            if raw_id.isdigit():
                m_id = int(raw_id)
                mapping[m_id] = (
                    f"{mapping[m_id]}/{group.position}"
                    if m_id in mapping and group.position not in mapping[m_id]
                    else group.position
                )
    return mapping


def add_text(
    msp: Modelspace,
    content: str,
    x: float,
    y: float,
    height: float = 42.0,
    layer: str = "TEXTO",
    align: TextEntityAlignment = TextEntityAlignment.MIDDLE_LEFT,
    rotation: float = 0.0,
) -> None:
    """Insere texto técnico alinhado no modelspace do DXF."""
    msp.add_text(
        content,
        height=height,
        dxfattribs={"layer": layer, "rotation": rotation},
    ).set_placement((x, y), align=align)


def add_balloon(
    msp: Modelspace,
    pos_tag: str,
    anchor: Point2D,
    center: Point2D,
    radius: float = 78.0,
) -> None:
    """Desenha balão circular de posição ligado por chamada ao elemento."""
    dx = center[0] - anchor[0]
    dy = center[1] - anchor[1]
    dist = math.hypot(dx, dy)
    if dist > radius:
        edge = (center[0] - dx / dist * radius, center[1] - dy / dist * radius)
        msp.add_line(anchor, edge, dxfattribs={"layer": "AUXILIAR"})
    msp.add_circle(center, radius=radius, dxfattribs={"layer": "DETALHES", "lineweight": 25})
    add_text(
        msp,
        pos_tag,
        center[0],
        center[1],
        height=38.0,
        layer="TEXTO",
        align=TextEntityAlignment.MIDDLE_CENTER,
    )


def draw_bar_real(
    msp: Modelspace,
    p1: Point2D,
    p2: Point2D,
    sec: CrossSectionSpec,
    role: MemberRole,
    view: ViewPlane,
    rotation_rad: float,
    layer: str = "ESTRUTURA",
) -> None:
    """Desenha barra com contorno real, linhas de dobra/parede ocultas e eixo."""
    bar = project_bar_2d(p1, p2, sec, role, view, rotation_rad)
    msp.add_lwpolyline(bar.outer_poly, close=True, dxfattribs={"layer": layer, "lineweight": 35})
    for seg in bar.inner_segments:
        msp.add_line(seg[0], seg[1], dxfattribs={"layer": "AUXILIAR", "lineweight": 18})
    for seg in bar.hidden_segments:
        msp.add_line(seg[0], seg[1], dxfattribs={"layer": "LINHA_OCULTA", "lineweight": 18})
    msp.add_line(bar.centerline[0], bar.centerline[1], dxfattribs={"layer": "EIXO"})


def add_dim_h(
    msp: Modelspace,
    p1: Point2D,
    p2: Point2D,
    base_y: float,
    text_override: str | None = None,
) -> None:
    """Adiciona cota linear horizontal no estilo GARAGEM_MM."""
    dim = msp.add_linear_dim(
        base=(0.0, base_y),
        p1=p1,
        p2=p2,
        angle=0.0,
        text=text_override if text_override is not None else "<>",
        dimstyle="GARAGEM_MM",
        dxfattribs={"layer": "COTAS"},
    )
    dim.render()


def add_dim_v(
    msp: Modelspace,
    p1: Point2D,
    p2: Point2D,
    base_x: float,
    text_override: str | None = None,
) -> None:
    """Adiciona cota linear vertical no estilo GARAGEM_MM."""
    dim = msp.add_linear_dim(
        base=(base_x, 0.0),
        p1=p1,
        p2=p2,
        angle=90.0,
        text=text_override if text_override is not None else "<>",
        dimstyle="GARAGEM_MM",
        dxfattribs={"layer": "COTAS"},
    )
    dim.render()
