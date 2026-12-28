"""Offline sample generator for the executive steel detailing pipeline.

Runs the full detailing, 1D bar-nesting, DXF, PDF, SVG/HTML, Markdown, and CSV
pipeline on a synthetic cold-formed steel canopy model — no Dlubal RFEM 6
installation or license required.

Usage:
    uv run --extra dev python examples/generate_sample_outputs.py
    uv run --extra dev python examples/generate_sample_outputs.py --out-dir /tmp/sample
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path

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
    ProfileKind,
    SectionId,
    SteelRatioSummary,
    SupportId,
    SupportReactionEnvelope,
)
from detalhamento_garagem.dxf_writer import write_dxf_detailing
from detalhamento_garagem.fabrication import normalize_project_for_detailing
from detalhamento_garagem.pdf_writer import dxf_to_pdf
from detalhamento_garagem.report_writer import write_reports

DEFAULT_OUT_DIR = Path(__file__).resolve().parent / "sample_output"


def build_synthetic_canopy() -> GarageProjectData:
    """Create a realistic synthetic 2.2m x 4.0m cold-formed steel canopy model."""
    steel = MaterialSpec(
        id=MaterialId(2),
        name="CF-26 (laminado a frio) | ABNT NBR 8800:2008",
        material_type="TYPE_STEEL",
    )
    sec_beam = CrossSectionSpec(
        SectionId(1), "Ue 100x40x17x2.00", MaterialId(2), 100.0, 40.0, 17.0, 2.0, 4.02, 3.1557, 0.4057, ProfileKind.UE
    )
    sec_col = CrossSectionSpec(
        SectionId(2), "Ue 150x60x20x2.00", MaterialId(2), 150.0, 60.0, 20.0, 2.0, 5.94, 4.6629, 0.5977, ProfileKind.UE
    )
    sec_purlin = CrossSectionSpec(
        SectionId(3), "Ue 75x40x15x2.00", MaterialId(2), 75.0, 40.0, 15.0, 2.0, 3.44, 2.7004, 0.3477, ProfileKind.UE
    )
    sec_base = CrossSectionSpec(
        SectionId(4), "Ue 150x60x20x3.00", MaterialId(2), 150.0, 60.0, 20.0, 3.0, 8.71, 6.8374, 0.5865, ProfileKind.UE
    )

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
        model_name="canopy_2.2x4.0m",
        model_id="sample-0001",
        model_path="models/canopy_2.2x4.0m.rf6",
        nodes=nodes,
        materials=(steel,),
        sections=(sec_beam, sec_col, sec_purlin, sec_base),
        members=members,
        supports=(
            NodalSupportSpec(
                SupportId(6),
                "Engaste Base",
                (NodeId(1), NodeId(4)),
                True,
                True,
                True,
                True,
                True,
                True,
            ),
        ),
        load_cases=(LoadCaseSpec(LoadCaseId(1), "Peso próprio", "G_ME"),),
        steel_ratios=(
            SteelRatioSummary(MemberId(5), 0.42, "CO2", "AISI S100 F/G", 1.2, Kilonewtons(1.5), Kilonewtons(2.1), 1.85),
            SteelRatioSummary(MemberId(1), 0.58, "CO3", "AISI S100 E/H", 0.9, Kilonewtons(4.2), Kilonewtons(1.1), 2.40),
        ),
        support_reactions=(
            SupportReactionEnvelope(NodeId(1), Kilonewtons(4.2), Kilonewtons(1.1), Kilonewtons(0.8), 2.4, 0.3, "CO2", "CO8"),
            SupportReactionEnvelope(NodeId(4), Kilonewtons(4.2), Kilonewtons(1.1), Kilonewtons(0.8), 2.4, 0.3, "CO2", "CO8"),
        ),
        deflections=(
            DeflectionSummary("CO25 (ELS Rara)", 8.5, 5.1, 3.2, 4.0, 0.8),
        ),
    )


def generate(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    project = normalize_project_for_detailing(build_synthetic_canopy())
    pieces = build_cut_pieces(project)
    bom = build_bom(project, pieces)
    plans = nest_commercial_bars(bom, 6000.0, 3.0)

    dxf_path = out_dir / f"{project.model_name}_Detalhamento.dxf"
    write_dxf_detailing(project, bom, plans, dxf_path)
    pdf_path = dxf_to_pdf(dxf_path)
    reports = write_reports(project, pieces, bom, plans, out_dir)

    print(f"Generated DXF:  {dxf_path}")
    print(f"Generated PDF:  {pdf_path}")
    print(f"Generated HTML: {reports.html_path}")
    print(f"Generated MD:   {reports.md_path}")
    print(f"Generated CSV:  {reports.csv_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    args = parser.parse_args()
    generate(args.out_dir)


if __name__ == "__main__":
    main()
