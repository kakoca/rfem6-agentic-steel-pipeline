#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "RFEM==2.0.1",
#     "ezdxf>=1.4",
#     "matplotlib>=3.9",
#     "rich>=13.9",
#     "typer>=0.15",
# ]
# ///

# ─── How to run ───
# 1. Install uv (if not installed):
#      powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
# 2. Abra o projeto no RFEM 6 (ex.: Garagem_2.2x4.0m) e execute:
#      uv run detalhar_garagem_rfem.py
# 3. Opcional — escolher pasta de saída:
#      uv run detalhar_garagem_rfem.py --out-dir ./detalhamento_saida
# ──────────────────

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Final

import typer
from rich.console import Console
from rich.table import Table

from detalhamento_garagem.cutlist import (
    build_bom,
    build_cut_pieces,
    nest_commercial_bars,
)
from detalhamento_garagem.domain import ProfileKind, RfemConnectionError
from detalhamento_garagem.dxf_writer import write_dxf_detailing
from detalhamento_garagem.fabrication import normalize_project_for_detailing
from detalhamento_garagem.pdf_writer import dxf_to_pdf
from detalhamento_garagem.report_writer import write_reports
from detalhamento_garagem.rfem_reader import load_active_rfem_project

DEFAULT_OUT_DIR: Final = Path("detalhamento_saida")
app = typer.Typer(add_completion=False, help="Detalhamento executivo do projeto aberto no RFEM 6.")
console = Console()


@app.command()
def executar(
    out_dir: Annotated[
        Path,
        typer.Option("--out-dir", "-o", help="Diretório para salvar DXF, HTML, MD e CSV."),
    ] = DEFAULT_OUT_DIR,
    modelo: Annotated[
        str | None,
        typer.Option("--modelo", "-m", help="Nome exato do modelo aberto no RFEM 6 (padrão: ativo)."),
    ] = None,
) -> None:
    """Lê o modelo no RFEM 6 e gera DXF cotado, Prancha PDF e relatório completo."""
    try:
        project = normalize_project_for_detailing(load_active_rfem_project(model_name=modelo))
    except RfemConnectionError as exc:
        console.print(f"[bold red]{exc}[/bold red]")
        raise typer.Exit(code=1) from exc

    pieces = build_cut_pieces(project)
    bom = build_bom(project, pieces)
    plans = nest_commercial_bars(bom, bar_length_mm=6000.0, kerf_mm=3.0)

    stem = project.model_name.replace(" ", "_")
    dxf_path = write_dxf_detailing(project, bom, plans, out_dir / f"{stem}_Detalhamento.dxf")
    pdf_path = dxf_to_pdf(dxf_path)
    reports = write_reports(project, pieces, bom, plans, out_dir)

    table = Table(title=f"Lista de Corte — {project.model_name}")
    table.add_column("Pos.", style="bold cyan")
    table.add_column("Elemento")
    table.add_column("Perfil", style="green")
    table.add_column("Comp. (mm)", justify="right")
    table.add_column("Qtd", justify="right")
    table.add_column("Massa Total (kg)", justify="right")
    table.add_column("Ângulo Corte")
    for g in bom:
        table.add_row(
            g.position,
            g.role.value,
            g.section_name,
            f"{g.cut_length_mm:.0f}",
            str(g.quantity),
            f"{g.total_mass_kg:.2f}",
            g.cut_angles_note,
        )
    console.print(table)

    total_mass = sum(g.total_mass_kg for g in bom)
    total_area = sum(g.total_surface_m2 for g in bom)
    console.print(
        f"[bold]Total aço:[/bold] {total_mass:.2f} kg | "
        + f"[bold]Pintura:[/bold] {total_area:.2f} m² | "
        + f"[bold]Barras 6,00 m:[/bold] {sum(p.bars_required for p in plans)}"
    )
    for plan in plans:
        console.print(
            f"  • {plan.section_name}: {plan.bars_required} barra(s) de 6,00 m "
            + f"(aproveitamento {plan.efficiency_pct:.1f}%)"
        )
    for g in bom:
        if g.profile_kind == ProfileKind.PLATE:
            console.print(
                f"  • {g.section_name} ({g.role.value}): {g.quantity} chapa(s) de {g.cut_length_mm:.0f} mm ({g.total_mass_kg:.2f} kg)"
            )
    console.print("\n[bold green]Arquivos gerados:[/bold green]")
    console.print(f"  • DXF (CAD):     {dxf_path.resolve()}")
    console.print(f"  • PDF (Prancha): {pdf_path.resolve()}")
    console.print(f"  • HTML/PDF:      {reports.html_path.resolve()}")
    console.print(f"  • Markdown:      {reports.md_path.resolve()}")
    console.print(f"  • CSV Excel:     {reports.csv_path.resolve()}")


def main() -> None:
    """Ponto de entrada CLI."""
    app()


if __name__ == "__main__":
    main()
