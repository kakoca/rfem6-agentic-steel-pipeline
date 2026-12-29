# RFEM 6 Agentic Steel Pipeline

🌐 [English](README.md) | **Português (BR)**

Pipeline guiado por agentes de IA para **modelagem, verificação normativa, otimização, aproveitamento linear de barras (nesting 1D) e detalhamento executivo** de estruturas metálicas no **Dlubal RFEM 6** — comunicando-se diretamente pelo **WebService local SOAP/WSDL (`RFEM==2.0.1`)**, sem necessidade de **créditos pagos da API/MCP em nuvem da Dlubal** nem de **software CAD externo**.

> **Nota sobre idioma:** Identificadores de domínio, terminologia ABNT e relatórios de engenharia gerados estão propositalmente em português para aderir às normas brasileiras de engenharia estrutural (`ABNT NBR 14762`, `NBR 8800`, `NBR 8681`, `NBR 6123`). A estrutura de código, tipagem, CLI e testes seguem boas práticas modernas de Python 3.12+.

![Showcase dos Modelos de Cobertura Metálica Gerados](docs/images/01_hero_showcase_modelos.png)

---

## Por que este projeto existe

A API em nuvem e o servidor MCP mais recentes da Dlubal exigem créditos pagos, e transformar um modelo analítico de elementos finitos (MEF) em pranchas executivas de fabricação normalmente exige uma licença de CAD separada (AutoCAD / Tekla / etc.).

Este repositório demonstra uma **interface local assistida por agentes de IA** que:

1. **Faz introspecção do runtime Python real do RFEM 6** (`scripts/introspection/mapear.py` → `rfem6_api_map.txt`) para que o agente de IA opere sobre o modelo de objetos e métodos exatos da API local, em vez de alucinar chamadas.
2. **Automatiza a modelagem estrutural e as verificações normativas de ponta a ponta** (`scripts/rfem_modeling/`): add-ons e materiais de aço/concreto, comprimentos efetivos de perfis formados a frio (`AISI S100` / `ABNT NBR 14762`), ações de vento (`ABNT NBR 6123`), sobrecarga (`ABNT NBR 8800`/`6120`), redistribuição de terças, alternativas com pilar inclinado e auditoria de utilização ELU/ELS.
3. **Lê o modelo ativo do RFEM 6 em modo estritamente somente-leitura** (`detalhamento_garagem/rfem_reader.py`) e executa um pipeline determinístico e testado de fabricação que gera:
   - **DXF compatível com AutoCAD** (vistas ortográficas, seções transversais, detalhes de chapa de base e enrijecedores, lista de materiais com croqui de perfil, plano de corte em barras de 6 m e carimbo técnico)
   - **PDF vetorial em alta resolução** renderizado diretamente a partir do DXF (`matplotlib` + `ezdxf`)
   - **Relatório HTML imprimível com desenhos técnicos em SVG inline**
   - **Resumo de engenharia em Markdown**
   - **Lista de corte em CSV** (separado por ponto e vírgula) pronta para planilhas de fabricação

---

## Arquitetura

```mermaid
flowchart LR
    A["Agente IA + Mapa da API\n(rfem6_api_map.txt)"] --> B["Scripts de Modelagem &\nVerificação (scripts/rfem_modeling)"]
    B --> C["Dlubal RFEM 6\nAPI Local SOAP/WSDL"]
    C --> D["Extrator Somente-Leitura\n(rfem_reader / rfem_results)"]
    D --> E["Modelo de Domínio Tipado\n(domain.py)"]
    E --> F["Normalização de Fabricação &\nNesting 1D (cutlist.py)"]
    F --> G["Saídas: DXF · PDF Vetorial\nHTML/SVG · Markdown · CSV"]
```

---

## Exemplos de Saídas Geradas

Todos os desenhos técnicos, listas de materiais (BOM), planos de corte e relatórios abaixo foram gerados diretamente por este pipeline a partir de duas configurações estruturais de um módulo de cobertura metálica em aço formado a frio de 2,20 m × 4,00 m.

### Pranchas Executivas de Detalhamento (PDF Vetorial a partir do DXF)

Pranchas completas prontas para fabricação, incluindo elevação longitudinal, vista transversal, planta de cobertura, Detalhe A (chapa de base e nervuras), detalhamento individual de peças com `CORTE AA`, tabela BOM com croqui dos perfis e plano de corte em barras comerciais de 6 m:

| Modelo A — Pórtico Vertical ("Y") | Modelo B — Pórtico em "V" (Inclinado 17°) |
| :---: | :---: |
| ![Prancha Executiva Modelo A](docs/images/02_prancha_executiva_modelo_vertical_Y.png) | ![Prancha Executiva Modelo B](docs/images/02b_prancha_executiva_modelo_inclinado_V.png) |

### Elevações Longitudinais CAD (DXF)

Saída DXF em camadas compatível com AutoCAD, aberta diretamente no CAD (`ESTRUTURA`, `PERFIS`, `COTAS`, `DETALHES`, `LINHA_OCULTA`, `EIXO`, `TABELAS`, `CARIMBO`):

| Modelo A — Pilar Vertical (DXF) | Modelo B — Pilar Inclinado 17° (DXF) |
| :---: | :---: |
| ![Elevação DXF Modelo A](docs/images/03_cad_dxf_modelo_vertical_Y.png) | ![Elevação DXF Modelo B](docs/images/04_cad_dxf_modelo_inclinado_V.png) |

### Relatórios Executivos HTML (SVG Inline + BOM + Plano de Corte 6 m)

Relatórios HTML autocontidos e imprimíveis, embutindo projeções SVG inline, quantitativos de materiais, aproveitamento das barras comerciais de 6,00 m, tabelas de resumo ELU/ELS e notas construtivas:

| Modelo A — Relatório HTML | Modelo B — Relatório HTML |
| :---: | :---: |
| ![Relatório HTML Modelo A](docs/images/05_relatorio_html_modelo_vertical_Y.png) | ![Relatório HTML Modelo B](docs/images/06_relatorio_html_modelo_inclinado_V.png) |

### Renders 3D de Referência (Ilustrativos)

Renders visuais ilustrativos representando as geometrias em perfis dobrados a frio `Ue` analisadas nas duas configurações:

| Modelo A — Pórtico Vertical ("Y") | Modelo B — Pórtico em "V" (Inclinado 17°) |
| :---: | :---: |
| ![Referência 3D Modelo A](docs/images/07_render_3d_modelo_vertical_Y.jpg) | ![Referência 3D Modelo B](docs/images/08_render_3d_modelo_inclinado_V.jpg) |

---

## Destaques Técnicos

- **Tipagem estrita de domínio em Python 3.12+** — IDs e unidades com `NewType` (`NodeId`, `MemberId`, `SectionId`, `Meters`, `Kilonewtons`), dataclasses `frozen=True`, interfaces `Protocol` para stubs SOAP/WSDL e checagens exaustivas com `assert_never`.
- **Nesting Linear 1D de Barras Comerciais** (`detalhamento_garagem/cutlist.py`) — agrupa peças fabricadas por perfil/material e empacota comprimentos de corte em barras padrão de 6.000 mm considerando perda de serra configurável (padrão 3 mm), calculando percentual de aproveitamento e sobras.
- **Normalização de Fabricação** (`detalhamento_garagem/fabrication.py`) — converte barras analíticas do modelo MEF (como trechos de base enrijecida modelados com perfis RHS equivalentes para os módulos Steel Joints/Concrete Foundations) de volta para chapas e perfis dobrados reais de oficina.
- **CAD Programático sem Licença CAD** (`dxf_primitives.py`, `dxf_views.py`, `dxf_details.py`, `dxf_tables.py`, `dxf_writer.py`, `pdf_writer.py`) — geração DXF em camadas (`ESTRUTURA`, `PERFIS`, `COTAS`, `DETALHES`, `LINHA_OCULTA`, `EIXO`, `TABELAS`, `CARIMBO`) com validação estrutural automatizada via `ezdxf` no `pytest`.
- **Reprodutibilidade em Modo Duplo** — todo o motor de detalhamento, o gerador de exemplos e a suíte de testes rodam **100% offline em Linux/macOS/Windows** sem o RFEM 6 instalado; apenas os scripts WSDL ao vivo exigem uma sessão aberta do RFEM 6.

---

## Estrutura do Repositório

| Caminho | Descrição |
|---|---|
| `detalhamento_garagem/` | Pacote Python tipado principal: modelo de domínio, leitor somente-leitura do RFEM 6, normalização de fabricação, lista de corte/nesting 1D e geradores DXF/PDF/SVG/HTML/Markdown/CSV |
| `detalhar_garagem_rfem.py` | Script standalone `uv` (CLI com `typer` + `rich`) para extrair e detalhar o modelo ativo aberto no RFEM 6 |
| `scripts/rfem_modeling/` | Nove scripts de modelagem, casos de carga, verificações normativas (`ABNT NBR 14762/6123/8800`, `AISI S100`), otimização e simulação de variantes |
| `scripts/introspection/` | Mapeador local do runtime RFEM 6 (`mapear.py`) e referência capturada da superfície da API (`rfem6_api_map.txt`) usada para ancorar agentes de IA |
| `examples/generate_sample_outputs.py` | Executor de demonstração offline que produz todos os entregáveis sintéticos sem o RFEM 6 |
| `examples/sample_output/` | Exemplos pré-gerados em DXF, PDF vetorial, relatório HTML/SVG, resumo Markdown e CSV de lista de corte para uma cobertura sintética de 2,2 m × 4,0 m |
| `docs/images/` | Galeria de vitrine com pranchas executivas PDF, elevações DXF, relatórios HTML/SVG e renders 3D ilustrativos |
| `tests/` | Suíte `pytest` cobrindo matemática de corte/nesting 1D, normalização de fabricação, camadas/entidades DXF, coordenadas SVG, relatórios HTML/MD/CSV e geração PDF |

---

## Como Executar

### 1. Demonstração Offline e Testes (Sem precisar do RFEM 6)

Requer [`uv`](https://docs.astral.sh/uv/) (Python 3.12+):

```bash
# Executar a suíte de testes
uv run --extra dev pytest -v

# Regerar as saídas sintéticas (DXF, PDF, HTML/SVG, Markdown e CSV)
uv run --extra dev python examples/generate_sample_outputs.py

# Executar linter
uv run --extra dev ruff check detalhamento_garagem tests examples detalhar_garagem_rfem.py
```

### 2. Execução ao Vivo no RFEM 6 (Windows com WebService Ativo)

1. Abra seu modelo `.rf6` no Dlubal RFEM 6 com o servidor WebService local ativo.
2. Execute a CLI de detalhamento executivo diretamente sobre o modelo ativo:
   ```bash
   uv run detalhar_garagem_rfem.py --out-dir ./detalhamento_saida
   ```
3. Para rodar os scripts de modelagem/otimização em `scripts/rfem_modeling/`, instale o extra `rfem` e aponte `RFEM_MODEL_PATH` (e opcionalmente `RFEM_COPY_MODEL_PATH`) para o seu arquivo `.rf6` local:
   ```bash
   export RFEM_MODEL_PATH="caminho/para/seu_modelo.rf6"
   uv run --extra rfem python scripts/rfem_modeling/verificar_resultados_e_otimizar.py
   ```
   *(A maioria dos scripts que alteram o modelo executa em modo consulta por padrão e exige `--aplicar` para aplicar modificações.)*

---

## Licença

MIT — consulte [LICENSE](LICENSE).
