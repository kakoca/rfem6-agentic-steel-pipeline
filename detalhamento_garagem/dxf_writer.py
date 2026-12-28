"""Coordenador de geração do arquivo DXF técnico da garagem."""

from __future__ import annotations

from pathlib import Path

import ezdxf

from detalhamento_garagem.domain import BomGroup, CommercialBarPlan, GarageProjectData
from detalhamento_garagem.dxf_details import draw_details_and_pieces
from detalhamento_garagem.dxf_tables import draw_materials_tables_and_title_block
from detalhamento_garagem.dxf_views import draw_orthographic_views


def _setup_linetypes(doc: ezdxf.document.Drawing) -> None:
    if "DASHED" not in doc.linetypes:
        doc.linetypes.add("DASHED", pattern=[15.0, 10.0, -5.0], description="Tracejado __ __")
    if "CENTER" not in doc.linetypes:
        doc.linetypes.add(
            "CENTER",
            pattern=[35.0, 20.0, -5.0, 5.0, -5.0],
            description="Eixo ____ _ ____",
        )


def _setup_layers_and_dimstyle(doc: ezdxf.document.Drawing) -> None:
    _setup_linetypes(doc)
    if "STANDARD" in doc.styles:
        doc.styles.get("STANDARD").dxf.font = "arial.ttf"
    layers: tuple[tuple[str, int, str], ...] = (
        ("ESTRUTURA", 7, "CONTINUOUS"),
        ("PERFIS", 3, "CONTINUOUS"),
        ("COTAS", 1, "CONTINUOUS"),
        ("TEXTO", 2, "CONTINUOUS"),
        ("DETALHES", 4, "CONTINUOUS"),
        ("AUXILIAR", 8, "CONTINUOUS"),
        ("LINHA_OCULTA", 9, "DASHED"),
        ("EIXO", 8, "CENTER"),
        ("TABELAS", 7, "CONTINUOUS"),
        ("CARIMBO", 5, "CONTINUOUS"),
    )
    for name, color, ltype in layers:
        if name not in doc.layers:
            doc.layers.add(name=name, color=color, linetype=ltype)

    if "GARAGEM_MM" not in doc.dimstyles:
        doc.dimstyles.add(
            "GARAGEM_MM",
            dxfattribs={
                "dimtxt": 48.0,
                "dimasz": 36.0,
                "dimexe": 30.0,
                "dimexo": 25.0,
                "dimdec": 0,
                "dimclrd": 1,
                "dimclre": 1,
                "dimclrt": 2,
            },
        )


def write_dxf_detailing(
    project: GarageProjectData,
    bom: tuple[BomGroup, ...],
    plans: tuple[CommercialBarPlan, ...],
    output_path: Path,
) -> Path:
    """Gera o arquivo DXF completo com perfis reais, detalhes, cortes e lista de materiais."""
    doc = ezdxf.new("R2010")
    doc.units = ezdxf.units.MM
    _setup_layers_and_dimstyle(doc)

    msp = doc.modelspace()
    msp.add_lwpolyline(
        [
            (-1200.0, -5600.0),
            (18550.0, -5600.0),
            (18550.0, 3650.0),
            (-1200.0, 3650.0),
            (-1200.0, -5600.0),
        ],
        dxfattribs={"layer": "CARIMBO", "lineweight": 50},
    )

    draw_orthographic_views(doc, project, bom)
    draw_details_and_pieces(doc, project, bom)
    draw_materials_tables_and_title_block(doc, project, bom, plans)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(str(output_path))
    return output_path
