"""Desenho das vistas ortográficas principais com dimensões reais e balões no DXF."""

from __future__ import annotations

import itertools
import math
from typing import Final

import ezdxf
from ezdxf.enums import TextEntityAlignment
from ezdxf.layouts import Modelspace

from detalhamento_garagem.cutlist import classify_member_role, split_non_collinear_runs
from detalhamento_garagem.domain import (
    BomGroup,
    CrossSectionSpec,
    GarageProjectData,
    MemberRole,
    NodeId,
    NodePoint,
    SectionId,
)
from detalhamento_garagem.dxf_primitives import (
    add_balloon,
    add_dim_h,
    add_dim_v,
    add_text,
    draw_bar_real,
    piece_pos_lookup,
    pos_lookup,
)
from detalhamento_garagem.profile_geometry import (
    Point2D,
    ViewPlane,
    section_outline_polygons,
)

SCALE_MM: Final = 1000.0


def _draw_elevation_xz(
    msp: Modelspace,
    project: GarageProjectData,
    nodes_by_id: dict[NodeId, NodePoint],
    sections_by_id: dict[SectionId, CrossSectionSpec],
    roles_by_id: dict[int, MemberRole],
    pos_by_member: dict[int, str],
    pos_by_piece: dict[str, str],
) -> None:
    """Desenha Elevação Longitudinal (X-Z) com perfis reais, terças em corte e balões."""
    add_text(
        msp,
        "ELEVAÇÃO LONGITUDINAL (PÓRTICO X-Z) - ESCALA 1:1 (mm)",
        2000.0,
        3280.0,
        82.0,
        align=TextEntityAlignment.MIDDLE_CENTER,
    )
    msp.add_line((-350.0, 0.0), (4350.0, 0.0), dxfattribs={"layer": "AUXILIAR"})

    roof_x_set: set[float] = set()
    z_col_set: set[float] = {0.0}
    beam_sec = next((s for s in project.sections if abs(s.height_mm - 100.0) < 1.0), project.sections[0])
    beam_slope_deg = 2.86
    base_pt: Point2D = (1000.0, 0.0)
    brace_front_x: float | None = None

    for member in project.members:
        pts = [nodes_by_id[nid] for nid in member.node_ids]
        role = roles_by_id[int(member.id)]
        sec = sections_by_id[member.section_id]
        if role == MemberRole.PURLIN:
            p0 = pts[0]
            px, pz = float(p0.x_m) * SCALE_MM, -float(p0.z_m) * SCALE_MM
            roof_x_set.add(round(px, 1))
            rad = math.radians(beam_slope_deg)
            off = (beam_sec.height_mm + sec.height_mm) / 2.0
            cx, cy = px - off * math.sin(rad), pz + off * math.cos(rad)
            for poly in section_outline_polygons(sec, (cx, cy), scale=1.0, angle_deg=beam_slope_deg):
                msp.add_lwpolyline(poly, close=True, dxfattribs={"layer": "PERFIS", "lineweight": 30})
            if int(member.id) == 24:
                add_balloon(msp, pos_by_member.get(24, "P07"), (cx, cy + sec.height_mm / 2.0), (cx - 120.0, cy + 280.0))
            continue

        if any(abs(float(p.y_m)) > 1e-3 for p in pts):
            continue
        coords = [(float(p.x_m) * SCALE_MM, -float(p.z_m) * SCALE_MM) for p in pts]
        bar_layer = "DETALHES" if role == MemberRole.BASE_CLOSURE else "ESTRUTURA"
        for a, b in itertools.pairwise(coords):
            draw_bar_real(msp, a, b, sec, role, ViewPlane.ELEVATION_XZ, member.rotation_rad, layer=bar_layer)
        for p in pts:
            if role in (MemberRole.BASE_STIFFENED, MemberRole.BASE_CLOSURE, MemberRole.COLUMN, MemberRole.CONTINUOUS_COLUMN):
                z_col_set.add(round(-float(p.z_m) * SCALE_MM, 1))

        mid = ((coords[0][0] + coords[-1][0]) / 2.0, (coords[0][1] + coords[-1][1]) / 2.0)
        tag = pos_by_member.get(int(member.id), f"B{int(member.id)}")
        if role in (MemberRole.BASE_STIFFENED, MemberRole.BASE_CLOSURE):
            base_pt = coords[0]
            add_balloon(msp, tag, coords[0], (coords[0][0] - 320.0, 220.0))
        elif role in (MemberRole.COLUMN, MemberRole.CONTINUOUS_COLUMN):
            if role == MemberRole.CONTINUOUS_COLUMN:
                base_pt = coords[0]
            roof_x_set.add(round(coords[-1][0], 1))
            add_balloon(msp, tag, mid, (mid[0] - 360.0, mid[1] + 60.0))
        elif role == MemberRole.MAIN_BEAM:
            beam_sec = sec
            roof_x_set.update((round(coords[0][0], 1), round(coords[-1][0], 1)))
            beam_slope_deg = math.degrees(math.atan2(coords[-1][1] - coords[0][1], coords[-1][0] - coords[0][0]))
            add_balloon(msp, tag, (mid[0] + 450.0, mid[1]), (mid[0] + 620.0, mid[1] + 250.0))
        elif role == MemberRole.LONGITUDINAL_BRACE:
            brace_front_x = round(max(c[0] for c in coords), 1)
            runs = split_non_collinear_runs(member.node_ids, nodes_by_id)
            for seg_idx, (n_a, n_b) in enumerate(runs, start=1):
                pa = (float(nodes_by_id[n_a].x_m) * SCALE_MM, -float(nodes_by_id[n_a].z_m) * SCALE_MM)
                pb = (float(nodes_by_id[n_b].x_m) * SCALE_MM, -float(nodes_by_id[n_b].z_m) * SCALE_MM)
                sub_mid = ((pa[0] + pb[0]) / 2.0, (pa[1] + pb[1]) / 2.0)
                ref = f"B{int(member.id)}" if len(runs) == 1 else f"B{int(member.id)}.{seg_idx}"
                sub_tag = pos_by_piece.get(ref, tag)
                center = (
                    (sub_mid[0] - 240.0, sub_mid[1] - 180.0)
                    if sub_mid[0] < base_pt[0] - 10.0
                    else (sub_mid[0] + 240.0, sub_mid[1] - 260.0)
                )
                add_balloon(msp, sub_tag, sub_mid, center)

    msp.add_circle(base_pt, radius=320.0, dxfattribs={"layer": "EIXO", "lineweight": 25})
    add_text(msp, 'Det. "A"', base_pt[0] + 380.0, base_pt[1] + 240.0, 48.0, "DETALHES", TextEntityAlignment.MIDDLE_LEFT)
    add_text(msp, "<- CAIMENTO 5,0% (2,86°)", 1900.0, 3070.0, 46.0, align=TextEntityAlignment.MIDDLE_CENTER)

    roof_xs = sorted(roof_x_set)
    for x1, x2 in itertools.pairwise(roof_xs):
        if x2 - x1 >= 80.0:
            add_dim_h(msp, (x1, 0.0), (x2, 0.0), -260.0)
    if len(roof_xs) >= 2:
        sup_xs = sorted({roof_xs[0], round(base_pt[0], 1), *( [brace_front_x] if brace_front_x else [] ), roof_xs[-1]})
        for x1, x2 in itertools.pairwise(sup_xs):
            if x2 - x1 >= 80.0:
                add_dim_h(msp, (x1, 0.0), (x2, 0.0), -540.0)
        add_dim_h(msp, (roof_xs[0], 0.0), (roof_xs[-1], 0.0), -820.0)

    for z1, z2 in itertools.pairwise(sorted(z_col_set)):
        if z2 - z1 >= 80.0:
            add_dim_v(msp, (base_pt[0], z1), (base_pt[0], z2), -280.0)
    beam_ys = [
        -float(nodes_by_id[nid].z_m) * SCALE_MM
        for m in project.members
        if roles_by_id[int(m.id)] == MemberRole.MAIN_BEAM
        for nid in m.node_ids
    ]
    if beam_ys:
        add_dim_v(msp, (0.0, 0.0), (0.0, min(beam_ys)), -560.0)
        add_dim_v(msp, (4000.0, 0.0), (4000.0, max(beam_ys)), 4320.0)


def _draw_front_yz(
    msp: Modelspace,
    project: GarageProjectData,
    nodes_by_id: dict[NodeId, NodePoint],
    sections_by_id: dict[SectionId, CrossSectionSpec],
    roles_by_id: dict[int, MemberRole],
    pos_by_member: dict[int, str],
) -> None:
    """Desenha a Vista Transversal (Plano Y-Z) dinamicamente."""
    ox = 5200.0
    add_text(
        msp,
        "VISTA TRANSVERSAL (PÓRTICO Y-Z) - ESCALA 1:1 (mm)",
        ox + 1100.0,
        3280.0,
        82.0,
        align=TextEntityAlignment.MIDDLE_CENTER,
    )
    msp.add_line((ox - 250.0, 0.0), (ox + 2450.0, 0.0), dxfattribs={"layer": "AUXILIAR"})

    purlins = [m for m in project.members if roles_by_id[int(m.id)] == MemberRole.PURLIN]
    col_top_x = min(
        (
            float(nodes_by_id[m.node_ids[-1]].x_m)
            for m in project.members
            if roles_by_id[int(m.id)] in (MemberRole.COLUMN, MemberRole.CONTINUOUS_COLUMN)
        ),
        default=1.33,
    )
    pillar_purlin = min(purlins, key=lambda m: abs(float(nodes_by_id[m.node_ids[0]].x_m) - col_top_x), default=None)
    y_top_stations: set[float] = {0.0, 2200.0}
    z_levels: set[float] = {0.0}
    brace_tagged = False

    for member in project.members:
        role = roles_by_id[int(member.id)]
        if role not in (
            MemberRole.BASE_STIFFENED,
            MemberRole.BASE_CLOSURE,
            MemberRole.COLUMN,
            MemberRole.CONTINUOUS_COLUMN,
            MemberRole.TRANSVERSE_BRACE,
        ) and member != pillar_purlin:
            continue
        if role == MemberRole.TRANSVERSE_BRACE and abs(float(nodes_by_id[member.node_ids[0]].x_m) - col_top_x) > 0.35:
            continue
        pts = [nodes_by_id[nid] for nid in member.node_ids]
        sec = sections_by_id[member.section_id]
        coords = [(ox + float(p.y_m) * SCALE_MM, -float(p.z_m) * SCALE_MM) for p in pts]
        layer_yz = "DETALHES" if role == MemberRole.BASE_CLOSURE else "ESTRUTURA"
        for a, b in itertools.pairwise(coords):
            draw_bar_real(msp, a, b, sec, role, ViewPlane.FRONT_YZ, member.rotation_rad, layer=layer_yz)
        for p in pts:
            z_levels.add(round(-float(p.z_m) * SCALE_MM, 1))
            if role == MemberRole.TRANSVERSE_BRACE:
                y_top_stations.add(round(float(p.y_m) * SCALE_MM, 1))
        if role == MemberRole.TRANSVERSE_BRACE and not brace_tagged:
            mid = ((coords[0][0] + coords[-1][0]) / 2.0, (coords[0][1] + coords[-1][1]) / 2.0)
            add_balloon(msp, pos_by_member.get(int(member.id), "P05"), mid, (mid[0] + 240.0, mid[1] - 200.0))
            brace_tagged = True

    if pillar_purlin is not None:
        pz = -float(nodes_by_id[pillar_purlin.node_ids[0]].z_m) * SCALE_MM
        beam_sec = next((s for s in project.sections if abs(s.height_mm - 100.0) < 1.0), project.sections[0])
        for by in (0.0, 2200.0):
            for poly in section_outline_polygons(beam_sec, (ox + by, pz)):
                msp.add_lwpolyline(poly, close=True, dxfattribs={"layer": "PERFIS", "lineweight": 25})
        add_balloon(msp, pos_by_member.get(int(pillar_purlin.id), "P07"), (ox + 1100.0, pz), (ox + 1100.0, pz - 220.0))

    top_z = max(z_levels)
    for y1, y2 in itertools.pairwise(sorted(y_top_stations)):
        if y2 - y1 >= 40.0:
            add_dim_h(msp, (ox + y1, top_z), (ox + y2, top_z), top_z + 280.0)
    add_dim_h(msp, (ox, 0.0), (ox + 2200.0, 0.0), -280.0)
    for z1, z2 in itertools.pairwise(sorted(z_levels)):
        if z2 - z1 >= 80.0:
            add_dim_v(msp, (ox + 2200.0, z1), (ox + 2200.0, z2), ox + 2440.0)
    add_dim_v(msp, (ox + 2200.0, 0.0), (ox + 2200.0, top_z), ox + 2690.0)


def _draw_plan_xy(
    msp: Modelspace,
    project: GarageProjectData,
    nodes_by_id: dict[NodeId, NodePoint],
    sections_by_id: dict[SectionId, CrossSectionSpec],
    roles_by_id: dict[int, MemberRole],
    pos_by_member: dict[int, str],
) -> None:
    """Desenha a Planta de Cobertura (X-Y) com larguras reais e estações dinâmicas."""
    oy = -4200.0
    add_text(
        msp,
        "PLANTA DE COBERTURA (X-Y) - ÁREA 2,20 x 4,00 m = 8,80 m²",
        2000.0,
        oy + 2580.0,
        82.0,
        align=TextEntityAlignment.MIDDLE_CENTER,
    )

    purlin_xs: set[float] = {0.0, 4000.0}
    for member in project.members:
        role = roles_by_id[int(member.id)]
        pts = [nodes_by_id[nid] for nid in member.node_ids]
        sec = sections_by_id[member.section_id]
        if role in (MemberRole.MAIN_BEAM, MemberRole.PURLIN):
            coords = [(float(p.x_m) * SCALE_MM, oy + float(p.y_m) * SCALE_MM) for p in pts]
            layer = "PERFIS" if role == MemberRole.PURLIN else "ESTRUTURA"
            for a, b in itertools.pairwise(coords):
                draw_bar_real(msp, a, b, sec, role, ViewPlane.PLAN_XY, member.rotation_rad, layer=layer)
            if role == MemberRole.PURLIN:
                px = coords[0][0]
                purlin_xs.add(round(px, 1))
                add_text(
                    msp,
                    f"T{int(member.id)} ({pos_by_member.get(int(member.id), 'P06')})",
                    px + 75.0,
                    oy + 1100.0,
                    42.0,
                    align=TextEntityAlignment.MIDDLE_CENTER,
                    rotation=90.0,
                )
        elif role in (MemberRole.BASE_STIFFENED, MemberRole.CONTINUOUS_COLUMN):
            bx = float(pts[0].x_m) * SCALE_MM
            by = oy + float(pts[0].y_m) * SCALE_MM
            hx, hy = sec.height_mm / 2.0, sec.width_mm / 2.0
            msp.add_lwpolyline(
                [(bx - hx, by - hy), (bx + hx, by - hy), (bx + hx, by + hy), (bx - hx, by + hy)],
                close=True,
                dxfattribs={"layer": "DETALHES", "lineweight": 35},
            )

    add_text(msp, "<- CAIMENTO DA TELHA (i = 5%)", 2000.0, oy + 2390.0, 48.0, align=TextEntityAlignment.MIDDLE_CENTER)
    for x1, x2 in itertools.pairwise(sorted(purlin_xs)):
        if x2 - x1 >= 40.0:
            add_dim_h(msp, (x1, oy), (x2, oy), oy - 280.0)
    add_dim_v(msp, (0.0, oy), (0.0, oy + 2200.0), -280.0)


def draw_orthographic_views(
    doc: ezdxf.document.Drawing,
    project: GarageProjectData,
    bom: tuple[BomGroup, ...],
) -> None:
    """Renderiza Elevação Longitudinal, Vista Transversal e Planta de Cobertura com dimensões reais."""
    msp = doc.modelspace()
    nodes_by_id = {n.id: n for n in project.nodes}
    sections_by_id = {s.id: s for s in project.sections}
    roles_by_id: dict[int, MemberRole] = {
        int(m.id): classify_member_role(m, nodes_by_id) for m in project.members
    }
    pos_by_member = pos_lookup(bom)
    pos_by_piece = piece_pos_lookup(bom)

    _draw_elevation_xz(msp, project, nodes_by_id, sections_by_id, roles_by_id, pos_by_member, pos_by_piece)
    _draw_front_yz(msp, project, nodes_by_id, sections_by_id, roles_by_id, pos_by_member)
    _draw_plan_xy(msp, project, nodes_by_id, sections_by_id, roles_by_id, pos_by_member)
