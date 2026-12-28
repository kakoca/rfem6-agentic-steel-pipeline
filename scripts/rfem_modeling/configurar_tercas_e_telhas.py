"""Posiciona 5 terças igualmente espaçadas (a cada 1,00 m) sobre as vigas e aplica 8,5 kg/m² no CC2.

Remove a Terça 25 (que ficava sobre o topo do pilar em X = 1,33 m), mantendo:
- Terça 23 em X = 0,00 m (extremidade, b_trib = 0,50 m)
- Terça 24 em X = 1,00 m (intermediária, b_trib = 1,00 m)
- Terça 26 em X = 2,00 m (intermediária, b_trib = 1,00 m)
- Terça 27 em X = 3,00 m (intermediária, b_trib = 1,00 m)
- Terça 28 em X = 4,00 m (extremidade, b_trib = 0,50 m)

Uso:
    uv run --no-project --with RFEM==2.0.1 python configurar_tercas_e_telhas.py
    uv run --no-project --with RFEM==2.0.1 python configurar_tercas_e_telhas.py --aplicar
"""

from __future__ import annotations

import argparse
import math
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from RFEM.initModel import Model, clearAttributes, connectionGlobals, deleteEmptyAttributes

MODEL_ID: Final = "18439c2d-b83a-4747-beee-8aa45fa0737c"
MODEL_NAME: Final = "Garagem_2.2x4.0m"
MODEL_PATH: Final = Path(os.environ.get("RFEM_MODEL_PATH", "models/canopy_2.2x4.0m.rf6"))

ROOF_LOAD_CASE: Final = 2
ROOF_PRESSURE_KG_M2: Final = 8.5
GRAVITY_M_S2: Final = 9.80665  # 1 kgf = 9.80665 N -> 8.5 kgf/m² = 83.3565 N/m²
ROOF_PRESSURE_N_M2: Final = ROOF_PRESSURE_KG_M2 * GRAVITY_M_S2

REMOVED_PURLIN_MEMBER: Final = 25
REMOVED_PURLIN_LINE: Final = 25

ECCENTRICITY_START_NO: Final = 1  # Início da terça apoiado sobre a Viga 5 (Y = 0.0 m)
ECCENTRICITY_END_NO: Final = 2    # Fim da terça apoiado sobre a Viga 12 (Y = 2.2 m)


@dataclass(frozen=True, slots=True)
class PurlinGeometrySpec:
    member_no: int
    line_no: int
    node_start: int
    node_end: int
    x_coord: float


# 5 terças igualmente espaçadas entre X = 0,00 m e X = 4,00 m (passo de 1,00 m):
PURLIN_GEOMETRY_SPECS: Final[tuple[PurlinGeometrySpec, ...]] = (
    PurlinGeometrySpec(member_no=23, line_no=23, node_start=7, node_end=14, x_coord=0.00),
    PurlinGeometrySpec(member_no=24, line_no=24, node_start=9, node_end=16, x_coord=1.00),
    PurlinGeometrySpec(member_no=26, line_no=26, node_start=10, node_end=17, x_coord=2.00),
    PurlinGeometrySpec(member_no=27, line_no=27, node_start=12, node_end=19, x_coord=3.00),
    PurlinGeometrySpec(member_no=28, line_no=28, node_start=13, node_end=20, x_coord=4.00),
)

PURLIN_MEMBERS: Final[tuple[int, ...]] = tuple(p.member_no for p in PURLIN_GEOMETRY_SPECS)


@dataclass(frozen=True, slots=True)
class PurlinLoadSpec:
    load_no: int
    members: str
    tributary_width_m: float
    description: str

    @property
    def magnitude_n_m(self) -> float:
        return round(ROOF_PRESSURE_N_M2 * self.tributary_width_m, 4)


# Com 5 terças espaçadas de 1,00 m:
# - Extremidades (23 e 28): b_trib = 0,50 m -> q = 83,3565 * 0,50 = 41,68 N/m
# - Intermediárias (24, 26 e 27): b_trib = 1,00 m -> q = 83,3565 * 1,00 = 83,36 N/m
PURLIN_LOAD_SPECS: Final[tuple[PurlinLoadSpec, ...]] = (
    PurlinLoadSpec(
        load_no=1,
        members="23 28",
        tributary_width_m=0.50,
        description="Terças de extremidade 23 e 28 (b_trib = 0,50 m)",
    ),
    PurlinLoadSpec(
        load_no=2,
        members="24 26 27",
        tributary_width_m=1.00,
        description="Terças intermediárias 24, 26 e 27 (b_trib = 1,00 m)",
    ),
)


class ConfigurationError(RuntimeError):
    """Erro de validação do modelo RFEM."""


def get_numbers(service: object, object_type: str) -> list[int]:
    res = getattr(service, "get_all_object_numbers_by_type")(object_type)
    return [item.no for item in res.item] if res and hasattr(res, "item") else []


def get_load_numbers(service: object, load_case: int) -> list[int]:
    res = getattr(service, "get_all_object_numbers_by_type")("E_OBJECT_TYPE_MEMBER_LOAD")
    if not res or not hasattr(res, "item"):
        return []
    for item in res.item:
        if item.no == load_case and getattr(item, "children", None):
            return [int(x) for x in str(item.children).split()]
    return []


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


def show_status(service: object) -> None:
    print(f"Modelo ativo: {MODEL_NAME} ({MODEL_ID})")
    existing_members = set(get_numbers(service, "E_OBJECT_TYPE_MEMBER"))
    if REMOVED_PURLIN_MEMBER in existing_members:
        print(f"  [!] Terça {REMOVED_PURLIN_MEMBER} ainda existe no modelo (será removida).")
    else:
        print(f"  [OK] Terça {REMOVED_PURLIN_MEMBER} já foi removida (5 terças ativas).")

    print("\n--- Posição e Excentricidade das 5 Terças (Barras 23, 24, 26, 27, 28) ---")
    for spec in PURLIN_GEOMETRY_SPECS:
        if spec.member_no in existing_members:
            mb = getattr(service, "get_member")(spec.member_no)
            n_start = getattr(service, "get_node")(spec.node_start)
            n_end = getattr(service, "get_node")(spec.node_end)
            print(
                f"  Terça {spec.member_no}: X_início={n_start.coordinate_1:.2f} m, "
                + f"X_fim={n_end.coordinate_1:.2f} m (alvo X={spec.x_coord:.2f} m) | "
                + f"ecc_início={getattr(mb, 'member_eccentricity_start', 0)}, "
                + f"ecc_fim={getattr(mb, 'member_eccentricity_end', 0)}"
            )

    load_nums = get_load_numbers(service, ROOF_LOAD_CASE)
    print(
        f"\n--- Cargas nas Terças no CC{ROOF_LOAD_CASE}: {load_nums} "
        + f"(Referência: {ROOF_PRESSURE_KG_M2} kg/m² = {ROOF_PRESSURE_N_M2:.2f} N/m²) ---"
    )
    for l_no in load_nums:
        ml = getattr(service, "get_member_load")(l_no, ROOF_LOAD_CASE)
        print(f"  Carga {l_no}: barras='{ml.members}', magnitude={ml.magnitude:.2f} N/m")


def create_purlin_eccentricity(
    service: object, factory: object, no: int, name: str, ref_beam: int, ref_node: int
) -> None:
    ecc = factory.create("ns0:member_eccentricity")
    clearAttributes(ecc)
    ecc.no = no
    ecc.user_defined_name_enabled = True
    ecc.name = name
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


def apply_changes(model: object) -> None:
    service = model.clientModel.service
    factory = model.clientModel.factory

    # 1. Remover cargas excedentes no CC2 (ex.: cargas 3 e 4 antigas) antes de remover a terça 25
    existing_loads = get_load_numbers(service, ROOF_LOAD_CASE)
    target_load_nos = {spec.load_no for spec in PURLIN_LOAD_SPECS}
    for l_no in existing_loads:
        if l_no not in target_load_nos:
            service.delete_object("E_OBJECT_TYPE_MEMBER_LOAD", l_no, ROOF_LOAD_CASE)
            print(f"Carga antiga {l_no} removida do CC{ROOF_LOAD_CASE}.")

    # 2. Atualizar ou criar as 2 cargas das 5 terças igualmente espaçadas
    for spec in PURLIN_LOAD_SPECS:
        ml = factory.create("ns0:member_load")
        clearAttributes(ml)
        ml.no = spec.load_no
        ml.load_case = ROOF_LOAD_CASE
        ml.members = spec.members
        ml.load_type = "LOAD_TYPE_FORCE"
        ml.load_distribution = "LOAD_DISTRIBUTION_UNIFORM"
        ml.load_direction = "LOAD_DIRECTION_GLOBAL_Z_OR_USER_DEFINED_W_TRUE"
        ml.magnitude = spec.magnitude_n_m
        deleteEmptyAttributes(ml)
        service.set_member_load(ROOF_LOAD_CASE, ml)
        actual = service.get_member_load(spec.load_no, ROOF_LOAD_CASE)
        if not math.isclose(actual.magnitude, spec.magnitude_n_m, rel_tol=1e-3):
            raise ConfigurationError(
                f"O RFEM não confirmou a magnitude da carga {spec.load_no} no CC2."
            )
        print(
            f"Carga {spec.load_no} ({spec.description}) configurada: {actual.magnitude:.2f} N/m."
        )

    # 3. Remover a Terça 25 (e a Linha 25), mantendo os nós 3 e 6 (que pertencem aos pilares e vigas)
    existing_members = set(get_numbers(service, "E_OBJECT_TYPE_MEMBER"))
    if REMOVED_PURLIN_MEMBER in existing_members:
        service.delete_object("E_OBJECT_TYPE_MEMBER", REMOVED_PURLIN_MEMBER)
        print(f"Terça {REMOVED_PURLIN_MEMBER} removida.")
    existing_lines = set(get_numbers(service, "E_OBJECT_TYPE_LINE"))
    if REMOVED_PURLIN_LINE in existing_lines:
        service.delete_object("E_OBJECT_TYPE_LINE", REMOVED_PURLIN_LINE)
        print(f"Linha {REMOVED_PURLIN_LINE} removida.")

    # 4. Garantir as coordenadas X = 0,00 | 1,00 | 2,00 | 3,00 | 4,00 m das 5 terças
    for spec in PURLIN_GEOMETRY_SPECS:
        for node_no in (spec.node_start, spec.node_end):
            node = service.get_node(node_no)
            if not math.isclose(node.coordinate_1, spec.x_coord, abs_tol=1e-6):
                node.coordinate_1 = spec.x_coord
                service.set_node(node)

    # 5. Garantir as excentricidades 1 e 2 (terças apoiadas sobre as vigas 5 e 12)
    create_purlin_eccentricity(
        service,
        factory,
        no=ECCENTRICITY_START_NO,
        name="Terça apoiada sobre Viga 5",
        ref_beam=5,
        ref_node=7,
    )
    create_purlin_eccentricity(
        service,
        factory,
        no=ECCENTRICITY_END_NO,
        name="Terça apoiada sobre Viga 12",
        ref_beam=12,
        ref_node=14,
    )
    for spec in PURLIN_GEOMETRY_SPECS:
        mb = service.get_member(spec.member_no)
        mb.member_eccentricity_start = ECCENTRICITY_START_NO
        mb.member_eccentricity_end = ECCENTRICITY_END_NO
        service.set_member(mb)
    print(f"5 terças {list(PURLIN_MEMBERS)} espaçadas a cada 1,00 m e posicionadas sobre as vigas.")

    # 6. Sincronizar Comprimento Efetivo 4 e Apoio de Dimensionamento 3 (se existirem) sem a barra 25
    el_nums = set(get_numbers(service, "E_OBJECT_TYPE_STEEL_EFFECTIVE_LENGTHS"))
    if 4 in el_nums:
        el4 = service.get_steel_effective_lengths(4)
        el4.members = "23 24 26 27 28"
        if el4.nodal_supports and el4.nodal_supports.steel_effective_lengths_nodal_supports:
            el4.nodal_supports.steel_effective_lengths_nodal_supports[0].row.nodes = "7 9 10 12 13"
            el4.nodal_supports.steel_effective_lengths_nodal_supports[1].row.nodes = "14 16 17 19 20"
        service.set_steel_effective_lengths(el4)
        print("Comprimento Efetivo 4 (Terças) atualizado para barras [23 24 26 27 28].")

    ds_nums = set(get_numbers(service, "E_OBJECT_TYPE_DESIGN_SUPPORT"))
    if 3 in ds_nums:
        ds3 = service.get_design_support(3)
        ds3.assigned_to_members = "23 24 26 27 28"
        ds3.assigned_to_nodes = "7 9 10 12 13 14 16 17 19 20"
        service.set_design_support(ds3)
        print("Apoio de Dimensionamento 3 (Terças) atualizado para barras [23 24 26 27 28].")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--aplicar", action="store_true", help="Aplicar alterações nas 5 terças e cargas."
    )
    args = parser.parse_args()

    model = Model(new_model=False, model_name="")
    service = model.clientModel.service
    verify_active_model(service)
    show_status(service)

    if not args.aplicar:
        print("\nModo somente leitura. Use --aplicar para gravar as alterações no RFEM.")
        return

    if input("\nDigite APLICAR para deixar 5 terças espaçadas de 1,00 m e ajustar as cargas: ").strip() != "APLICAR":
        print("Operação cancelada.")
        return

    active_endpoint = connectionGlobals.client.service.get_active_model()
    if active_endpoint.rstrip("/") != model.clientModel.options.location.rstrip("/"):
        raise ConfigurationError("O modelo ativo mudou; nenhuma alteração foi realizada.")

    apply_changes(model)
    print("\n--- Estado Atualizado ---")
    show_status(service)


if __name__ == "__main__":
    main()
