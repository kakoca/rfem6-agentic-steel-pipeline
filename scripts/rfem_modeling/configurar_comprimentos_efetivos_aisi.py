"""Configura comprimentos efetivos (AISI S100) e apoios de dimensionamento da garagem.

Uso:
    uv run --no-project --with RFEM==2.0.1 python configurar_comprimentos_efetivos_aisi.py
    uv run --no-project --with RFEM==2.0.1 python configurar_comprimentos_efetivos_aisi.py --aplicar

Sem --aplicar, apenas consulta o modelo. A aplicação exige confirmação no terminal.
"""

from __future__ import annotations

import argparse
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from RFEM.initModel import Model, clearAttributes, connectionGlobals, deleteEmptyAttributes

MODEL_ID: Final = "18439c2d-b83a-4747-beee-8aa45fa0737c"
MODEL_NAME: Final = "Garagem_2.2x4.0m"
MODEL_PATH: Final = Path(os.environ.get("RFEM_MODEL_PATH", "models/canopy_2.2x4.0m.rf6"))
AISI_STANDARD: Final = "STANDARD_OF_EFFECTIVE_LENGTHS_AISI_S100"
AISI_FCRE: Final = "AISI_DETERMINATION_OF_FCRE_ACC_TO_CHAPTERS_E2_F21"
AISI_CB_BASIC: Final = "AISI_MODIFICATION_FACTOR_CB_BASIC_VALUE"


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



EFFECTIVE_LENGTH_SPECS: Final[tuple[EffectiveLengthSpec, ...]] = (
    EffectiveLengthSpec(
        no=1,
        name="Pilares (AISI S100)",
        members="1 3",
        intermediate_nodes=True,
        different_properties=True,
        supports=(
            NodalSupportSpec(
                nodes="1 4",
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
                nodes="3 6",
                support_type="SUPPORT_TYPE_FIXED_IN_Z_AND_TORSION",
                support_in_z=True,
                support_in_y_type="SUPPORT_STATUS_NO",
                restraint_about_x_type="SUPPORT_STATUS_YES",
                restraint_about_z_type="SUPPORT_STATUS_NO",
                restraint_warping_type="SUPPORT_STATUS_NO",
            ),
        ),
        factors=(
            SegmentFactorSpec(ku=2.0, kv=1.0, kt=1.0, klt=1.0),
            SegmentFactorSpec(ku=2.0, kv=2.0, kt=1.0, klt=1.0),
        ),
    ),
    EffectiveLengthSpec(
        no=2,
        name="Mãos-Francesas (AISI S100)",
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
                nodes="9 16",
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
            SegmentFactorSpec(ku=1.0, kv=1.0, kt=1.0, klt=1.0),
            SegmentFactorSpec(ku=2.0, kv=1.0, kt=1.0, klt=1.0),
            SegmentFactorSpec(ku=2.0, kv=1.0, kt=1.0, klt=1.0),
        ),
    ),
    EffectiveLengthSpec(
        no=4,
        name="Terças (AISI S100)",
        members="23 24 26 27 28",
        intermediate_nodes=False,
        different_properties=True,
        supports=(
            NodalSupportSpec(
                nodes="7 9 10 12 13",
                support_type="SUPPORT_TYPE_FIXED_IN_Z_Y_AND_TORSION",
                support_in_z=True,
                support_in_y_type="SUPPORT_STATUS_YES",
                restraint_about_x_type="SUPPORT_STATUS_YES",
                restraint_about_z_type="SUPPORT_STATUS_NO",
                restraint_warping_type="SUPPORT_STATUS_NO",
            ),
            NodalSupportSpec(
                nodes="14 16 17 19 20",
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

DESIGN_SUPPORT_SPECS: Final[tuple[DesignSupportSpec, ...]] = (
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
        name="Apoios Internos Pilares (Mão-Francesa)",
        support_type="DESIGN_SUPPORT_TYPE_STEEL",
        members="1 3",
        nodes="2 5",
        end_support_z=False,
        width_z=0.04,
    ),
    DesignSupportSpec(
        no=3,
        name="Apoios Extremidades Terças",
        support_type="DESIGN_SUPPORT_TYPE_GENERAL",
        members="23 24 26 27 28",
        nodes="7 9 10 12 13 14 16 17 19 20",
        end_support_z=True,
        width_z=0.04,
    ),
    DesignSupportSpec(
        no=4,
        name="Apoios Extremidades Pilares (Base e Topo)",
        support_type="DESIGN_SUPPORT_TYPE_STEEL",
        members="1 3",
        nodes="1 3 4 6",
        end_support_z=True,
        width_z=0.06,
        overhang_z=0.01,
    ),
)


class ConfigurationError(RuntimeError):
    """Erro de validação do modelo RFEM."""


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


def show_status(service: object) -> None:
    print(f"Modelo ativo: {MODEL_NAME} ({MODEL_ID})")
    el_nums = get_numbers(service, "E_OBJECT_TYPE_STEEL_EFFECTIVE_LENGTHS")
    print(f"\n--- Comprimentos Efetivos Existentes: {el_nums} ---")
    for n in el_nums:
        el = getattr(service, "get_steel_effective_lengths")(n)
        std = getattr(el, "standard_of_effective_lengths", "N/A")
        inter = getattr(el, "intermediate_nodes", False)
        print(
            f"  CE {n} ({el.name}): barras='{el.members}', norma={std}, "
            + f"nós_intermédios={inter}"
        )

    ds_nums = get_numbers(service, "E_OBJECT_TYPE_DESIGN_SUPPORT")
    print(f"\n--- Apoios de Dimensionamento Existentes: {ds_nums} ---")
    for n in ds_nums:
        ds = getattr(service, "get_design_support")(n)
        print(
            f"  AD {n} ({ds.name}): barras='{ds.assigned_to_members}', "
            + f"nós='{ds.assigned_to_nodes}'"
        )


def apply_changes(model: object) -> None:
    service = model.clientModel.service
    factory = model.clientModel.factory

    for spec in EFFECTIVE_LENGTH_SPECS:
        el = factory.create("ns0:steel_effective_lengths")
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

        el.nodal_supports = factory.create(
            "ns0:array_of_steel_effective_lengths_nodal_supports"
        )
        for idx, sup in enumerate(spec.supports, start=1):
            row = factory.create("ns0:steel_effective_lengths_nodal_supports_row")
            row.no = idx
            row.row = factory.create("ns0:steel_effective_lengths_nodal_supports")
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

        el.factors = factory.create("ns0:array_of_steel_effective_lengths_factors")
        for idx, fac in enumerate(spec.factors, start=1):
            frow = factory.create("ns0:steel_effective_lengths_factors_row")
            frow.no = idx
            frow.row = factory.create("ns0:steel_effective_lengths_factors")
            clearAttributes(frow.row)
            frow.row.flexural_buckling_u = fac.ku
            frow.row.flexural_buckling_v = fac.kv
            frow.row.torsional_buckling = fac.kt
            frow.row.lateral_torsional_buckling = fac.klt
            el.factors.steel_effective_lengths_factors.append(frow)

        deleteEmptyAttributes(el)
        service.set_steel_effective_lengths(el)
        actual = service.get_steel_effective_lengths(spec.no)
        if actual.standard_of_effective_lengths != AISI_STANDARD:
            raise ConfigurationError(
                f"Falha ao confirmar AISI S100 no Comprimento Efetivo {spec.no}."
            )
        print(f"Comprimento Efetivo {spec.no} configurado: {spec.name} -> Barras [{spec.members}]")

    for dspec in DESIGN_SUPPORT_SPECS:
        ds = factory.create("ns0:design_support")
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
        service.set_design_support(ds)
        print(f"Apoio de Dimensionamento {dspec.no} configurado: {dspec.name}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--aplicar", action="store_true", help="Aplicar alterações no RFEM."
    )
    args = parser.parse_args()

    model = Model(new_model=False, model_name="")
    service = model.clientModel.service
    verify_active_model(service)
    show_status(service)

    if not args.aplicar:
        print("\nModo somente leitura. Use --aplicar para gravar as configurações no RFEM.")
        return

    if input("\nDigite APLICAR para configurar comprimentos efetivos e apoios: ").strip() != "APLICAR":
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

