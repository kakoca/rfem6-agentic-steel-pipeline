"""Configura e simula o Cenário A (Pilar em X_base=0,90 m inclinado para o fundo + Mão-Francesa frontal)
no modelo 'Garagem_2.2x4.0m-cópia' (RFEM 6).

Geometria do Cenário A:
1. Pilares (1 e 3 + bases enrijecidas 31 e 32):
   - Base no solo (Nós 1 e 4): X_base = 0,900 m, Z = 0,000 m.
   - Topo na viga (Nós 3 e 6): inclinado para o fundo até X_topo = 0,450 m (parametrizável via --x-topo),
     onde Z_topo = -2,4560 m (mantendo a cobertura com inclinação de 5% subindo até Z = -2,6335 m em X = 4,00 m).
   - Todos os nós intermediários do pilar (21/22 em Z=-0,30m, 2/5 em Z=-1,65m e 23/24 em Z=-2,006m)
     são posicionados exatamente sobre a reta inclinada do pilar:
     X_pilar(Z) = X_base + (Z / Z_topo) * (X_topo - X_base)
2. Mãos-Francesas Longitudinais (Barras 19 e 21):
   - Saem dos Pilares (Nós 2 e 5 em Z = -1,650 m, X = 0,5977 m) no sentido do balanço e apoiam as
     Vigas Principais (5 e 12) nos Nós 11 e 18 em X_mf = 2,300 m (parametrizável via --x-mf).
   - Como o próprio pilar inclinado para trás já sustenta a traseira da viga em X = 0,450 m,
     o braço traseiro redundante (antigos Nós 8 e 15) é removido.
3. Terças (23, 24, 26, 27, 28 - Ue 75x40x15):
   - Terça 23: X = 0,000 m
   - Terça 24: X = X_topo = 0,450 m (alinhada ao topo do pilar e contraventada pelas mãos-francesas
     transversais 29 e 30)
   - Terças 26, 27 e 28: espaçadas uniformemente de X_topo até X = 4,000 m.

Uso:
    uv run --no-project --with RFEM==2.0.1 python testar_cenario_a_pilar_inclinado.py --aplicar --sim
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

COPY_MODEL_ID: Final = "f3d5206b-67fb-44fc-aec9-1c18a1ffb7bb"
COPY_MODEL_NAME: Final = "Garagem_2.2x4.0m-cópia"
COPY_MODEL_PATH: Final = Path(os.environ.get("RFEM_COPY_MODEL_PATH", "models/canopy_2.2x4.0m_variant.rf6"))

AISI_STANDARD: Final = "STANDARD_OF_EFFECTIVE_LENGTHS_AISI_S100"
AISI_FCRE: Final = "AISI_DETERMINATION_OF_FCRE_ACC_TO_CHAPTERS_E2_F21"
AISI_CB_BASIC: Final = "AISI_MODIFICATION_FACTOR_CB_BASIC_VALUE"

ROOF_SLOPE: Final = 0.05  # 5% subindo para X = 4,00 m
Z_AT_X0: Final = -2.4335  # Mesma cota da cobertura inclinada de 5% (Z = -2,50 m em X = 1,33 m)
Y_SPAN: Final = 2.200
Y_BRACE_TRANS_OFFSET: Final = 0.180  # Cateto mínimo de 18 cm nas mãos-francesas transversais

ROOF_PRESSURE_KG_M2: Final = 8.5
GRAVITY_M_S2: Final = 9.80665
ROOF_PRESSURE_N_M2: Final = ROOF_PRESSURE_KG_M2 * GRAVITY_M_S2
LIVE_LOAD_N_M2: Final = 250.0

MEMBER_GROUPS: Final[dict[int, str]] = {
    1: "Pilar Inclinado Sup. (Y=0)",
    3: "Pilar Inclinado Sup. (Y=2,2)",
    31: "Base Enrij. Pilar (Y=0)",
    32: "Base Enrij. Pilar (Y=2,2)",
    5: "Viga Principal (Y=0)",
    12: "Viga Principal (Y=2,2)",
    19: "Mão-Francesa Frontal (Y=0)",
    21: "Mão-Francesa Frontal (Y=2,2)",
    29: "MF Transv. Pilar (Y=0)",
    30: "MF Transv. Pilar (Y=2,2)",
    33: "MF Transv. Frontal (Y=0)",
    34: "MF Transv. Frontal (Y=2,2)",
    24: "Terça 24 (Topo Pilar)",
    23: "Terça 23 (Interm. 1)",
    26: "Terça 26 (Interm. 2 / MF)",
    27: "Terça 27 (Interm. 3)",
    28: "Terça 28 (Ponta Balanço)",
}


def z_roof(x_coord: float) -> float:
    return round(Z_AT_X0 - ROOF_SLOPE * x_coord, 6)


def x_along_column(z_coord: float, x_base: float, x_top: float, z_top: float) -> float:
    """Interpola linearmente a coordenada X sobre o eixo do pilar inclinado na cota Z."""
    return round(x_base + (z_coord / z_top) * (x_top - x_base), 6)


@dataclass(frozen=True, slots=True)
class WindParameters:
    v0_m_s: float = 30.0
    s1: float = 1.00
    s2: float = 0.86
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


def build_purlin_specs(x_top: float, x_mf: float) -> tuple[PurlinTributarySpec, ...]:
    # Terça 24 no topo do pilar (x_top = 0,25 m), vencendo o beiral traseiro de 0,00 a 0,25 m;
    # Terça 26 posicionada 15 cm antes da chegada da mão-francesa (x26 = x_mf - 0,15 = 2,20 m),
    # onde a distância vertical entre a terça e as barras 19/21 é ~18,3 cm;
    # Terça 23 reposicionada no meio entre x24 e x26 (x23 = 1,225 m);
    # Terça 27 no meio entre x26 e a ponta x28 = 4,00 m (x27 = 3,10 m).
    x24 = round(x_top, 6)
    x26 = round(x_mf - 0.150, 6)
    x23 = round((x24 + x26) / 2.0, 6)
    x28 = 4.000
    x27 = round((x26 + x28) / 2.0, 6)

    # Larguras tributárias cobrindo 100% dos 4,00 m de cobertura (incluindo o beiral traseiro 0..x24):
    b24 = round(x24 + (x23 - x24) / 2.0, 6)
    b23 = round((x23 - x24) / 2.0 + (x26 - x23) / 2.0, 6)
    b26 = round((x26 - x23) / 2.0 + (x27 - x26) / 2.0, 6)
    b27 = round((x27 - x26) / 2.0 + (x28 - x27) / 2.0, 6)
    b28 = round((x28 - x27) / 2.0, 6)

    return (
        PurlinTributarySpec(24, x24, b24, cp_suction=-0.8, cp_pressure=+0.4),
        PurlinTributarySpec(23, x23, b23, cp_suction=-0.8, cp_pressure=+0.4),
        PurlinTributarySpec(26, x26, b26, cp_suction=-1.0, cp_pressure=+0.6),
        PurlinTributarySpec(27, x27, b27, cp_suction=-1.2, cp_pressure=+0.8),
        PurlinTributarySpec(28, x28, b28, cp_suction=-1.2, cp_pressure=+0.8),
    )


def get_numbers(service: object, object_type: str) -> list[int]:
    res = getattr(service, "get_all_object_numbers_by_type")(object_type)
    return [item.no for item in res.item] if res and hasattr(res, "item") else []


def verify_copy_model(service: object) -> None:
    info = getattr(service, "get_model_main_parameters")()
    if str(info.model_id).strip("{}").lower() != COPY_MODEL_ID:
        raise RuntimeError(
            f"Modelo aberto ({info.model_name} / {info.model_id}) não é a cópia esperada ({COPY_MODEL_NAME})."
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
        raise RuntimeError(
            f"Falha ao atualizar Nó {no}: esperado ({x}, {y}, {z}), obtido ({actual.coordinate_1}, {actual.coordinate_2}, {actual.coordinate_3})."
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


def set_transverse_brace_member(
    service: object,
    factory: object,
    member_no: int,
    line_no: int,
    comment: str,
) -> None:
    mb = getattr(factory, "create")("ns0:member")
    clearAttributes(mb)
    mb.no = member_no
    mb.type = "TYPE_BEAM"
    mb.line = line_no
    mb.cross_section_distribution_type = "SECTION_DISTRIBUTION_TYPE_UNIFORM"
    mb.cross_section_start = 3
    mb.cross_section_end = 3
    mb.rotation_specification_type = "COORDINATE_SYSTEM_ROTATION_VIA_ANGLE"
    mb.rotation_angle = math.radians(90.0)
    mb.member_hinge_start = 0
    mb.member_hinge_end = 0
    mb.member_eccentricity_start = 0
    mb.member_eccentricity_end = 0
    mb.comment = comment
    deleteEmptyAttributes(mb)
    getattr(service, "set_member")(mb)


def apply_scenario_a(
    model: object,
    x_base: float,
    x_top: float,
    x_mf: float,
    x_rear_mf: float,
    z_mf_col: float,
    wind: WindParameters,
) -> None:
    service = model.clientModel.service
    factory = model.clientModel.factory

    z_top = z_roof(x_top)
    z_base_stiff = round(z_mf_col / 2.0, 6)  # Nó intermediário na metade da base enrijecida
    z_trans_col = round(z_top + Y_BRACE_TRANS_OFFSET, 6)  # 18 cm abaixo do topo do pilar

    x_stiff = x_along_column(z_base_stiff, x_base, x_top, z_top)
    x_mf_col = x_along_column(z_mf_col, x_base, x_top, z_top)
    x_trans_col = x_along_column(z_trans_col, x_base, x_top, z_top)

    purlins = build_purlin_specs(x_top, x_mf)
    x23 = purlins[1].x_coord
    x26 = purlins[2].x_coord
    x27 = purlins[3].x_coord

    # 1. Atualizar nós dos Pilares Inclinados (1 e 3):
    # Pilar 1 (Y = 0,0 m)
    set_node_coords(service, factory, 1, x_base, 0.000, 0.000, "Base Pilar 1")
    set_node_coords(service, factory, 21, x_stiff, 0.000, z_base_stiff, "Meio Base Enrij. Pilar 1")
    set_node_coords(service, factory, 2, x_mf_col, 0.000, z_mf_col, "Topo Base Enrij. / Saída MF 19 no Pilar 1")
    set_node_coords(service, factory, 23, x_trans_col, 0.000, z_trans_col, "Saída MF Transv. 29 no Pilar 1")
    set_node_coords(service, factory, 3, x_top, 0.000, z_top, "Topo Pilar 1 Inclinado / Terça 24")

    # Pilar 3 (Y = 2,2 m)
    set_node_coords(service, factory, 4, x_base, Y_SPAN, 0.000, "Base Pilar 3")
    set_node_coords(service, factory, 22, x_stiff, Y_SPAN, z_base_stiff, "Meio Base Enrij. Pilar 3")
    set_node_coords(service, factory, 5, x_mf_col, Y_SPAN, z_mf_col, "Topo Base Enrij. / Saída MF 21 no Pilar 3")
    set_node_coords(service, factory, 24, x_trans_col, Y_SPAN, z_trans_col, "Saída MF Transv. 30 no Pilar 3")
    set_node_coords(service, factory, 6, x_top, Y_SPAN, z_top, "Topo Pilar 3 Inclinado / Terça 24")

    set_polyline(service, factory, 31, "1 21 2", "Base Enrijecida Pilar 1 (até saída da MF)")
    set_polyline(service, factory, 32, "4 22 5", "Base Enrijecida Pilar 3 (até saída da MF)")
    set_polyline(service, factory, 1, "2 23 3", "Pilar 1 Trecho Superior (acima da MF)")
    set_polyline(service, factory, 3, "5 24 6", "Pilar 3 Trecho Superior (acima da MF)")

    # 2. Nós das Mãos-Francesas Transversais Mínimas (18 cm x 18 cm) na Terça 24 (X = x_top, Z = z_top):
    set_node_coords(service, factory, 9, x_top, Y_BRACE_TRANS_OFFSET, z_top, "Chegada MF Transv. 29 na Terça 24")
    set_node_coords(service, factory, 16, x_top, Y_SPAN - Y_BRACE_TRANS_OFFSET, z_top, "Chegada MF Transv. 30 na Terça 24")

    # 3. Nós ao longo das Vigas Principais 5 (Y = 0) e 12 (Y = 2,2):
    # Nós 25 e 26 mantêm a ponta traseira das vigas em X = 0,000 m (beiral de 25 cm),
    # enquanto os Nós 7 e 14 (Terça 23) vão para x23 = 1,225 m:
    beam_nodes_list = [
        (25, 26, 0.000, "Ponta Traseira Beiral Viga"),
        (7, 14, x23, "Terça 23 (Interm. 1)"),
        (10, 17, x26, "Terça 26 (Interm. 2)"),
        (11, 18, x_mf, "Chegada Mão-Francesa Frontal"),
        (12, 19, x27, "Terça 27 (Interm. 3)"),
        (13, 20, 4.000, "Terça 28 (Ponta do Balanço)"),
    ]
    for ny0, ny22, xv, desc in beam_nodes_list:
        zv = z_roof(xv)
        set_node_coords(service, factory, ny0, xv, 0.000, zv, f"{desc} (Y=0)")
        set_node_coords(service, factory, ny22, xv, Y_SPAN, zv, f"{desc} (Y=2,2)")

    set_polyline(service, factory, 5, "25 3 7 10 11 12 13", "Viga Principal Y=0 (Cenário A)")
    set_polyline(service, factory, 12, "26 6 14 17 18 19 20", "Viga Principal Y=2,2 (Cenário A)")

    # 4. Novas Mãos-Francesas Transversais Mínimas (Barras 33 e 34, ~18,3 cm x 18,0 cm)
    # entre a Terça 26 (Nós 27 e 28 em X = x26) e as Mãos-Francesas Frontais 19 e 21 (Nós 29 e 30 em X = x26):
    z26 = z_roof(x26)
    z_mf_end = z_roof(x_mf)
    t_brace_26 = (x26 - x_mf_col) / (x_mf - x_mf_col)
    z_mf_at_26 = round(z_mf_col + t_brace_26 * (z_mf_end - z_mf_col), 6)

    set_node_coords(service, factory, 27, x26, Y_BRACE_TRANS_OFFSET, z26, "Chegada MF Transv. 33 na Terça 26")
    set_node_coords(service, factory, 28, x26, Y_SPAN - Y_BRACE_TRANS_OFFSET, z26, "Chegada MF Transv. 34 na Terça 26")
    set_node_coords(service, factory, 29, x26, 0.000, z_mf_at_26, "Saída MF Transv. 33 na MF Frontal 19")
    set_node_coords(service, factory, 30, x26, Y_SPAN, z_mf_at_26, "Saída MF Transv. 34 na MF Frontal 21")

    set_polyline(service, factory, 24, "3 9 16 6", "Terça 24 Contraventada (X=0,25 m)")
    set_polyline(service, factory, 26, "10 27 28 17", "Terça 26 Contraventada (X=2,20 m)")
    set_polyline(service, factory, 19, "2 29 11", "Mão-Francesa Frontal Y=0 (Contraventada em X=2,20 m)")
    set_polyline(service, factory, 21, "5 30 18", "Mão-Francesa Frontal Y=2,2 (Contraventada em X=2,20 m)")

    set_polyline(service, factory, 29, "23 9", "Mão-Francesa Transv. Pilar 29 (18x18 cm)")
    set_polyline(service, factory, 30, "24 16", "Mão-Francesa Transv. Pilar 30 (18x18 cm)")
    set_polyline(service, factory, 33, "29 27", "Mão-Francesa Transv. Frontal 33 (MF 19 -> Terça 26)")
    set_polyline(service, factory, 34, "30 28", "Mão-Francesa Transv. Frontal 34 (MF 21 -> Terça 26)")
    set_transverse_brace_member(
        service, factory, 29, 29, "Mão-Francesa Transv. Pilar 29 (18x18 cm)"
    )
    set_transverse_brace_member(
        service, factory, 30, 30, "Mão-Francesa Transv. Pilar 30 (18x18 cm)"
    )
    set_transverse_brace_member(
        service, factory, 33, 33, "Mão-Francesa Transv. Frontal 33 (18x18 cm)"
    )
    set_transverse_brace_member(
        service, factory, 34, 34, "Mão-Francesa Transv. Frontal 34 (18x18 cm)"
    )

    existing_nodes = set(get_numbers(service, "E_OBJECT_TYPE_NODE"))
    for old_node in (8, 15):
        if old_node in existing_nodes:
            try:
                service.delete_object("E_OBJECT_TYPE_NODE", old_node)
            except Exception:
                pass

    for m_brace in (19, 21):
        mb = getattr(service, "get_member")(m_brace)
        mb.rotation_specification_type = "COORDINATE_SYSTEM_ROTATION_VIA_ANGLE"
        mb.rotation_angle = 0.0
        deleteEmptyAttributes(mb)
        getattr(service, "set_member")(mb)

    # 5. Atualizar cargas nas 5 terças conforme as novas larguras tributárias:
    q = wind.q_n_m2
    q_drag = round(0.10 * q * 1.10, 2)

    clear_lc_loads(service, 2)
    for idx, p in enumerate(purlins, start=1):
        set_member_load(service, factory, 2, idx, str(p.member_no), ROOF_PRESSURE_N_M2 * p.b_trib_m)

    clear_lc_loads(service, 3)
    for idx, p in enumerate(purlins, start=1):
        set_member_load(service, factory, 3, idx, str(p.member_no), p.cp_suction * q * p.b_trib_m)
    set_member_load(
        service,
        factory,
        3,
        6,
        "5 12",
        -q_drag,
        direction="LOAD_DIRECTION_GLOBAL_X_OR_USER_DEFINED_U_TRUE",
    )

    clear_lc_loads(service, 4)
    for idx, p in enumerate(purlins, start=1):
        set_member_load(service, factory, 4, idx, str(p.member_no), p.cp_pressure * q * p.b_trib_m)
    set_member_load(
        service,
        factory,
        4,
        6,
        "5 12",
        +q_drag,
        direction="LOAD_DIRECTION_GLOBAL_X_OR_USER_DEFINED_U_TRUE",
    )

    clear_lc_loads(service, 5)
    for idx, p in enumerate(purlins, start=1):
        set_member_load(service, factory, 5, idx, str(p.member_no), LIVE_LOAD_N_M2 * p.b_trib_m)

    # 6. Atualizar Comprimentos Efetivos CE 1..6:
    ce1_spec = EffectiveLengthSpec(
        no=1,
        name="Pilares Superiores Acima da MF (AISI S100)",
        members="1 3",
        intermediate_nodes=True,
        different_properties=True,
        supports=(
            NodalSupportSpec(
                nodes="2 5",
                support_type="SUPPORT_TYPE_FIXED_ALL",
                support_in_z=True,
                support_in_y_type="SUPPORT_STATUS_YES",
                restraint_about_x_type="SUPPORT_STATUS_YES",
                restraint_about_z_type="SUPPORT_STATUS_YES",
                restraint_warping_type="SUPPORT_STATUS_YES",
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
            SegmentFactorSpec(0.85, 0.85, 0.85, 0.85),
            SegmentFactorSpec(1.0, 1.0, 1.0, 1.0),
        ),
    )

    ce2_spec = EffectiveLengthSpec(
        no=2,
        name="Mãos-Francesas Frontais Contraventadas (AISI S100)",
        members="19 21",
        intermediate_nodes=True,
        different_properties=True,
        supports=(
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
                nodes="29 30",
                support_type="SUPPORT_TYPE_FIXED_IN_Y",
                support_in_z=False,
                support_in_y_type="SUPPORT_STATUS_YES",
                restraint_about_x_type="SUPPORT_STATUS_YES",
                restraint_about_z_type="SUPPORT_STATUS_NO",
                restraint_warping_type="SUPPORT_STATUS_NO",
            ),
            NodalSupportSpec(
                nodes="11 18",
                support_type="SUPPORT_TYPE_FIXED_IN_Z_Y_AND_TORSION",
                support_in_z=True,
                support_in_y_type="SUPPORT_STATUS_YES",
                restraint_about_x_type="SUPPORT_STATUS_YES",
                restraint_about_z_type="SUPPORT_STATUS_NO",
                restraint_warping_type="SUPPORT_STATUS_NO",
            ),
        ),
        factors=(
            SegmentFactorSpec(1.0, 1.0, 1.0, 1.0),
            SegmentFactorSpec(1.0, 1.0, 1.0, 1.0),
        ),
    )

    supports_beam_order = (
        ("25 26", "SUPPORT_TYPE_FIXED_IN_Y", False, "SUPPORT_STATUS_YES"),
        ("3 6", "SUPPORT_TYPE_FIXED_IN_Z_Y_AND_TORSION", True, "SUPPORT_STATUS_YES"),
        ("7 14", "SUPPORT_TYPE_FIXED_IN_Y", False, "SUPPORT_STATUS_YES"),
        ("10 17", "SUPPORT_TYPE_FIXED_IN_Y", False, "SUPPORT_STATUS_YES"),
        ("11 18", "SUPPORT_TYPE_FIXED_IN_Z_AND_TORSION", True, "SUPPORT_STATUS_NO"),
        ("12 19", "SUPPORT_TYPE_FIXED_IN_Y", False, "SUPPORT_STATUS_YES"),
        ("13 20", "SUPPORT_TYPE_FIXED_IN_Y", False, "SUPPORT_STATUS_YES"),
    )
    factors_beam = (
        SegmentFactorSpec(2.0, 1.0, 1.0, 1.0),
        SegmentFactorSpec(1.0, 1.0, 1.0, 1.0),
        SegmentFactorSpec(1.0, 1.0, 1.0, 1.0),
        SegmentFactorSpec(1.0, 1.0, 1.0, 1.0),
        SegmentFactorSpec(2.0, 1.0, 1.0, 1.0),
        SegmentFactorSpec(2.0, 1.0, 1.0, 1.0),
    )

    ce4_spec = EffectiveLengthSpec(
        no=4,
        name="Terças Simples 23, 27, 28 (AISI S100)",
        members="23 27 28",
        intermediate_nodes=False,
        different_properties=True,
        supports=(
            NodalSupportSpec(
                nodes="7 12 13",
                support_type="SUPPORT_TYPE_FIXED_IN_Z_Y_AND_TORSION",
                support_in_z=True,
                support_in_y_type="SUPPORT_STATUS_YES",
                restraint_about_x_type="SUPPORT_STATUS_YES",
                restraint_about_z_type="SUPPORT_STATUS_NO",
                restraint_warping_type="SUPPORT_STATUS_NO",
            ),
            NodalSupportSpec(
                nodes="14 19 20",
                support_type="SUPPORT_TYPE_FIXED_IN_Z_Y_AND_TORSION",
                support_in_z=True,
                support_in_y_type="SUPPORT_STATUS_YES",
                restraint_about_x_type="SUPPORT_STATUS_YES",
                restraint_about_z_type="SUPPORT_STATUS_NO",
                restraint_warping_type="SUPPORT_STATUS_NO",
            ),
        ),
        factors=(SegmentFactorSpec(1.0, 1.0, 1.0, 1.0),),
    )

    ce5_spec = EffectiveLengthSpec(
        no=5,
        name="Terças 24 e 26 Contraventadas (AISI S100)",
        members="24 26",
        intermediate_nodes=True,
        different_properties=True,
        supports=(
            NodalSupportSpec(
                nodes="3 10",
                support_type="SUPPORT_TYPE_FIXED_IN_Z_Y_AND_TORSION",
                support_in_z=True,
                support_in_y_type="SUPPORT_STATUS_YES",
                restraint_about_x_type="SUPPORT_STATUS_YES",
                restraint_about_z_type="SUPPORT_STATUS_NO",
                restraint_warping_type="SUPPORT_STATUS_NO",
            ),
            NodalSupportSpec(
                nodes="9 27",
                support_type="SUPPORT_TYPE_FIXED_IN_Z_AND_TORSION",
                support_in_z=True,
                support_in_y_type="SUPPORT_STATUS_NO",
                restraint_about_x_type="SUPPORT_STATUS_YES",
                restraint_about_z_type="SUPPORT_STATUS_NO",
                restraint_warping_type="SUPPORT_STATUS_NO",
            ),
            NodalSupportSpec(
                nodes="16 28",
                support_type="SUPPORT_TYPE_FIXED_IN_Z_AND_TORSION",
                support_in_z=True,
                support_in_y_type="SUPPORT_STATUS_NO",
                restraint_about_x_type="SUPPORT_STATUS_YES",
                restraint_about_z_type="SUPPORT_STATUS_NO",
                restraint_warping_type="SUPPORT_STATUS_NO",
            ),
            NodalSupportSpec(
                nodes="6 17",
                support_type="SUPPORT_TYPE_FIXED_IN_Z_Y_AND_TORSION",
                support_in_z=True,
                support_in_y_type="SUPPORT_STATUS_YES",
                restraint_about_x_type="SUPPORT_STATUS_YES",
                restraint_about_z_type="SUPPORT_STATUS_NO",
                restraint_warping_type="SUPPORT_STATUS_NO",
            ),
        ),
        factors=(
            SegmentFactorSpec(1.0, 1.0, 1.0, 1.0),
            SegmentFactorSpec(1.0, 1.0, 1.0, 1.0),
            SegmentFactorSpec(1.0, 1.0, 1.0, 1.0),
        ),
    )

    ce6_spec = EffectiveLengthSpec(
        no=6,
        name="Mãos-Francesas Transv. e Base Pilares (AISI S100)",
        members="29 30 31 32 33 34",
        intermediate_nodes=False,
        different_properties=True,
        supports=(
            NodalSupportSpec(
                nodes="1 4 23 24 29 30",
                support_type="SUPPORT_TYPE_FIXED_IN_Z_Y_AND_TORSION",
                support_in_z=True,
                support_in_y_type="SUPPORT_STATUS_YES",
                restraint_about_x_type="SUPPORT_STATUS_YES",
                restraint_about_z_type="SUPPORT_STATUS_NO",
                restraint_warping_type="SUPPORT_STATUS_NO",
            ),
            NodalSupportSpec(
                nodes="2 5 9 16 27 28",
                support_type="SUPPORT_TYPE_FIXED_IN_Z_Y_AND_TORSION",
                support_in_z=True,
                support_in_y_type="SUPPORT_STATUS_YES",
                restraint_about_x_type="SUPPORT_STATUS_YES",
                restraint_about_z_type="SUPPORT_STATUS_NO",
                restraint_warping_type="SUPPORT_STATUS_NO",
            ),
        ),
        factors=(SegmentFactorSpec(1.0, 1.0, 1.0, 1.0),),
    )

    ef_updates = (
        ce1_spec,
        ce2_spec,
        EffectiveLengthSpec(
            no=3,
            name="Vigas Principais (AISI S100)",
            members="5 12",
            intermediate_nodes=True,
            different_properties=True,
            supports=tuple(
                NodalSupportSpec(
                    nodes=ns,
                    support_type=st,
                    support_in_z=sz,
                    support_in_y_type=sy,
                    restraint_about_x_type="SUPPORT_STATUS_YES",
                    restraint_about_z_type="SUPPORT_STATUS_NO",
                    restraint_warping_type="SUPPORT_STATUS_NO",
                )
                for ns, st, sz, sy in supports_beam_order
            ),
            factors=factors_beam,
        ),
        ce4_spec,
        ce5_spec,
        ce6_spec,
    )

    for spec in ef_updates:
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

    # Atualizar Apoios de Dimensionamento 1, 2, 3 e 4:
    ds1 = getattr(service, "get_design_support")(1)
    ds1.assigned_to_members = "5 12"
    ds1.assigned_to_nodes = "3 6 11 18"
    deleteEmptyAttributes(ds1)
    getattr(service, "set_design_support")(ds1)

    ds2 = getattr(service, "get_design_support")(2)
    ds2.assigned_to_members = "24 26"
    ds2.assigned_to_nodes = "9 16 27 28"
    deleteEmptyAttributes(ds2)
    getattr(service, "set_design_support")(ds2)

    ds4 = getattr(service, "get_design_support")(4)
    ds4.assigned_to_members = "1 3 31 32"
    ds4.assigned_to_nodes = "1 3 4 6"
    deleteEmptyAttributes(ds4)
    getattr(service, "set_design_support")(ds4)

    all_design_members = "1 3 5 12 19 21 23 24 26 27 28 29 30 31 32 33 34"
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


def audit_scenario_a(model: object) -> None:
    print("\n=== RESULTADOS CENÁRIO A: TAXAS DE UTILIZAÇÃO ELU (AISI S100 / SD1) ===")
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
        status = "OK" if r_val <= 1.0 else "REPROVADO"
        print(
            f"  Barra {m_no:2d} ({grupo:28s}): {r_val * 100:6.1f}% [{status:9s}] | Comb={loading:4s} | Verif={check}"
        )

    print("\n=== FLECHAS E DESLOCAMENTOS NO ELS (CENÁRIO A) ===")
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
            for nd in ndefs or []:
                if isinstance(nd, dict) and nd.get("node_no"):
                    nno = int(float(nd["node_no"]))
                    uz = abs(float(nd.get("displacement_z", 0.0) or 0.0)) * 1000.0
                    ux = abs(float(nd.get("displacement_x", 0.0) or 0.0)) * 1000.0
                    if nno in (13, 20) and uz > tip_uz:
                        tip_uz = uz
                    if nno in (11, 18) and uz > sup_uz:
                        sup_uz = uz
                    if nno in (3, 6) and ux > top_ux:
                        top_ux = ux
            rel_uz = abs(tip_uz - sup_uz)
            print(
                f"  CO{c.no:2d} (DS{co.design_situation} | {co.name:34s}): "
                + f"Ponta Z={tip_uz:5.2f} mm (Elást. balanço={rel_uz:5.2f} mm) | Topo Pilar X={top_ux:5.2f} mm"
            )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--aplicar", action="store_true", help="Aplica o Cenário A na cópia.")
    parser.add_argument("--sim", action="store_true", help="Confirma sem prompt.")
    parser.add_argument("--x-base", type=float, default=1.000, help="X da base do pilar (m).")
    parser.add_argument("--x-topo", type=float, default=0.250, help="X do topo do pilar (m).")
    parser.add_argument("--x-mf", type=float, default=2.360, help="X da mão-francesa frontal na viga (m).")
    parser.add_argument("--x-tras", type=float, default=0.000, help="X da mão-francesa traseira na viga (m).")
    parser.add_argument("--z-mf", type=float, default=-0.440, help="Z da mão-francesa no pilar (m).")
    args = parser.parse_args()

    wind = WindParameters()
    model = Model(new_model=False, model_name="")
    service = model.clientModel.service
    verify_copy_model(service)

    z_top = z_roof(args.x_topo)
    x_mf_col = x_along_column(args.z_mf, args.x_base, args.x_topo, z_top)
    angle_deg = math.degrees(math.atan2(args.x_base - args.x_topo, abs(z_top)))
    print(
        f"=== CENÁRIO A COM MÃO-FRANCESA EM 'V' ({COPY_MODEL_NAME}) ===\n"
        + f"  - Pilar Inclinado: Base X={args.x_base:.3f} m (Z=0) -> Topo X={args.x_topo:.3f} m (Z={z_top:.4f} m) | Inclinação={angle_deg:.1f}° p/ fundo\n"
        + f"  - Mão-Francesa em V: Traseira X={args.x_tras:.3f} m <- Pilar (X={x_mf_col:.3f} m, Z={args.z_mf:.3f} m) -> Frontal X={args.x_mf:.3f} m\n"
        + f"  - Balanço livre frontal da viga: {4.0 - args.x_mf:.2f} m"
    )

    if not args.aplicar:
        return

    if not args.sim:
        if input("\nDigite APLICAR para simular o Cenário A na cópia: ").strip() != "APLICAR":
            return

    active_endpoint = connectionGlobals.client.service.get_active_model()
    if active_endpoint.rstrip("/") != model.clientModel.options.location.rstrip("/"):
        raise RuntimeError("O modelo ativo mudou; abortando.")

    service.begin_modification("Configurar Cenário A - Pilar Inclinado com MF em V")
    try:
        apply_scenario_a(
            model, args.x_base, args.x_topo, args.x_mf, args.x_tras, args.z_mf, wind
        )
    finally:
        service.finish_modification()

    print("Recalculando Cenário A no RFEM 6 (calculate_all)...")
    res = service.calculate_all(False)
    print(f"Resultado do cálculo: {res}")
    audit_scenario_a(model)


if __name__ == "__main__":
    main()
