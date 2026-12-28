# RFEM 6 Agentic Steel Pipeline

AI-agent-driven structural steel **modeling, code-checking, optimization, 1D cutting-stock nesting, and executive detailing** pipeline for **Dlubal RFEM 6** — communicating directly through RFEM 6's **local SOAP/WSDL WebService (`RFEM==2.0.1`)**, with **no paid Dlubal cloud API/MCP credits** and **no external CAD software** required.

> **Language note:** Domain identifiers, ABNT terminology, and generated engineering reports are intentionally in Portuguese to align with Brazilian structural engineering standards (`ABNT NBR 14762`, `NBR 8800`, `NBR 8681`, `NBR 6123`). Code structure, typing, CLI, and tests follow modern Python 3.12+ practices.

---

## Why This Exists

Dlubal's newer cloud API and MCP server require paid API credits, and turning an analytical FEM model into shop-ready fabrication drawings normally requires a separate CAD license (AutoCAD / Tekla / etc.).

This repository demonstrates an **agent-assisted local interface** that:

1. **Introspects the live RFEM 6 Python runtime** (`scripts/introspection/mapear.py` → `rfem6_api_map.txt`) so an AI coding agent operates against the exact local object model and methods instead of hallucinating API calls.
2. **Automates end-to-end structural modeling & code checks** (`scripts/rfem_modeling/`): base add-ons and concrete/steel materials, cold-formed steel effective lengths (`AISI S100` / `ABNT NBR 14762`), wind loads (`ABNT NBR 6123`), live loads (`ABNT NBR 8800`/`6120`), purlin redistribution, braced-column alternatives, and ELU/ELS utilization audits.
3. **Reads the active RFEM 6 model strictly read-only** (`detalhamento_garagem/rfem_reader.py`) and runs a deterministic, unit-tested fabrication pipeline that outputs:
   - **AutoCAD-compatible DXF** (orthographic views, cross-sections, base-plate/gusset details, BOM table with profile sketches, 6 m bar-cutting plan, and title block)
   - **High-resolution vector PDF** rendered directly from DXF (`matplotlib` + `ezdxf`)
   - **Printable HTML report with inline SVG technical drawings**
   - **Markdown engineering summary**
   - **Semicolon-delimited CSV cutlist** ready for fabrication spreadsheets

---

## Architecture

```mermaid
flowchart LR
    A["AI Agent + API Map\n(rfem6_api_map.txt)"] --> B["Modeling & Code-Check\nScripts (scripts/rfem_modeling)"]
    B --> C["Dlubal RFEM 6\nLocal SOAP/WSDL API"]
    C --> D["Read-Only Extractor\n(rfem_reader / rfem_results)"]
    D --> E["Typed Domain Model\n(domain.py)"]
    E --> F["Fabrication Normalizer &\n1D Bar Nesting (cutlist.py)"]
    F --> G["Outputs: DXF · Vector PDF\nHTML/SVG · Markdown · CSV"]
```

---

## Key Engineering Highlights

- **Strict Python 3.12+ domain typing** — `NewType` IDs and units (`NodeId`, `MemberId`, `SectionId`, `Meters`, `Kilonewtons`), `frozen=True` dataclasses, `Protocol` interfaces for SOAP/WSDL stubs, and exhaustive `assert_never` checks.
- **1D Commercial Bar Nesting** (`detalhamento_garagem/cutlist.py`) — groups fabricated pieces by profile/material and packs cut lengths onto standard 6,000 mm stock bars with configurable saw kerf (default 3 mm), tracking waste percentage and leftovers.
- **Fabrication Normalization** (`detalhamento_garagem/fabrication.py`) — converts analytical FEM members (such as stiffened base segments modeled with equivalent RHS profiles for Steel Joints/Foundation checks) back into real shop-fabrication plates and cold-formed sections.
- **Programmatic CAD Without CAD Licenses** (`dxf_primitives.py`, `dxf_views.py`, `dxf_details.py`, `dxf_tables.py`, `dxf_writer.py`, `pdf_writer.py`) — layered DXF output (`ESTRUTURA`, `PERFIS`, `COTAS`, `DETALHES`, `LINHA_OCULTA`, `EIXO`, `TABELAS`, `CARIMBO`) with automated `ezdxf` structural verification in `pytest`.
- **Dual-Mode Reproducibility** — the full detailing engine, sample generator, and test suite run **100% offline on Linux/macOS/Windows** without RFEM 6 installed; only the live WSDL scripts need a running RFEM 6 session.

---

## Repository Structure

| Path | Description |
|---|---|
| `detalhamento_garagem/` | Core typed Python package: domain model, RFEM 6 read-only reader, fabrication normalization, 1D cutlist/nesting, DXF/PDF/SVG/HTML/Markdown/CSV writers |
| `detalhar_garagem_rfem.py` | Standalone `uv` script (`typer` + `rich` CLI) to extract and detail the active model open in RFEM 6 |
| `scripts/rfem_modeling/` | Nine modeling, load-case, code-check (`ABNT NBR 14762/6123/8800`, `AISI S100`), optimization, and variant-simulation scripts |
| `scripts/introspection/` | Local RFEM 6 runtime mapper (`mapear.py`) and captured API surface reference (`rfem6_api_map.txt`) used to ground AI agents |
| `examples/generate_sample_outputs.py` | Offline demo runner that produces complete synthetic deliverables without RFEM 6 |
| `examples/sample_output/` | Pre-generated example DXF, vector PDF, HTML/SVG report, Markdown summary, and CSV cutlist from a synthetic 2.2 m × 4.0 m steel canopy |
| `tests/` | `pytest` suite covering cutlist/bar-nesting math, fabrication normalization, DXF layers/entities, SVG coordinates, HTML/MD/CSV reports, and PDF rendering |

---

## Quick Start

### 1. Offline Demo & Tests (No RFEM 6 Required)

Requires [`uv`](https://docs.astral.sh/uv/) (Python 3.12+):

```bash
# Run the test suite
uv run --extra dev pytest -v

# Regenerate synthetic DXF, PDF, HTML/SVG, Markdown, and CSV outputs
uv run --extra dev python examples/generate_sample_outputs.py

# Run linter
uv run --extra dev ruff check detalhamento_garagem tests examples detalhar_garagem_rfem.py
```

### 2. Live RFEM 6 Execution (Windows with RFEM 6 WebService Enabled)

1. Open your `.rf6` model in Dlubal RFEM 6 with the local WebService server active.
2. Run the executive detailing CLI directly against the active model:
   ```bash
   uv run detalhar_garagem_rfem.py --out-dir ./detalhamento_saida
   ```
3. To run the modeling / optimization scripts in `scripts/rfem_modeling/`, install the `rfem` extra and point `RFEM_MODEL_PATH` (and optionally `RFEM_COPY_MODEL_PATH`) to your local `.rf6` file:
   ```bash
   export RFEM_MODEL_PATH="path/to/your_model.rf6"
   uv run --extra rfem python scripts/rfem_modeling/verificar_resultados_e_otimizar.py
   ```
   *(Most mutating scripts default to dry-run read-only inspection and require `--aplicar` to apply changes.)*

---

## License

MIT — see [LICENSE](LICENSE).
