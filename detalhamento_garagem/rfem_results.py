"""Leitura de resultados calculados (ELU, reações de apoio e ELS) no RFEM 6."""

from __future__ import annotations

import math
from typing import Protocol

from RFEM.enums import CaseObjectType
from RFEM.initModel import Model
from RFEM.Results.resultTables import ResultTables
from suds import WebFault

from detalhamento_garagem.domain import (
    DeflectionSummary,
    Kilonewtons,
    MemberId,
    NodeId,
    SteelRatioSummary,
    SupportReactionEnvelope,
)

type _CellScalar = int | float | str | None


class _NumItem(Protocol):
    no: int


class _NumList(Protocol):
    item: list[_NumItem]


class _LoadCombo(Protocol):
    no: int
    name: str
    design_situation: int


class ResultsService(Protocol):
    """Subconjunto da API SOAP do RFEM 6 necessário para ler combinações."""

    def get_all_object_numbers_by_type(self, object_type: str) -> _NumList | None: ...
    def get_load_combination(self, number: int) -> _LoadCombo: ...


def _as_float(val: _CellScalar, default: float = 0.0) -> float:
    if isinstance(val, int | float):
        return float(val)
    if isinstance(val, str):
        try:
            return float(val)
        except ValueError:
            return default
    return default


def _combo_numbers(service: ResultsService) -> list[int]:
    result = service.get_all_object_numbers_by_type("E_OBJECT_TYPE_LOAD_COMBINATION")
    if result is None:
        return []
    return sorted(int(entry.no) for entry in getattr(result, "item", []))


def read_steel_ratios(model: Model) -> tuple[SteelRatioSummary, ...]:
    """Lê as taxas governantes de dimensionamento AISI S100 por barra."""
    try:
        rows = ResultTables.SteelDesignGoverningInternalForcesByMember(
            include_base=True, model=model
        )
    except (WebFault, RuntimeError, ValueError):
        return ()

    best: dict[int, SteelRatioSummary] = {}
    for row in rows or ():
        if not isinstance(row, dict):
            continue
        m_val = row.get("member")
        r_val = row.get("design_ratio")
        if m_val is None or r_val is None:
            continue
        m_id = int(_as_float(m_val))
        ratio = _as_float(r_val)
        shear = math.hypot(
            _as_float(row.get("force_vy")), _as_float(row.get("force_vz"))
        )
        candidate = SteelRatioSummary(
            member_id=MemberId(m_id),
            ratio=ratio,
            combination=str(row.get("loading", "")),
            check_code=str(row.get("design_check_type", "")),
            location_m=_as_float(row.get("location")),
            axial_kn=Kilonewtons(round(_as_float(row.get("force_n")) / 1000.0, 2)),
            shear_kn=Kilonewtons(round(shear / 1000.0, 2)),
            moment_knm=round(_as_float(row.get("moment_my")) / 1000.0, 2),
        )
        prev = best.get(m_id)
        if prev is None or candidate.ratio > prev.ratio:
            best[m_id] = candidate

    return tuple(best[k] for k in sorted(best))


def read_support_reactions(
    service: ResultsService,
    model: Model,
) -> tuple[SupportReactionEnvelope, ...]:
    """Calcula a envoltória de reações na base across combinações ELU (DS1)."""
    comp: dict[int, tuple[float, str]] = {}
    uplift: dict[int, tuple[float, str]] = {}
    shear_max: dict[int, float] = {}
    my_max: dict[int, float] = {}
    mx_max: dict[int, float] = {}

    for co_no in _combo_numbers(service):
        co = service.get_load_combination(co_no)
        if co.design_situation != 1:
            continue
        try:
            rows = ResultTables.NodesSupportForces(
                CaseObjectType.E_OBJECT_TYPE_LOAD_COMBINATION,
                co_no,
                include_base=True,
                model=model,
            )
        except (WebFault, RuntimeError, ValueError):
            continue
        for row in rows or ():
            if not isinstance(row, dict) or row.get("node_no") is None:
                continue
            nid = int(_as_float(row.get("node_no")))
            pz_kn = _as_float(row.get("support_force_p_z")) / 1000.0
            px_kn = _as_float(row.get("support_force_p_x")) / 1000.0
            py_kn = _as_float(row.get("support_force_p_y")) / 1000.0
            my_knm = abs(_as_float(row.get("support_moment_m_y"))) / 1000.0
            mx_knm = abs(_as_float(row.get("support_moment_m_x"))) / 1000.0
            label = f"CO{co_no}"

            if pz_kn > comp.get(nid, (0.0, ""))[0]:
                comp[nid] = (pz_kn, label)
            if pz_kn < 0.0 and abs(pz_kn) > uplift.get(nid, (0.0, ""))[0]:
                uplift[nid] = (abs(pz_kn), label)
            shear_max[nid] = max(shear_max.get(nid, 0.0), math.hypot(px_kn, py_kn))
            my_max[nid] = max(my_max.get(nid, 0.0), my_knm)
            mx_max[nid] = max(mx_max.get(nid, 0.0), mx_knm)

    all_nodes = sorted(set(comp) | set(uplift) | set(shear_max))
    return tuple(
        SupportReactionEnvelope(
            node_id=NodeId(nid),
            max_compression_kn=Kilonewtons(round(comp.get(nid, (0.0, "-"))[0], 2)),
            max_uplift_kn=Kilonewtons(round(uplift.get(nid, (0.0, "-"))[0], 2)),
            max_shear_kn=Kilonewtons(round(shear_max.get(nid, 0.0), 2)),
            max_moment_y_knm=round(my_max.get(nid, 0.0), 2),
            max_moment_x_knm=round(mx_max.get(nid, 0.0), 2),
            governing_comp_combo=comp.get(nid, (0.0, "-"))[1],
            governing_uplift_combo=uplift.get(nid, (0.0, "-"))[1],
        )
        for nid in all_nodes
    )


def read_deflections(
    service: ResultsService,
    model: Model,
) -> tuple[DeflectionSummary, ...]:
    """Lê os deslocamentos críticos de ELS (DS5, DS6, DS7) para ponta, terças e pilares."""
    items: list[DeflectionSummary] = []
    for co_no in _combo_numbers(service):
        co = service.get_load_combination(co_no)
        if co.design_situation not in (5, 6, 7):
            continue
        try:
            ndefs = ResultTables.NodesDeformations(
                CaseObjectType.E_OBJECT_TYPE_LOAD_COMBINATION,
                co_no,
                include_base=True,
                model=model,
            )
            mdefs = ResultTables.MembersLocalDeformations(
                CaseObjectType.E_OBJECT_TYPE_LOAD_COMBINATION,
                co_no,
                include_base=True,
                model=model,
            )
        except (WebFault, RuntimeError, ValueError):
            continue

        tip_z = 0.0
        sup_z = 0.0
        top_x = 0.0
        top_y = 0.0
        for nd in ndefs or ():
            if not isinstance(nd, dict) or nd.get("node_no") is None:
                continue
            nno = int(_as_float(nd.get("node_no")))
            uz = abs(_as_float(nd.get("displacement_z"))) * 1000.0
            ux = abs(_as_float(nd.get("displacement_x"))) * 1000.0
            uy = abs(_as_float(nd.get("displacement_y"))) * 1000.0
            if nno in (13, 20):
                tip_z = max(tip_z, uz)
            if nno in (11, 18):
                sup_z = max(sup_z, uz)
            if nno in (3, 6):
                top_x = max(top_x, ux)
                top_y = max(top_y, uy)

        purlin_max = 0.0
        for md in mdefs or ():
            if not isinstance(md, dict):
                continue
            mno = int(_as_float(md.get("member_no") or md.get("member")))
            if mno in (23, 24, 26, 27, 28):
                purlin_max = max(
                    purlin_max, abs(_as_float(md.get("displacement_absolute"))) * 1000.0
                )

        items.append(
            DeflectionSummary(
                combination_label=f"CO{co_no} (DS{co.design_situation})",
                tip_z_mm=round(tip_z, 2),
                cantilever_elastic_mm=round(abs(tip_z - sup_z), 2),
                purlin_max_mm=round(purlin_max, 2),
                column_top_x_mm=round(top_x, 2),
                column_top_y_mm=round(top_y, 2),
            )
        )
    return tuple(items)

