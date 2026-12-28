"""Conversão da geometria analítica em peças físicas de corte, BOM e plano de barras 6 m."""

from __future__ import annotations

import math
from typing import Final, assert_never

from detalhamento_garagem.domain import (
    BomGroup,
    CommercialBarCut,
    CommercialBarPlan,
    CrossSectionSpec,
    CutPiece,
    GarageProjectData,
    MemberModel,
    MemberRole,
    NodeId,
    NodePoint,
    ProfileKind,
    SectionId,
)

COLLINEAR_DOT_MIN: Final = 0.9995
ROLE_ORDER: Final[dict[MemberRole, int]] = {
    MemberRole.CONTINUOUS_COLUMN: 1,
    MemberRole.BASE_CLOSURE: 2,
    MemberRole.BASE_STIFFENED: 3,
    MemberRole.COLUMN: 4,
    MemberRole.MAIN_BEAM: 5,
    MemberRole.LONGITUDINAL_BRACE: 6,
    MemberRole.TRANSVERSE_BRACE: 7,
    MemberRole.PURLIN: 8,
    MemberRole.OTHER: 9,
}


def classify_member_role(
    member: MemberModel,
    nodes_by_id: dict[NodeId, NodePoint],
) -> MemberRole:
    """Classifica o papel estrutural da barra pela geometria e IDs da garagem."""
    pts = [nodes_by_id[nid] for nid in member.node_ids]
    xs = [float(p.x_m) for p in pts]
    ys = [float(p.y_m) for p in pts]
    zs = [float(p.z_m) for p in pts]
    dx = max(xs) - min(xs)
    dy = max(ys) - min(ys)
    dz = max(zs) - min(zs)
    min_abs_z = min(abs(z) for z in zs)
    comment_lower = member.comment.lower()

    if dx < 0.25 and dy > 0.10 and dz > 0.10:
        return MemberRole.TRANSVERSE_BRACE
    if dx < 1e-3 and dy > 0.30 and dz < 1e-3:
        return MemberRole.PURLIN
    if "fechamento" in comment_lower and dy < 1e-3:
        return MemberRole.BASE_CLOSURE
    if "contínuo" in comment_lower and dy < 1e-3:
        return MemberRole.CONTINUOUS_COLUMN
    if "base" in comment_lower and dy < 1e-3:
        return MemberRole.BASE_STIFFENED
    if dy < 1e-3 and min_abs_z < 0.05 and dz <= 0.55 and dz > 2.2 * dx:
        return MemberRole.BASE_STIFFENED
    if dy < 1e-3 and dz > 0.35 and (
        ("pilar" in comment_lower and "mão" not in comment_lower) or dz > 2.2 * dx
    ):
        return MemberRole.COLUMN
    if dy < 1e-3 and dz > 0.35 and dx > 0.35:
        return MemberRole.LONGITUDINAL_BRACE
    if dy < 1e-3 and dx > 2.0:
        return MemberRole.MAIN_BEAM
    return MemberRole.OTHER


def _unit_vec(a: NodePoint, b: NodePoint) -> tuple[float, float, float]:
    dx = float(b.x_m) - float(a.x_m)
    dy = float(b.y_m) - float(a.y_m)
    dz = float(b.z_m) - float(a.z_m)
    norm = math.sqrt(dx * dx + dy * dy + dz * dz)
    if norm <= 1e-9:
        return (0.0, 0.0, 0.0)
    return (dx / norm, dy / norm, dz / norm)


def split_non_collinear_runs(
    node_ids: tuple[NodeId, ...],
    nodes_by_id: dict[NodeId, NodePoint],
) -> list[tuple[NodeId, NodeId]]:
    """Mantém trechos colineares contínuos e divide apenas nos vértices com mudança de direção."""
    if len(node_ids) < 2:
        return []
    if len(node_ids) == 2:
        return [(node_ids[0], node_ids[1])]

    runs: list[tuple[NodeId, NodeId]] = []
    run_start = node_ids[0]
    prev_vec = _unit_vec(nodes_by_id[node_ids[0]], nodes_by_id[node_ids[1]])

    for idx in range(1, len(node_ids) - 1):
        curr_vec = _unit_vec(nodes_by_id[node_ids[idx]], nodes_by_id[node_ids[idx + 1]])
        dot = prev_vec[0] * curr_vec[0] + prev_vec[1] * curr_vec[1] + prev_vec[2] * curr_vec[2]
        if dot < COLLINEAR_DOT_MIN:
            runs.append((run_start, node_ids[idx]))
            run_start = node_ids[idx]
        prev_vec = curr_vec

    runs.append((run_start, node_ids[-1]))
    return runs


def _compute_cut_angles(
    role: MemberRole,
    a: NodePoint,
    b: NodePoint,
) -> tuple[float, float]:
    """Estima ângulo de chanfro em relação ao corte reto (0° = corte esquadro 90°)."""
    dx = abs(float(b.x_m) - float(a.x_m))
    dy = abs(float(b.y_m) - float(a.y_m))
    dz = abs(float(b.z_m) - float(a.z_m))
    horiz = math.hypot(dx, dy)

    match role:
        case MemberRole.BASE_STIFFENED | MemberRole.BASE_CLOSURE:
            if dx > 1e-3 and dz > 1e-9:
                return (round(math.degrees(math.atan2(dx, dz)), 1), 0.0)
            return (0.0, 0.0)
        case MemberRole.COLUMN:
            if dx > 1e-3 and dz > 1e-9:
                tilt = math.degrees(math.atan2(dx, dz))
                return (0.0, round(tilt + 2.86, 1))
            return (0.0, 0.0)
        case MemberRole.CONTINUOUS_COLUMN:
            if dx > 1e-3 and dz > 1e-9:
                tilt = math.degrees(math.atan2(dx, dz))
                return (round(tilt, 1), round(tilt + 2.86, 1))
            return (0.0, 2.9)
        case MemberRole.LONGITUDINAL_BRACE | MemberRole.TRANSVERSE_BRACE:
            angle_horiz = math.degrees(math.atan2(dz, horiz)) if horiz > 1e-9 else 0.0
            return (round(angle_horiz, 1), round(90.0 - angle_horiz, 1))
        case MemberRole.MAIN_BEAM:
            slope_deg = math.degrees(math.atan2(dz, dx)) if dx > 1e-9 else 0.0
            return (round(slope_deg, 1), round(slope_deg, 1))
        case MemberRole.PURLIN | MemberRole.OTHER:
            return (0.0, 0.0)
        case unreachable:
            assert_never(unreachable)


def build_cut_pieces(project: GarageProjectData) -> tuple[CutPiece, ...]:
    """Gera todas as peças individuais de corte a partir das barras do modelo."""
    nodes_by_id = {n.id: n for n in project.nodes}
    sections_by_id: dict[SectionId, CrossSectionSpec] = {s.id: s for s in project.sections}
    pieces: list[CutPiece] = []

    for member in sorted(project.members, key=lambda m: int(m.id)):
        sec = sections_by_id[member.section_id]
        role = classify_member_role(member, nodes_by_id)
        runs = split_non_collinear_runs(member.node_ids, nodes_by_id)
        for seg_idx, (n_start_id, n_end_id) in enumerate(runs, start=1):
            p1, p2 = nodes_by_id[n_start_id], nodes_by_id[n_end_id]
            length_m = math.dist(
                (float(p1.x_m), float(p1.y_m), float(p1.z_m)),
                (float(p2.x_m), float(p2.y_m), float(p2.z_m)),
            )
            start_ang, end_ang = _compute_cut_angles(role, p1, p2)
            tag = f"B{int(member.id)}" if len(runs) == 1 else f"B{int(member.id)}.{seg_idx}"
            pieces.append(
                CutPiece(
                    piece_tag=tag,
                    member_id=member.id,
                    role=role,
                    section_id=member.section_id,
                    start_node=n_start_id,
                    end_node=n_end_id,
                    length_mm=round(length_m * 1000.0, 1),
                    start_cut_angle_deg=start_ang,
                    end_cut_angle_deg=end_ang,
                    rotation_deg=round(math.degrees(member.rotation_rad), 1),
                    mass_kg=round(length_m * sec.mass_kg_per_m, 3),
                    surface_area_m2=round(length_m * sec.surface_area_m2_per_m, 3),
                )
            )

    return tuple(pieces)


def build_bom(
    project: GarageProjectData,
    pieces: tuple[CutPiece, ...],
) -> tuple[BomGroup, ...]:
    """Agrupa peças idênticas em posições P01, P02... para fabricação e compra."""
    sections_by_id = {s.id: s for s in project.sections}
    materials_by_id = {m.id: m for m in project.materials}

    buckets: dict[tuple[int, int, str, int], list[CutPiece]] = {}
    for piece in pieces:
        key = (
            ROLE_ORDER[piece.role],
            int(piece.section_id),
            piece.role.value,
            round(piece.length_mm),
        )
        buckets.setdefault(key, []).append(piece)

    groups: list[BomGroup] = []
    for pos_idx, key in enumerate(sorted(buckets), start=1):
        group_pieces = buckets[key]
        sample = group_pieces[0]
        sec = sections_by_id[sample.section_id]
        mat = materials_by_id[sec.material_id]
        avg_len_mm = round(
            sum(p.length_mm for p in group_pieces) / len(group_pieces), 1
        )
        total_len_m = round(sum(p.length_mm for p in group_pieces) / 1000.0, 3)
        total_mass = round(sum(p.mass_kg for p in group_pieces), 2)
        total_area = round(sum(p.surface_area_m2 for p in group_pieces), 2)
        unit_mass = round(total_mass / len(group_pieces), 2)

        if sample.start_cut_angle_deg == 0.0 and sample.end_cut_angle_deg == 0.0:
            cut_note = "Reto (90° / 90°)"
        else:
            cut_note = (
                f"{sample.start_cut_angle_deg:.1f}° / {sample.end_cut_angle_deg:.1f}°"
            )

        groups.append(
            BomGroup(
                position=f"P{pos_idx:02d}",
                role=sample.role,
                section_name=sec.name,
                material_name=mat.name,
                cut_length_mm=avg_len_mm,
                quantity=len(group_pieces),
                unit_mass_kg=unit_mass,
                total_mass_kg=total_mass,
                total_length_m=total_len_m,
                total_surface_m2=total_area,
                cut_angles_note=cut_note,
                member_refs=tuple(p.piece_tag for p in group_pieces),
                profile_kind=sec.profile_kind,
            )
        )

    return tuple(groups)


def nest_commercial_bars(
    bom: tuple[BomGroup, ...],
    bar_length_mm: float = 6000.0,
    kerf_mm: float = 3.0,
) -> tuple[CommercialBarPlan, ...]:
    """Otimiza cortes em barras comerciais de 6,00 m via First-Fit Decreasing."""
    by_section: dict[str, list[tuple[float, str]]] = {}
    for group in bom:
        if group.profile_kind == ProfileKind.PLATE:
            continue
        items = by_section.setdefault(group.section_name, [])
        items.extend((group.cut_length_mm, group.position) for _ in range(group.quantity))

    plans: list[CommercialBarPlan] = []
    for section_name in sorted(by_section):
        cuts = sorted(by_section[section_name], key=lambda item: item[0], reverse=True)
        bins_cuts: list[list[float]] = []
        bins_pos: list[list[str]] = []

        for cut_mm, pos in cuts:
            placed = False
            for idx, existing in enumerate(bins_cuts):
                used = sum(existing) + kerf_mm * len(existing)
                if used + cut_mm <= bar_length_mm + 1e-6:
                    existing.append(cut_mm)
                    bins_pos[idx].append(pos)
                    placed = True
                    break
            if not placed:
                bins_cuts.append([cut_mm])
                bins_pos.append([pos])

        bar_cuts: list[CommercialBarCut] = []
        total_cut = 0.0
        for b_idx, (c_list, p_list) in enumerate(zip(bins_cuts, bins_pos, strict=True), start=1):
            cut_sum = sum(c_list)
            total_cut += cut_sum
            kerf_total = kerf_mm * max(0, len(c_list) - 1)
            waste = max(0.0, round(bar_length_mm - cut_sum - kerf_total, 1))
            bar_cuts.append(
                CommercialBarCut(
                    bar_index=b_idx,
                    cuts_mm=tuple(round(v, 1) for v in c_list),
                    positions=tuple(p_list),
                    waste_mm=waste,
                )
            )

        total_stock = len(bar_cuts) * bar_length_mm
        efficiency = round((total_cut / total_stock) * 100.0, 1) if total_stock > 0 else 0.0
        plans.append(
            CommercialBarPlan(
                section_name=section_name,
                bar_length_mm=bar_length_mm,
                bars_required=len(bar_cuts),
                total_cut_mm=round(total_cut, 1),
                efficiency_pct=efficiency,
                bars=tuple(bar_cuts),
            )
        )

    return tuple(plans)
