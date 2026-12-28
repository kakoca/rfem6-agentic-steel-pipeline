"""Modelos de domínio tipados para extração e detalhamento estrutural do RFEM 6."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import NewType, override

NodeId = NewType("NodeId", int)
MemberId = NewType("MemberId", int)
SectionId = NewType("SectionId", int)
MaterialId = NewType("MaterialId", int)
LoadCaseId = NewType("LoadCaseId", int)
SupportId = NewType("SupportId", int)

Meters = NewType("Meters", float)
Kilonewtons = NewType("Kilonewtons", float)


class MemberRole(StrEnum):
    """Papel estrutural de cada barra na garagem metálica."""

    CONTINUOUS_COLUMN = "Pilar Principal"
    BASE_CLOSURE = "Fechamento Base (Chapa)"
    BASE_STIFFENED = "Base Enrijecida do Pilar"
    COLUMN = "Pilar Superior"
    MAIN_BEAM = "Viga Principal"
    LONGITUDINAL_BRACE = "Mão-Francesa Longitudinal"
    TRANSVERSE_BRACE = "Mão-Francesa Transversal"
    PURLIN = "Terça de Cobertura"
    OTHER = "Outro Elemento"


class ProfileKind(StrEnum):
    """Família geométrica da seção transversal para desenho e perímetro."""

    UE = "Ue"
    RHS = "RHS"
    PLATE = "CHAPA"


@dataclass(frozen=True, slots=True)
class RfemConnectionError(Exception):
    """Erro ao conectar ou consultar o modelo ativo no RFEM 6."""

    detail: str

    @override
    def __str__(self) -> str:
        """Retorna a descrição formatada do erro de conexão."""
        return f"Erro na API do RFEM 6: {self.detail}"


@dataclass(frozen=True, slots=True)
class NodePoint:
    """Nó estrutural em coordenadas globais do RFEM 6 (Z negativo para cima)."""

    id: NodeId
    x_m: Meters
    y_m: Meters
    z_m: Meters
    support_id: SupportId | None
    comment: str


@dataclass(frozen=True, slots=True)
class MaterialSpec:
    """Material cadastrado no RFEM 6."""

    id: MaterialId
    name: str
    material_type: str


@dataclass(frozen=True, slots=True)
class CrossSectionSpec:
    """Seção transversal e propriedades geométricas lineares."""

    id: SectionId
    name: str
    material_id: MaterialId
    height_mm: float
    width_mm: float
    lip_mm: float
    thickness_mm: float
    area_cm2: float
    mass_kg_per_m: float
    surface_area_m2_per_m: float
    profile_kind: ProfileKind = ProfileKind.UE


@dataclass(frozen=True, slots=True)
class MemberModel:
    """Barra analítica lida diretamente do RFEM 6."""

    id: MemberId
    section_id: SectionId
    node_ids: tuple[NodeId, ...]
    length_m: Meters
    rotation_rad: float
    comment: str


@dataclass(frozen=True, slots=True)
class NodalSupportSpec:
    """Condição de contorno de apoio nodal."""

    id: SupportId
    name: str
    node_ids: tuple[NodeId, ...]
    restrain_ux: bool
    restrain_uy: bool
    restrain_uz: bool
    restrain_rx: bool
    restrain_ry: bool
    restrain_rz: bool


@dataclass(frozen=True, slots=True)
class LoadCaseSpec:
    """Caso de carga definido no modelo."""

    id: LoadCaseId
    name: str
    action_category: str


@dataclass(frozen=True, slots=True)
class SteelRatioSummary:
    """Taxa máxima de utilização (ELU - AISI S100) por barra."""

    member_id: MemberId
    ratio: float
    combination: str
    check_code: str
    location_m: float
    axial_kn: Kilonewtons
    shear_kn: Kilonewtons
    moment_knm: float


@dataclass(frozen=True, slots=True)
class SupportReactionEnvelope:
    """Envoltória de reações críticas nos apoios da base para dimensionamento da fundação."""

    node_id: NodeId
    max_compression_kn: Kilonewtons
    max_uplift_kn: Kilonewtons
    max_shear_kn: Kilonewtons
    max_moment_y_knm: float
    max_moment_x_knm: float
    governing_comp_combo: str
    governing_uplift_combo: str


@dataclass(frozen=True, slots=True)
class DeflectionSummary:
    """Deslocamentos críticos no Estado Limite de Serviço (ELS)."""

    combination_label: str
    tip_z_mm: float
    cantilever_elastic_mm: float
    purlin_max_mm: float
    column_top_x_mm: float
    column_top_y_mm: float


@dataclass(frozen=True, slots=True)
class CutPiece:
    """Peça física individual para corte e fabricação."""

    piece_tag: str
    member_id: MemberId
    role: MemberRole
    section_id: SectionId
    start_node: NodeId
    end_node: NodeId
    length_mm: float
    start_cut_angle_deg: float
    end_cut_angle_deg: float
    rotation_deg: float
    mass_kg: float
    surface_area_m2: float


@dataclass(frozen=True, slots=True)
class BomGroup:
    """Agrupamento de peças idênticas por marca de posição (P01, P02...)."""

    position: str
    role: MemberRole
    section_name: str
    material_name: str
    cut_length_mm: float
    quantity: int
    unit_mass_kg: float
    total_mass_kg: float
    total_length_m: float
    total_surface_m2: float
    cut_angles_note: str
    member_refs: tuple[str, ...]
    profile_kind: ProfileKind = ProfileKind.UE


@dataclass(frozen=True, slots=True)
class CommercialBarCut:
    """Plano de corte de uma barra comercial de 6,00 m."""

    bar_index: int
    cuts_mm: tuple[float, ...]
    positions: tuple[str, ...]
    waste_mm: float


@dataclass(frozen=True, slots=True)
class CommercialBarPlan:
    """Resumo de compra e aproveitamento por perfil em barras comerciais de 6,00 m."""

    section_name: str
    bar_length_mm: float
    bars_required: int
    total_cut_mm: float
    efficiency_pct: float
    bars: tuple[CommercialBarCut, ...]


@dataclass(frozen=True, slots=True)
class GarageProjectData:
    """Snapshot completo do projeto aberto no RFEM 6."""

    model_name: str
    model_id: str
    model_path: str
    nodes: tuple[NodePoint, ...]
    materials: tuple[MaterialSpec, ...]
    sections: tuple[CrossSectionSpec, ...]
    members: tuple[MemberModel, ...]
    supports: tuple[NodalSupportSpec, ...]
    load_cases: tuple[LoadCaseSpec, ...]
    steel_ratios: tuple[SteelRatioSummary, ...]
    support_reactions: tuple[SupportReactionEnvelope, ...]
    deflections: tuple[DeflectionSummary, ...]
