"""Geração dos relatórios HTML (imprimível em PDF), Markdown e CSV da lista de corte."""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from html import escape
from pathlib import Path

from detalhamento_garagem.cutlist import classify_member_role
from detalhamento_garagem.domain import (
    BomGroup,
    CommercialBarPlan,
    CutPiece,
    GarageProjectData,
    MemberRole,
    ProfileKind,
)
from detalhamento_garagem.svg_views import build_svg_views


def _constructive_notes(project: GarageProjectData) -> tuple[str, ...]:
    nodes = {n.id: n for n in project.nodes}
    sections = {s.id: s for s in project.sections}
    roles = {int(m.id): classify_member_role(m, nodes) for m in project.members}
    base_sec = project.sections[-1]
    closure_sec = None
    tilt_deg = 0.0
    base_len_mm = 300.0
    for m in project.members:
        if roles[int(m.id)] in (MemberRole.BASE_CLOSURE, MemberRole.BASE_STIFFENED):
            closure_sec = sections[m.section_id] if roles[int(m.id)] == MemberRole.BASE_CLOSURE else None
            base_sec = sections[m.section_id]
            pts = [nodes[nid] for nid in m.node_ids]
            dx = abs(float(pts[-1].x_m) - float(pts[0].x_m))
            dz = abs(float(pts[-1].z_m) - float(pts[0].z_m))
            tilt_deg = math.degrees(math.atan2(dx, dz)) if dz > 1e-9 else 0.0
            base_len_mm = float(m.length_m) * 1000.0
            break
    for m in project.members:
        if roles[int(m.id)] == MemberRole.CONTINUOUS_COLUMN:
            base_sec = sections[m.section_id]
            break
    orient = f"inclinado em {tilt_deg:.1f}°" if tilt_deg > 0.5 else "vertical"
    base_line = (
        f"Pilar contínuo ({orient}) em `{base_sec.name}` com fechamento frontal na base ({base_len_mm:.0f} mm) em `{closure_sec.name}` (mesma espessura #{closure_sec.thickness_mm:.2f} mm), apoiado sobre chapa de base `100 x 250 x 4,8 mm` com 2 nervuras centrais ortogonais (`h=100 mm`, `b=45 mm`, solda `4,0 mm`)."
        if closure_sec is not None
        else f"Base engastada ({base_len_mm:.0f} mm, pilar {orient}) em `{base_sec.name}`, apoiada sobre chapa de base `100 x 250 x 4,8 mm` com 2 nervuras centrais ortogonais (`h=100 mm`, `b=45 mm`, solda `4,0 mm`)."
    )
    return (
        base_line,
        "Base fechada sem folga inferior: preenchimento interno com espuma de PU expansivo e cordão perimetral em PU40, com 4 chumbadores `Ø 1/2\"` F1554 (`h_ef=200 mm`, anilha `Ø 55 mm`).",
        "Inclinação da cobertura de 5,0% (2,86°) subindo para a ponta do balanço (`X = 4,00 m`), com caimento para a traseira (`X = 0,00 m`).",
        "Mãos-francesas longitudinais e transversais em cantos conforme geometria do modelo ativo no RFEM 6.",
    )


@dataclass(frozen=True, slots=True)
class ReportArtifacts:
    """Caminhos gerados pelo módulo de relatórios."""

    html_path: Path
    md_path: Path
    csv_path: Path


def _write_csv(bom: tuple[BomGroup, ...], csv_path: Path) -> Path:
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow(
            [
                "Posição",
                "Função Estrutural",
                "Perfil",
                "Material",
                "Comprimento Corte (mm)",
                "Quantidade",
                "Massa Unitária (kg)",
                "Massa Total (kg)",
                "Área Pintura (m²)",
                "Ângulo de Corte",
                "Peças / Barras RFEM",
            ]
        )
        for g in bom:
            writer.writerow(
                [
                    g.position,
                    g.role.value,
                    g.section_name,
                    g.material_name,
                    f"{g.cut_length_mm:.1f}",
                    g.quantity,
                    f"{g.unit_mass_kg:.2f}",
                    f"{g.total_mass_kg:.2f}",
                    f"{g.total_surface_m2:.2f}",
                    g.cut_angles_note,
                    ", ".join(g.member_refs),
                ]
            )
    return csv_path


def _write_markdown(
    project: GarageProjectData,
    pieces: tuple[CutPiece, ...],
    bom: tuple[BomGroup, ...],
    plans: tuple[CommercialBarPlan, ...],
    md_path: Path,
) -> Path:
    total_mass = sum(g.total_mass_kg for g in bom)
    total_area = sum(g.total_surface_m2 for g in bom)
    lines: list[str] = [
        f"# Detalhamento Executivo — {project.model_name}",
        "",
        f"- **Arquivo RFEM 6:** `{project.model_path}`",
        f"- **Massa total de aço:** **{total_mass:.2f} kg** | **Área de pintura:** **{total_area:.2f} m²**",
        f"- **Peças individuais de corte:** {len(pieces)} | **Posições agrupadas:** {len(bom)}",
        "",
        "## 1. Lista de Corte e Materiais (BOM)",
        "",
        "| Pos. | Elemento | Perfil | Comp. (mm) | Qtd | Massa Total (kg) | Corte | Barras RFEM |",
        "|---|---|---|---:|---:|---:|---|---|",
    ]
    for g in bom:
        lines.append(
            f"| {g.position} | {g.role.value} | {g.section_name} | {g.cut_length_mm:.1f} | "
            f"{g.quantity} | {g.total_mass_kg:.2f} | {g.cut_angles_note} | {', '.join(g.member_refs)} |"
        )

    lines.extend(["", "## 2. Plano de Compra em Barras Comerciais (6,00 m)", ""])
    for p in plans:
        lines.append(
            f"- **{p.section_name}**: **{p.bars_required} barra(s)** de 6,00 m (aproveitamento {p.efficiency_pct:.1f}%)"
        )
        for bar in p.bars:
            cuts = " + ".join(f"{c:.0f}mm({pos})" for c, pos in zip(bar.cuts_mm, bar.positions, strict=True))
            lines.append(f"  - Barra {bar.bar_index}: {cuts} | sobra {bar.waste_mm:.0f} mm")
    for g in bom:
        if g.profile_kind == ProfileKind.PLATE:
            lines.append(
                f"- **{g.section_name} ({g.role.value})**: **{g.quantity} chapa(s)** de {g.cut_length_mm:.0f} mm ({g.total_mass_kg:.2f} kg — chapa plana/recorte)"
            )

    if project.support_reactions:
        lines.extend(["", "## 3. Reações Críticas na Fundação (ELU)", ""])
        lines.append("| Nó | Compressão Máx (kN) | Tração Máx (kN) | Cortante Máx (kN) | Momento My (kN·m) | Comb. | ")
        lines.append("|---:|---:|---:|---:|---:|---|")
        for r in project.support_reactions:
            lines.append(
                f"| N{int(r.node_id)} | {float(r.max_compression_kn):.2f} | {float(r.max_uplift_kn):.2f} | "
                f"{float(r.max_shear_kn):.2f} | {r.max_moment_y_knm:.2f} | {r.governing_comp_combo} |"
            )

    lines.extend(["", "## 4. Verificação ELU (AISI S100 / AISC 360)", ""])
    if project.steel_ratios:
        lines.append("| Barra | Taxa (%) | Combinação | Verificação | Axial N (kN) | Momento My (kN·m) |")
        lines.append("|---:|---:|---|---|---:|---:|")
        for sr in sorted(project.steel_ratios, key=lambda x: x.ratio, reverse=True):
            lines.append(
                f"| B{int(sr.member_id)} | {sr.ratio * 100:.1f}% | {sr.combination} | {sr.check_code} | "
                f"{float(sr.axial_kn):.2f} | {sr.moment_knm:.2f} |"
            )
    else:
        lines.append("_Cálculo ELU pendente após edições no RFEM 6 (execução de cálculo não solicitada)._")

    if project.deflections:
        lines.extend(["", "## 5. Deslocamentos Críticos (ELS)", ""])
        lines.append("| Combinação ELS | Ponta Z (mm) | Elást. Balanço (mm) | Terça Máx (mm) | Topo Pilar X (mm) |")
        lines.append("|---|---:|---:|---:|---:|")
        for d in project.deflections:
            lines.append(
                f"| {d.combination_label} | {d.tip_z_mm:.2f} | {d.cantilever_elastic_mm:.2f} | "
                f"{d.purlin_max_mm:.2f} | {d.column_top_x_mm:.2f} |"
            )

    notes = _constructive_notes(project)
    lines.extend(["", "## 6. Detalhes Construtivos Específicos", *(f"- {n}" for n in notes)])
    md_path.write_text("\n".join(lines), encoding="utf-8")
    return md_path


def _write_html(
    project: GarageProjectData,
    bom: tuple[BomGroup, ...],
    plans: tuple[CommercialBarPlan, ...],
    html_path: Path,
) -> Path:
    svg_elev, svg_front = build_svg_views(project, bom)
    total_mass = sum(g.total_mass_kg for g in bom)
    total_area = sum(g.total_surface_m2 for g in bom)

    bom_rows = "\n".join(
        f"<tr><td><b>{escape(g.position)}</b></td><td>{escape(g.role.value)}</td>"
        f"<td>{escape(g.section_name)}</td><td>{g.cut_length_mm:.0f}</td>"
        f"<td>{g.quantity}</td><td>{g.total_mass_kg:.2f}</td><td>{escape(g.cut_angles_note)}</td></tr>"
        for g in bom
    )
    plan_items = "\n".join(
        [
            *(
                f"<li><b>{escape(p.section_name)}</b>: {p.bars_required} barra(s) de 6,00 m "
                f"(aproveitamento {p.efficiency_pct:.1f}%)</li>"
                for p in plans
            ),
            *(
                f"<li><b>{escape(g.section_name)} ({escape(g.role.value)})</b>: {g.quantity} chapa(s) de "
                f"{g.cut_length_mm:.0f} mm ({g.total_mass_kg:.2f} kg — recorte chapa plana)</li>"
                for g in bom
                if g.profile_kind == ProfileKind.PLATE
            ),
        ]
    )
    ratio_rows = (
        "\n".join(
            f"<tr><td>B{int(sr.member_id)}</td><td><b>{sr.ratio * 100:.1f}%</b></td>"
            f"<td>{escape(sr.combination)}</td><td>{escape(sr.check_code)}</td>"
            f"<td>{float(sr.axial_kn):.2f}</td><td>{sr.moment_knm:.2f}</td></tr>"
            for sr in sorted(project.steel_ratios, key=lambda x: x.ratio, reverse=True)
        )
        if project.steel_ratios
        else '<tr><td colspan="6">Cálculo ELU pendente após edições no RFEM 6 (execução de cálculo não solicitada).</td></tr>'
    )
    deflection_rows = (
        "\n".join(
            f"<tr><td>{escape(d.combination_label)}</td><td>{d.tip_z_mm:.2f}</td>"
            f"<td>{d.cantilever_elastic_mm:.2f}</td><td>{d.purlin_max_mm:.2f}</td>"
            f"<td>{d.column_top_x_mm:.2f}</td></tr>"
            for d in project.deflections
        )
        if project.deflections
        else '<tr><td colspan="5">Deslocamentos ELS pendentes após edições no RFEM 6.</td></tr>'
    )
    notes_html = "\n".join(f"<li>{escape(n)}</li>" for n in _constructive_notes(project))

    html = f"""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8"/>
<title>Detalhamento - {escape(project.model_name)}</title>
<style>
  body {{ font-family: system-ui, -apple-system, sans-serif; margin: 24px; color: #0f172a; background: #f8fafc; }}
  h1, h2 {{ color: #0f172a; }}
  .kpi-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin: 16px 0; }}
  .kpi {{ background: #fff; border: 1px solid #cbd5e1; border-radius: 8px; padding: 12px; }}
  .kpi span {{ display: block; font-size: 12px; color: #475569; }}
  .kpi b {{ font-size: 20px; }}
  .svg-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin: 16px 0; }}
  .cad-svg {{ width: 100%; height: auto; }}
  table {{ width: 100%; border-collapse: collapse; background: #fff; margin: 12px 0; font-size: 13px; }}
  th, td {{ border: 1px solid #cbd5e1; padding: 6px 8px; text-align: left; }}
  th {{ background: #e2e8f0; }}
  @media print {{ body {{ background: #fff; margin: 10px; }} .svg-grid {{ grid-template-columns: 1fr; }} }}
</style>
</head>
<body>
  <h1>Detalhamento Executivo — {escape(project.model_name)}</h1>
  <p>Modelo RFEM 6: <code>{escape(project.model_path)}</code> | Material principal: Aço CF-26 (fy = 260 MPa)</p>
  <div class="kpi-grid">
    <div class="kpi"><span>Massa Total de Aço</span><b>{total_mass:.2f} kg</b></div>
    <div class="kpi"><span>Área de Pintura</span><b>{total_area:.2f} m²</b></div>
    <div class="kpi"><span>Posições de Corte</span><b>{len(bom)} posições</b></div>
    <div class="kpi"><span>Barras Comerciais (6m)</span><b>{sum(p.bars_required for p in plans)} barras</b></div>
  </div>
  <div class="svg-grid">{svg_elev}{svg_front}</div>
  <h2>Lista de Corte e Materiais (BOM)</h2>
  <table><thead><tr><th>Pos.</th><th>Elemento</th><th>Perfil</th><th>Comp. (mm)</th><th>Qtd</th><th>Massa (kg)</th><th>Corte</th></tr></thead><tbody>{bom_rows}</tbody></table>
  <h2>Plano de Compra em Barras de 6,00 m</h2><ul>{plan_items}</ul>
  <h2>Verificações ELU (AISI S100 / AISC 360)</h2>
  <table><thead><tr><th>Barra</th><th>Taxa ELU</th><th>Combinação</th><th>Norma</th><th>N (kN)</th><th>My (kN·m)</th></tr></thead><tbody>{ratio_rows}</tbody></table>
  <h2>Deslocamentos Críticos ELS (mm)</h2>
  <table><thead><tr><th>Combinação ELS</th><th>Ponta Z (mm)</th><th>Elást. Balanço (mm)</th><th>Terça Máx (mm)</th><th>Topo Pilar X (mm)</th></tr></thead><tbody>{deflection_rows}</tbody></table>
  <h2>Notas Construtivas e Detalhe de Base</h2>
  <ul>{notes_html}</ul>
</body>
</html>"""
    html_path.write_text(html, encoding="utf-8")
    return html_path


def write_reports(
    project: GarageProjectData,
    pieces: tuple[CutPiece, ...],
    bom: tuple[BomGroup, ...],
    plans: tuple[CommercialBarPlan, ...],
    out_dir: Path,
) -> ReportArtifacts:
    """Escreve os relatórios HTML, Markdown e CSV no diretório informado."""
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = project.model_name.replace(" ", "_")
    html_path = _write_html(project, bom, plans, out_dir / f"{stem}_Detalhamento.html")
    md_path = _write_markdown(project, pieces, bom, plans, out_dir / f"{stem}_Detalhamento.md")
    csv_path = _write_csv(bom, out_dir / f"{stem}_Lista_Corte.csv")
    return ReportArtifacts(html_path=html_path, md_path=md_path, csv_path=csv_path)
