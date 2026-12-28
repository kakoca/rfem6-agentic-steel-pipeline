"""Quadros técnicos DXF: Lista de Materiais (com croqui), Plano de Barras 6 m e Carimbo."""

from __future__ import annotations

import ezdxf
from ezdxf.layouts import Modelspace

from detalhamento_garagem.domain import (
    BomGroup,
    CommercialBarPlan,
    CrossSectionSpec,
    GarageProjectData,
    MaterialId,
    ProfileKind,
    SectionId,
)
from detalhamento_garagem.dxf_primitives import add_text
from detalhamento_garagem.profile_geometry import section_outline_polygons


def _text(
    msp: Modelspace,
    content: str,
    x: float,
    y: float,
    height: float = 36.0,
    layer: str = "TABELAS",
) -> None:
    add_text(msp, content, x, y, height=height, layer=layer)


def _draw_profile_glyph(
    msp: Modelspace,
    group: BomGroup,
    sections_by_name: dict[str, CrossSectionSpec],
    cx: float,
    cy: float,
) -> None:
    sec = sections_by_name.get(group.section_name)
    if sec is None:
        sec = CrossSectionSpec(
            id=SectionId(0),
            name=group.section_name,
            material_id=MaterialId(0),
            height_mm=100.0,
            width_mm=50.0,
            lip_mm=15.0,
            thickness_mm=2.0,
            area_cm2=4.0,
            mass_kg_per_m=3.1,
            surface_area_m2_per_m=0.4,
            profile_kind=group.profile_kind,
        )
    scale = 75.0 / max(sec.height_mm, 40.0)
    layer = "DETALHES" if sec.profile_kind == ProfileKind.PLATE else "PERFIS"
    for poly in section_outline_polygons(sec, (cx, cy), scale=scale):
        msp.add_lwpolyline(poly, close=True, dxfattribs={"layer": layer, "lineweight": 25})


def _draw_materials_grid(
    msp: Modelspace,
    sections_by_name: dict[str, CrossSectionSpec],
    bom: tuple[BomGroup, ...],
    ox: float,
    oy: float,
) -> float:
    table_w = 5550.0
    row_h = 155.0
    _text(
        msp,
        "QUADRO 1 - LISTA DE MATERIAIS / LISTA DE CORTE (BOM)",
        ox + 40.0,
        oy + 95.0,
        58.0,
    )

    col_bounds = (0.0, 260.0, 1580.0, 1860.0, 2860.0, 3120.0, 3620.0, 4050.0, 4480.0, 4920.0, table_w)
    headers = (
        "POS",
        "ELEMENTO",
        "PERF.",
        "TIPO / SEÇÃO",
        "QTD",
        "C.UNIT(mm)",
        "C.TOT(m)",
        "P.UN(kg)",
        "P.TOT(kg)",
        "CORTE",
    )

    def draw_row(
        y_top: float,
        values: tuple[str, ...],
        height: float = 26.0,
        glyph_group: BomGroup | None = None,
    ) -> None:
        msp.add_lwpolyline(
            [
                (ox, y_top),
                (ox + table_w, y_top),
                (ox + table_w, y_top - row_h),
                (ox, y_top - row_h),
                (ox, y_top),
            ],
            dxfattribs={"layer": "TABELAS"},
        )
        for bx in col_bounds[1:-1]:
            msp.add_line(
                (ox + bx, y_top),
                (ox + bx, y_top - row_h),
                dxfattribs={"layer": "TABELAS"},
            )
        cy = y_top - row_h / 2.0
        for idx, val in enumerate(values):
            if idx == 2 and glyph_group is not None:
                mid_x = ox + (col_bounds[2] + col_bounds[3]) / 2.0
                _draw_profile_glyph(msp, glyph_group, sections_by_name, mid_x, cy)
                continue
            _text(msp, val, ox + col_bounds[idx] + 22.0, cy, height)

    draw_row(oy, headers, height=26.0)
    cursor_y = oy - row_h
    for group in bom:
        draw_row(
            cursor_y,
            (
                group.position,
                group.role.value,
                "",
                group.section_name,
                str(group.quantity),
                f"{group.cut_length_mm:.0f}",
                f"{group.total_length_m:.2f}",
                f"{group.unit_mass_kg:.2f}",
                f"{group.total_mass_kg:.2f}",
                group.cut_angles_note,
            ),
            glyph_group=group,
        )
        cursor_y -= row_h

    total_mass = sum(g.total_mass_kg for g in bom)
    total_len = sum(g.total_length_m for g in bom)
    total_area = sum(g.total_surface_m2 for g in bom)
    draw_row(
        cursor_y,
        (
            "TOT",
            "ESTRUTURA METÁLICA",
            "-",
            "CF-26 / CONDESA",
            str(sum(g.quantity for g in bom)),
            "-",
            f"{total_len:.2f}",
            "-",
            f"{total_mass:.2f}",
            f"{total_area:.1f} m²",
        ),
        height=27.0,
    )
    return cursor_y - row_h


def _draw_cutting_plan_and_title_block(
    msp: Modelspace,
    project: GarageProjectData,
    bom: tuple[BomGroup, ...],
    plans: tuple[CommercialBarPlan, ...],
    ox: float,
    start_y: float,
) -> None:
    cursor_y = start_y - 220.0
    _text(
        msp,
        "QUADRO 2 - PLANO DE CORTE EM BARRAS COMERCIAIS DE 6,00 m (SERRA 3 mm)",
        ox + 40.0,
        cursor_y + 70.0,
        52.0,
    )
    for plan in plans:
        summary = (
            f"• {plan.section_name}: {plan.bars_required} barra(s) x 6,00 m "
            f"(Aproveit. {plan.efficiency_pct:.1f}%)"
        )
        _text(msp, summary, ox + 40.0, cursor_y - 40.0, 36.0)
        cursor_y -= 115.0
        for bar in plan.bars:
            cuts = " + ".join(
                f"{c:.0f}({pos})" for c, pos in zip(bar.cuts_mm, bar.positions, strict=True)
            )
            _text(
                msp,
                f"   Barra {bar.bar_index}: {cuts} | sobra {bar.waste_mm:.0f} mm",
                ox + 60.0,
                cursor_y - 30.0,
                28.0,
                layer="AUXILIAR",
            )
            cursor_y -= 90.0

    sections_by_name = {s.name: s for s in project.sections}
    plate_groups = [g for g in bom if g.profile_kind == ProfileKind.PLATE]
    for pg in plate_groups:
        sec = sections_by_name.get(pg.section_name)
        t_mm = sec.thickness_mm if sec else 2.0
        w_mm = sec.height_mm if sec else 150.0
        _text(
            msp,
            f"• {pg.section_name} (Fechamento Base): {pg.quantity} pç(s) {w_mm:.0f}x{pg.cut_length_mm:.0f}x{t_mm:.2f} mm ({pg.total_mass_kg:.2f} kg)",
            ox + 40.0,
            cursor_y - 40.0,
            34.0,
        )
        cursor_y -= 100.0

    total_mass = sum(g.total_mass_kg for g in bom)
    total_area = sum(g.total_surface_m2 for g in bom)
    has_rhs = any(s.profile_kind == ProfileKind.RHS for s in project.sections)
    plate_secs = [s for s in project.sections if s.profile_kind == ProfileKind.PLATE]
    if plate_secs:
        profile_std = f"PERFIS: ABNT NBR 6355 + CHAPA FECHAMENTO #{plate_secs[0].thickness_mm:.2f}"
    elif has_rhs:
        profile_std = "PERFIS: ABNT NBR 6355 + RHS EN 10219-2"
    else:
        profile_std = "PERFIS: ABNT NBR 6355"
    table_w = 5550.0
    car_y = -4350.0
    msp.add_lwpolyline(
        [
            (ox, car_y),
            (ox + table_w, car_y),
            (ox + table_w, car_y - 980.0),
            (ox, car_y - 980.0),
            (ox, car_y),
        ],
        dxfattribs={"layer": "CARIMBO", "lineweight": 40},
    )
    _text(
        msp,
        f"PROJETO: {project.model_name} (GARAGEM METÁLICA 2,20 x 4,00 m)",
        ox + 70.0,
        car_y - 160.0,
        52.0,
        layer="CARIMBO",
    )
    _text(
        msp,
        f"MATERIAL: AÇO CF-26 | {profile_std} | NORMAS: AISI S100 / AISC 360 / ACI 318",
        ox + 70.0,
        car_y - 350.0,
        36.0,
        layer="CARIMBO",
    )
    _text(
        msp,
        f"MASSA TOTAL: {total_mass:.2f} kg | ÁREA PINTURA: {total_area:.2f} m² | UNIDADE: mm",
        ox + 70.0,
        car_y - 540.0,
        36.0,
        layer="CARIMBO",
    )
    _text(
        msp,
        "BASE FECHADA: CHAPA 100x250x4,8 mm + 2 NERVURAS + PU EXPANSIVO/PU40 | SOLDA: ER70S-6 >= 4 mm",
        ox + 70.0,
        car_y - 730.0,
        34.0,
        layer="CARIMBO",
    )


def draw_materials_tables_and_title_block(
    doc: ezdxf.document.Drawing,
    project: GarageProjectData,
    bom: tuple[BomGroup, ...],
    plans: tuple[CommercialBarPlan, ...],
) -> None:
    """Desenha Quadro de Materiais (com croqui), Plano de Barras e Carimbo Técnico."""
    msp = doc.modelspace()
    sections_by_name = {s.name: s for s in project.sections}
    end_y = _draw_materials_grid(msp, sections_by_name, bom, 12650.0, 2650.0)
    _draw_cutting_plan_and_title_block(msp, project, bom, plans, 12650.0, end_y)
