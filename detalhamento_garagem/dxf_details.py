"""Detalhes construtivos no DXF: peças individuais com CORTE AA e Detalhe A da base."""

from __future__ import annotations

import math

import ezdxf
from ezdxf.enums import TextEntityAlignment
from ezdxf.layouts import Modelspace

from detalhamento_garagem.cutlist import classify_member_role
from detalhamento_garagem.domain import (
    BomGroup,
    CrossSectionSpec,
    GarageProjectData,
    MemberRole,
    NodeId,
    NodePoint,
    ProfileKind,
)
from detalhamento_garagem.dxf_primitives import add_dim_h, add_dim_v, add_text
from detalhamento_garagem.profile_geometry import (
    Point2D,
    ViewPlane,
    project_bar_2d,
    section_outline_polygons,
)


def _draw_single_piece_shop_card(
    msp: Modelspace,
    group: BomGroup,
    sec: CrossSectionSpec,
    ox: float,
    oy: float,
    context_col_sec: CrossSectionSpec | None = None,
) -> None:
    """Desenha uma peça isolada em vista longitudinal + CORTE AA da seção real."""
    msp.add_circle((ox + 70.0, oy), radius=65.0, dxfattribs={"layer": "DETALHES", "lineweight": 25})
    add_text(msp, group.position, ox + 70.0, oy, 34.0, align=TextEntityAlignment.MIDDLE_CENTER)
    add_text(
        msp,
        f"{group.role.value.upper()} (x{group.quantity})",
        ox + 160.0,
        oy + 22.0,
        34.0,
    )
    add_text(
        msp,
        f"{sec.name} | C = {group.cut_length_mm:.0f} mm | Corte: {group.cut_angles_note}",
        ox + 160.0,
        oy - 32.0,
        26.0,
        layer="AUXILIAR",
    )

    bar_len = max(320.0, min(820.0, group.cut_length_mm * 0.25))
    y_bar = oy - 310.0
    p1: Point2D = (ox + 60.0, y_bar)
    p2: Point2D = (ox + 60.0 + bar_len, y_bar)
    bar = project_bar_2d(p1, p2, sec, group.role, ViewPlane.ELEVATION_XZ, 0.0)
    msp.add_lwpolyline(bar.outer_poly, close=True, dxfattribs={"layer": "ESTRUTURA", "lineweight": 35})
    for seg in bar.inner_segments:
        msp.add_line(seg[0], seg[1], dxfattribs={"layer": "AUXILIAR"})
    for seg in bar.hidden_segments:
        msp.add_line(seg[0], seg[1], dxfattribs={"layer": "LINHA_OCULTA"})

    # Plano de corte A - A no meio da peça
    cut_x = (p1[0] + p2[0]) / 2.0
    half_h = bar.depth_mm / 2.0
    msp.add_line(
        (cut_x, y_bar - half_h - 65.0),
        (cut_x, y_bar + half_h + 65.0),
        dxfattribs={"layer": "EIXO", "lineweight": 25},
    )
    add_text(msp, "A", cut_x + 20.0, y_bar + half_h + 55.0, 32.0, layer="COTAS")
    add_text(msp, "A", cut_x + 20.0, y_bar - half_h - 55.0, 32.0, layer="COTAS")

    # Cota simbólica mostrando o comprimento real de fabricação
    msp.add_line((p1[0], y_bar - half_h - 110.0), (p2[0], y_bar - half_h - 110.0), dxfattribs={"layer": "COTAS"})
    msp.add_line((p1[0], y_bar - half_h - 20.0), (p1[0], y_bar - half_h - 130.0), dxfattribs={"layer": "COTAS"})
    msp.add_line((p2[0], y_bar - half_h - 20.0), (p2[0], y_bar - half_h - 130.0), dxfattribs={"layer": "COTAS"})
    add_text(
        msp,
        f"L = {group.cut_length_mm:.0f} mm",
        cut_x,
        y_bar - half_h - 155.0,
        32.0,
        layer="COTAS",
        align=TextEntityAlignment.MIDDLE_CENTER,
    )

    # CORTE AA ampliado à direita
    corte_x = ox + 1280.0
    sec_scale = 1.6 if sec.height_mm >= 140.0 else 2.0
    h_vis = sec.height_mm * sec_scale
    b_vis = sec.width_mm * sec_scale
    if sec.profile_kind == ProfileKind.PLATE and context_col_sec is not None:
        col_b = context_col_sec.width_mm * sec_scale
        for poly in section_outline_polygons(context_col_sec, (corte_x, y_bar), scale=sec_scale):
            msp.add_lwpolyline(poly, close=True, dxfattribs={"layer": "AUXILIAR", "lineweight": 18})
        t_plate = max(sec.thickness_mm * sec_scale, 4.0)
        x_p = corte_x + col_b / 2.0
        msp.add_lwpolyline(
            [(x_p, y_bar - h_vis / 2.0), (x_p + t_plate, y_bar - h_vis / 2.0), (x_p + t_plate, y_bar + h_vis / 2.0), (x_p, y_bar + h_vis / 2.0)],
            close=True,
            dxfattribs={"layer": "DETALHES", "lineweight": 40},
        )
        add_text(msp, "CORTE AA", corte_x, y_bar - h_vis / 2.0 - 75.0, 34.0, layer="DETALHES", align=TextEntityAlignment.MIDDLE_CENTER)
        add_text(msp, f"Chapa {sec.height_mm:.0f}x{sec.thickness_mm:.2f}", x_p + t_plate + 40.0, y_bar + 18.0, 26.0)
        add_text(msp, f"(fecha {context_col_sec.name.split()[0]} {context_col_sec.height_mm:.0f})", x_p + t_plate + 40.0, y_bar - 18.0, 22.0, layer="AUXILIAR")
        return

    for poly in section_outline_polygons(sec, (corte_x, y_bar), scale=sec_scale):
        msp.add_lwpolyline(poly, close=True, dxfattribs={"layer": "DETALHES", "lineweight": 35})
    add_text(msp, "CORTE AA", corte_x, y_bar - h_vis / 2.0 - 75.0, 34.0, layer="DETALHES", align=TextEntityAlignment.MIDDLE_CENTER)
    add_text(
        msp,
        f"{sec.height_mm:.0f}x{sec.width_mm:.0f}x{sec.thickness_mm:.1f}",
        corte_x + b_vis / 2.0 + 45.0,
        y_bar,
        28.0,
    )


def _find_base_specs(
    project: GarageProjectData,
    nodes_by_id: dict[NodeId, NodePoint],
) -> tuple[CrossSectionSpec, float, float, CrossSectionSpec | None]:
    sections_by_id = {s.id: s for s in project.sections}
    roles = {int(m.id): classify_member_role(m, nodes_by_id) for m in project.members}
    closure_sec: CrossSectionSpec | None = None
    base_len_mm = 300.0
    for member in project.members:
        if roles[int(member.id)] in (MemberRole.BASE_CLOSURE, MemberRole.BASE_STIFFENED):
            closure_sec = sections_by_id[member.section_id]
            base_len_mm = float(member.length_m) * 1000.0
            break
    for target_role in (MemberRole.CONTINUOUS_COLUMN, MemberRole.BASE_STIFFENED, MemberRole.COLUMN):
        for member in project.members:
            if roles[int(member.id)] == target_role:
                pts = [nodes_by_id[nid] for nid in member.node_ids]
                dx = float(pts[-1].x_m) - float(pts[0].x_m)
                dz = abs(float(pts[-1].z_m) - float(pts[0].z_m))
                tilt_deg = math.degrees(math.atan2(dx, dz)) if dz > 1e-9 else 0.0
                return (sections_by_id[member.section_id], tilt_deg, base_len_mm, closure_sec if target_role == MemberRole.CONTINUOUS_COLUMN else None)
    return (project.sections[-1], 0.0, base_len_mm, None)


def _draw_detail_a_base(
    msp: Modelspace,
    project: GarageProjectData,
    nodes_by_id: dict[NodeId, NodePoint],
    ox: float,
    oy: float,
) -> None:
    """Detalhe A: Chapa de base 100x250x4,8 mm, 2 nervuras centrais e 4 chumbadores 1/2\"."""
    base_sec, tilt_deg, base_len_mm, closure_sec = _find_base_specs(project, nodes_by_id)
    add_text(
        msp,
        "DETALHE A - CHAPA DE BASE ENGASTADA COM 2 NERVURAS CENTRAIS (ESC. 2:1)",
        ox,
        oy + 1250.0,
        56.0,
    )

    # Elevação da base (escala 2:1 -> chapa 250 mm = 500 unid; e = 4,8 mm -> ~12 unid visíveis)
    cx = ox + 320.0
    msp.add_line((cx - 320.0, oy), (cx + 320.0, oy), dxfattribs={"layer": "AUXILIAR"})
    msp.add_lwpolyline(
        [(cx - 250.0, oy), (cx + 250.0, oy), (cx + 250.0, oy + 12.0), (cx - 250.0, oy + 12.0)],
        close=True,
        dxfattribs={"layer": "DETALHES", "lineweight": 35},
    )
    # Chumbadores 1/2" (210 mm -> ±210 em 2:1) com anilha circular d_h=55 mm
    for ax in (cx - 210.0, cx + 210.0):
        msp.add_line((ax, oy - 360.0), (ax, oy + 65.0), dxfattribs={"layer": "COTAS", "lineweight": 30})
        msp.add_lwpolyline(
            [(ax - 55.0, oy - 375.0), (ax + 55.0, oy - 375.0), (ax + 55.0, oy - 360.0), (ax - 55.0, oy - 360.0)],
            close=True,
            dxfattribs={"layer": "DETALHES"},
        )

    # Pilar base (RHS 160x60x3 ou Ue 150x60x20x3) com chanfro nivelado sobre a chapa (sem fresta)
    half_h = base_sec.height_mm  # 2:1 -> half_h = height_mm
    rad = math.radians(-tilt_deg)
    sin_r, cos_r = math.sin(rad), math.cos(rad)
    half_h_horiz = half_h / max(cos_r, 0.5)
    plate_top = oy + 12.0
    col_top: Point2D = (cx + 780.0 * sin_r, plate_top + 780.0 * cos_r)
    dx_b = half_h * cos_r
    dy_b = -half_h * sin_r
    col_poly = (
        (cx - half_h_horiz, plate_top),
        (col_top[0] - dx_b, col_top[1] - dy_b),
        (col_top[0] + dx_b, col_top[1] + dy_b),
        (cx + half_h_horiz, plate_top),
    )
    msp.add_lwpolyline(col_poly, close=True, dxfattribs={"layer": "ESTRUTURA", "lineweight": 35})

    # 2 Nervuras centrais ortogonais (b=45 mm -> 90 unid; h=100 mm -> 200 unid)
    for sign in (-1.0, 1.0):
        root_x = cx + sign * half_h_horiz
        rib_pts = (
            (root_x, plate_top),
            (cx + sign * 250.0, plate_top),
            (root_x + 200.0 * sin_r, plate_top + 200.0 * cos_r),
        )
        msp.add_lwpolyline(rib_pts, close=True, dxfattribs={"layer": "DETALHES", "lineweight": 30})

    # Planta da chapa de base (250 x 100 mm -> 500 x 200 em 2:1; cotas reais em mm)
    px, py = ox + 1020.0, oy + 420.0
    msp.add_lwpolyline(
        [(px - 250.0, py - 100.0), (px + 250.0, py - 100.0), (px + 250.0, py + 100.0), (px - 250.0, py + 100.0)],
        close=True,
        dxfattribs={"layer": "DETALHES", "lineweight": 35},
    )
    for poly in section_outline_polygons(base_sec, (px, py), scale=2.0, angle_deg=90.0):
        msp.add_lwpolyline(poly, close=True, dxfattribs={"layer": "ESTRUTURA", "lineweight": 30})
    if closure_sec is not None:
        t_vis = max(closure_sec.thickness_mm * 2.0, 5.0)
        y_top_face = py + base_sec.width_mm
        msp.add_lwpolyline(
            [(px - half_h, y_top_face), (px + half_h, y_top_face), (px + half_h, y_top_face + t_vis), (px - half_h, y_top_face + t_vis)],
            close=True,
            dxfattribs={"layer": "DETALHES", "lineweight": 35},
        )
    for sign in (-1.0, 1.0):
        msp.add_lwpolyline(
            [(px + sign * half_h, py - 8.0), (px + sign * 250.0, py - 8.0), (px + sign * 250.0, py + 8.0), (px + sign * half_h, py + 8.0)],
            close=True,
            dxfattribs={"layer": "PERFIS", "lineweight": 25},
        )
    for bx in (-210.0, 210.0):
        for by in (-36.0, 36.0):
            msp.add_circle((px + bx, py + by), radius=14.0, dxfattribs={"layer": "COTAS"})
    add_dim_h(msp, (px - 250.0, py - 100.0), (px + 250.0, py - 100.0), py - 190.0, text_override="250")
    add_dim_h(msp, (px - 210.0, py - 100.0), (px + 210.0, py - 100.0), py - 310.0, text_override="210")
    add_dim_v(msp, (px + 250.0, py - 100.0), (px + 250.0, py + 100.0), px + 340.0, text_override="100")

    orient_txt = f"inclinação {abs(tilt_deg):.1f}°" if abs(tilt_deg) > 0.2 else "vertical"
    if closure_sec is not None:
        note1 = (
            f"1. Pilar: {base_sec.name} ({orient_txt}) + chapa fechamento "
            f"{closure_sec.height_mm:.0f}x{base_len_mm:.0f}x{closure_sec.thickness_mm:.2f} mm"
        )
    else:
        note1 = f"1. Perfil base: {base_sec.name} ({orient_txt})"

    notes = [
        note1,
        "2. Chapa de base: 100 x 250 x 4,8 mm | Solda a_w = 4,0 mm (E70xx)",
        "3. 2 nervuras centrais ortogonais nos banzos (b=45 mm, h=100 mm, chanfro inclinado)",
        "4. 4x chumbadores Ø1/2\" F1554 (h_ef=200 mm, anilha Ø55 mm) | 20|210|20 x 32|36|32",
        "5. Base fechada SEM fresta de 20 mm: PU expansivo interno + cordão perimetral PU40",
    ]
    if project.support_reactions:
        max_comp = max(float(r.max_compression_kn) for r in project.support_reactions)
        max_uplift = max(float(r.max_uplift_kn) for r in project.support_reactions)
        max_my = max(r.max_moment_y_knm for r in project.support_reactions)
        notes.append(
            f"6. Envoltória ELU: P_comp={max_comp:.2f} kN | Tração={max_uplift:.2f} kN | My={max_my:.2f} kN·m"
        )
    for idx, line in enumerate(notes):
        add_text(msp, line, ox + 1500.0, oy + 920.0 - idx * 145.0, 34.0)


def draw_details_and_pieces(
    doc: ezdxf.document.Drawing,
    project: GarageProjectData,
    bom: tuple[BomGroup, ...],
) -> None:
    """Desenha detalhes individuais das peças com CORTE AA e o Detalhe A da base."""
    msp = doc.modelspace()
    nodes_by_id = {n.id: n for n in project.nodes}
    sections_by_name = {s.name: s for s in project.sections}

    ox_pieces, oy_pieces = 8420.0, 2750.0
    col_sec_ref = next(
        (
            sections_by_name[g.section_name]
            for g in bom
            if g.role in (MemberRole.CONTINUOUS_COLUMN, MemberRole.COLUMN) and g.section_name in sections_by_name
        ),
        None,
    )
    add_text(msp, "DETALHAMENTO INDIVIDUAL DAS PEÇAS E SEÇÕES (CORTE AA) - SEM ESCALA", ox_pieces, oy_pieces + 280.0, 68.0)
    for idx, group in enumerate(bom):
        col = idx % 2
        row = idx // 2
        cx = ox_pieces + col * 2060.0
        cy = oy_pieces - row * 980.0
        sec = sections_by_name[group.section_name]
        _draw_single_piece_shop_card(msp, group, sec, cx, cy, col_sec_ref)

    _draw_detail_a_base(msp, project, nodes_by_id, 5200.0, -4500.0)
    _ = ProfileKind.UE
