"""Configura os casos normativos completos (ABNT NBR 6123 V0=30 m/s e ABNT NBR 8800/6120) e audita ELU/ELS.

O que este script faz:
1. Calcula a pressão dinâmica de vento pela ABNT NBR 6123 para V0 = 30 m/s (h = 2,50 m):
   - S1 = 1,00 (terreno plano)
   - S2 = 0,86 (Categoria III, Classe A, z <= 5 m; parametrizável via --s2)
   - S3 = 1,00 (edificação normal/garagem; parametrizável via --s3)
   - Vk = V0 * S1 * S2 * S3 = 25,80 m/s -> q = 0,613 * Vk² = 408,04 N/m²
   - Cobertura isolada a uma água (NBR 6123 Tabela 18, inclinação 0° a 5°):
     * CC3 (Vento Sucção Crítica -Z + Arrasto): Cp = -1,2 na metade de barlavento (balanço X=2..4m),
       Cp = -1,0 na transição central (X=2m) e Cp = -0,8 a sotavento (X=0..2m), mais arrasto horizontal (-X).
     * CC4 (Vento Sobrepressão Crítica +Z + Arrasto): Cp = +0,8 na metade de barlavento (balanço),
       Cp = +0,6 na transição central e Cp = +0,4 a sotavento, mais arrasto horizontal (+X).
2. Configura no CC5 a Sobrecarga Normativa de Cobertura Inacessível (ABNT NBR 8800 Anexo B.5.1 / NBR 6120):
   - Q = 0,25 kN/m² = 250,0 N/m² (125,0 N/m nas terças extremas 23 e 28; 250,0 N/m nas internas 24, 26 e 27).
3. Configura a Ação 3 (Vento: CC3 e CC4 atuando alternativamente) e a Ação 4 (Sobrecarga variável: CC5),
   remove situações ELU duplicadas, regenera todas as combinações da ABNT NBR 8681:2003 e recalcula o modelo.
4. Exibe o relatório completo de taxas de utilização no ELU (AISI S100), flechas no ELS (balanço de 1,87 m e
   deslocamento horizontal do pilar) e a análise comparativa da coluna treliçada em 'V'.

Uso:
    uv run --no-project --with RFEM==2.0.1 python configurar_vento_e_analisar_trelica_v.py
    uv run --no-project --with RFEM==2.0.1 python configurar_vento_e_analisar_trelica_v.py --aplicar
"""

from __future__ import annotations

import argparse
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

MEMBER_GROUPS: Final[dict[int, str]] = {
    1: "Pilar",
    3: "Pilar",
    5: "Viga Principal",
    12: "Viga Principal",
    19: "Mão-Francesa",
    21: "Mão-Francesa",
    23: "Terça (Extremidade)",
    24: "Terça (Intermediária)",
    26: "Terça (Intermediária)",
    27: "Terça (Intermediária)",
    28: "Terça (Extremidade)",
}


@dataclass(frozen=True, slots=True)
class WindParameters:
    v0_m_s: float = 30.0
    s1: float = 1.00
    s2: float = 0.86  # NBR 6123 Cat III, Classe A, z <= 5m (0.86) | Cat IV = 0.74
    s3: float = 1.00

    @property
    def vk_m_s(self) -> float:
        return self.v0_m_s * self.s1 * self.s2 * self.s3

    @property
    def q_n_m2(self) -> float:
        return 0.613 * (self.vk_m_s**2)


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


def clear_lc_loads(service: object, lc_no: int) -> None:
    try:
        loads = getattr(service, "get_all_object_numbers_by_type_and_parent_no")(
            "E_OBJECT_TYPE_MEMBER_LOAD", lc_no
        )
        for item in getattr(loads, "item", []):
            getattr(service, "delete_object")("E_OBJECT_TYPE_MEMBER_LOAD", item.no, lc_no)
    except Exception:
        pass


def show_wind_status(wind: WindParameters) -> None:
    q = wind.q_n_m2
    print(f"=== PARÂMETROS NORMATIVOS DE VENTO (ABNT NBR 6123 - V0 = {wind.v0_m_s:.1f} m/s) ===")
    print(
        f"  S1 = {wind.s1:.2f} | S2 = {wind.s2:.2f} | S3 = {wind.s3:.2f} "
        + f"-> Vk = {wind.vk_m_s:.2f} m/s | q = {q:.2f} N/m² ({q/9.80665:.1f} kgf/m²)"
    )
    print("  - CC3 (Vento Sucção Crítica -Z, Tabela 18 com obstrução):")
    print(
        f"    * Barlavento/Balanço (Cp=-1,2): Terça 28 = {-1.2*q*0.5:+.2f} N/m | Terça 27 = {-1.2*q*1.0:+.2f} N/m"
    )
    print(
        f"    * Transição (Cp=-1,0) e Sotavento (Cp=-0,8): Terça 26 = {-1.0*q*1.0:+.2f} N/m | "
        + f"Terça 24 = {-0.8*q*1.0:+.2f} N/m | Terça 23 = {-0.8*q*0.5:+.2f} N/m"
    )
    print("  - CC4 (Vento Sobrepressão Crítica +Z, Tabela 18):")
    print(
        f"    * Barlavento/Balanço (Cp=+0,8): Terça 28 = {+0.8*q*0.5:+.2f} N/m | Terça 27 = {+0.8*q*1.0:+.2f} N/m"
    )
    print(
        f"    * Transição (Cp=+0,6) e Sotavento (Cp=+0,4): Terça 26 = {+0.6*q*1.0:+.2f} N/m | "
        + f"Terça 24 = {+0.4*q*1.0:+.2f} N/m | Terça 23 = {+0.4*q*0.5:+.2f} N/m"
    )
    print("  - CC5 (Sobrecarga de Cobertura Inacessível - ABNT NBR 8800 Anexo B.5.1 / NBR 6120):")
    print("    * Q = 250,0 N/m²: Terças 23 e 28 = +125,00 N/m | Terças 24, 26 e 27 = +250,00 N/m")


def apply_wind_and_recalculate(model: object, wind: WindParameters) -> None:
    service = model.clientModel.service
    factory = model.clientModel.factory
    q = wind.q_n_m2
    q_drag = round(0.10 * q * 1.10, 2)

    # 1. Atualizar CC3 (Vento Sucção -Z + Arrasto)
    lc3 = service.get_load_case(3)
    lc3.name = "Vento Sucção Crítica (-Z) [NBR 6123 V0=30m/s]"
    lc3.action_category = "ACTION_CATEGORY_WIND_QW"
    deleteEmptyAttributes(lc3)
    service.set_load_case(lc3)
    clear_lc_loads(service, 3)
    set_member_load(service, factory, 3, 1, "28", -1.2 * q * 0.50, comment="Terça 28 (b=0.5m, Cp=-1.2)")
    set_member_load(service, factory, 3, 2, "27", -1.2 * q * 1.00, comment="Terça 27 (b=1.0m, Cp=-1.2)")
    set_member_load(service, factory, 3, 3, "26", -1.0 * q * 1.00, comment="Terça 26 (b=1.0m, Cp=-1.0)")
    set_member_load(service, factory, 3, 4, "24", -0.8 * q * 1.00, comment="Terça 24 (b=1.0m, Cp=-0.8)")
    set_member_load(service, factory, 3, 5, "23", -0.8 * q * 0.50, comment="Terça 23 (b=0.5m, Cp=-0.8)")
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

    # 2. Criar/Atualizar CC4 (Vento Sobrepressão +Z + Arrasto)
    lc4 = factory.create("ns0:load_case")
    clearAttributes(lc4)
    lc4.no = 4
    lc4.name = "Vento Sobrepressão (+Z) [NBR 6123 V0=30m/s]"
    lc4.analysis_type = "ANALYSIS_TYPE_STATIC"
    lc4.static_analysis_settings = 1
    lc4.to_solve = True
    lc4.self_weight_active = False
    lc4.action_category = "ACTION_CATEGORY_WIND_QW"
    deleteEmptyAttributes(lc4)
    service.set_load_case(lc4)
    clear_lc_loads(service, 4)
    set_member_load(service, factory, 4, 1, "28", +0.8 * q * 0.50, comment="Terça 28 (b=0.5m, Cp=+0.8)")
    set_member_load(service, factory, 4, 2, "27", +0.8 * q * 1.00, comment="Terça 27 (b=1.0m, Cp=+0.8)")
    set_member_load(service, factory, 4, 3, "26", +0.6 * q * 1.00, comment="Terça 26 (b=1.0m, Cp=+0.6)")
    set_member_load(service, factory, 4, 4, "24", +0.4 * q * 1.00, comment="Terça 24 (b=1.0m, Cp=+0.4)")
    set_member_load(service, factory, 4, 5, "23", +0.4 * q * 0.50, comment="Terça 23 (b=0.5m, Cp=+0.4)")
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

    # 3. Criar/Atualizar CC5 (Sobrecarga de Cobertura Inacessível 0,25 kN/m²)
    lc5 = factory.create("ns0:load_case")
    clearAttributes(lc5)
    lc5.no = 5
    lc5.name = "Sobrecarga de Cobertura (0,25 kN/m² - NBR 8800)"
    lc5.analysis_type = "ANALYSIS_TYPE_STATIC"
    lc5.static_analysis_settings = 1
    lc5.to_solve = True
    lc5.self_weight_active = False
    lc5.action_category = "ACTION_CATEGORY_GENERAL_VARIABLE_ACTIONS_Q_GE"
    deleteEmptyAttributes(lc5)
    service.set_load_case(lc5)
    clear_lc_loads(service, 5)
    set_member_load(service, factory, 5, 1, "23 28", 125.00, comment="Terças extremas (b=0.5m, Q=250 N/m²)")
    set_member_load(service, factory, 5, 2, "24 26 27", 250.00, comment="Terças internas (b=1.0m, Q=250 N/m²)")

    # 4. Ajustar Ações 1, 2, 3 e 4
    act1 = service.get_action(1)
    act1.items.action_items = [
        item for item in act1.items.action_items if item.row.load_case_item == 1
    ]
    deleteEmptyAttributes(act1)
    service.set_action(act1)

    act3 = factory.create("ns0:action")
    clearAttributes(act3)
    act3.no = 3
    act3.is_active = True
    act3.action_category = "ACTION_CATEGORY_WIND_QW"
    act3.action_type = "ACTING_ALTERNATIVELY"
    act3.items = factory.create("ns0:array_of_action_items")
    for idx, lc_id in enumerate([3, 4], start=1):
        r = factory.create("ns0:action_items_row")
        r.no = idx
        r.row = factory.create("ns0:action_items")
        r.row.load_case_item = lc_id
        act3.items.action_items.append(r)
    deleteEmptyAttributes(act3)
    service.set_action(act3)

    act4 = factory.create("ns0:action")
    clearAttributes(act4)
    act4.no = 4
    act4.is_active = True
    act4.action_category = "ACTION_CATEGORY_GENERAL_VARIABLE_ACTIONS_Q_GE"
    act4.action_type = "ACTING_SIMULTANEOUSLY"
    act4.items = factory.create("ns0:array_of_action_items")
    r4 = factory.create("ns0:action_items_row")
    r4.no = 1
    r4.row = factory.create("ns0:action_items")
    r4.row.load_case_item = 5
    act4.items.action_items.append(r4)
    deleteEmptyAttributes(act4)
    service.set_action(act4)

    for act_no in (1, 2, 3, 4):
        a_obj = service.get_action(act_no)
        if not a_obj.is_active:
            a_obj.is_active = True
            deleteEmptyAttributes(a_obj)
            service.set_action(a_obj)

    cw = service.get_combination_wizard(1)
    if not cw.favorable_permanent_actions:
        cw.favorable_permanent_actions = True
        service.set_combination_wizard(cw)

    service.generate_load_cases_and_combinations()
    service.calculate_all(False)


def print_results_summary(model: object) -> dict[int, dict[str, float]]:
    service = model.clientModel.service
    print("\n=== 1. TAXAS DE UTILIZAÇÃO NO ELU (AISI S100 / ABNT NBR 8681) ===")
    res = service.get_results_for_steel_design_design_ratios_members_by_member()
    max_by_mem: dict[int, tuple[float, str, float, str, str]] = {}
    for r in res[0]:
        if r.row and r.row.design_situation.value == "SD1":
            mno = int(r.description)
            try:
                ratio = float(r.row.design_ratio.value)
            except ValueError:
                continue
            chk = r.row.design_check_type.value
            desc = r.row.design_check_description.value
            load = r.row.loading.value
            loc = float(r.row.location.value)
            if ratio > max_by_mem.get(mno, (-1.0,))[0]:
                max_by_mem[mno] = (ratio, load, loc, chk, desc)

    for mno in sorted(max_by_mem):
        ratio, load, loc, chk, desc = max_by_mem[mno]
        grupo = MEMBER_GROUPS.get(mno, "Barra")
        print(
            f"  Barra {mno:2d} ({grupo:21s}): {ratio*100:6.2f}% | {load} (x={loc:.2f}m) | {chk} - {desc}"
        )

    print("\n=== 2. VERIFICAÇÃO DE DEFORMAÇÕES NO ELS (BALANÇO E DESLOCAMENTO HORIZONTAL) ===")
    cos = service.get_all_object_numbers_by_type("E_OBJECT_TYPE_LOAD_COMBINATION")
    for c in getattr(cos, "item", []):
        co = service.get_load_combination(c.no)
        if co.design_situation in (5, 6, 7):
            ndefs = ResultTables.NodesDeformations(
                CaseObjectType.E_OBJECT_TYPE_LOAD_COMBINATION, c.no, include_base=True, model=model
            )
            tip_uz = 0.0
            sup_uz = 0.0
            top_ux = 0.0
            for nd in ndefs:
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
    return {}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--aplicar", action="store_true", help="Aplica os casos normativos e recalcula."
    )
    parser.add_argument("--v0", type=float, default=30.0, help="Velocidade básica V0 (m/s).")
    parser.add_argument("--s2", type=float, default=0.86, help="Fator S2 da NBR 6123.")
    args = parser.parse_args()

    wind = WindParameters(v0_m_s=args.v0, s2=args.s2)
    model = Model(new_model=False, model_name="")
    service = model.clientModel.service

    show_wind_status(wind)

    if args.aplicar:
        active_endpoint = connectionGlobals.client.service.get_active_model()
        if active_endpoint.rstrip("/") != model.clientModel.options.location.rstrip("/"):
            raise RuntimeError("O modelo ativo mudou; nenhuma alteração foi realizada.")
        apply_wind_and_recalculate(model, wind)

    print_results_summary(model)


if __name__ == "__main__":
    main()
