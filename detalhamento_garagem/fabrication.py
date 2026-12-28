"""Normalização do modelo analítico do RFEM 6 para peças reais de fabricação."""

from __future__ import annotations

import math
from dataclasses import replace
from typing import Final

from detalhamento_garagem.cutlist import classify_member_role
from detalhamento_garagem.domain import (
    CrossSectionSpec,
    GarageProjectData,
    MemberModel,
    MemberRole,
    Meters,
    NodeId,
    NodePoint,
    ProfileKind,
    SectionId,
)

STEEL_DENSITY_KG_M3: Final = 7850.0


def _member_dir(member: MemberModel, nodes_by_id: dict[NodeId, NodePoint]) -> tuple[float, float, float]:
    p1 = nodes_by_id[member.node_ids[0]]
    p2 = nodes_by_id[member.node_ids[-1]]
    dx = float(p2.x_m) - float(p1.x_m)
    dy = float(p2.y_m) - float(p1.y_m)
    dz = float(p2.z_m) - float(p1.z_m)
    norm = math.sqrt(dx * dx + dy * dy + dz * dz)
    if norm <= 1e-9:
        return (0.0, 0.0, 0.0)
    return (dx / norm, dy / norm, dz / norm)


def _are_collinear_connected(
    base: MemberModel,
    col: MemberModel,
    nodes_by_id: dict[NodeId, NodePoint],
) -> tuple[bool, bool]:
    """Retorna (eh_par_colinear, precisa_inverter_base) se base e pilar se conectam."""
    if len(base.node_ids) < 2 or len(col.node_ids) < 2:
        return (False, False)

    shared_direct = base.node_ids[-1] == col.node_ids[0]
    shared_reverse = base.node_ids[0] == col.node_ids[0]
    if not shared_direct and not shared_reverse:
        return (False, False)

    v_base = _member_dir(base, nodes_by_id)
    v_col = _member_dir(col, nodes_by_id)
    dot = abs(v_base[0] * v_col[0] + v_base[1] * v_col[1] + v_base[2] * v_col[2])
    return (dot >= 0.995, shared_reverse)


def _build_closure_plate_section(
    col_sec: CrossSectionSpec,
    next_id: int,
) -> CrossSectionSpec:
    """Cria especificação da chapa de fechamento na mesma espessura do Ue do pilar."""
    w_mm = col_sec.height_mm
    t_mm = col_sec.thickness_mm
    area_cm2 = round((w_mm * t_mm) / 100.0, 2)
    mass_kg_m = round((w_mm / 1000.0) * (t_mm / 1000.0) * STEEL_DENSITY_KG_M3, 4)
    surface_m2_m = round(w_mm / 1000.0, 4)
    return CrossSectionSpec(
        id=SectionId(next_id),
        name=f"Chapa {w_mm:.0f}x{t_mm:.2f}",
        material_id=col_sec.material_id,
        height_mm=w_mm,
        width_mm=t_mm,
        lip_mm=0.0,
        thickness_mm=t_mm,
        area_cm2=area_cm2,
        mass_kg_per_m=mass_kg_m,
        surface_area_m2_per_m=surface_m2_m,
        profile_kind=ProfileKind.PLATE,
    )


def normalize_project_for_detailing(project: GarageProjectData) -> GarageProjectData:
    """Converte base equivalente RHS do RFEM em pilar Ue contínuo + chapa de fechamento."""
    nodes_by_id = {n.id: n for n in project.nodes}
    sections_by_id = {s.id: s for s in project.sections}
    roles = {int(m.id): classify_member_role(m, nodes_by_id) for m in project.members}

    rhs_bases = [
        m
        for m in project.members
        if roles[int(m.id)] == MemberRole.BASE_STIFFENED
        and sections_by_id[m.section_id].profile_kind == ProfileKind.RHS
    ]
    if not rhs_bases:
        return project

    upper_cols = [m for m in project.members if roles[int(m.id)] == MemberRole.COLUMN]
    closure_sections: dict[int, CrossSectionSpec] = {}
    next_sec_id = max((int(s.id) for s in project.sections), default=0) + 1

    replacements: dict[int, MemberModel] = {}
    for base_m in rhs_bases:
        matched_pair: tuple[MemberModel, bool] | None = None
        for col_m in upper_cols:
            ok, rev_base = _are_collinear_connected(base_m, col_m, nodes_by_id)
            if ok:
                matched_pair = (col_m, rev_base)
                break
        if matched_pair is None:
            continue

        col_m, rev_base = matched_pair
        col_sec = sections_by_id[col_m.section_id]
        if col_sec.profile_kind != ProfileKind.UE:
            continue

        sec_key = int(col_sec.id)
        if sec_key not in closure_sections:
            closure_sections[sec_key] = _build_closure_plate_section(col_sec, next_sec_id)
            next_sec_id += 1
        closure_sec = closure_sections[sec_key]

        ordered_base_nodes = tuple(reversed(base_m.node_ids)) if rev_base else base_m.node_ids
        merged_nodes = ordered_base_nodes[:-1] + col_m.node_ids
        merged_len = Meters(round(float(base_m.length_m) + float(col_m.length_m), 6))

        replacements[int(col_m.id)] = replace(
            col_m,
            node_ids=merged_nodes,
            length_m=merged_len,
            comment=f"Pilar Principal Contínuo (B{int(base_m.id)}+B{int(col_m.id)})",
        )
        replacements[int(base_m.id)] = replace(
            base_m,
            node_ids=ordered_base_nodes,
            section_id=closure_sec.id,
            comment=f"Fechamento Base Chapa #{col_sec.thickness_mm:.2f} (B{int(base_m.id)})",
        )

    if not replacements:
        return project

    new_members = tuple(replacements.get(int(m.id), m) for m in project.members)
    used_section_ids = {m.section_id for m in new_members}
    all_sections = list(project.sections) + list(closure_sections.values())
    filtered_sections = tuple(s for s in all_sections if s.id in used_section_ids)
    return replace(project, sections=filtered_sections, members=new_members)
