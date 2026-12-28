from __future__ import annotations

import csv
import math
from pathlib import Path

import ezdxf
from ezdxf.entities import MText, Text

from detalhamento_garagem.cutlist import (
    build_bom,
    build_cut_pieces,
    nest_commercial_bars,
)
from detalhamento_garagem.domain import (
    CrossSectionSpec,
    DeflectionSummary,
    GarageProjectData,
    Kilonewtons,
    LoadCaseId,
    LoadCaseSpec,
    MaterialId,
    MaterialSpec,
    MemberId,
    MemberModel,
    Meters,
    NodalSupportSpec,
    NodeId,
    NodePoint,
    SectionId,
    SteelRatioSummary,
    SupportId,
    SupportReactionEnvelope,
)
from detalhamento_garagem.dxf_writer import write_dxf_detailing
from detalhamento_garagem.report_writer import write_reports


def _full_garage_fixture() -> GarageProjectData:
    mat = MaterialSpec(
        id=MaterialId(2),
        name="CF-26 (laminado a frio) | ABNT NBR 8800:2008",
        material_type="TYPE_STEEL",
    )
    sec1 = CrossSectionSpec(SectionId(1), "Ue 100x40x17x2.00", MaterialId(2), 100, 40, 17, 2.0, 4.02, 3.1557, 0.4057)
    sec2 = CrossSectionSpec(SectionId(2), "Ue 150x60x20x2.00", MaterialId(2), 150, 60, 20, 2.0, 5.94, 4.6629, 0.5977)
    sec3 = CrossSectionSpec(SectionId(3), "Ue 75x40x15x2.00", MaterialId(2), 75, 40, 15, 2.0, 3.44, 2.7004, 0.3477)
    sec4 = CrossSectionSpec(SectionId(4), "Ue 150x60x20x3.00", MaterialId(2), 150, 60, 20, 3.0, 8.71, 6.8374, 0.5865)

    nodes = (
        NodePoint(NodeId(1), Meters(1.33), Meters(0.0), Meters(0.0), SupportId(6), "Base P1"),
        NodePoint(NodeId(2), Meters(1.33), Meters(0.0), Meters(-1.70), None, "MF19 Pilar"),
        NodePoint(NodeId(3), Meters(1.33), Meters(0.0), Meters(-2.50), None, "Topo P1"),
        NodePoint(NodeId(4), Meters(1.33), Meters(2.2), Meters(0.0), SupportId(6), "Base P3"),
        NodePoint(NodeId(5), Meters(1.33), Meters(2.2), Meters(-1.70), None, "MF21 Pilar"),
        NodePoint(NodeId(6), Meters(1.33), Meters(2.2), Meters(-2.50), None, "Topo P3"),
        NodePoint(NodeId(7), Meters(0.00), Meters(0.0), Meters(-2.4335), None, "T23 Y0"),
        NodePoint(NodeId(8), Meters(0.53), Meters(0.0), Meters(-2.4600), None, "MF19 Tras"),
        NodePoint(NodeId(9), Meters(1.33), Meters(0.45), Meters(-2.5000), None, "MF29 T24"),
        NodePoint(NodeId(10), Meters(2.22), Meters(0.0), Meters(-2.5445), None, "T26 Y0"),
        NodePoint(NodeId(11), Meters(2.50), Meters(0.0), Meters(-2.5585), None, "MF19 Front"),
        NodePoint(NodeId(12), Meters(3.11), Meters(0.0), Meters(-2.5890), None, "T27 Y0"),
        NodePoint(NodeId(13), Meters(4.00), Meters(0.0), Meters(-2.6335), None, "T28 Y0"),
        NodePoint(NodeId(14), Meters(0.00), Meters(2.2), Meters(-2.4335), None, "T23 Y2.2"),
        NodePoint(NodeId(15), Meters(0.53), Meters(2.2), Meters(-2.4600), None, "MF21 Tras"),
        NodePoint(NodeId(16), Meters(1.33), Meters(1.75), Meters(-2.5000), None, "MF30 T24"),
        NodePoint(NodeId(17), Meters(2.22), Meters(2.2), Meters(-2.5445), None, "T26 Y2.2"),
        NodePoint(NodeId(18), Meters(2.50), Meters(2.2), Meters(-2.5585), None, "MF21 Front"),
        NodePoint(NodeId(19), Meters(3.11), Meters(2.2), Meters(-2.5890), None, "T27 Y2.2"),
        NodePoint(NodeId(20), Meters(4.00), Meters(2.2), Meters(-2.6335), None, "T28 Y2.2"),
        NodePoint(NodeId(21), Meters(1.33), Meters(0.0), Meters(-0.30), None, "Base Enrij P1"),
        NodePoint(NodeId(22), Meters(1.33), Meters(2.2), Meters(-0.30), None, "Base Enrij P3"),
        NodePoint(NodeId(23), Meters(1.33), Meters(0.0), Meters(-2.05), None, "MF29 P1"),
        NodePoint(NodeId(24), Meters(1.33), Meters(2.2), Meters(-2.05), None, "MF30 P3"),
    )

    members = (
        MemberModel(MemberId(31), SectionId(4), (NodeId(1), NodeId(21)), Meters(0.30), 0.0, "Base Enrij P1"),
        MemberModel(MemberId(32), SectionId(4), (NodeId(4), NodeId(22)), Meters(0.30), 0.0, "Base Enrij P3"),
        MemberModel(MemberId(1), SectionId(2), (NodeId(21), NodeId(2), NodeId(23), NodeId(3)), Meters(2.20), 0.0, "Pilar 1"),
        MemberModel(MemberId(3), SectionId(2), (NodeId(22), NodeId(5), NodeId(24), NodeId(6)), Meters(2.20), 0.0, "Pilar 3"),
        MemberModel(MemberId(5), SectionId(1), (NodeId(7), NodeId(8), NodeId(3), NodeId(10), NodeId(11), NodeId(12), NodeId(13)), Meters(4.005), 0.0, "Viga 5"),
        MemberModel(MemberId(12), SectionId(1), (NodeId(14), NodeId(15), NodeId(6), NodeId(17), NodeId(18), NodeId(19), NodeId(20)), Meters(4.005), 0.0, "Viga 12"),
        MemberModel(MemberId(19), SectionId(1), (NodeId(11), NodeId(2), NodeId(8)), Meters(2.5546), math.pi / 2.0, "MF Long 19"),
        MemberModel(MemberId(21), SectionId(1), (NodeId(18), NodeId(5), NodeId(15)), Meters(2.5546), math.pi / 2.0, "MF Long 21"),
        MemberModel(MemberId(29), SectionId(3), (NodeId(23), NodeId(9)), Meters(0.6364), math.pi / 2.0, "MF Trans 29"),
        MemberModel(MemberId(30), SectionId(3), (NodeId(24), NodeId(16)), Meters(0.6364), math.pi / 2.0, "MF Trans 30"),
        MemberModel(MemberId(23), SectionId(3), (NodeId(7), NodeId(14)), Meters(2.20), 0.0, "T23"),
        MemberModel(MemberId(24), SectionId(3), (NodeId(3), NodeId(9), NodeId(16), NodeId(6)), Meters(2.20), 0.0, "T24"),
        MemberModel(MemberId(26), SectionId(3), (NodeId(10), NodeId(17)), Meters(2.20), 0.0, "T26"),
        MemberModel(MemberId(27), SectionId(3), (NodeId(12), NodeId(19)), Meters(2.20), 0.0, "T27"),
        MemberModel(MemberId(28), SectionId(3), (NodeId(13), NodeId(20)), Meters(2.20), 0.0, "T28"),
    )

    return GarageProjectData(
        model_name="Garagem_2.2x4.0m",
        model_id="18439c2d",
        model_path="models/canopy_2.2x4.0m.rf6",
        nodes=nodes,
        materials=(mat,),
        sections=(sec1, sec2, sec3, sec4),
        members=members,
        supports=(NodalSupportSpec(SupportId(6), "Engaste Base", (NodeId(1), NodeId(4)), True, True, True, True, True, True),),
        load_cases=(LoadCaseSpec(LoadCaseId(1), "Peso próprio", "G_ME"),),
        steel_ratios=(
            SteelRatioSummary(MemberId(5), 0.42, "CO2", "AISI S100 F/G", 1.2, Kilonewtons(1.5), Kilonewtons(2.1), 1.85),
        ),
        support_reactions=(
            SupportReactionEnvelope(NodeId(1), Kilonewtons(4.2), Kilonewtons(1.1), Kilonewtons(0.8), 2.4, 0.3, "CO2", "CO8"),
        ),
        deflections=(
            DeflectionSummary("CO25 (ELS Rara)", 8.5, 5.1, 3.2, 4.0, 0.8),
        ),
    )


def test_generate_dxf_contains_required_layers_views_and_dimensions(tmp_path: Path) -> None:
    project = _full_garage_fixture()
    pieces = build_cut_pieces(project)
    bom = build_bom(project, pieces)
    plans = nest_commercial_bars(bom, 6000.0, 3.0)

    dxf_path = tmp_path / "Garagem_Detalhamento.dxf"
    _ = write_dxf_detailing(project, bom, plans, dxf_path)

    assert dxf_path.exists()
    doc = ezdxf.filemanagement.readfile(str(dxf_path))
    for layer_name in (
        "ESTRUTURA",
        "PERFIS",
        "COTAS",
        "TEXTO",
        "DETALHES",
        "LINHA_OCULTA",
        "EIXO",
        "TABELAS",
        "CARIMBO",
    ):
        assert layer_name in doc.layers

    msp = doc.modelspace()
    dimensions = list(msp.query("DIMENSION"))
    circles = list(msp.query("CIRCLE"))
    closed_polys = [p for p in msp.query("LWPOLYLINE") if p.closed]
    hidden_lines = list(msp.query('*[layer=="LINHA_OCULTA"]'))
    texts = [e.dxf.text for e in msp.query("TEXT") if isinstance(e, Text)]
    mtexts = [e.plain_text() for e in msp.query("MTEXT") if isinstance(e, MText)]
    all_text = "\n".join([*texts, *mtexts])

    assert len(dimensions) >= 8
    assert len(circles) >= 4
    assert len(closed_polys) >= 12
    assert len(hidden_lines) >= 6
    assert "P01" in all_text
    assert "CHAPA DE BASE" in all_text.upper()
    assert "NERVURA" in all_text.upper()
    assert "CORTE AA" in all_text.upper()
    assert "LISTA DE MATERIAIS" in all_text.upper()


def test_generate_reports_produces_html_md_and_csv(tmp_path: Path) -> None:
    project = _full_garage_fixture()
    pieces = build_cut_pieces(project)
    bom = build_bom(project, pieces)
    plans = nest_commercial_bars(bom, 6000.0, 3.0)

    artifacts = write_reports(project, pieces, bom, plans, tmp_path)

    assert artifacts.html_path.exists()
    assert artifacts.md_path.exists()
    assert artifacts.csv_path.exists()

    html = artifacts.html_path.read_text(encoding="utf-8")
    assert "<svg" in html
    assert "<polygon" in html
    assert "Garagem_2.2x4.0m" in html
    assert "Ue 150x60x20x3.00" in html
    assert "fresta de drenagem" not in html.lower()

    md = artifacts.md_path.read_text(encoding="utf-8")
    assert "| Pos." in md

    with artifacts.csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f, delimiter=";"))
    assert len(rows) >= 7
    assert rows[0][0] == "Posição"


def test_generate_scenario_a_dxf_and_svg_with_inclined_columns_and_rhs(tmp_path: Path) -> None:
    from detalhamento_garagem.domain import ProfileKind

    mat = MaterialSpec(
        id=MaterialId(2),
        name="CF-26 (laminado a frio) | ABNT NBR 8800:2008",
        material_type="TYPE_STEEL",
    )
    sec1 = CrossSectionSpec(
        SectionId(1), "Ue 100x40x17x2.00", MaterialId(2), 100, 40, 17, 2.0, 4.02, 3.1557, 0.4057, ProfileKind.UE
    )
    sec2 = CrossSectionSpec(
        SectionId(2), "Ue 150x60x20x2.00", MaterialId(2), 150, 60, 20, 2.0, 5.94, 4.6629, 0.5977, ProfileKind.UE
    )
    sec3 = CrossSectionSpec(
        SectionId(3), "Ue 75x40x15x2.00", MaterialId(2), 75, 40, 15, 2.0, 3.44, 2.7004, 0.3477, ProfileKind.UE
    )
    sec4 = CrossSectionSpec(
        SectionId(4), "RHS 160x60x3", MaterialId(2), 160, 60, 0.0, 3.0, 12.60, 9.891, 0.440, ProfileKind.RHS
    )
    nodes = (
        NodePoint(NodeId(1), Meters(1.000), Meters(0.0), Meters(0.0), SupportId(6), "Base P1"),
        NodePoint(NodeId(21), Meters(0.933), Meters(0.0), Meters(-0.220), None, "Meio Base 1"),
        NodePoint(NodeId(2), Meters(0.865), Meters(0.0), Meters(-0.440), None, "Topo Base 1"),
        NodePoint(NodeId(23), Meters(0.305), Meters(0.0), Meters(-2.266), None, "MF Trans P1"),
        NodePoint(NodeId(3), Meters(0.250), Meters(0.0), Meters(-2.446), None, "Topo P1"),
        NodePoint(NodeId(4), Meters(1.000), Meters(2.200), Meters(0.0), SupportId(6), "Base P3"),
        NodePoint(NodeId(22), Meters(0.933), Meters(2.200), Meters(-0.220), None, "Meio Base 3"),
        NodePoint(NodeId(5), Meters(0.865), Meters(2.200), Meters(-0.440), None, "Topo Base 3"),
        NodePoint(NodeId(24), Meters(0.305), Meters(2.200), Meters(-2.266), None, "MF Trans P3"),
        NodePoint(NodeId(6), Meters(0.250), Meters(2.200), Meters(-2.446), None, "Topo P3"),
        NodePoint(NodeId(25), Meters(0.000), Meters(0.0), Meters(-2.4335), None, "Ponta Tras 5"),
        NodePoint(NodeId(7), Meters(1.230), Meters(0.0), Meters(-2.4950), None, "T23 Y0"),
        NodePoint(NodeId(9), Meters(0.250), Meters(0.180), Meters(-2.4460), None, "MF29 T24"),
        NodePoint(NodeId(10), Meters(2.210), Meters(0.0), Meters(-2.5440), None, "T26 Y0"),
        NodePoint(NodeId(11), Meters(2.360), Meters(0.0), Meters(-2.5515), None, "MF19 Front"),
        NodePoint(NodeId(12), Meters(3.105), Meters(0.0), Meters(-2.5888), None, "T27 Y0"),
        NodePoint(NodeId(13), Meters(4.000), Meters(0.0), Meters(-2.6335), None, "T28 Y0"),
        NodePoint(NodeId(26), Meters(0.000), Meters(2.200), Meters(-2.4335), None, "Ponta Tras 12"),
        NodePoint(NodeId(14), Meters(1.230), Meters(2.200), Meters(-2.4950), None, "T23 Y2.2"),
        NodePoint(NodeId(16), Meters(0.250), Meters(2.020), Meters(-2.4460), None, "MF30 T24"),
        NodePoint(NodeId(17), Meters(2.210), Meters(2.200), Meters(-2.5440), None, "T26 Y2.2"),
        NodePoint(NodeId(18), Meters(2.360), Meters(2.200), Meters(-2.5515), None, "MF21 Front"),
        NodePoint(NodeId(19), Meters(3.105), Meters(2.200), Meters(-2.5888), None, "T27 Y2.2"),
        NodePoint(NodeId(20), Meters(4.000), Meters(2.200), Meters(-2.6335), None, "T28 Y2.2"),
        NodePoint(NodeId(29), Meters(2.210), Meters(0.0), Meters(-2.3396), None, "MF33 Bot"),
        NodePoint(NodeId(30), Meters(2.210), Meters(2.200), Meters(-2.3396), None, "MF34 Bot"),
        NodePoint(NodeId(27), Meters(2.210), Meters(0.180), Meters(-2.5440), None, "MF33 Top"),
        NodePoint(NodeId(28), Meters(2.210), Meters(2.020), Meters(-2.5440), None, "MF34 Top"),
    )
    members = (
        MemberModel(MemberId(31), SectionId(4), (NodeId(1), NodeId(21), NodeId(2)), Meters(0.4602), 0.0, "Base 31"),
        MemberModel(MemberId(32), SectionId(4), (NodeId(4), NodeId(22), NodeId(5)), Meters(0.4602), 0.0, "Base 32"),
        MemberModel(MemberId(1), SectionId(2), (NodeId(2), NodeId(23), NodeId(3)), Meters(2.0982), 0.0, "Pilar 1"),
        MemberModel(MemberId(3), SectionId(2), (NodeId(5), NodeId(24), NodeId(6)), Meters(2.0982), 0.0, "Pilar 3"),
        MemberModel(MemberId(5), SectionId(1), (NodeId(25), NodeId(3), NodeId(7), NodeId(10), NodeId(11), NodeId(12), NodeId(13)), Meters(4.005), 0.0, "Viga 5"),
        MemberModel(MemberId(12), SectionId(1), (NodeId(26), NodeId(6), NodeId(14), NodeId(17), NodeId(18), NodeId(19), NodeId(20)), Meters(4.005), 0.0, "Viga 12"),
        MemberModel(MemberId(19), SectionId(1), (NodeId(2), NodeId(29), NodeId(11)), Meters(2.5871), 0.0, "MF Long 19"),
        MemberModel(MemberId(21), SectionId(1), (NodeId(5), NodeId(30), NodeId(18)), Meters(2.5871), 0.0, "MF Long 21"),
        MemberModel(MemberId(23), SectionId(3), (NodeId(7), NodeId(14)), Meters(2.20), 0.0, "T23"),
        MemberModel(MemberId(24), SectionId(3), (NodeId(3), NodeId(9), NodeId(16), NodeId(6)), Meters(2.20), 0.0, "T24"),
        MemberModel(MemberId(26), SectionId(3), (NodeId(10), NodeId(27), NodeId(28), NodeId(17)), Meters(2.20), 0.0, "T26"),
        MemberModel(MemberId(27), SectionId(3), (NodeId(12), NodeId(19)), Meters(2.20), 0.0, "T27"),
        MemberModel(MemberId(28), SectionId(3), (NodeId(13), NodeId(20)), Meters(2.20), 0.0, "T28"),
        MemberModel(MemberId(29), SectionId(3), (NodeId(23), NodeId(9)), Meters(0.2605), math.pi / 2.0, "MF29"),
        MemberModel(MemberId(30), SectionId(3), (NodeId(24), NodeId(16)), Meters(0.2605), math.pi / 2.0, "MF30"),
        MemberModel(MemberId(33), SectionId(3), (NodeId(29), NodeId(27)), Meters(0.2723), math.pi / 2.0, "MF33"),
        MemberModel(MemberId(34), SectionId(3), (NodeId(30), NodeId(28)), Meters(0.2723), math.pi / 2.0, "MF34"),
    )
    project = GarageProjectData(
        model_name="Garagem_2.2x4.0m-cópia",
        model_id="scn-a",
        model_path="models/canopy_2.2x4.0m_variant.rf6",
        nodes=nodes,
        materials=(mat,),
        sections=(sec1, sec2, sec3, sec4),
        members=members,
        supports=(NodalSupportSpec(SupportId(6), "Engaste Base", (NodeId(1), NodeId(4)), True, True, True, True, True, True),),
        load_cases=(LoadCaseSpec(LoadCaseId(1), "Peso próprio", "G_ME"),),
        steel_ratios=(),
        support_reactions=(),
        deflections=(),
    )

    from detalhamento_garagem.fabrication import normalize_project_for_detailing

    fab_project = normalize_project_for_detailing(project)
    pieces = build_cut_pieces(fab_project)
    bom = build_bom(fab_project, pieces)
    plans = nest_commercial_bars(bom, 6000.0, 3.0)
    dxf_path = write_dxf_detailing(fab_project, bom, plans, tmp_path / "ScenarioA.dxf")
    reports = write_reports(fab_project, pieces, bom, plans, tmp_path)

    doc = ezdxf.filemanagement.readfile(str(dxf_path))
    msp = doc.modelspace()
    texts = [e.dxf.text for e in msp.query("TEXT") if isinstance(e, Text)]
    all_text = "\n".join(texts)
    assert "RHS 160x60x3" not in all_text
    assert "Chapa 150x2.00" in all_text
    assert "CORTE AA" in all_text.upper()
    assert len(list(msp.query("CIRCLE"))) >= 6

    html = reports.html_path.read_text(encoding="utf-8")
    assert "RHS 160x60x3" not in html
    assert "Chapa 150x2.00" in html
    assert "<polygon" in html
    import re
    svg_y_coords = [
        float(m.group(2))
        for m in re.finditer(r'(\d+\.\d+),(-?\d+\.\d+)', html)
    ]
    assert svg_y_coords
    assert all(0.0 <= y <= 340.0 for y in svg_y_coords)
    dim_texts = [d.dxf.text for d in msp.query("DIMENSION")]
    assert "250" in dim_texts
    assert "210" in dim_texts
    assert "100" in dim_texts

    from detalhamento_garagem.pdf_writer import dxf_to_pdf

    pdf_path = dxf_to_pdf(dxf_path)
    assert pdf_path.exists()
    pdf_bytes = pdf_path.read_bytes()
    assert pdf_bytes.startswith(b"%PDF-")
    assert len(pdf_bytes) > 50_000

