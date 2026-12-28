"""Leitura somente-leitura da geometria e parâmetros do modelo aberto no RFEM 6."""

from __future__ import annotations

import re
from typing import Final, Protocol, assert_never

import requests
from RFEM.initModel import Model, RequestsTransport, connectionGlobals, connectToServer
from suds import WebFault
from suds.client import Client

from detalhamento_garagem.domain import (
    CrossSectionSpec,
    GarageProjectData,
    LoadCaseId,
    LoadCaseSpec,
    MaterialId,
    MaterialSpec,
    MemberId,
    MemberModel,
    Meters,
    NodalSupportSpec,
    NodeId,
    NodePoint,
    ProfileKind,
    RfemConnectionError,
    SectionId,
    SupportId,
)
from detalhamento_garagem.rfem_results import (
    ResultsService,
    read_deflections,
    read_steel_ratios,
    read_support_reactions,
)

STEEL_DENSITY_KG_M3: Final = 7850.0


class _NumberItem(Protocol):
    no: int


class _NumberList(Protocol):
    item: list[_NumberItem]


class _MainParams(Protocol):
    model_name: str
    model_id: str
    model_path: str


class _RawNode(Protocol):
    no: int
    coordinate_1: float
    coordinate_2: float
    coordinate_3: float
    support: int | None
    comment: str | None


class _RawLine(Protocol):
    no: int
    definition_nodes: str | None


class _RawMaterial(Protocol):
    no: int
    name: str
    material_type: str


class _RawCrossSection(Protocol):
    no: int
    name: str
    material: int
    h: float | None
    b: float | None
    t: float | None
    A: float | None
    G: float | None


class _RawMember(Protocol):
    no: int
    line: int
    node_start: int
    node_end: int
    length: float
    cross_section_start: int
    rotation_angle: float | None
    comment: str | None


class _RawSupport(Protocol):
    no: int
    name: str
    nodes: str | None
    spring_x: float | None
    spring_y: float | None
    spring_z: float | None
    rotational_restraint_x: float | None
    rotational_restraint_y: float | None
    rotational_restraint_z: float | None


class _RawLoadCase(Protocol):
    no: int
    name: str
    action_category: str


class _RfemService(ResultsService, Protocol):
    def get_model_main_parameters(self) -> _MainParams: ...
    def get_all_object_numbers_by_type(self, object_type: str) -> _NumberList | None: ...
    def get_node(self, number: int) -> _RawNode: ...
    def get_line(self, number: int) -> _RawLine: ...
    def get_material(self, number: int) -> _RawMaterial: ...
    def get_cross_section(self, number: int) -> _RawCrossSection: ...
    def get_member(self, number: int) -> _RawMember: ...
    def get_nodal_support(self, number: int) -> _RawSupport: ...
    def get_load_case(self, number: int) -> _RawLoadCase: ...


def _object_numbers(service: _RfemService, object_type: str) -> list[int]:
    result = service.get_all_object_numbers_by_type(object_type)
    if result is None:
        return []
    return sorted(int(entry.no) for entry in getattr(result, "item", []))


def _parse_int_tokens(raw: str | None) -> tuple[int, ...]:
    if not raw:
        return ()
    return tuple(int(tok) for tok in re.findall(r"\d+", raw))


def _parse_section_dimensions(
    name: str,
    raw_h_m: float | None,
    raw_b_m: float | None,
    raw_t_m: float | None,
) -> tuple[float, float, float, float, ProfileKind]:
    ue_match = re.search(
        r"Ue?\s*(\d+(?:[.,]\d+)?)[xX](\d+(?:[.,]\d+)?)[xX](\d+(?:[.,]\d+)?)[xX](\d+(?:[.,]\d+)?)",
        name,
    )
    if ue_match:
        return (
            float(ue_match.group(1).replace(",", ".")),
            float(ue_match.group(2).replace(",", ".")),
            float(ue_match.group(3).replace(",", ".")),
            float(ue_match.group(4).replace(",", ".")),
            ProfileKind.UE,
        )
    rhs_match = re.search(
        r"(?:RHS|SHS)\s*(\d+(?:[.,]\d+)?)[xX](\d+(?:[.,]\d+)?)[xX](\d+(?:[.,]\d+)?)",
        name,
        re.IGNORECASE,
    )
    if rhs_match:
        return (
            float(rhs_match.group(1).replace(",", ".")),
            float(rhs_match.group(2).replace(",", ".")),
            0.0,
            float(rhs_match.group(3).replace(",", ".")),
            ProfileKind.RHS,
        )
    h_mm = (raw_h_m or 0.1) * 1000.0
    b_mm = (raw_b_m or 0.04) * 1000.0
    t_mm = (raw_t_m or 0.002) * 1000.0
    is_rhs = any(tok in name.upper() for tok in ("RHS", "SHS", "TUBO"))
    kind = ProfileKind.RHS if is_rhs else ProfileKind.UE
    lip_mm = 0.0 if is_rhs else 15.0
    return (round(h_mm, 1), round(b_mm, 1), lip_mm, round(t_mm, 2), kind)


def _read_nodes(service: _RfemService) -> tuple[NodePoint, ...]:
    items: list[NodePoint] = []
    for n_no in _object_numbers(service, "E_OBJECT_TYPE_NODE"):
        raw = service.get_node(n_no)
        sup_raw = getattr(raw, "support", None)
        sup_id = SupportId(int(sup_raw)) if sup_raw and int(sup_raw) > 0 else None
        items.append(
            NodePoint(
                id=NodeId(int(raw.no)),
                x_m=Meters(float(raw.coordinate_1)),
                y_m=Meters(float(raw.coordinate_2)),
                z_m=Meters(float(raw.coordinate_3)),
                support_id=sup_id,
                comment=str(raw.comment or ""),
            )
        )
    return tuple(items)


def _read_sections(service: _RfemService) -> tuple[CrossSectionSpec, ...]:
    items: list[CrossSectionSpec] = []
    for c_no in _object_numbers(service, "E_OBJECT_TYPE_CROSS_SECTION"):
        raw = service.get_cross_section(c_no)
        clean_name = raw.name.split("|")[0].strip()
        h_mm, b_mm, d_mm, t_mm, kind = _parse_section_dimensions(clean_name, raw.h, raw.b, raw.t)
        area_m2 = float(raw.A or 0.0)
        mass_kg_m = float(raw.G or area_m2 * STEEL_DENSITY_KG_M3)
        match kind:
            case ProfileKind.UE:
                perimeter_m = 2.0 * (h_mm + 2.0 * b_mm + 2.0 * d_mm) / 1000.0
            case ProfileKind.RHS:
                perimeter_m = 2.0 * (h_mm + b_mm) / 1000.0
            case unreachable:
                assert_never(unreachable)
        items.append(
            CrossSectionSpec(
                id=SectionId(int(raw.no)),
                name=clean_name,
                material_id=MaterialId(int(raw.material)),
                height_mm=h_mm,
                width_mm=b_mm,
                lip_mm=d_mm,
                thickness_mm=t_mm,
                area_cm2=round(area_m2 * 10_000.0, 2),
                mass_kg_per_m=round(mass_kg_m, 4),
                surface_area_m2_per_m=round(perimeter_m, 4),
                profile_kind=kind,
            )
        )
    return tuple(items)


def _read_members(service: _RfemService) -> tuple[MemberModel, ...]:
    items: list[MemberModel] = []
    for m_no in _object_numbers(service, "E_OBJECT_TYPE_MEMBER"):
        raw = service.get_member(m_no)
        line = service.get_line(int(raw.line))
        parsed_nodes = _parse_int_tokens(line.definition_nodes)
        node_ids = (
            tuple(NodeId(n) for n in parsed_nodes)
            if len(parsed_nodes) >= 2
            else (NodeId(int(raw.node_start)), NodeId(int(raw.node_end)))
        )
        items.append(
            MemberModel(
                id=MemberId(int(raw.no)),
                section_id=SectionId(int(raw.cross_section_start)),
                node_ids=node_ids,
                length_m=Meters(float(raw.length)),
                rotation_rad=float(raw.rotation_angle or 0.0),
                comment=str(raw.comment or ""),
            )
        )
    return tuple(items)


def _read_supports(service: _RfemService) -> tuple[NodalSupportSpec, ...]:
    items: list[NodalSupportSpec] = []
    for s_no in _object_numbers(service, "E_OBJECT_TYPE_NODAL_SUPPORT"):
        raw = service.get_nodal_support(s_no)
        node_ids = tuple(NodeId(n) for n in _parse_int_tokens(raw.nodes))
        if not node_ids:
            continue
        items.append(
            NodalSupportSpec(
                id=SupportId(int(raw.no)),
                name=str(raw.name or f"Apoio {raw.no}"),
                node_ids=node_ids,
                restrain_ux=bool(raw.spring_x and raw.spring_x != 0.0),
                restrain_uy=bool(raw.spring_y and raw.spring_y != 0.0),
                restrain_uz=bool(raw.spring_z and raw.spring_z != 0.0),
                restrain_rx=bool(raw.rotational_restraint_x and raw.rotational_restraint_x != 0.0),
                restrain_ry=bool(raw.rotational_restraint_y and raw.rotational_restraint_y != 0.0),
                restrain_rz=bool(raw.rotational_restraint_z and raw.rotational_restraint_z != 0.0),
            )
        )
    return tuple(items)


def _open_rfem_model(model_name: str | None) -> Model:
    """Conecta ao modelo ativo ou busca por nome exato entre as abas abertas no RFEM 6."""
    if not model_name:
        return Model(new_model=False, model_name="")

    connectToServer()
    srv = connectionGlobals.client.service
    model_vct = srv.get_model_list()
    names = list(getattr(model_vct, "name", []))
    target_idx = next(
        (idx for idx, candidate in enumerate(names) if str(candidate).strip() == model_name.strip()),
        None,
    )
    if target_idx is None:
        raise RfemConnectionError(
            detail=f"Modelo '{model_name}' não encontrado entre os abertos: {names}."
        )
    model_path = str(srv.get_model(target_idx))
    model_port = model_path[-5:-1]
    model_url = f"{connectionGlobals.url}:{model_port}"
    session = requests.Session()
    connectionGlobals.session = session
    transport = RequestsTransport(
        api_key=connectionGlobals.api_key,
        session=session,
        verify=connectionGlobals.verify,
    )
    client_model = Client(
        f"{model_url}/wsdl",
        transport=transport,
        location=model_url,
        cache=connectionGlobals.ca,
        timeout=120,
    )
    model = object.__new__(Model)
    model.clientModel = client_model
    Model.clientModel = client_model
    return model


def load_active_rfem_project(model_name: str | None = None) -> GarageProjectData:
    """Conecta ao modelo aberto no RFEM 6 (ativo ou pelo nome) e extrai dados somente-leitura."""
    try:
        model = _open_rfem_model(model_name)
        client = model.clientModel
        if client is None:
            raise RfemConnectionError(detail="Cliente SOAP do RFEM não inicializado.")
        service: _RfemService = client.service
        params = service.get_model_main_parameters()
    except (WebFault, ConnectionError, OSError, RuntimeError, ValueError) as exc:
        raise RfemConnectionError(detail=str(exc)) from exc

    materials = tuple(
        MaterialSpec(MaterialId(int(mat.no)), str(mat.name), str(mat.material_type))
        for mat_no in _object_numbers(service, "E_OBJECT_TYPE_MATERIAL")
        for mat in (service.get_material(mat_no),)
    )
    load_cases = tuple(
        LoadCaseSpec(LoadCaseId(int(lc.no)), str(lc.name), str(lc.action_category))
        for lc_no in _object_numbers(service, "E_OBJECT_TYPE_LOAD_CASE")
        for lc in (service.get_load_case(lc_no),)
    )

    return GarageProjectData(
        model_name=str(params.model_name),
        model_id=str(params.model_id),
        model_path=str(params.model_path),
        nodes=_read_nodes(service),
        materials=materials,
        sections=_read_sections(service),
        members=_read_members(service),
        supports=_read_supports(service),
        load_cases=load_cases,
        steel_ratios=read_steel_ratios(model),
        support_reactions=read_support_reactions(service, model),
        deflections=read_deflections(service, model),
    )
