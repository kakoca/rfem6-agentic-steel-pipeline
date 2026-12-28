"""Aplica o pacote completo de 6 melhorias estruturais no modelo Garagem_2.2x4.0m (RFEM 6).

Melhorias implementadas por este script:
1. Inclinação de 5% (2,8624°) nas vigas principais (5 e 12) subindo em direção à ponta do
   balanço (X = 4,000 m), mantendo o topo dos pilares fixo em Z = -2,500 m (X = 1,330 m):
   Z(X) = -2,500 - 0,05 * (X - 1,330)
   - X = 0,000 m (Terça 23, Nós 7 e 14):       Z = -2,4335 m (h = 2,4335 m)
   - X = 0,530 m (Mão-francesa tras., Nós 8/15): Z = -2,4600 m (h = 2,4600 m)
   - X = 1,330 m (Topo Pilar / Terça 24, Nós 3/6): Z = -2,5000 m (h = 2,5000 m)
   - X = 2,220 m (Terça 26, Nós 10 e 17):      Z = -2,5445 m (h = 2,5445 m)
   - X = 2,500 m (Mão-francesa front., Nós 11/18): Z = -2,5585 m (h = 2,5585 m)
   - X = 3,110 m (Terça 27, Nós 12 e 19):      Z = -2,5890 m (h = 2,5890 m)
   - X = 4,000 m (Ponta / Terça 28, Nós 13/20): Z = -2,6335 m (h = 2,6335 m)
2. Alinhamento da Terça 24 com os Pilares (X = 1,330 m) e redistribuição uniforme das
   terças do balanço (passo de 0,890 m: X = 2,220 m, 3,110 m e 4,000 m), atualizando as
   larguras tributárias em todos os casos de carga (CC2, CC3, CC4 e CC5):
   - Terça 23 (X = 0,000 m): b_trib = 0,665 m
   - Terça 24 (X = 1,330 m): b_trib = 1,110 m (descarrega direto sobre os pilares)
   - Terça 26 (X = 2,220 m): b_trib = 0,890 m
   - Terça 27 (X = 3,110 m): b_trib = 0,890 m
   - Terça 28 (X = 4,000 m): b_trib = 0,445 m (-11% de carga na ponta do balanço)
3. Atualização do perfil das 5 Terças (Seção 3) de Ue 50x25x10x2.00 para
   Ue 75x40x15x1.80 (Chapa 15, t = 1,80 mm, formado a frio), soldadas nas vigas.
4. Avanço das Mãos-Francesas principais (Barras 19 e 21, plano X-Z) de X = 2,130 m para
   X = 2,500 m (reduzindo o balanço livre de 1,87 m para 1,50 m), mantendo o ponto nos
   pilares em Z = -1,700 m (Nós 2 e 5) e traseiro em X = 0,530 m (Nós 8 e 15).
5. Adição de Mãos-Francesas Transversais (Barras 29 e 30, plano Y-Z em X = 1,330 m)
   ligando os Pilares 1 e 3 (em Z = -2,050 m, Nós 23 e 24) diretamente à Terça 24
   (em Y = 0,450 m e Y = 1,750 m, Nós 9 e 16).
6. Enrijecedores tipo cunha + fechamento do bocal na base dos Pilares 1 e 3 até 30 cm
   de altura (Z = 0,000 m a Z = -0,300 m, Barras 31 e 32 até os Nós 21 e 22, deixando
   fresta de drenagem de 2 cm na base), com atualização sincronizada dos Comprimentos
   Efetivos (AISI S100) e Apoios de Dimensionamento.

Uso:
    uv run --no-project --with RFEM==2.0.1 python aplicar_melhorias_garagem.py
    uv run --no-project --with RFEM==2.0.1 python aplicar_melhorias_garagem.py --aplicar
    uv run --no-project --with RFEM==2.0.1 python aplicar_melhorias_garagem.py --aplicar --sim
"""

from __future__ import annotations

import argparse
import math
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from RFEM.enums import CaseObjectType
from RFEM.initModel import Model, clearAttributes, connectionGlobals, deleteEmptyAttributes
from RFEM.Results.resultTables import ResultTables

MODEL_ID: Final = "18439c2d-b83a-4747-beee-8aa45fa0737c"
MODEL_NAME: Final = "Garagem_2.2x4.0m"
MODEL_PATH: Final = Path(os.environ.get("RFEM_MODEL_PATH", "models/canopy_2.2x4.0m.rf6"))

AISI_STANDARD: Final = "STANDARD_OF_EFFECTIVE_LENGTHS_AISI_S100"
AISI_FCRE: Final = "AISI_DETERMINATION_OF_FCRE_ACC_TO_CHAPTERS_E2_F21"
AISI_CB_BASIC: Final = "AISI_MODIFICATION_FACTOR_CB_BASIC_VALUE"

# Geometria global da cobertura (inclinação de 5% subindo para X = 4,00 m, fixa no pilar X = 1,33 m)
X_COLUMN: Final = 1.330
Z_COLUMN_TOP: Final = -2.500
ROOF_SLOPE: Final = 0.05  # 5% (subindo em direção a X = 4,00 m -> Z mais negativo no RFEM)
Z_BASE_STIFFENER: Final = -0.300  # 30 cm de altura para cunha + fechamento do bocal
Z_BRACE_MAIN: Final = -1.700  # Ligação da mão-francesa longitudinal no pilar
Z_BRACE_TRANS: Final = -2.050  # Ligação da mão-francesa transversal no pilar
Y_SPAN: Final = 2.200
Y_BRACE_TRANS_OFFSET: Final = 0.450  # 45 cm de cada pilar na Terça 24 (mão-francesa a 45°)

# Cargas permanentes e variáveis
ROOF_PRESSURE_KG_M2: Final = 8.5
GRAVITY_M_S2: Final = 9.80665
ROOF_PRESSURE_N_M2: Final = ROOF_PRESSURE_KG_M2 * GRAVITY_M_S2  # 83,3565 N/m²
LIVE_LOAD_N_M2: Final = 250.0  # 0,25 kN/m² (ABNT NBR 8800 Anexo B.5.1 / NBR 6120)

MEMBER_GROUPS: Final[dict[int, str]] = {
    1: "Pilar Sup. (Y=0)",
    3: "Pilar Sup. (Y=2,2)",
    31: "Base Enrij. Pilar (Y=0)",
    32: "Base Enrij. Pilar (Y=2,2)",
    5: "Viga Principal (Y=0)",
    12: "Viga Principal (Y=2,2)",
    19: "Mão-Francesa Long. (Y=0)",
    21: "Mão-Francesa Long. (Y=2,2)",
    29: "Mão-Francesa Transv. (Y=0)",
    30: "Mão-Francesa Transv. (Y=2,2)",
    23: "Terça 23 (X=0,00m)",
    24: "Terça 24 (X=1,33m Pilar)",
    26: "Terça 26 (X=2,22m)",
    27: "Terça 27 (X=3,11m)",
    28: "Terça 28 (X=4,00m Ponta)",
}


def z_roof(x_coord: float) -> float:
    """Retorna a coordenada Z (m) da viga principal na posição X com inclinação de 5%."""
    return round(Z_COLUMN_TOP - ROOF_SLOPE * (x_coord - X_COLUMN), 6)


@dataclass(frozen=True, slots=True)
class WindParameters:
    v0_m_s: float = 30.0
    s1: float = 1.00
    s2: float = 0.86  # NBR 6123 Cat III, Classe A, z <= 5 m
    s3: float = 1.00

    @property
    def vk_m_s(self) -> float:
        return self.v0_m_s * self.s1 * self.s2 * self.s3

    @property
    def q_n_m2(self) -> float:
        return 0.613 * (self.vk_m_s**2)


@dataclass(frozen=True, slots=True)
class PurlinTributarySpec:
    member_no: int
    x_coord: float
    b_trib_m: float
    cp_suction: float
    cp_pressure: float


# Novas posições das 5 terças e respectivas larguras tributárias (soma = 4,000 m):
PURLIN_SPECS: Final[tuple[PurlinTributarySpec, ...]] = (
    PurlinTributarySpec(23, 0.000, 0.665, cp_suction=-0.8, cp_pressure=+0.4),
    PurlinTributarySpec(24, 1.330, 1.110, cp_suction=-0.8, cp_pressure=+0.4),
    PurlinTributarySpec(26, 2.220, 0.890, cp_suction=-1.0, cp_pressure=+0.6),
    PurlinTributarySpec(27, 3.110, 0.890, cp_suction=-1.2, cp_pressure=+0.8),
    PurlinTributarySpec(28, 4.000, 0.445, cp_suction=-1.2, cp_pressure=+0.8),
)


@dataclass(frozen=True, slots=True)
class NodalSupportSpec:
    nodes: str
    support_type: str
    support_in_z: bool
    support_in_y_type: str
    restraint_about_x_type: str
    restraint_about_z_type: str
    restraint_warping_type: str


@dataclass(frozen=True, slots=True)
class SegmentFactorSpec:
    ku: float
    kv: float
    kt: float
    klt: float


@dataclass(frozen=True, slots=True)
class EffectiveLengthSpec:
    no: int
    name: str
    members: str
    intermediate_nodes: bool
    different_properties: bool
    supports: tuple[NodalSupportSpec, ...]
    factors: tuple[SegmentFactorSpec, ...]


@dataclass(frozen=True, slots=True)
class DesignSupportSpec:
    no: int
    name: str
    support_type: str
    members: str
    nodes: str
    end_support_z: bool
    width_z: float
    overhang_z: float = 0.0


class ConfigurationError(RuntimeError):
    """Erro de validação ou configuração no modelo RFEM 6."""


def get_numbers(service: object, object_type: str) -> list[int]:
    res = getattr(service, "get_all_object_numbers_by_type")(object_type)
    return [item.no for item in res.item] if res and hasattr(res, "item") else []


def verify_active_model(service: object) -> None:
    info = getattr(service, "get_model_main_parameters")()
    if (
        str(info.model_id).strip("{}").lower() != MODEL_ID
        or info.model_name != MODEL_NAME
        or Path(info.model_path).resolve() != MODEL_PATH.resolve()
    ):
        raise ConfigurationError(
            f"Modelo ativo incorreto: {info.model_name} ({info.model_id})."
        )


def set_node_coords(
    service: object,
    factory: object,
    no: int,
    x: float,
    y: float,
    z: float,
    comment: str = "",
) -> None:
    existing = set(get_numbers(service, "E_OBJECT_TYPE_NODE"))
    if no in existing:
        node = getattr(service, "get_node")(no)
        node.coordinates = None
        node.global_coordinates = None
        node.global_coordinate_1 = None
        node.global_coordinate_2 = None
        node.global_coordinate_3 = None
    else:
        node = getattr(factory, "create")("ns0:node")
        clearAttributes(node)
        node.no = no
        node.type = "TYPE_STANDARD"
        node.coordinate_system_type = "COORDINATE_SYSTEM_CARTESIAN"
    node.coordinate_1 = round(x, 6)
    node.coordinate_2 = round(y, 6)
    node.coordinate_3 = round(z, 6)
    if comment:
        node.comment = comment
    deleteEmptyAttributes(node)
    getattr(service, "set_node")(node)
    actual = getattr(service, "get_node")(no)
    if not (
        math.isclose(actual.coordinate_1, x, abs_tol=1e-4)
        and math.isclose(actual.coordinate_2, y, abs_tol=1e-4)
        and math.isclose(actual.coordinate_3, z, abs_tol=1e-4)
    ):
        raise ConfigurationError(
            f"Falha ao atualizar coordenadas do Nó {no}: esperado ({x}, {y}, {z}), "
            + f"obtido ({actual.coordinate_1}, {actual.coordinate_2}, {actual.coordinate_3})."
        )


def set_polyline(
    service: object,
    factory: object,
    no: int,
    definition_nodes: str,
    comment: str = "",
) -> None:
    existing = set(get_numbers(service, "E_OBJECT_TYPE_LINE"))
    if no in existing:
        line = getattr(service, "get_line")(no)
    else:
        line = getattr(factory, "create")("ns0:line")
        clearAttributes(line)
        line.no = no
        line.type = "TYPE_POLYLINE"
    line.definition_nodes = definition_nodes
    if comment:
        line.comment = comment
    deleteEmptyAttributes(line)
    getattr(service, "set_line")(line)


def set_beam_member(
    service: object,
    factory: object,
    no: int,
    line_no: int,
    section_no: int,
    rotation_deg: float = 0.0,
    ecc_start: int = 0,
    ecc_end: int = 0,
    comment: str = "",
) -> None:
    existing = set(get_numbers(service, "E_OBJECT_TYPE_MEMBER"))
    if no in existing:
        mb = getattr(service, "get_member")(no)
    else:
        mb = getattr(factory, "create")("ns0:member")
        clearAttributes(mb)
        mb.no = no
        mb.type = "TYPE_BEAM"
    mb.line = line_no
    mb.cross_section_distribution_type = "SECTION_DISTRIBUTION_TYPE_UNIFORM"
    mb.cross_section_start = section_no
    mb.cross_section_end = section_no
    mb.rotation_specification_type = "COORDINATE_SYSTEM_ROTATION_VIA_ANGLE"
    mb.rotation_angle = math.radians(rotation_deg)
    mb.member_hinge_start = 0
    mb.member_hinge_end = 0
    mb.member_eccentricity_start = ecc_start
    mb.member_eccentricity_end = ecc_end
    if comment:
        mb.comment = comment
    deleteEmptyAttributes(mb)
    getattr(service, "set_member")(mb)


def configure_sections(service: object, factory: object) -> tuple[str, str]:
    """Configura a Seção 3 (Ue 75x40x15x1.80) e a Seção 4 (Base Enrijecida do Pilar)."""
    # 1. Seção 3: Terças e mãos-francesas transversais -> Ue 75x40x15x1.80 (Chapa 15, t=1,80 mm)
    sec3_name_applied = ""
    # Tentativa A: nome padronizado ABNT NBR 6355:2012 com espessura 1.80 mm
    for candidate_name in (
        "Ue 75x40x15x1.80 | ABNT NBR 6355:2012 | --",
        "Ue 75x40x15x1.8 | ABNT NBR 6355:2012 | --",
    ):
        try:
            cs3 = getattr(factory, "create")("ns0:cross_section")
            clearAttributes(cs3)
            cs3.no = 3
            cs3.material = 2
            cs3.type = "TYPE_STANDARDIZED_STEEL"
            cs3.manufacturing_type = "MANUFACTURING_TYPE_COLD_FORMED"
            cs3.name = candidate_name
            cs3.warping_stiffness_deactivated = True
            deleteEmptyAttributes(cs3)
            getattr(service, "set_cross_section")(cs3)
            sec3_name_applied = getattr(service, "get_cross_section")(3).name
            break
        except Exception:
            continue

    # Tentativa B: seção paramétrica de parede fina formada a frio C 75/40/15/1.8 (exata para Chapa 15 = 1,80 mm)
    if not sec3_name_applied:
        for param_attempt in (
            {"name": "C 75/40/15/1.8/1.8/2.7", "h": 0.075, "b": 0.040, "c": 0.015, "s": 0.0018, "t": 0.0018, "r_1": 0.0027},
            {"name": "C 75/40/15/1.8", "h": 0.075, "b": 0.040, "c_1": 0.015, "s": 0.0018, "t": 0.0018},
            {"name": "Cold-formed C 75x40x15x1.8", "h": 0.075, "b": 0.040, "s": 0.0018, "t": 0.0018},
        ):
            try:
                cs3 = getattr(factory, "create")("ns0:cross_section")
                clearAttributes(cs3)
                cs3.no = 3
                cs3.material = 2
                cs3.type = "TYPE_PARAMETRIC_THIN_WALLED"
                cs3.parametrization_type = (
                    "PARAMETRIZATION_TYPE_PARAMETRIC_THIN_WALLED__C_SECTION__C"
                )
                cs3.manufacturing_type = "MANUFACTURING_TYPE_COLD_FORMED"
                for k, v in param_attempt.items():
                    setattr(cs3, k, v)
                cs3.warping_stiffness_deactivated = True
                cs3.comment = "Ue 75x40x15x1.80 (Chapa 15 - t=1,80 mm)"
                deleteEmptyAttributes(cs3)
                getattr(service, "set_cross_section")(cs3)
                sec3_name_applied = getattr(service, "get_cross_section")(3).name
                break
            except Exception:
                continue

    if not sec3_name_applied:
        cs3 = getattr(factory, "create")("ns0:cross_section")
        clearAttributes(cs3)
        cs3.no = 3
        cs3.material = 2
        cs3.type = "TYPE_STANDARDIZED_STEEL"
        cs3.manufacturing_type = "MANUFACTURING_TYPE_COLD_FORMED"
        cs3.name = "Ue 75x40x15x2.00 | ABNT NBR 6355:2012 | --"
        cs3.warping_stiffness_deactivated = True
        cs3.comment = "Ue 75x40x15 (padronizado NBR 6355; equivalente comercial Chapa 15 = 1,80 mm)"
        deleteEmptyAttributes(cs3)
        getattr(service, "set_cross_section")(cs3)
        sec3_name_applied = getattr(service, "get_cross_section")(3).name

    # 2. Seção 4: Trecho de base enrijecida dos pilares (0,00 m a -0,30 m com cunhas + fechamento do bocal)
    # Representada por seção formada a frio enrijecida na mesma família NBR 6355 (Ue 150x60x20x3.00)
    sec4_name_applied = ""
    for candidate_sec4 in (
        "Ue 150x60x20x3.00 | ABNT NBR 6355:2012 | --",
        "Ue 150x60x20x2.65 | ABNT NBR 6355:2012 | --",
    ):
        try:
            cs4 = getattr(factory, "create")("ns0:cross_section")
            clearAttributes(cs4)
            cs4.no = 4
            cs4.material = 2
            cs4.type = "TYPE_STANDARDIZED_STEEL"
            cs4.manufacturing_type = "MANUFACTURING_TYPE_COLD_FORMED"
            cs4.name = candidate_sec4
            cs4.warping_stiffness_deactivated = False
            cs4.comment = (
                "Base enrijecida (0 a 30 cm): Ue 150x60x20 + cunhas e fechamento do bocal"
            )
            deleteEmptyAttributes(cs4)
            getattr(service, "set_cross_section")(cs4)
            sec4_name_applied = getattr(service, "get_cross_section")(4).name
            break
        except Exception:
            continue

    if not sec4_name_applied:
        raise ConfigurationError("Não foi possível criar a Seção 4 (base enrijecida dos pilares).")

    return sec3_name_applied, sec4_name_applied


def configure_geometry(service: object, factory: object) -> None:
    """Atualiza nós, linhas e barras com inclinação de 5%, terça 24 no pilar, mãos-francesas e base enrijecida."""
    # 1. Atualizar nós existentes dos pilares e criar nós intermediários (Z = -0,30 m e Z = -2,05 m)
    # Pilar 1 (Y = 0,000 m):
    set_node_coords(service, factory, 1, X_COLUMN, 0.000, 0.000, "Base Pilar 1 (apoio fixo)")
    set_node_coords(
        service,
        factory,
        21,
        X_COLUMN,
        0.000,
        Z_BASE_STIFFENER,
        "Topo da base enrijecida (30 cm) do Pilar 1",
    )
    set_node_coords(
        service,
        factory,
        2,
        X_COLUMN,
        0.000,
        Z_BRACE_MAIN,
        "Ligação mão-francesa longitudinal 19 no Pilar 1",
    )
    set_node_coords(
        service,
        factory,
        23,
        X_COLUMN,
        0.000,
        Z_BRACE_TRANS,
        "Ligação mão-francesa transversal 29 no Pilar 1",
    )
    set_node_coords(
        service,
        factory,
        3,
        X_COLUMN,
        0.000,
        Z_COLUMN_TOP,
        "Topo do Pilar 1 / Viga 5 / Terça 24",
    )

    # Pilar 3 (Y = 2,200 m):
    set_node_coords(service, factory, 4, X_COLUMN, Y_SPAN, 0.000, "Base Pilar 3 (apoio fixo)")
    set_node_coords(
        service,
        factory,
        22,
        X_COLUMN,
        Y_SPAN,
        Z_BASE_STIFFENER,
        "Topo da base enrijecida (30 cm) do Pilar 3",
    )
    set_node_coords(
        service,
        factory,
        5,
        X_COLUMN,
        Y_SPAN,
        Z_BRACE_MAIN,
        "Ligação mão-francesa longitudinal 21 no Pilar 3",
    )
    set_node_coords(
        service,
        factory,
        24,
        X_COLUMN,
        Y_SPAN,
        Z_BRACE_TRANS,
        "Ligação mão-francesa transversal 30 no Pilar 3",
    )
    set_node_coords(
        service,
        factory,
        6,
        X_COLUMN,
        Y_SPAN,
        Z_COLUMN_TOP,
        "Topo do Pilar 3 / Viga 12 / Terça 24",
    )

    # 2. Nós ao longo das Vigas Principais 5 (Y = 0,0 m) e 12 (Y = 2,2 m) com inclinação de 5%:
    beam_x_nodes = (
        (7, 14, 0.000, "Terça 23 (extremidade traseira)"),
        (8, 15, 0.530, "Apoio traseiro mão-francesa longitudinal"),
        (10, 17, 2.220, "Terça 26 (1/3 do balanço após pilar)"),
        (11, 18, 2.500, "Apoio frontal mão-francesa longitudinal avançada (X=2,50 m)"),
        (12, 19, 3.110, "Terça 27 (2/3 do balanço após pilar)"),
        (13, 20, 4.000, "Terça 28 (ponta do balanço)"),
    )
    for n_y0, n_y22, x_val, desc in beam_x_nodes:
        z_val = z_roof(x_val)
        set_node_coords(service, factory, n_y0, x_val, 0.000, z_val, f"{desc} (Y=0)")
        set_node_coords(service, factory, n_y22, x_val, Y_SPAN, z_val, f"{desc} (Y=2,2)")

    # 3. Reaproveitar os Nós 9 e 16 como pontos de chegada das mãos-francesas transversais na Terça 24:
    set_node_coords(
        service,
        factory,
        9,
        X_COLUMN,
        Y_BRACE_TRANS_OFFSET,
        Z_COLUMN_TOP,
        "Ligação mão-francesa transversal 29 na Terça 24 (Y=0,45 m)",
    )
    set_node_coords(
        service,
        factory,
        16,
        X_COLUMN,
        Y_SPAN - Y_BRACE_TRANS_OFFSET,
        Z_COLUMN_TOP,
        "Ligação mão-francesa transversal 30 na Terça 24 (Y=1,75 m)",
    )

    # 4. Atualizar as Linhas existentes e criar as novas Linhas (29, 30, 31, 32):
    # Vigas principais (sem os nós 9 e 16, pois a Terça 24 agora passa pelos nós 3 e 6):
    set_polyline(service, factory, 5, "7 8 3 10 11 12 13", "Viga Principal Y=0 (i=5%)")
    set_polyline(service, factory, 12, "14 15 6 17 18 19 20", "Viga Principal Y=2,2 (i=5%)")

    # Pilares: trecho base enrijecida (Linhas 31 e 32: 0 a -0,30 m) e trecho superior (Linhas 1 e 3: -0,30 a -2,50 m)
    set_polyline(service, factory, 31, "1 21", "Base Enrijecida Pilar 1 (0 a 30 cm)")
    set_polyline(service, factory, 32, "4 22", "Base Enrijecida Pilar 3 (0 a 30 cm)")
    set_polyline(service, factory, 1, "21 2 23 3", "Pilar 1 Trecho Superior (-0,30 a -2,50 m)")
    set_polyline(service, factory, 3, "22 5 24 6", "Pilar 3 Trecho Superior (-0,30 a -2,50 m)")

    # Mãos-francesas longitudinais (19 e 21):
    set_polyline(service, factory, 19, "11 2 8", "Mão-Francesa Longitudinal Y=0 (X=2,50 m)")
    set_polyline(service, factory, 21, "18 5 15", "Mão-Francesa Longitudinal Y=2,2 (X=2,50 m)")

    # Terças (23, 24 com nós 9 e 16, 26, 27, 28):
    set_polyline(service, factory, 23, "7 14", "Terça 23 (X=0,00 m)")
    set_polyline(service, factory, 24, "3 9 16 6", "Terça 24 alinhada aos pilares (X=1,33 m)")
    set_polyline(service, factory, 26, "10 17", "Terça 26 (X=2,22 m)")
    set_polyline(service, factory, 27, "12 19", "Terça 27 (X=3,11 m)")
    set_polyline(service, factory, 28, "13 20", "Terça 28 (X=4,00 m)")

    # Mãos-francesas transversais no plano Y-Z (Linhas 29 e 30):
    set_polyline(service, factory, 29, "23 9", "Mão-Francesa Transversal Y=0 -> Terça 24")
    set_polyline(service, factory, 30, "24 16", "Mão-Francesa Transversal Y=2,2 -> Terça 24")

    # 5. Garantir excentricidades 1 e 2 das terças apoiadas sobre o banzo superior das vigas 5 e 12:
    for ecc_no, ecc_name, ref_beam, ref_node in (
        (1, "Terça apoiada sobre Viga 5", 5, 7),
        (2, "Terça apoiada sobre Viga 12", 12, 14),
    ):
        ecc = getattr(factory, "create")("ns0:member_eccentricity")
        clearAttributes(ecc)
        ecc.no = ecc_no
        ecc.user_defined_name_enabled = True
        ecc.name = ecc_name
        ecc.specification_type = "TYPE_RELATIVE"
        ecc.horizontal_cross_section_alignment = "ALIGN_MIDDLE"
        ecc.vertical_cross_section_alignment = "ALIGN_BOTTOM"
        ecc.transverse_offset_reference_type = "TRANSVERSE_OFFSET_TYPE_FROM_MEMBER_SECTION"
        ecc.transverse_offset_reference_member = ref_beam
        ecc.transverse_offset_member_reference_node = ref_node
        ecc.transverse_offset_horizontal_alignment = "ALIGN_MIDDLE"
        ecc.transverse_offset_vertical_alignment = "ALIGN_TOP"
        ecc.axial_offset_active = False
        ecc.hinge_location_at_node = False
        deleteEmptyAttributes(ecc)
        getattr(service, "set_member_eccentricity")(ecc)

    # 6. Configurar Barras (Members):
    # Pilares superiores (1 e 3) e bases enrijecidas (31 e 32):
    set_beam_member(service, factory, 1, 1, section_no=2, rotation_deg=0.0, comment="Pilar 1 Sup.")
    set_beam_member(service, factory, 3, 3, section_no=2, rotation_deg=0.0, comment="Pilar 3 Sup.")
    set_beam_member(
        service,
        factory,
        31,
        31,
        section_no=4,
        rotation_deg=0.0,
        comment="Base Enrijecida Pilar 1 (0 a 30 cm)",
    )
    set_beam_member(
        service,
        factory,
        32,
        32,
        section_no=4,
        rotation_deg=0.0,
        comment="Base Enrijecida Pilar 3 (0 a 30 cm)",
    )

    # Vigas principais (5 e 12):
    set_beam_member(service, factory, 5, 5, section_no=1, rotation_deg=0.0, comment="Viga 5 (i=5%)")
    set_beam_member(
        service, factory, 12, 12, section_no=1, rotation_deg=0.0, comment="Viga 12 (i=5%)"
    )

    # Mãos-francesas longitudinais (19 e 21, beta = 90°):
    set_beam_member(
        service,
        factory,
        19,
        19,
        section_no=1,
        rotation_deg=90.0,
        comment="Mão-Francesa Long. 19 (X=2,50 m)",
    )
    set_beam_member(
        service,
        factory,
        21,
        21,
        section_no=1,
        rotation_deg=90.0,
        comment="Mão-Francesa Long. 21 (X=2,50 m)",
    )

    # Terças soldadas (23, 24, 26, 27, 28) com Seção 3 (Ue 75x40x15x1.80) e excentricidades 1 e 2:
    for p_spec in PURLIN_SPECS:
        set_beam_member(
            service,
            factory,
            p_spec.member_no,
            p_spec.member_no,
            section_no=3,
            rotation_deg=0.0,
            ecc_start=1,
            ecc_end=2,
            comment=f"Terça {p_spec.member_no} (X={p_spec.x_coord:.2f} m, b={p_spec.b_trib_m:.3f} m)",
        )

    # Mãos-francesas transversais (29 e 30, plano Y-Z, beta = 90°, Seção 3):
    set_beam_member(
        service,
        factory,
        29,
        29,
        section_no=3,
        rotation_deg=90.0,
        comment="Mão-Francesa Transversal 29 (Pilar 1 -> Terça 24)",
    )
    set_beam_member(
        service,
        factory,
        30,
        30,
        section_no=3,
        rotation_deg=90.0,
        comment="Mão-Francesa Transversal 30 (Pilar 3 -> Terça 24)",
    )


def clear_lc_loads(service: object, lc_no: int) -> None:
    try:
        loads = getattr(service, "get_all_object_numbers_by_type_and_parent_no")(
            "E_OBJECT_TYPE_MEMBER_LOAD", lc_no
        )
        for item in getattr(loads, "item", []):
            getattr(service, "delete_object")("E_OBJECT_TYPE_MEMBER_LOAD", item.no, lc_no)
    except Exception:
        pass


def set_member_load(
    service: object,
    factory: object,
    lc_no: int,
    load_no: int,
    members_str: str,
    mag: float,
    direction: str = "LOAD_DIRECTION_GLOBAL_Z_OR_USER_DEFINED_W_TRUE",
    comment: str = "",
) -> None:
    ml = getattr(factory, "create")("ns0:member_load")
    clearAttributes(ml)
    ml.no = load_no
    ml.load_case = lc_no
    ml.members = members_str
    ml.load_type = "LOAD_TYPE_FORCE"
    ml.load_distribution = "LOAD_DISTRIBUTION_UNIFORM"
    ml.load_direction = direction
    ml.magnitude = round(mag, 2)
    ml.comment = comment
    deleteEmptyAttributes(ml)
    getattr(service, "set_member_load")(lc_no, ml)


def configure_loads(service: object, factory: object, wind: WindParameters) -> None:
    """Atualiza as cargas nas 5 terças (CC2, CC3, CC4, CC5) conforme as novas larguras tributárias."""
    q = wind.q_n_m2
    q_drag = round(0.10 * q * 1.10, 2)

    # 1. CC2: Peso das Telhas (8,5 kgf/m² = 83,36 N/m²)
    clear_lc_loads(service, 2)
    for idx, p in enumerate(PURLIN_SPECS, start=1):
        set_member_load(
            service,
            factory,
            2,
            idx,
            str(p.member_no),
            ROOF_PRESSURE_N_M2 * p.b_trib_m,
            comment=f"Telhas Terça {p.member_no} (b={p.b_trib_m:.3f}m)",
        )

    # 2. CC3: Vento Sucção Crítica (-Z) + Arrasto (-X)
    clear_lc_loads(service, 3)
    for idx, p in enumerate(PURLIN_SPECS, start=1):
        set_member_load(
            service,
            factory,
            3,
            idx,
            str(p.member_no),
            p.cp_suction * q * p.b_trib_m,
            comment=f"Vento Sucção Terça {p.member_no} (b={p.b_trib_m:.3f}m, Cp={p.cp_suction:+.1f})",
        )
    set_member_load(
        service,
        factory,
        3,
        6,
        "5 12",
        -q_drag,
        direction="LOAD_DIRECTION_GLOBAL_X_OR_USER_DEFINED_U_TRUE",
        comment="Arrasto horizontal vento (-X)",
    )

    # 3. CC4: Vento Sobrepressão Crítica (+Z) + Arrasto (+X)
    clear_lc_loads(service, 4)
    for idx, p in enumerate(PURLIN_SPECS, start=1):
        set_member_load(
            service,
            factory,
            4,
            idx,
            str(p.member_no),
            p.cp_pressure * q * p.b_trib_m,
            comment=f"Vento Sobrepressão Terça {p.member_no} (b={p.b_trib_m:.3f}m, Cp={p.cp_pressure:+.1f})",
        )
    set_member_load(
        service,
        factory,
        4,
        6,
        "5 12",
        +q_drag,
        direction="LOAD_DIRECTION_GLOBAL_X_OR_USER_DEFINED_U_TRUE",
        comment="Arrasto horizontal vento (+X)",
    )

    # 4. CC5: Sobrecarga de Cobertura Inacessível (250 N/m² - NBR 8800)
    clear_lc_loads(service, 5)
    for idx, p in enumerate(PURLIN_SPECS, start=1):
        set_member_load(
            service,
            factory,
            5,
            idx,
            str(p.member_no),
            LIVE_LOAD_N_M2 * p.b_trib_m,
            comment=f"Sobrecarga Terça {p.member_no} (b={p.b_trib_m:.3f}m, Q=250 N/m²)",
        )


def configure_effective_lengths_and_supports(service: object, factory: object) -> None:
    """Atualiza Comprimentos Efetivos (CE 1..6) e Apoios de Dimensionamento (AD 1..4) e atribui às barras."""
    ef_specs: tuple[EffectiveLengthSpec, ...] = (
        # CE 1: Pilares Superiores (1 e 3, de Z = -0,30 m a Z = -2,50 m, 3 segmentos: 21->2, 2->23, 23->3)
        EffectiveLengthSpec(
            no=1,
            name="Pilares Superiores (AISI S100)",
            members="1 3",
            intermediate_nodes=True,
            different_properties=True,
            supports=(
                NodalSupportSpec(
                    nodes="21 22",
                    support_type="SUPPORT_TYPE_FIXED_ALL",
                    support_in_z=True,
                    support_in_y_type="SUPPORT_STATUS_YES",
                    restraint_about_x_type="SUPPORT_STATUS_YES",
                    restraint_about_z_type="SUPPORT_STATUS_YES",
                    restraint_warping_type="SUPPORT_STATUS_YES",
                ),
                NodalSupportSpec(
                    nodes="2 5",
                    support_type="SUPPORT_TYPE_FIXED_IN_Z_AND_TORSION",
                    support_in_z=True,
                    support_in_y_type="SUPPORT_STATUS_NO",
                    restraint_about_x_type="SUPPORT_STATUS_YES",
                    restraint_about_z_type="SUPPORT_STATUS_NO",
                    restraint_warping_type="SUPPORT_STATUS_NO",
                ),
                NodalSupportSpec(
                    nodes="23 24",
                    support_type="SUPPORT_TYPE_FIXED_IN_Y",
                    support_in_z=False,
                    support_in_y_type="SUPPORT_STATUS_YES",
                    restraint_about_x_type="SUPPORT_STATUS_YES",
                    restraint_about_z_type="SUPPORT_STATUS_NO",
                    restraint_warping_type="SUPPORT_STATUS_NO",
                ),
                NodalSupportSpec(
                    nodes="3 6",
                    support_type="SUPPORT_TYPE_FIXED_IN_Z_Y_AND_TORSION",
                    support_in_z=True,
                    support_in_y_type="SUPPORT_STATUS_YES",
                    restraint_about_x_type="SUPPORT_STATUS_YES",
                    restraint_about_z_type="SUPPORT_STATUS_NO",
                    restraint_warping_type="SUPPORT_STATUS_NO",
                ),
            ),
            factors=(
                SegmentFactorSpec(ku=2.0, kv=1.0, kt=1.0, klt=1.0),
                SegmentFactorSpec(ku=2.0, kv=1.0, kt=1.0, klt=1.0),
                SegmentFactorSpec(ku=2.0, kv=1.0, kt=1.0, klt=1.0),
            ),
        ),
        # CE 2: Mãos-Francesas Longitudinais (19 e 21)
        EffectiveLengthSpec(
            no=2,
            name="Mãos-Francesas Longitudinais (AISI S100)",
            members="19 21",
            intermediate_nodes=True,
            different_properties=True,
            supports=(
                NodalSupportSpec(
                    nodes="11 18",
                    support_type="SUPPORT_TYPE_FIXED_IN_Z_Y_AND_TORSION",
                    support_in_z=True,
                    support_in_y_type="SUPPORT_STATUS_YES",
                    restraint_about_x_type="SUPPORT_STATUS_YES",
                    restraint_about_z_type="SUPPORT_STATUS_NO",
                    restraint_warping_type="SUPPORT_STATUS_NO",
                ),
                NodalSupportSpec(
                    nodes="2 5",
                    support_type="SUPPORT_TYPE_FIXED_IN_Z_Y_AND_TORSION",
                    support_in_z=True,
                    support_in_y_type="SUPPORT_STATUS_YES",
                    restraint_about_x_type="SUPPORT_STATUS_YES",
                    restraint_about_z_type="SUPPORT_STATUS_NO",
                    restraint_warping_type="SUPPORT_STATUS_NO",
                ),
                NodalSupportSpec(
                    nodes="8 15",
                    support_type="SUPPORT_TYPE_FIXED_IN_Z_Y_AND_TORSION",
                    support_in_z=True,
                    support_in_y_type="SUPPORT_STATUS_YES",
                    restraint_about_x_type="SUPPORT_STATUS_YES",
                    restraint_about_z_type="SUPPORT_STATUS_NO",
                    restraint_warping_type="SUPPORT_STATUS_NO",
                ),
            ),
            factors=(
                SegmentFactorSpec(ku=1.0, kv=1.0, kt=1.0, klt=1.0),
                SegmentFactorSpec(ku=1.0, kv=1.0, kt=1.0, klt=1.0),
            ),
        ),
        # CE 3: Vigas Principais (5 e 12, agora com 7 nós e 6 segmentos)
        EffectiveLengthSpec(
            no=3,
            name="Vigas Principais (AISI S100)",
            members="5 12",
            intermediate_nodes=True,
            different_properties=True,
            supports=(
                NodalSupportSpec(
                    nodes="7 14",
                    support_type="SUPPORT_TYPE_FIXED_IN_Y",
                    support_in_z=False,
                    support_in_y_type="SUPPORT_STATUS_YES",
                    restraint_about_x_type="SUPPORT_STATUS_YES",
                    restraint_about_z_type="SUPPORT_STATUS_NO",
                    restraint_warping_type="SUPPORT_STATUS_NO",
                ),
                NodalSupportSpec(
                    nodes="8 15",
                    support_type="SUPPORT_TYPE_FIXED_IN_Z_AND_TORSION",
                    support_in_z=True,
                    support_in_y_type="SUPPORT_STATUS_NO",
                    restraint_about_x_type="SUPPORT_STATUS_YES",
                    restraint_about_z_type="SUPPORT_STATUS_NO",
                    restraint_warping_type="SUPPORT_STATUS_NO",
                ),
                NodalSupportSpec(
                    nodes="3 6",
                    support_type="SUPPORT_TYPE_FIXED_IN_Z_Y_AND_TORSION",
                    support_in_z=True,
                    support_in_y_type="SUPPORT_STATUS_YES",
                    restraint_about_x_type="SUPPORT_STATUS_YES",
                    restraint_about_z_type="SUPPORT_STATUS_NO",
                    restraint_warping_type="SUPPORT_STATUS_NO",
                ),
                NodalSupportSpec(
                    nodes="10 17",
                    support_type="SUPPORT_TYPE_FIXED_IN_Y",
                    support_in_z=False,
                    support_in_y_type="SUPPORT_STATUS_YES",
                    restraint_about_x_type="SUPPORT_STATUS_YES",
                    restraint_about_z_type="SUPPORT_STATUS_NO",
                    restraint_warping_type="SUPPORT_STATUS_NO",
                ),
                NodalSupportSpec(
                    nodes="11 18",
                    support_type="SUPPORT_TYPE_FIXED_IN_Z_AND_TORSION",
                    support_in_z=True,
                    support_in_y_type="SUPPORT_STATUS_NO",
                    restraint_about_x_type="SUPPORT_STATUS_YES",
                    restraint_about_z_type="SUPPORT_STATUS_NO",
                    restraint_warping_type="SUPPORT_STATUS_NO",
                ),
                NodalSupportSpec(
                    nodes="12 19",
                    support_type="SUPPORT_TYPE_FIXED_IN_Y",
                    support_in_z=False,
                    support_in_y_type="SUPPORT_STATUS_YES",
                    restraint_about_x_type="SUPPORT_STATUS_YES",
                    restraint_about_z_type="SUPPORT_STATUS_NO",
                    restraint_warping_type="SUPPORT_STATUS_NO",
                ),
                NodalSupportSpec(
                    nodes="13 20",
                    support_type="SUPPORT_TYPE_FIXED_IN_Y",
                    support_in_z=False,
                    support_in_y_type="SUPPORT_STATUS_YES",
                    restraint_about_x_type="SUPPORT_STATUS_YES",
                    restraint_about_z_type="SUPPORT_STATUS_NO",
                    restraint_warping_type="SUPPORT_STATUS_NO",
                ),
            ),
            factors=(
                SegmentFactorSpec(ku=2.0, kv=1.0, kt=1.0, klt=1.0),
                SegmentFactorSpec(ku=1.0, kv=1.0, kt=1.0, klt=1.0),
                SegmentFactorSpec(ku=1.0, kv=1.0, kt=1.0, klt=1.0),
                SegmentFactorSpec(ku=1.0, kv=1.0, kt=1.0, klt=1.0),
                SegmentFactorSpec(ku=2.0, kv=1.0, kt=1.0, klt=1.0),
                SegmentFactorSpec(ku=2.0, kv=1.0, kt=1.0, klt=1.0),
            ),
        ),
        # CE 4: Terças Simples (23, 26, 27, 28)
        EffectiveLengthSpec(
            no=4,
            name="Terças 23, 26, 27, 28 (AISI S100)",
            members="23 26 27 28",
            intermediate_nodes=False,
            different_properties=True,
            supports=(
                NodalSupportSpec(
                    nodes="7 10 12 13",
                    support_type="SUPPORT_TYPE_FIXED_IN_Z_Y_AND_TORSION",
                    support_in_z=True,
                    support_in_y_type="SUPPORT_STATUS_YES",
                    restraint_about_x_type="SUPPORT_STATUS_YES",
                    restraint_about_z_type="SUPPORT_STATUS_NO",
                    restraint_warping_type="SUPPORT_STATUS_NO",
                ),
                NodalSupportSpec(
                    nodes="14 17 19 20",
                    support_type="SUPPORT_TYPE_FIXED_IN_Z_Y_AND_TORSION",
                    support_in_z=True,
                    support_in_y_type="SUPPORT_STATUS_YES",
                    restraint_about_x_type="SUPPORT_STATUS_YES",
                    restraint_about_z_type="SUPPORT_STATUS_NO",
                    restraint_warping_type="SUPPORT_STATUS_NO",
                ),
            ),
            factors=(SegmentFactorSpec(ku=1.0, kv=1.0, kt=1.0, klt=1.0),),
        ),
        # CE 5: Terça 24 Contraventada pelas Mãos-Francesas Transversais (3 -> 9 -> 16 -> 6)
        EffectiveLengthSpec(
            no=5,
            name="Terça 24 Contraventada (AISI S100)",
            members="24",
            intermediate_nodes=True,
            different_properties=True,
            supports=(
                NodalSupportSpec(
                    nodes="3",
                    support_type="SUPPORT_TYPE_FIXED_IN_Z_Y_AND_TORSION",
                    support_in_z=True,
                    support_in_y_type="SUPPORT_STATUS_YES",
                    restraint_about_x_type="SUPPORT_STATUS_YES",
                    restraint_about_z_type="SUPPORT_STATUS_NO",
                    restraint_warping_type="SUPPORT_STATUS_NO",
                ),
                NodalSupportSpec(
                    nodes="9",
                    support_type="SUPPORT_TYPE_FIXED_IN_Z_AND_TORSION",
                    support_in_z=True,
                    support_in_y_type="SUPPORT_STATUS_NO",
                    restraint_about_x_type="SUPPORT_STATUS_YES",
                    restraint_about_z_type="SUPPORT_STATUS_NO",
                    restraint_warping_type="SUPPORT_STATUS_NO",
                ),
                NodalSupportSpec(
                    nodes="16",
                    support_type="SUPPORT_TYPE_FIXED_IN_Z_AND_TORSION",
                    support_in_z=True,
                    support_in_y_type="SUPPORT_STATUS_NO",
                    restraint_about_x_type="SUPPORT_STATUS_YES",
                    restraint_about_z_type="SUPPORT_STATUS_NO",
                    restraint_warping_type="SUPPORT_STATUS_NO",
                ),
                NodalSupportSpec(
                    nodes="6",
                    support_type="SUPPORT_TYPE_FIXED_IN_Z_Y_AND_TORSION",
                    support_in_z=True,
                    support_in_y_type="SUPPORT_STATUS_YES",
                    restraint_about_x_type="SUPPORT_STATUS_YES",
                    restraint_about_z_type="SUPPORT_STATUS_NO",
                    restraint_warping_type="SUPPORT_STATUS_NO",
                ),
            ),
            factors=(
                SegmentFactorSpec(ku=1.0, kv=1.0, kt=1.0, klt=1.0),
                SegmentFactorSpec(ku=1.0, kv=1.0, kt=1.0, klt=1.0),
                SegmentFactorSpec(ku=1.0, kv=1.0, kt=1.0, klt=1.0),
            ),
        ),
        # CE 6: Mãos-Francesas Transversais (29, 30) e Bases Enrijecidas dos Pilares (31, 32)
        EffectiveLengthSpec(
            no=6,
            name="Mãos-Francesas Transv. e Base Pilares (AISI S100)",
            members="29 30 31 32",
            intermediate_nodes=False,
            different_properties=True,
            supports=(
                NodalSupportSpec(
                    nodes="1 4 23 24",
                    support_type="SUPPORT_TYPE_FIXED_IN_Z_Y_AND_TORSION",
                    support_in_z=True,
                    support_in_y_type="SUPPORT_STATUS_YES",
                    restraint_about_x_type="SUPPORT_STATUS_YES",
                    restraint_about_z_type="SUPPORT_STATUS_NO",
                    restraint_warping_type="SUPPORT_STATUS_NO",
                ),
                NodalSupportSpec(
                    nodes="9 16 21 22",
                    support_type="SUPPORT_TYPE_FIXED_IN_Z_Y_AND_TORSION",
                    support_in_z=True,
                    support_in_y_type="SUPPORT_STATUS_YES",
                    restraint_about_x_type="SUPPORT_STATUS_YES",
                    restraint_about_z_type="SUPPORT_STATUS_NO",
                    restraint_warping_type="SUPPORT_STATUS_NO",
                ),
            ),
            factors=(SegmentFactorSpec(ku=1.0, kv=1.0, kt=1.0, klt=1.0),),
        ),
    )

    for spec in ef_specs:
        el = getattr(factory, "create")("ns0:steel_effective_lengths")
        clearAttributes(el)
        el.no = spec.no
        el.user_defined_name_enabled = True
        el.name = spec.name
        el.members = spec.members
        el.flexural_buckling_about_y = True
        el.flexural_buckling_about_z = True
        el.torsional_buckling = True
        el.lateral_torsional_buckling = True
        el.buckling_factor_value_type = "BUCKLING_FACTOR_VALUE_TYPE_THEORETICAL"
        el.principal_section_axes = True
        el.geometric_section_axes = False
        el.intermediate_nodes = spec.intermediate_nodes
        el.different_properties = spec.different_properties
        el.factors_definition_absolute = False
        el.import_from_stability_analysis_enabled = False
        el.standard_of_effective_lengths = AISI_STANDARD
        el.determination_of_elastic_critical_stress_aisi = AISI_FCRE
        el.modification_factor_cb_aisi = AISI_CB_BASIC

        el.nodal_supports = getattr(factory, "create")(
            "ns0:array_of_steel_effective_lengths_nodal_supports"
        )
        for idx, sup in enumerate(spec.supports, start=1):
            row = getattr(factory, "create")("ns0:steel_effective_lengths_nodal_supports_row")
            row.no = idx
            row.row = getattr(factory, "create")("ns0:steel_effective_lengths_nodal_supports")
            clearAttributes(row.row)
            row.row.support_type = sup.support_type
            row.row.support_in_z = sup.support_in_z
            row.row.eccentricity_type = "ECCENTRICITY_TYPE_NONE"
            row.row.support_in_y_type = sup.support_in_y_type
            row.row.restraint_about_x_type = sup.restraint_about_x_type
            row.row.restraint_about_z_type = sup.restraint_about_z_type
            row.row.restraint_warping_type = sup.restraint_warping_type
            row.row.nodes = sup.nodes
            el.nodal_supports.steel_effective_lengths_nodal_supports.append(row)

        el.factors = getattr(factory, "create")("ns0:array_of_steel_effective_lengths_factors")
        for idx, fac in enumerate(spec.factors, start=1):
            frow = getattr(factory, "create")("ns0:steel_effective_lengths_factors_row")
            frow.no = idx
            frow.row = getattr(factory, "create")("ns0:steel_effective_lengths_factors")
            clearAttributes(frow.row)
            frow.row.flexural_buckling_u = fac.ku
            frow.row.flexural_buckling_v = fac.kv
            frow.row.torsional_buckling = fac.kt
            frow.row.lateral_torsional_buckling = fac.klt
            el.factors.steel_effective_lengths_factors.append(frow)

        deleteEmptyAttributes(el)
        getattr(service, "set_steel_effective_lengths")(el)

    ds_specs: tuple[DesignSupportSpec, ...] = (
        DesignSupportSpec(
            no=1,
            name="Apoios Internos Vigas (Pilar e Mão-Francesa)",
            support_type="DESIGN_SUPPORT_TYPE_STEEL",
            members="5 12",
            nodes="3 6 8 11 15 18",
            end_support_z=False,
            width_z=0.06,
        ),
        DesignSupportSpec(
            no=2,
            name="Apoios Internos Pilares e Terça 24 (Mãos-Francesas)",
            support_type="DESIGN_SUPPORT_TYPE_STEEL",
            members="1 3 24",
            nodes="2 5 9 16 23 24",
            end_support_z=False,
            width_z=0.04,
        ),
        DesignSupportSpec(
            no=3,
            name="Apoios Extremidades Terças",
            support_type="DESIGN_SUPPORT_TYPE_GENERAL",
            members="23 24 26 27 28",
            nodes="3 6 7 10 12 13 14 17 19 20",
            end_support_z=True,
            width_z=0.04,
        ),
        DesignSupportSpec(
            no=4,
            name="Apoios Extremidades Pilares (Base e Topo)",
            support_type="DESIGN_SUPPORT_TYPE_STEEL",
            members="1 3 31 32",
            nodes="1 3 4 6 21 22",
            end_support_z=True,
            width_z=0.06,
            overhang_z=0.01,
        ),
    )

    for dspec in ds_specs:
        ds = getattr(factory, "create")("ns0:design_support")
        clearAttributes(ds)
        ds.no = dspec.no
        ds.type = dspec.support_type
        ds.user_defined_name_enabled = True
        ds.name = dspec.name
        ds.assigned_to_members = dspec.members
        ds.assigned_to_nodes = dspec.nodes
        ds.activate_in_z = True
        ds.consider_in_deflection_design_z = True
        ds.design_support_orientation_z = "DESIGN_SUPPORT_ORIENTATION_ZAXIS_BOTH"
        ds.support_depth_by_section_width_of_member_z_enabled = True
        ds.support_width_z = dspec.width_z
        if dspec.support_type == "DESIGN_SUPPORT_TYPE_STEEL":
            ds.end_support_z_enabled = dspec.end_support_z
            if dspec.end_support_z:
                ds.overhang_length_z = dspec.overhang_z
            ds.fastened_to_support_z_enabled = True
        ds.activate_in_y = True
        ds.consider_in_deflection_design_y = True
        ds.design_support_orientation_y = "DESIGN_SUPPORT_ORIENTATION_YAXIS_BOTH"
        ds.support_depth_by_section_width_of_member_y_enabled = True
        ds.support_width_y = dspec.width_z
        deleteEmptyAttributes(ds)
        getattr(service, "set_design_support")(ds)

    # Garantir que as novas barras (29, 30, 31, 32) estejam atribuídas às configurações ELU (1) e ELS (1)
    all_design_members = "1 3 5 12 19 21 23 24 26 27 28 29 30 31 32"
    try:
        uls_cfg = getattr(service, "get_steel_design_uls_configuration")(1)
        uls_cfg.assigned_to_members = all_design_members
        deleteEmptyAttributes(uls_cfg)
        getattr(service, "set_steel_design_uls_configuration")(uls_cfg)
    except Exception:
        pass
    try:
        sls_cfg = getattr(service, "get_steel_design_sls_configuration")(1)
        sls_cfg.assigned_to_members = all_design_members
        deleteEmptyAttributes(sls_cfg)
        getattr(service, "set_steel_design_sls_configuration")(sls_cfg)
    except Exception:
        pass


def print_planned_summary(wind: WindParameters) -> None:
    q = wind.q_n_m2
    print("=== RESUMO DAS 6 MELHORIAS ESTRUTURAIS PROGRAMADAS ===")
    print("  1. Inclinação da Cobertura: 5,0% (2,86°) subindo para X = 4,00 m (fixo em Z = -2,500 m no pilar):")
    for x_pt, label in (
        (0.000, "Terça 23 (Traseira)"),
        (0.530, "Mão-Francesa Traseira"),
        (1.330, "Topo dos Pilares / Terça 24"),
        (2.220, "Terça 26"),
        (2.500, "Mão-Francesa Frontal (Avançada)"),
        (3.110, "Terça 27"),
        (4.000, "Terça 28 (Ponta do Balanço)"),
    ):
        z_pt = z_roof(x_pt)
        print(f"     - X = {x_pt:5.3f} m -> Z = {z_pt:8.4f} m (altura = {abs(z_pt):.4f} m) [{label}]")

    print("\n  2. Posições das 5 Terças e Cargas Lineares Atualizadas (Soma b_trib = 4,000 m):")
    for p in PURLIN_SPECS:
        q_tile = ROOF_PRESSURE_N_M2 * p.b_trib_m
        q_suc = p.cp_suction * q * p.b_trib_m
        q_pre = p.cp_pressure * q * p.b_trib_m
        q_live = LIVE_LOAD_N_M2 * p.b_trib_m
        print(
            f"     - Terça {p.member_no} (X={p.x_coord:5.3f} m | b_trib={p.b_trib_m:5.3f} m): "
            + f"CC2={q_tile:+6.2f} N/m | CC3={q_suc:+7.2f} N/m | CC4={q_pre:+6.2f} N/m | CC5={q_live:+6.2f} N/m"
        )

    print("\n  3. Perfil das Terças (Seção 3): Ue 75x40x15x1.80 (Chapa 15, t = 1,80 mm, soldadas nas vigas)")
    print("  4. Mãos-Francesas Principais (19 e 21): apoio frontal em X = 2,500 m (balanço livre = 1,500 m)")
    print("  5. Mãos-Francesas Transversais (29 e 30): plano Y-Z em X = 1,330 m (Z = -2,050 m -> Terça 24)")
    print("  6. Base dos Pilares (31 e 32): enrijecida de Z = 0,000 m até Z = -0,300 m (cunha + bocal fechado)")


def audit_results(model: object) -> None:
    print("\n=== AUDITORIA PÓS-MELHORIAS: TAXAS DE UTILIZAÇÃO ELU (AISI S100 / SD1) ===")
    rows = ResultTables.SteelDesignDesignRatiosMembersByMember(include_base=True, model=model)
    max_by_member: dict[int, tuple[float, str, str]] = {}
    for r in rows or []:
        if not isinstance(r, dict):
            continue
        m_raw = r.get("member") or r.get("member_no") or r.get("description")
        ratio = r.get("design_ratio")
        check = str(r.get("design_check_type", ""))
        loading = str(r.get("loading", ""))
        if ratio is None or check.startswith("SP"):
            continue
        try:
            m_no = int(float(str(m_raw).strip()))
            r_val = float(ratio)
        except Exception:
            continue
        prev = max_by_member.get(m_no, (0.0, "", ""))[0]
        if r_val >= prev:
            max_by_member[m_no] = (r_val, loading, check)

    for m_no in sorted(max_by_member):
        r_val, loading, check = max_by_member[m_no]
        grupo = MEMBER_GROUPS.get(m_no, f"Barra {m_no}")
        print(
            f"  Barra {m_no:2d} ({grupo:27s}): {r_val * 100:6.1f}% | Comb={loading:4s} | Verif={check}"
        )

    print("\n=== FLECHAS E DESLOCAMENTOS NO ELS (ABNT NBR 8800 Anexo C) ===")
    # Balanço livre: X = 2,50 m (Nó 11/18) até X = 4,00 m (Nó 13/20) -> L_bal = 1500 mm
    # Limite ELS balanço livre = 2 * 1500 / 250 = 12,00 mm (e desde o pilar L = 2670 mm -> 21,36 mm)
    # Limite terças (L = 2200 mm): gravidade L/180 = 12,22 mm | vento sucção L/120 = 18,33 mm
    # Limite topo do pilar (H = 2500 mm): H/300 = 8,33 mm
    service = model.clientModel.service
    cos = service.get_all_object_numbers_by_type("E_OBJECT_TYPE_LOAD_COMBINATION")
    for c in getattr(cos, "item", []):
        co = service.get_load_combination(c.no)
        if co.design_situation in (5, 6, 7):
            ndefs = ResultTables.NodesDeformations(
                CaseObjectType.E_OBJECT_TYPE_LOAD_COMBINATION,
                c.no,
                include_base=True,
                model=model,
            )
            tip_uz = 0.0
            sup_uz = 0.0
            top_ux = 0.0
            top_uy = 0.0
            for nd in ndefs or []:
                if isinstance(nd, dict) and nd.get("node_no"):
                    nno = int(float(nd["node_no"]))
                    uz = abs(float(nd.get("displacement_z", 0.0) or 0.0)) * 1000.0
                    ux = abs(float(nd.get("displacement_x", 0.0) or 0.0)) * 1000.0
                    uy = abs(float(nd.get("displacement_y", 0.0) or 0.0)) * 1000.0
                    if nno in (13, 20) and uz > tip_uz:
                        tip_uz = uz
                    if nno in (11, 18) and uz > sup_uz:
                        sup_uz = uz
                    if nno in (3, 6):
                        top_ux = max(top_ux, ux)
                        top_uy = max(top_uy, uy)
            rel_uz = abs(tip_uz - sup_uz)

            mdefs = ResultTables.MembersLocalDeformations(
                CaseObjectType.E_OBJECT_TYPE_LOAD_COMBINATION,
                c.no,
                include_base=True,
                model=model,
            )
            max_purlin_uz = 0.0
            for md in mdefs or []:
                if not isinstance(md, dict):
                    continue
                try:
                    mno = int(float(str(md.get("member_no") or md.get("member") or 0)))
                except Exception:
                    continue
                if mno in (23, 24, 26, 27, 28):
                    u_tot = abs(float(md.get("displacement_absolute", 0.0) or 0.0)) * 1000.0
                    max_purlin_uz = max(max_purlin_uz, u_tot)

            print(
                f"  CO{c.no:2d} (DS{co.design_situation} | {co.name:34s}): "
                + f"Ponta Z={tip_uz:5.2f} mm (Elást. balanço={rel_uz:5.2f} mm) | "
                + f"Terça={max_purlin_uz:5.2f} mm | Topo Pilar X={top_ux:5.2f} mm, Y={top_uy:4.2f} mm"
            )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--aplicar",
        action="store_true",
        help="Grava as 6 melhorias no modelo RFEM 6 e recalcula tudo.",
    )
    parser.add_argument(
        "--sim",
        action="store_true",
        help="Confirma automaticamente a aplicação sem prompt interativo.",
    )
    parser.add_argument(
        "--s2",
        type=float,
        default=0.86,
        help="Fator S2 da ABNT NBR 6123 (padrão: 0.86 Cat III).",
    )
    args = parser.parse_args()

    wind = WindParameters(s2=args.s2)
    print_planned_summary(wind)

    model = Model(new_model=False, model_name="")
    service = model.clientModel.service
    factory = model.clientModel.factory
    verify_active_model(service)

    if not args.aplicar:
        audit_results(model)
        print("\nModo somente leitura. Execute com --aplicar para gravar e recalcular no RFEM 6.")
        return

    if not args.sim:
        resp = input("\nDigite APLICAR para gravar as 6 melhorias e recalcular o modelo: ").strip()
        if resp != "APLICAR":
            print("Operação cancelada.")
            return

    active_endpoint = connectionGlobals.client.service.get_active_model()
    if active_endpoint.rstrip("/") != model.clientModel.options.location.rstrip("/"):
        raise ConfigurationError("O modelo ativo mudou; nenhuma alteração foi realizada.")

    print("\nAplicando modificações no RFEM 6 (modo transacional)...")
    service.begin_modification("Aplicar 6 melhorias estruturais na garagem")
    try:
        sec3_name, sec4_name = configure_sections(service, factory)
        configure_geometry(service, factory)
        configure_loads(service, factory, wind)
        configure_effective_lengths_and_supports(service, factory)
    finally:
        service.finish_modification()

    print(f"  [OK] Seção 3 (Terças/Contraventamento): {sec3_name}")
    print(f"  [OK] Seção 4 (Base Enrijecida Pilares): {sec4_name}")
    print("Recalculando análise estática e dimensionamento AISI S100 (calculate_all)...")
    res = service.calculate_all(False)
    print(f"Resultado do cálculo: {res}")

    audit_results(model)


if __name__ == "__main__":
    main()

