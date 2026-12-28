"""Geração de desenhos vetoriais SVG com perfis reais e balões para o relatório HTML."""

from __future__ import annotations

import itertools
import math
from html import escape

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
from detalhamento_garagem.dxf_primitives import piece_pos_lookup
from detalhamento_garagem.profile_geometry import (
    Point2D,
    ViewPlane,
    project_bar_2d,
    section_outline_polygons,
)


def _pos_by_member(bom: tuple[BomGroup, ...]) -> dict[int, str]:
    mapping: dict[int, str] = {}
    for group in bom:
        for ref in group.member_refs:
            raw = ref.removeprefix("B").split(".")[0]
            if raw.isdigit():
                mid = int(raw)
                if mid not in mapping:
                    mapping[mid] = group.position
                elif group.position not in mapping[mid]:
                    mapping[mid] = f"{mapping[mid]}/{group.position}"
    return mapping


def _svg_poly(
    pts_mm: tuple[Point2D, ...],
    tx_fn: tuple[float, float, float],
    fill: str,
    stroke: str,
    stroke_w: str = "1.2",
) -> str:
    ox, oy, sx = tx_fn
    coord_str = " ".join(f"{ox + x * sx:.1f},{oy - y * sx:.1f}" for x, y in pts_mm)
    return f'<polygon points="{coord_str}" fill="{fill}" fill-opacity="0.28" stroke="{stroke}" stroke-width="{stroke_w}"/>'


def _svg_elevation(
    project: GarageProjectData,
    nodes: dict[NodeId, NodePoint],
    sections: dict[SectionId, CrossSectionSpec],
    roles: dict[int, MemberRole],
    pos_map: dict[int, str],
    piece_pos_map: dict[str, str],
) -> str:
    xs_mm = [float(n.x_m) * 1000.0 for n in project.nodes]
    zs_mm = [-float(n.z_m) * 1000.0 for n in project.nodes]
    min_x, max_x = min(xs_mm, default=0.0) - 200.0, max(xs_mm, default=4000.0) + 150.0
    min_z, max_z = min(zs_mm, default=0.0), max(zs_mm, default=2500.0) + 460.0
    sc = min(515.0 / max(1000.0, max_x - min_x), 236.0 / max(1000.0, max_z - min_z))
    ox = 50.0 + (515.0 - (max_x - min_x) * sc) * 0.5 - min_x * sc
    oy = 278.0 + min_z * sc
    tx_params = (ox, oy, sc)
    x_ticks_m: set[float] = set()
    beam_sec = next((s for s in project.sections if abs(s.height_mm - 100.0) < 1.0), project.sections[0])
    slope_deg = 2.86
    tilt_deg = 0.0

    lines: list[str] = [
        '<svg viewBox="0 0 600 340" class="cad-svg" role="img" aria-label="Elevação Longitudinal X-Z">',
        '<rect x="0" y="0" width="600" height="340" fill="#0f172a" rx="8"/>',
        f'<line x1="35" y1="{oy:.1f}" x2="565" y2="{oy:.1f}" stroke="#475569" stroke-dasharray="4 4" stroke-width="1"/>',
    ]

    for m in project.members:
        role = roles[int(m.id)]
        sec = sections[m.section_id]
        pts = [nodes[nid] for nid in m.node_ids]
        if role == MemberRole.PURLIN:
            p0 = pts[0]
            x_ticks_m.add(round(float(p0.x_m), 2))
            px, pz = float(p0.x_m) * 1000.0, -float(p0.z_m) * 1000.0
            rad = math.radians(slope_deg)
            off = (beam_sec.height_mm + sec.height_mm) / 2.0
            cx, cy = px - off * math.sin(rad), pz + off * math.cos(rad)
            for poly in section_outline_polygons(sec, (cx, cy), scale=1.0, angle_deg=slope_deg):
                lines.append(_svg_poly(poly, tx_params, "#a78bfa", "#c4b5fd", "1.0"))
            continue

        if any(abs(float(p.y_m)) > 1e-3 for p in pts):
            continue
        coords = [(float(p.x_m) * 1000.0, -float(p.z_m) * 1000.0) for p in pts]
        is_base = role in (MemberRole.BASE_STIFFENED, MemberRole.BASE_CLOSURE)
        stroke = "#f59e0b" if is_base else "#38bdf8"
        fill = "#fbbf24" if is_base else "#0ea5e9"
        for a, b in itertools.pairwise(coords):
            bar = project_bar_2d(a, b, sec, role, ViewPlane.ELEVATION_XZ, m.rotation_rad)
            lines.append(_svg_poly(bar.outer_poly, tx_params, fill, stroke, "1.2"))
            for h_a, h_b in bar.hidden_segments:
                lines.append(
                    f'<line x1="{ox + h_a[0] * sc:.1f}" y1="{oy - h_a[1] * sc:.1f}" '
                    f'x2="{ox + h_b[0] * sc:.1f}" y2="{oy - h_b[1] * sc:.1f}" '
                    f'stroke="{stroke}" stroke-dasharray="3 2" stroke-width="0.7" stroke-opacity="0.75"/>'
                )
        if role in (MemberRole.BASE_STIFFENED, MemberRole.BASE_CLOSURE, MemberRole.CONTINUOUS_COLUMN):
            x_ticks_m.add(round(float(pts[0].x_m), 2))
        if role == MemberRole.MAIN_BEAM:
            beam_sec = sec
            x_ticks_m.update((round(float(pts[0].x_m), 2), round(float(pts[-1].x_m), 2)))
            slope_deg = math.degrees(math.atan2(coords[-1][1] - coords[0][1], coords[-1][0] - coords[0][0]))
        if role in (MemberRole.COLUMN, MemberRole.CONTINUOUS_COLUMN) and abs(coords[-1][0] - coords[0][0]) > 5.0:
            x_ticks_m.add(round(float(pts[-1].x_m), 2))
            tilt_deg = math.degrees(math.atan2(abs(coords[-1][0] - coords[0][0]), abs(coords[-1][1] - coords[0][1])))

        if role == MemberRole.LONGITUDINAL_BRACE:
            runs = split_non_collinear_runs(m.node_ids, nodes)
            for seg_idx, (n_a, n_b) in enumerate(runs, start=1):
                sx_a, sy_a = ox + float(nodes[n_a].x_m) * 1000.0 * sc, oy + float(nodes[n_a].z_m) * 1000.0 * sc
                sx_b, sy_b = ox + float(nodes[n_b].x_m) * 1000.0 * sc, oy + float(nodes[n_b].z_m) * 1000.0 * sc
                bx, by = (sx_a + sx_b) * 0.5, (sy_a + sy_b) * 0.5 + 16.0
                ref = f"B{int(m.id)}" if len(runs) == 1 else f"B{int(m.id)}.{seg_idx}"
                sub_tag = escape(piece_pos_map.get(ref, pos_map.get(int(m.id), f"B{int(m.id)}")))
                lines.append(f'<circle cx="{bx:.1f}" cy="{by:.1f}" r="9.5" fill="#0f172a" stroke="#f59e0b" stroke-width="1"/>')
                lines.append(f'<text x="{bx:.1f}" y="{by + 3.2:.1f}" fill="#f8fafc" font-size="8" text-anchor="middle">{sub_tag}</text>')
            continue

        mx = ox + (coords[0][0] + coords[-1][0]) * 0.5 * sc
        my = oy - (coords[0][1] + coords[-1][1]) * 0.5 * sc
        tag = escape(pos_map.get(int(m.id), f"B{int(m.id)}"))
        bx, by = (
            (mx - 22.0, my)
            if role in (MemberRole.BASE_STIFFENED, MemberRole.BASE_CLOSURE, MemberRole.COLUMN, MemberRole.CONTINUOUS_COLUMN)
            else (mx + 25.0, my - 16.0)
        )
        lines.append(f'<circle cx="{bx:.1f}" cy="{by:.1f}" r="9.5" fill="#0f172a" stroke="#f59e0b" stroke-width="1"/>')
        lines.append(f'<text x="{bx:.1f}" y="{by + 3.2:.1f}" fill="#f8fafc" font-size="8" text-anchor="middle">{tag}</text>')

    title_extra = f" | Pilar {tilt_deg:.1f}°" if tilt_deg > 0.5 else " | Pilar Vertical"
    lines.insert(
        2,
        f'<text x="20" y="22" fill="#94a3b8" font-size="11.5" font-weight="700">'
        f"ELEVAÇÃO (X-Z) COM PERFIS REAIS | i = 5,0%{title_extra}</text>",
    )
    last_tick = -1e9
    for xv in sorted(x_ticks_m):
        px = ox + xv * 1000.0 * sc
        if px - last_tick < 24.0:
            continue
        last_tick = px
        lines.append(f'<line x1="{px:.1f}" y1="{oy:.1f}" x2="{px:.1f}" y2="{oy + 12:.1f}" stroke="#64748b" stroke-width="1"/>')
        lines.append(f'<text x="{px:.1f}" y="{oy + 28:.1f}" fill="#cbd5e1" font-size="9" text-anchor="middle">{xv:.2f}</text>')
    lines.append("</svg>")
    return "\n".join(lines)


def _svg_front_and_plan(
    project: GarageProjectData,
    nodes: dict[NodeId, NodePoint],
    sections: dict[SectionId, CrossSectionSpec],
    roles: dict[int, MemberRole],
) -> str:
    xs_mm = [float(n.x_m) * 1000.0 for n in project.nodes]
    ys_mm = [float(n.y_m) * 1000.0 for n in project.nodes]
    zs_mm = [-float(n.z_m) * 1000.0 for n in project.nodes]
    min_x, max_x = min(xs_mm, default=0.0), max(xs_mm, default=4000.0)
    min_y, max_y = min(ys_mm, default=0.0), max(ys_mm, default=2200.0)
    min_z, max_z = min(zs_mm, default=0.0), max(zs_mm, default=2500.0) + 320.0
    span_x = max(500.0, max_x - min_x)
    span_y = max(500.0, max_y - min_y)

    sc_yz = min(220.0 / (span_y + 180.0), 236.0 / max(500.0, max_z - min_z))
    ox_yz = 35.0 + (220.0 - span_y * sc_yz) * 0.5 - min_y * sc_yz
    oy_yz = 278.0 + min_z * sc_yz
    tx_yz = (ox_yz, oy_yz, sc_yz)
    col_top_x = min(
        (
            float(nodes[m.node_ids[-1]].x_m)
            for m in project.members
            if roles[int(m.id)] in (MemberRole.COLUMN, MemberRole.CONTINUOUS_COLUMN)
        ),
        default=1.33,
    )
    purlins = [m for m in project.members if roles[int(m.id)] == MemberRole.PURLIN]
    pillar_purlin = min(purlins, key=lambda m: abs(float(nodes[m.node_ids[0]].x_m) - col_top_x), default=None)

    lines: list[str] = [
        '<svg viewBox="0 0 600 340" class="cad-svg" role="img" aria-label="Vista Transversal e Planta">',
        '<rect x="0" y="0" width="600" height="340" fill="#0f172a" rx="8"/>',
        '<text x="20" y="22" fill="#94a3b8" font-size="11.5" font-weight="700">VISTA TRANSVERSAL (Y-Z) &amp; PLANTA (X-Y) — PERFIS REAIS</text>',
        f'<line x1="25" y1="{oy_yz:.1f}" x2="265" y2="{oy_yz:.1f}" stroke="#475569" stroke-dasharray="4 4"/>',
    ]

    for m in project.members:
        role = roles[int(m.id)]
        if role not in (
            MemberRole.BASE_STIFFENED,
            MemberRole.BASE_CLOSURE,
            MemberRole.COLUMN,
            MemberRole.CONTINUOUS_COLUMN,
            MemberRole.TRANSVERSE_BRACE,
        ) and m != pillar_purlin:
            continue
        if role == MemberRole.TRANSVERSE_BRACE and abs(float(nodes[m.node_ids[0]].x_m) - col_top_x) > 0.35:
            continue
        pts = [nodes[nid] for nid in m.node_ids]
        sec = sections[m.section_id]
        coords = [(float(p.y_m) * 1000.0, -float(p.z_m) * 1000.0) for p in pts]
        is_base_el = role in (MemberRole.BASE_STIFFENED, MemberRole.BASE_CLOSURE)
        stroke = "#f59e0b" if is_base_el else "#22c55e"
        fill = "#fbbf24" if is_base_el else "#16a34a"
        for a, b in itertools.pairwise(coords):
            bar = project_bar_2d(a, b, sec, role, ViewPlane.FRONT_YZ, m.rotation_rad)
            lines.append(_svg_poly(bar.outer_poly, tx_yz, fill, stroke, "1.1"))

    sc_xy = min(260.0 / (span_x + 150.0), 185.0 / (span_y + 150.0))
    ox_xy = 305.0 + (260.0 - span_x * sc_xy) * 0.5 - min_x * sc_xy
    oy_xy = 250.0 - (185.0 - span_y * sc_xy) * 0.5 + min_y * sc_xy
    tx_xy = (ox_xy, oy_xy, sc_xy)
    for m in project.members:
        role = roles[int(m.id)]
        sec = sections[m.section_id]
        pts = [nodes[nid] for nid in m.node_ids]
        if role in (MemberRole.MAIN_BEAM, MemberRole.PURLIN):
            coords = [(float(p.x_m) * 1000.0, float(p.y_m) * 1000.0) for p in pts]
            stroke = "#a78bfa" if role == MemberRole.PURLIN else "#38bdf8"
            fill = "#8b5cf6" if role == MemberRole.PURLIN else "#0ea5e9"
            for a, b in itertools.pairwise(coords):
                bar = project_bar_2d(a, b, sec, role, ViewPlane.PLAN_XY, m.rotation_rad)
                lines.append(_svg_poly(bar.outer_poly, tx_xy, fill, stroke, "1.0"))
        elif role in (MemberRole.BASE_STIFFENED, MemberRole.CONTINUOUS_COLUMN):
            bx, by = float(pts[0].x_m) * 1000.0, float(pts[0].y_m) * 1000.0
            hx, hy = sec.height_mm / 2.0, sec.width_mm / 2.0
            rect = ((bx - hx, by - hy), (bx + hx, by - hy), (bx + hx, by + hy), (bx - hx, by + hy))
            lines.append(_svg_poly(rect, tx_xy, "#f59e0b", "#fbbf24", "1.2"))

    area_m2 = (span_x / 1000.0) * (span_y / 1000.0)
    lines.append(
        f'<text x="435" y="278" fill="#cbd5e1" font-size="10" text-anchor="middle">'
        f"Planta {span_y / 1000.0:.2f} m x {span_x / 1000.0:.2f} m ({area_m2:.2f} m²)</text>"
    )
    lines.append(
        f'<text x="145" y="306" fill="#cbd5e1" font-size="10" text-anchor="middle">'
        f"Vão {span_y / 1000.0:.2f} m | Bases e MFs Transv.</text>"
    )
    lines.append("</svg>")
    return "\n".join(lines)


def build_svg_views(
    project: GarageProjectData,
    bom: tuple[BomGroup, ...],
) -> tuple[str, str]:
    """Retorna os SVGs de Elevação Longitudinal e Vista Transversal/Planta com dimensões reais."""
    nodes = {n.id: n for n in project.nodes}
    sections = {s.id: s for s in project.sections}
    roles = {int(m.id): classify_member_role(m, nodes) for m in project.members}
    pos_map = _pos_by_member(bom)
    piece_pos_map = piece_pos_lookup(bom)
    return (
        _svg_elevation(project, nodes, sections, roles, pos_map, piece_pos_map),
        _svg_front_and_plan(project, nodes, sections, roles),
    )
