from __future__ import annotations

import math

import pytest

from detalhamento_garagem.cutlist import (
    build_bom,
    build_cut_pieces,
    nest_commercial_bars,
)
from detalhamento_garagem.domain import (
    CrossSectionSpec,
    GarageProjectData,
    LoadCaseId,
    LoadCaseSpec,
    MaterialId,
    MaterialSpec,
    MemberId,
    MemberModel,
    MemberRole,
    Meters,
    NodalSupportSpec,
    NodeId,
    NodePoint,
    SectionId,
    SupportId,
)


def _sample_project() -> GarageProjectData:
    mat = MaterialSpec(
        id=MaterialId(2),
        name="CF-26 (laminado a frio) | ABNT NBR 8800:2008",
        material_type="TYPE_STEEL",
    )
    sec_viga = CrossSectionSpec(
        id=SectionId(1),
        name="Ue 100x40x17x2.00",
        material_id=MaterialId(2),
        height_mm=100.0,
        width_mm=40.0,
        lip_mm=17.0,
        thickness_mm=2.0,
        area_cm2=4.02,
        mass_kg_per_m=3.1557,
        surface_area_m2_per_m=0.4057,
    )
    sec_pilar = CrossSectionSpec(
        id=SectionId(2),
        name="Ue 150x60x20x2.00",
        material_id=MaterialId(2),
        height_mm=150.0,
        width_mm=60.0,
        lip_mm=20.0,
        thickness_mm=2.0,
        area_cm2=5.94,
        mass_kg_per_m=4.6629,
        surface_area_m2_per_m=0.5977,
    )
    sec_terca = CrossSectionSpec(
        id=SectionId(3),
        name="Ue 75x40x15x2.00",
        material_id=MaterialId(2),
        height_mm=75.0,
        width_mm=40.0,
        lip_mm=15.0,
        thickness_mm=2.0,
        area_cm2=3.44,
        mass_kg_per_m=2.7004,
        surface_area_m2_per_m=0.3477,
    )
    sec_base = CrossSectionSpec(
        id=SectionId(4),
        name="Ue 150x60x20x3.00",
        material_id=MaterialId(2),
        height_mm=150.0,
        width_mm=60.0,
        lip_mm=20.0,
        thickness_mm=3.0,
        area_cm2=8.71,
        mass_kg_per_m=6.8374,
        surface_area_m2_per_m=0.5865,
    )

    nodes = (
        NodePoint(NodeId(1), Meters(1.33), Meters(0.0), Meters(0.0), SupportId(6), "Base Pilar 1"),
        NodePoint(NodeId(2), Meters(1.33), Meters(0.0), Meters(-1.70), None, "Nó MF 19"),
        NodePoint(NodeId(3), Meters(1.33), Meters(0.0), Meters(-2.50), None, "Topo Pilar 1"),
        NodePoint(NodeId(7), Meters(0.00), Meters(0.0), Meters(-2.4335), None, "Traseira Viga 5"),
        NodePoint(NodeId(8), Meters(0.53), Meters(0.0), Meters(-2.4600), None, "MF Tras 19"),
        NodePoint(NodeId(10), Meters(2.22), Meters(0.0), Meters(-2.5445), None, "Terça 26"),
        NodePoint(NodeId(11), Meters(2.50), Meters(0.0), Meters(-2.5585), None, "MF Front 19"),
        NodePoint(NodeId(12), Meters(3.11), Meters(0.0), Meters(-2.5890), None, "Terça 27"),
        NodePoint(NodeId(13), Meters(4.00), Meters(0.0), Meters(-2.6335), None, "Ponta Viga 5"),
        NodePoint(NodeId(21), Meters(1.33), Meters(0.0), Meters(-0.30), None, "Topo Base 31"),
    )

    members = (
        MemberModel(
            id=MemberId(31),
            section_id=SectionId(4),
            node_ids=(NodeId(1), NodeId(21)),
            length_m=Meters(0.30),
            rotation_rad=0.0,
            comment="Base Enrijecida Pilar 1",
        ),
        MemberModel(
            id=MemberId(1),
            section_id=SectionId(2),
            node_ids=(NodeId(21), NodeId(2), NodeId(3)),
            length_m=Meters(2.20),
            rotation_rad=0.0,
            comment="Pilar 1 Sup.",
        ),
        MemberModel(
            id=MemberId(5),
            section_id=SectionId(1),
            node_ids=(
                NodeId(7),
                NodeId(8),
                NodeId(3),
                NodeId(10),
                NodeId(11),
                NodeId(12),
                NodeId(13),
            ),
            length_m=Meters(4.005),
            rotation_rad=0.0,
            comment="Viga 5 (i=5%)",
        ),
        MemberModel(
            id=MemberId(19),
            section_id=SectionId(1),
            node_ids=(NodeId(11), NodeId(2), NodeId(8)),
            length_m=Meters(2.5546),
            rotation_rad=math.pi / 2.0,
            comment="Mão-Francesa Long. 19",
        ),
    )

    return GarageProjectData(
        model_name="Garagem_2.2x4.0m",
        model_id="test-id",
        model_path="models/canopy_2.2x4.0m.rf6",
        nodes=nodes,
        materials=(mat,),
        sections=(sec_viga, sec_pilar, sec_terca, sec_base),
        members=members,
        supports=(
            NodalSupportSpec(
                id=SupportId(6),
                name="Engaste Base",
                node_ids=(NodeId(1),),
                restrain_ux=True,
                restrain_uy=True,
                restrain_uz=True,
                restrain_rx=True,
                restrain_ry=True,
                restrain_rz=True,
            ),
        ),
        load_cases=(
            LoadCaseSpec(LoadCaseId(1), "Peso próprio", "G_ME"),
        ),
        steel_ratios=(),
        support_reactions=(),
        deflections=(),
    )


def test_split_non_collinear_v_brace_when_member_has_angle_bend() -> None:
    project = _sample_project()
    pieces = build_cut_pieces(project)
    brace_pieces = [p for p in pieces if p.member_id == MemberId(19)]

    assert len(brace_pieces) == 2
    lengths_mm = sorted(round(p.length_mm) for p in brace_pieces)
    assert lengths_mm == [1103, 1451]
    assert all(p.role == MemberRole.LONGITUDINAL_BRACE for p in brace_pieces)
    assert all(p.start_cut_angle_deg > 0.0 for p in brace_pieces)


def test_keep_collinear_beam_intact_when_intermediate_nodes_align() -> None:
    project = _sample_project()
    pieces = build_cut_pieces(project)
    beam_pieces = [p for p in pieces if p.member_id == MemberId(5)]

    assert len(beam_pieces) == 1
    assert beam_pieces[0].length_mm == pytest.approx(4005.0, abs=0.5)
    assert beam_pieces[0].role == MemberRole.MAIN_BEAM


def test_group_identical_pieces_and_nest_into_6m_bars() -> None:
    project = _sample_project()
    pieces = build_cut_pieces(project)
    bom = build_bom(project, pieces)
    plans = nest_commercial_bars(bom, bar_length_mm=6000.0, kerf_mm=3.0)

    assert len(bom) == 5
    assert all(group.position.startswith("P0") for group in bom)
    total_mass = sum(g.total_mass_kg for g in bom)
    assert total_mass > 25.0

    ue100_plan = next(p for p in plans if "100x40" in p.section_name)
    assert ue100_plan.bars_required >= 2
    assert all(sum(bar.cuts_mm) <= 6000.0 for bar in ue100_plan.bars)
    assert 0.0 < ue100_plan.efficiency_pct <= 100.0


def test_classify_inclined_columns_rhs_base_and_short_transverse_braces_in_scenario_a() -> None:
    from detalhamento_garagem.domain import ProfileKind

    mat = MaterialSpec(
        id=MaterialId(2),
        name="CF-26 (laminado a frio) | ABNT NBR 8800:2008",
        material_type="TYPE_STEEL",
    )
    sec_viga = CrossSectionSpec(
        SectionId(1), "Ue 100x40x17x2.00", MaterialId(2), 100, 40, 17, 2.0, 4.02, 3.1557, 0.4057, ProfileKind.UE
    )
    sec_pilar = CrossSectionSpec(
        SectionId(2), "Ue 150x60x20x2.00", MaterialId(2), 150, 60, 20, 2.0, 5.94, 4.6629, 0.5977, ProfileKind.UE
    )
    sec_terca = CrossSectionSpec(
        SectionId(3), "Ue 75x40x15x2.00", MaterialId(2), 75, 40, 15, 2.0, 3.44, 2.7004, 0.3477, ProfileKind.UE
    )
    sec_rhs = CrossSectionSpec(
        SectionId(4), "RHS 160x60x3", MaterialId(2), 160, 60, 0.0, 3.0, 12.60, 9.891, 0.440, ProfileKind.RHS
    )
    nodes = (
        NodePoint(NodeId(1), Meters(1.000), Meters(0.0), Meters(0.0), SupportId(6), "Base P1"),
        NodePoint(NodeId(21), Meters(0.933), Meters(0.0), Meters(-0.220), None, "Meio Base"),
        NodePoint(NodeId(2), Meters(0.865), Meters(0.0), Meters(-0.440), None, "Topo Base"),
        NodePoint(NodeId(23), Meters(0.305), Meters(0.0), Meters(-2.266), None, "MF Trans P1"),
        NodePoint(NodeId(3), Meters(0.250), Meters(0.0), Meters(-2.446), None, "Topo P1"),
        NodePoint(NodeId(9), Meters(0.250), Meters(0.180), Meters(-2.446), None, "MF Trans T24"),
        NodePoint(NodeId(6), Meters(0.250), Meters(2.200), Meters(-2.446), None, "Topo P3"),
        NodePoint(NodeId(11), Meters(2.360), Meters(0.0), Meters(-2.5515), None, "MF Front"),
        NodePoint(NodeId(25), Meters(0.000), Meters(0.0), Meters(-2.4335), None, "Ponta Tras"),
        NodePoint(NodeId(13), Meters(4.000), Meters(0.0), Meters(-2.6335), None, "Ponta Front"),
        NodePoint(NodeId(29), Meters(2.210), Meters(0.0), Meters(-2.3396), None, "MF Trans Front Bot"),
        NodePoint(NodeId(27), Meters(2.210), Meters(0.180), Meters(-2.5440), None, "MF Trans Front Top"),
        NodePoint(NodeId(10), Meters(2.210), Meters(0.0), Meters(-2.5440), None, "T26 Y0"),
        NodePoint(NodeId(17), Meters(2.210), Meters(2.200), Meters(-2.5440), None, "T26 Y2.2"),
    )
    members = (
        MemberModel(MemberId(31), SectionId(4), (NodeId(1), NodeId(21), NodeId(2)), Meters(0.4602), 0.0, "Base 31"),
        MemberModel(MemberId(1), SectionId(2), (NodeId(2), NodeId(23), NodeId(3)), Meters(2.0982), 0.0, "Pilar 1"),
        MemberModel(MemberId(5), SectionId(1), (NodeId(25), NodeId(3), NodeId(10), NodeId(11), NodeId(13)), Meters(4.005), 0.0, "Viga 5"),
        MemberModel(MemberId(19), SectionId(1), (NodeId(2), NodeId(29), NodeId(11)), Meters(2.5871), 0.0, "MF Long 19"),
        MemberModel(MemberId(24), SectionId(3), (NodeId(3), NodeId(9), NodeId(6)), Meters(2.20), 0.0, "T24"),
        MemberModel(MemberId(29), SectionId(3), (NodeId(23), NodeId(9)), Meters(0.2605), math.pi / 2.0, "Mão-Francesa Transv. Pilar 29 (18x18 cm)"),
        MemberModel(MemberId(33), SectionId(3), (NodeId(29), NodeId(27)), Meters(0.2723), math.pi / 2.0, "Mão-Francesa Transv. Frontal 33 (18x18 cm)"),
    )
    project = GarageProjectData(
        model_name="Garagem_2.2x4.0m-cópia",
        model_id="scn-a",
        model_path="models/canopy_2.2x4.0m_variant.rf6",
        nodes=nodes,
        materials=(mat,),
        sections=(sec_viga, sec_pilar, sec_terca, sec_rhs),
        members=members,
        supports=(),
        load_cases=(),
        steel_ratios=(),
        support_reactions=(),
        deflections=(),
    )

    pieces = build_cut_pieces(project)
    by_mid = {int(p.member_id): p for p in pieces}

    assert by_mid[31].role == MemberRole.BASE_STIFFENED
    assert by_mid[31].start_cut_angle_deg > 15.0
    assert by_mid[1].role == MemberRole.COLUMN
    assert by_mid[19].role == MemberRole.LONGITUDINAL_BRACE
    assert by_mid[29].role == MemberRole.TRANSVERSE_BRACE
    assert by_mid[33].role == MemberRole.TRANSVERSE_BRACE
    assert by_mid[24].role == MemberRole.PURLIN
    assert by_mid[5].role == MemberRole.MAIN_BEAM

    bom = build_bom(project, pieces)
    rhs_group = next(g for g in bom if "RHS 160x60x3" in g.section_name)
    assert rhs_group.profile_kind == ProfileKind.RHS

    from detalhamento_garagem.fabrication import normalize_project_for_detailing

    fab_project = normalize_project_for_detailing(project)
    fab_pieces = build_cut_pieces(fab_project)
    fab_bom = build_bom(fab_project, fab_pieces)
    fab_plans = nest_commercial_bars(fab_bom, bar_length_mm=6000.0, kerf_mm=3.0)

    assert not any("RHS" in g.section_name for g in fab_bom)
    col_group = next(g for g in fab_bom if g.role == MemberRole.CONTINUOUS_COLUMN)
    closure_group = next(g for g in fab_bom if g.role == MemberRole.BASE_CLOSURE)
    assert col_group.section_name == "Ue 150x60x20x2.00"
    assert col_group.cut_length_mm == pytest.approx(2558.4, abs=1.0)
    assert closure_group.section_name == "Chapa 150x2.00"
    assert closure_group.profile_kind == ProfileKind.PLATE
    assert closure_group.cut_length_mm == pytest.approx(460.2, abs=1.0)
    assert not any("Chapa" in p.section_name for p in fab_plans)


def test_profile_geometry_projects_true_widths_and_section_polygons() -> None:
    from detalhamento_garagem.domain import ProfileKind
    from detalhamento_garagem.profile_geometry import (
        ViewPlane,
        project_bar_2d,
        section_outline_polygons,
    )

    sec_rhs = CrossSectionSpec(
        SectionId(4), "RHS 160x60x3", MaterialId(2), 160.0, 60.0, 0.0, 3.0, 12.6, 9.891, 0.44, ProfileKind.RHS
    )
    sec_ue = CrossSectionSpec(
        SectionId(1), "Ue 100x40x17x2.00", MaterialId(2), 100.0, 40.0, 17.0, 2.0, 4.02, 3.1557, 0.4057, ProfileKind.UE
    )

    rhs_xz = project_bar_2d(
        (1000.0, 0.0), (865.0, 440.0), sec_rhs, MemberRole.BASE_STIFFENED, ViewPlane.ELEVATION_XZ, 0.0
    )
    assert rhs_xz.depth_mm == pytest.approx(160.0)
    assert len(rhs_xz.outer_poly) == 4
    assert len(rhs_xz.hidden_segments) == 2

    ue_xz = project_bar_2d(
        (0.0, 2433.5), (4000.0, 2633.5), sec_ue, MemberRole.MAIN_BEAM, ViewPlane.ELEVATION_XZ, 0.0
    )
    assert ue_xz.depth_mm == pytest.approx(100.0)
    assert len(ue_xz.hidden_segments) == 2

    ue_polys = section_outline_polygons(sec_ue, (0.0, 0.0), scale=1.0)
    assert len(ue_polys) == 1
    assert len(ue_polys[0]) == 12

    rhs_polys = section_outline_polygons(sec_rhs, (0.0, 0.0), scale=1.0)
    assert len(rhs_polys) == 2

