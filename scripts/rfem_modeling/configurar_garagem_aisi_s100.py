"""Prepara a garagem para dimensionamento AISI S100 usando a API I do RFEM.

Uso:
    uv run --no-project --with RFEM==2.0.1 python configurar_garagem_aisi_s100.py
    uv run --no-project --with RFEM==2.0.1 python configurar_garagem_aisi_s100.py --aplicar

Sem --aplicar, apenas consulta o modelo. A aplicação exige confirmação no terminal.
O script não calcula, salva ou fecha o modelo e não altera o material.
"""

from __future__ import annotations

import argparse
import math
import os
import re
import tempfile
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final, Protocol, runtime_checkable

from suds import WebFault

MODEL_ID: Final = "18439c2d-b83a-4747-beee-8aa45fa0737c"
MODEL_NAME: Final = "Garagem_2.2x4.0m"
MODEL_PATH: Final = Path(os.environ.get("RFEM_MODEL_PATH", "models/canopy_2.2x4.0m.rf6"))
STEEL_STANDARD: Final = "AISC 360 | 2022"
COMBINATION_STANDARD: Final = 6270  # NBR 8681 | 2003-03, conforme a API I
YIELD_STRENGTH_PA: Final = 210_000_000.0
ULTIMATE_STRENGTH_PA: Final = 380_000_000.0
ACTION_ROOF: Final = "ACTION_CATEGORY_INDUSTRIALIZED_CONSTRUCTION_ELEMENTS_G_IN"
ACTION_WIND: Final = "ACTION_CATEGORY_WIND_QW"
ACTION_SELF_WEIGHT: Final = "ACTION_CATEGORY_SELF_WEIGHT_OF_METAL_STRUCTURES_G_ME"
SLS_TYPES: Final = (
    "DESIGN_SITUATION_TYPE_SLS_RARE",
    "DESIGN_SITUATION_TYPE_SLS_FREQUENT",
    "DESIGN_SITUATION_TYPE_SLS_QUASI_PERMANENT",
)


class ObjectNumber(Protocol):
    no: int


class ObjectNumberResult(Protocol):
    item: Iterable[ObjectNumber]


class ModelMainParameters(Protocol):
    model_id: str
    model_name: str
    model_path: str


class CrossSection(Protocol):
    manufacturing_type: str
    material: int


class SteelProperties(Protocol):
    yield_strength_for_thickness: float
    ultimate_strength_for_thickness: float


class MaterialTemperatureRow(Protocol):
    row: SteelProperties


class MaterialTemperature(Protocol):
    material_temperature: Sequence[MaterialTemperatureRow]


class Material(Protocol):
    material_type: str
    temperature: MaterialTemperature


class LoadCase(Protocol):
    name: str
    action_category: str
    self_weight_active: bool
    self_weight_factor_x: float
    self_weight_factor_y: float
    self_weight_factor_z: float


class LoadCasesAndCombinations(Protocol):
    combination_wizard_and_classification_active: bool
    combination_wizard_active: bool
    current_standard_for_combination_wizard: int


class ActionCategory(Protocol):
    constant: str


class ActionCategories(Protocol):
    action_category: Iterable[ActionCategory]


@runtime_checkable
class ActionItemData(Protocol):
    load_case_item: int


@runtime_checkable
class ActionItemRow(Protocol):
    no: int
    row: ActionItemData


@runtime_checkable
class ActionItems(Protocol):
    action_items: list[ActionItemRow]


@runtime_checkable
class ActionObject(Protocol):
    no: int
    is_active: bool
    action_category: str
    action_type: str
    user_defined_name_enabled: bool | None
    comment: str | None
    has_inclusive_action: bool | None
    imposed_load_category: str | None
    items: ActionItems


class SituationCaseRow(Protocol):
    row: int


class SituationCaseObjects(Protocol):
    design_situation_case_objects: Iterable[SituationCaseRow]


class LoadCombinationRowData(Protocol):
    load_case: int


class LoadCombinationRow(Protocol):
    row: LoadCombinationRowData


class LoadCombinationItems(Protocol):
    load_combination_items: Iterable[LoadCombinationRow]


class LoadCombination(Protocol):
    design_situation: int
    items: LoadCombinationItems | None


@runtime_checkable
class DesignSituation(Protocol):
    no: int
    design_situation_type: str
    active: bool
    combination_wizard: int
    case_objects: SituationCaseObjects | None


class DesignAddons(Protocol):
    steel_design_active: bool


class AddonStatuses(Protocol):
    design_addons: DesignAddons


@runtime_checkable
class SteelDesignConfiguration(Protocol):
    no: int
    assigned_to_all_members: bool


class SOAPFactory(Protocol):
    def create(self, object_type: str) -> object: ...


class RFEMService(Protocol):
    def get_all_object_numbers_by_type(
        self, object_type: str
    ) -> ObjectNumberResult | None: ...

    def get_model_main_parameters(self) -> ModelMainParameters: ...

    def get_cross_section(self, number: int) -> CrossSection: ...

    def get_material(self, number: int) -> Material: ...

    def get_load_case(self, number: int) -> LoadCase: ...

    def get_load_cases_and_combinations(self) -> LoadCasesAndCombinations: ...

    def get_action_categories_for_load_case(self) -> ActionCategories: ...

    def get_action(self, number: int) -> ActionObject: ...

    def set_action(self, action: ActionObject) -> object: ...

    def get_design_situation(self, number: int) -> DesignSituation: ...

    def get_load_combination(self, number: int) -> LoadCombination: ...

    def get_addon_statuses(self) -> AddonStatuses: ...

    def run_script(self, script_path: str) -> object: ...

    def set_addon_statuses(self, statuses: AddonStatuses) -> object: ...

    def set_load_case(self, load_case: LoadCase) -> object: ...

    def get_steel_design_uls_configuration(
        self, number: int
    ) -> SteelDesignConfiguration: ...

    def set_steel_design_uls_configuration(
        self, configuration: SteelDesignConfiguration
    ) -> object: ...

    def get_steel_design_sls_configuration(
        self, number: int
    ) -> SteelDesignConfiguration: ...

    def set_steel_design_sls_configuration(
        self, configuration: SteelDesignConfiguration
    ) -> object: ...

    def get_first_free_number(self, object_type: str, start_number: int) -> int: ...

    def set_design_situation(self, situation: DesignSituation) -> object: ...

    def generate_load_cases_and_combinations(self) -> object: ...


class RFEMClientModel(Protocol):
    service: RFEMService
    factory: SOAPFactory
    options: SOAPOptions


class SOAPOptions(Protocol):
    location: str


class RFEMModel(Protocol):
    clientModel: RFEMClientModel


class ScriptArguments(argparse.Namespace):
    aplicar: bool = False


@dataclass(frozen=True, slots=True)
class SituationState:
    no: int
    design_situation_type: str
    active: bool
    combination_wizard: int


@dataclass(frozen=True, slots=True)
class PreflightState:
    name: str
    sections: tuple[int, ...]
    materials: tuple[int, ...]
    roof_action_category: str
    wind_action_category: str
    situations: tuple[SituationState, ...]
    steel_active: bool
    split_actions: bool
    inactive_actions: tuple[int, ...]


class ConfigurationError(RuntimeError):
    """Configuração incompatível ou não confirmada pelo RFEM."""


def object_numbers(service: RFEMService, object_type: str) -> list[int]:
    result = service.get_all_object_numbers_by_type(object_type)
    return [item.no for item in result.item] if result else []


def read_steel_standard(service: RFEMService, script_dir: Path) -> str:
    """Consulta propriedade interna sem modificar o modelo.

    A API I executa JavaScript, mas não devolve o valor de expressões. A consulta
    retorna o valor em uma exceção deliberada; outras falhas são propagadas.
    """
    script = script_dir / "ler_norma.js"
    _ = script.write_text(
        'throw new Error("RFEM_NORMA_ACO=" + general.current_standard_for_steel_design);',
        encoding="utf-8",
    )
    try:
        _ = service.run_script(str(script))
    except WebFault as exc:
        message = str(exc.fault.faultstring)
        match = re.search(r"RFEM_NORMA_ACO=([^<\r\n]+)", message)
        if match:
            return match.group(1).strip()
        raise
    raise ConfigurationError("O RFEM não retornou a norma de aço.")


def actions_need_split(service: RFEMService) -> bool:
    numbers = sorted(object_numbers(service, "E_OBJECT_TYPE_ACTION"))
    actions = [service.get_action(number) for number in numbers]
    if numbers == [1]:
        action = actions[0]
        cases = sorted(item.row.load_case_item for item in action.items.action_items)
        if (
            cases == [1, 2, 3]
            and action.is_active
            and action.action_category == ACTION_SELF_WEIGHT
            and action.action_type == "ACTING_SIMULTANEOUSLY"
            and not action.user_defined_name_enabled
            and not action.comment
        ):
            return True
    if numbers == [1, 2, 3]:
        expected = (ACTION_SELF_WEIGHT, ACTION_ROOF, ACTION_WIND)
        for number, action, category in zip(numbers, actions, expected, strict=True):
            cases = [item.row.load_case_item for item in action.items.action_items]
            if (
                cases != [number]
                or action.action_type != "ACTING_SIMULTANEOUSLY"
                or action.action_category != category
            ):
                break
        else:
            return False
    raise ConfigurationError(
        "As ações existentes diferem do esquema esperado; revise-as antes de continuar."
    )


def verify_model(service: RFEMService) -> PreflightState:
    info = service.get_model_main_parameters()
    if (
        str(info.model_id).strip("{}").lower() != MODEL_ID
        or info.model_name != MODEL_NAME
        or Path(info.model_path).resolve() != MODEL_PATH.resolve()
    ):
        raise ConfigurationError(
            f"Modelo ativo incorreto: {info.model_name} ({info.model_id}). "
            + "Abra a garagem correta e tente novamente."
        )

    sections = object_numbers(service, "E_OBJECT_TYPE_CROSS_SECTION")
    if not sections:
        raise ConfigurationError("O modelo não contém seções transversais.")
    materials: set[int] = set()
    for number in sections:
        section = service.get_cross_section(number)
        if section.manufacturing_type != "MANUFACTURING_TYPE_COLD_FORMED":
            raise ConfigurationError(
                f"Seção {number} não está identificada como formada a frio."
            )
        materials.add(section.material)

    for number in materials:
        material = service.get_material(number)
        if material.material_type != "TYPE_STEEL":
            raise ConfigurationError(f"Material {number} não está classificado como aço.")
        rows = material.temperature.material_temperature
        if len(rows) != 1:
            raise ConfigurationError(
                f"Material {number} tem mais de uma linha de temperatura; revise-o."
            )
        properties = rows[0].row
        if not math.isclose(
            properties.yield_strength_for_thickness,
            YIELD_STRENGTH_PA,
            rel_tol=0.001,
        ) or not math.isclose(
            properties.ultimate_strength_for_thickness,
            ULTIMATE_STRENGTH_PA,
            rel_tol=0.001,
        ):
            raise ConfigurationError(
                f"Material {number}: fy/fu não correspondem a 210/380 MPa."
            )

    cases = object_numbers(service, "E_OBJECT_TYPE_LOAD_CASE")
    if sorted(cases) != [1, 2, 3]:
        raise ConfigurationError("Os casos de carga não correspondem aos três esperados.")
    self_weight = service.get_load_case(1)
    if (
        self_weight.action_category != ACTION_SELF_WEIGHT
        or not self_weight.self_weight_active
        or not math.isclose(self_weight.self_weight_factor_x, 0.0, abs_tol=1e-9)
        or not math.isclose(self_weight.self_weight_factor_y, 0.0, abs_tol=1e-9)
        or not math.isclose(self_weight.self_weight_factor_z, 1.0, abs_tol=1e-9)
    ):
        raise ConfigurationError("Confira a categoria e o peso próprio do CC1.")
    roof = service.get_load_case(2)
    wind = service.get_load_case(3)
    if "telha" not in roof.name.lower() or "vento" not in wind.name.lower():
        raise ConfigurationError("CC2 ou CC3 não corresponde aos casos de telha e vento.")

    settings = service.get_load_cases_and_combinations()
    if not settings.combination_wizard_and_classification_active:
        raise ConfigurationError("A classificação de ações está desativada no modelo.")
    if not settings.combination_wizard_active:
        raise ConfigurationError("O assistente de combinações está desativado no modelo.")
    if settings.current_standard_for_combination_wizard != COMBINATION_STANDARD:
        raise ConfigurationError(
            "A norma das combinações não é a NBR 8681:2003 esperada. "
            + "Nenhuma alteração foi realizada."
        )

    categories = {
        item.constant for item in service.get_action_categories_for_load_case().action_category
    }
    if not {ACTION_ROOF, ACTION_WIND}.issubset(categories):
        raise ConfigurationError("Categorias de telha ou vento não disponíveis na NBR 8681.")
    split_actions = actions_need_split(service)
    inactive_actions = tuple(
        number
        for number in object_numbers(service, "E_OBJECT_TYPE_ACTION")
        if not service.get_action(number).is_active
    )

    situations = [
        service.get_design_situation(number)
        for number in object_numbers(service, "E_OBJECT_TYPE_DESIGN_SITUATION")
    ]
    steel_active = service.get_addon_statuses().design_addons.steel_design_active
    for object_type, getter in (
        ("E_OBJECT_TYPE_STEEL_DESIGN_ULS_CONFIGURATION", service.get_steel_design_uls_configuration),
        ("E_OBJECT_TYPE_STEEL_DESIGN_SLS_CONFIGURATION", service.get_steel_design_sls_configuration),
    ):
        numbers = object_numbers(service, object_type)
        if not steel_active and numbers:
            raise ConfigurationError(f"Configurações existentes de {object_type} requerem revisão.")
        if steel_active and (
            numbers != [1] or not getter(1).assigned_to_all_members
        ):
            raise ConfigurationError(
                f"Confira as configurações e atribuições existentes de {object_type}."
            )
    return PreflightState(
        name=info.model_name,
        sections=tuple(sections),
        materials=tuple(sorted(materials)),
        roof_action_category=roof.action_category,
        wind_action_category=wind.action_category,
        situations=tuple(
            SituationState(
                no=item.no,
                design_situation_type=item.design_situation_type,
                active=item.active,
                combination_wizard=item.combination_wizard,
            )
            for item in situations
        ),
        steel_active=steel_active,
        split_actions=split_actions,
        inactive_actions=inactive_actions,
    )


def show_preflight(
    service: RFEMService, state: PreflightState, script_dir: Path
) -> None:
    print(f"Modelo: {state.name} ({MODEL_ID})")
    print(f"Seções formadas a frio: {list(state.sections)}")
    print(
        f"Materiais de aço: {list(state.materials)} | fy = 210 MPa | fu = 380 MPa"
    )
    print(f"Norma de aço atual: {read_steel_standard(service, script_dir)}")
    print("Norma de combinações: NBR 8681:2003")
    print(f"Dimensionamento de aço ativo: {state.steel_active}")
    print(f"CC2 telhas: {state.roof_action_category} -> {ACTION_ROOF}")
    print(f"CC3 vento: {state.wind_action_category} -> {ACTION_WIND}")
    if state.split_actions:
        print("Ação 1 contém CC1, CC2 e CC3; será separada em três ações.")
    if state.inactive_actions:
        print(f"Ações que precisam ser ativadas: {list(state.inactive_actions)}")
    active_types = {
        item.design_situation_type
        for item in state.situations
        if item.active and item.combination_wizard == 1
    }
    print(f"Situações ELS a criar: {[item for item in SLS_TYPES if item not in active_types]}")
    print(
        "Pendências de engenharia: revisar cargas e combinações geradas, "
        + "travamentos, comprimentos efetivos, estabilidade e limites de flecha."
    )


def apply_configuration(
    model: RFEMModel, state: PreflightState, script_dir: Path
) -> None:
    service = model.clientModel.service
    addon = service.get_addon_statuses()
    if not addon.design_addons.steel_design_active:
        addon.design_addons.steel_design_active = True
        _ = service.set_addon_statuses(addon)
        if not service.get_addon_statuses().design_addons.steel_design_active:
            raise ConfigurationError("O RFEM não confirmou a ativação do dimensionamento de aço.")

    script = script_dir / "selecionar_aisc.js"
    _ = script.write_text(
        "general.current_standard_for_steel_design = "
        + "general.NATIONAL_ANNEX_AND_EDITION_AISC_360_2022;",
        encoding="utf-8",
    )
    if read_steel_standard(service, script_dir) != STEEL_STANDARD:
        _ = service.run_script(str(script))
    if read_steel_standard(service, script_dir) != STEEL_STANDARD:
        raise ConfigurationError("O RFEM não confirmou a norma AISC 360 | 2022.")
    print("Norma de aço AISC 360 confirmada.", flush=True)
    if service.get_load_cases_and_combinations().current_standard_for_combination_wizard != COMBINATION_STANDARD:
        raise ConfigurationError("A norma de combinações mudou ao selecionar AISC 360.")

    for number, category in ((2, ACTION_ROOF), (3, ACTION_WIND)):
        load_case = service.get_load_case(number)
        if load_case.action_category != category:
            load_case.action_category = category
            _ = service.set_load_case(load_case)
        if service.get_load_case(number).action_category != category:
            raise ConfigurationError(f"O RFEM não confirmou a categoria do CC{number}.")

    if state.split_actions:
        print("Separando peso próprio, telhas e vento em ações distintas.", flush=True)
        action = service.get_action(1)
        action.items.action_items = [
            item for item in action.items.action_items if item.row.load_case_item == 1
        ]
        _ = service.set_action(action)
        for number, category in ((2, ACTION_ROOF), (3, ACTION_WIND)):
            new_action = model.clientModel.factory.create("ns0:action")
            row = model.clientModel.factory.create("ns0:action_items_row")
            if not isinstance(new_action, ActionObject) or not isinstance(row, ActionItemRow):
                raise ConfigurationError("A fábrica SOAP não retornou uma ação válida.")
            new_action.no = number
            new_action.is_active = True
            new_action.action_category = category
            new_action.action_type = "ACTING_SIMULTANEOUSLY"
            new_action.imposed_load_category = None
            row.no = 1
            row.row.load_case_item = number
            new_action.items.action_items.append(row)
            _ = service.set_action(new_action)
            print(f"Ação {number} criada para CC{number}.", flush=True)
    if actions_need_split(service):
        raise ConfigurationError("O RFEM não confirmou a separação das ações.")
    for number in (1, 2, 3):
        existing_action = service.get_action(number)
        if not existing_action.is_active:
            existing_action.is_active = True
            _ = service.set_action(existing_action)
        if not service.get_action(number).is_active:
            raise ConfigurationError(f"O RFEM não confirmou a ativação da ação {number}.")

    for config_type, getter, setter, object_type in (
        (
            "steel_design_uls_configuration",
            service.get_steel_design_uls_configuration,
            service.set_steel_design_uls_configuration,
            "E_OBJECT_TYPE_STEEL_DESIGN_ULS_CONFIGURATION",
        ),
        (
            "steel_design_sls_configuration",
            service.get_steel_design_sls_configuration,
            service.set_steel_design_sls_configuration,
            "E_OBJECT_TYPE_STEEL_DESIGN_SLS_CONFIGURATION",
        ),
    ):
        numbers = object_numbers(service, object_type)
        if not state.steel_active:
            if numbers == [1]:
                config = getter(1)
            elif not numbers:
                config = model.clientModel.factory.create(f"ns0:{config_type}")
                if not isinstance(config, SteelDesignConfiguration):
                    raise ConfigurationError(f"O RFEM retornou {config_type} incompatível.")
                config.no = 1
            else:
                raise ConfigurationError(
                    f"Configurações {config_type} inesperadas; revise-as no RFEM."
                )
            config.assigned_to_all_members = True
            _ = setter(config)
            if not getter(1).assigned_to_all_members:
                raise ConfigurationError(f"O RFEM não confirmou a atribuição de {config_type}.")

    active_types = {
        item.design_situation_type
        for item in state.situations
        if item.active and item.combination_wizard == 1
    }
    for situation_type in SLS_TYPES:
        if situation_type not in active_types:
            situation = model.clientModel.factory.create("ns0:design_situation")
            if not isinstance(situation, DesignSituation):
                raise ConfigurationError("O RFEM retornou uma situação incompatível.")
            situation.no = service.get_first_free_number("E_OBJECT_TYPE_DESIGN_SITUATION", 0)
            situation.design_situation_type = situation_type
            situation.active = True
            situation.combination_wizard = 1
            _ = service.set_design_situation(situation)
            actual = service.get_design_situation(situation.no)
            if (
                actual.design_situation_type != situation_type
                or not actual.active
                or actual.combination_wizard != 1
            ):
                raise ConfigurationError(f"O RFEM não confirmou a situação {situation_type}.")

    print("Regenerando combinações conforme as ações separadas.", flush=True)
    _ = service.generate_load_cases_and_combinations()
    if service.get_load_cases_and_combinations().current_standard_for_combination_wizard != COMBINATION_STANDARD:
        raise ConfigurationError("A norma das combinações deixou de ser NBR 8681:2003.")
    situation_numbers = object_numbers(service, "E_OBJECT_TYPE_DESIGN_SITUATION")
    covered: set[str] = set()
    wind_in_uls = False
    for number in situation_numbers:
        situation = service.get_design_situation(number)
        if not situation.active or situation.combination_wizard != 1:
            continue
        rows = situation.case_objects
        combinations = (
            [service.get_load_combination(row.row) for row in rows.design_situation_case_objects]
            if rows
            else []
        )
        if any(combination.design_situation != number for combination in combinations):
            raise ConfigurationError(f"Combinação associada à situação incorreta: {number}.")
        if combinations:
            covered.add(situation.design_situation_type)
        if situation.design_situation_type == "DESIGN_SITUATION_TYPE_ULS_NORMAL":
            wind_in_uls |= any(
                item.row.load_case == 3
                for combination in combinations
                if combination.items
                for item in combination.items.load_combination_items
            )
    if not set(SLS_TYPES).issubset(covered) or not wind_in_uls:
        raise ConfigurationError(
            "Combinações ELS ou de vento no ELU ausentes; revise os dados no RFEM."
        )
    _ = verify_model(service)
    print("AISC 360 e NBR 8681 configuradas; combinações verificadas quanto à cobertura.")
    print(
        "Confirme AISI S100 no relatório de dimensionamento e revise "
        + "comprimentos efetivos, travamentos e limites de flecha."
    )
    print("Nenhum cálculo, salvamento ou fechamento foi executado.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    _ = parser.add_argument(
        "--aplicar", action="store_true", help="Aplicar após confirmação."
    )
    args = ScriptArguments()
    _ = parser.parse_args(namespace=args)

    with tempfile.TemporaryDirectory(prefix="rfem_aisi_") as temporary:
        script_dir = Path(temporary)
        tempfile.tempdir = temporary
        from RFEM.initModel import Model, connectionGlobals

        model = Model(new_model=False, model_name="")
        service = model.clientModel.service
        state = verify_model(service)
        show_preflight(service, state, script_dir)
        if not args.aplicar:
            print("Somente leitura. Use --aplicar para configurar.")
            return
        print(
            "\nA aplicação altera normas, categorias e situações de projeto. "
            + "Combinações geradas podem ser substituídas e resultados anteriores "
            + "podem ficar desatualizados. Faça uma cópia do modelo antes de continuar."
        )
        if input("Digite APLICAR para continuar: ").strip() != "APLICAR":
            print("Operação cancelada; nenhuma alteração foi realizada.")
            return
        active_endpoint = connectionGlobals.client.service.get_active_model()
        if active_endpoint.rstrip("/") != model.clientModel.options.location.rstrip("/"):
            raise ConfigurationError("O modelo ativo mudou; nenhuma alteração foi realizada.")
        state = verify_model(service)
        try:
            apply_configuration(model, state, script_dir)
        except Exception:
            print(
                "A aplicação falhou: alterações parciais podem permanecer no RFEM. "
                + "Confira o modelo antes de repetir; não foi feito rollback."
            )
            raise


if __name__ == "__main__":
    main()
