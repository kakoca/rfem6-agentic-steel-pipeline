"""Prepara os dois modelos ('Garagem_2.2x4.0m' e 'Garagem_2.2x4.0m-cópia') no RFEM 6
para o Caminho 1 (módulos nativos 'Ligações de Aço / Steel Joints' e 'Fundações de Concreto / Concrete Foundations'):

1. Ativa os 4 add-ons ('steel_design_active', 'concrete_design_active', 'steel_joints_active', 'concrete_foundations_active').
2. Cria o Material 4 de Concreto ('C25/30') para o Bloco de Fundação e para a Placa de Base no Steel Joints.
3. Atualiza a Seção 4 (Barras 31 e 32 — Base Enrijecida com 4 faces soldadas) para o perfil tubular
   retangular fechado equivalente 'RHS 140x60x2.5 | -- | Ruukki' (100% compatível com o componente
   Placa de Base + Enrijecedores + Chumbadores do módulo Steel Joints e com o AISI S100).
4. Recalcula os dois modelos e extrai as taxas de utilização ELU.
"""

from __future__ import annotations

import requests
from suds.client import Client

from RFEM.initModel import (
    Model,
    RequestsTransport,
    clearAttributes,
    connectToServer,
    connectionGlobals,
    deleteEmptyAttributes,
)
from RFEM.Results.resultTables import ResultTables


def connect_open_model_by_index(idx: int) -> Model:
    model_path = connectionGlobals.client.service.get_model(idx)
    model_port = model_path[-5:-1]
    model_url_port = f"{connectionGlobals.url}:{model_port}"
    model_wsdl = f"{model_url_port}/wsdl"

    connectionGlobals.session = requests.Session()
    adapter = requests.adapters.HTTPAdapter(pool_connections=1, pool_maxsize=1)
    connectionGlobals.session.mount("http://", adapter)
    connectionGlobals.session.mount("https://", adapter)
    trans = RequestsTransport(
        api_key=connectionGlobals.api_key,
        session=connectionGlobals.session,
        verify=connectionGlobals.verify,
    )
    c_model = Client(
        model_wsdl,
        transport=trans,
        location=model_url_port,
        cache=connectionGlobals.ca,
        timeout=360,
    )
    m = object.__new__(Model)
    m.clientModel = c_model
    Model.clientModel = c_model
    return m


def configure_model_for_base_detailing(idx: int, model_name: str) -> None:
    print("\n======================================================================")
    print(f"PREPARANDO MODELO [{idx}]: {model_name}")
    print("======================================================================")
    model = connect_open_model_by_index(idx)
    service = model.clientModel.service
    factory = model.clientModel.factory

    service.begin_modification("Preparar Base RHS Fechada + Add-ons Ligações e Fundações")
    try:
        # 1. Garantir os 4 add-ons ativos:
        addons = service.get_addon_statuses()
        addons.design_addons.steel_design_active = True
        addons.design_addons.concrete_design_active = True
        addons.design_addons.steel_joints_active = True
        addons.design_addons.concrete_foundations_active = True
        service.set_addon_statuses(addons)

        # 2. Criar Material 4 (Concreto C25/30 EN 1992) para o Bloco de Concreto e Placa de Base:
        for conc_name in (
            "C25/30 | EN 1992-1-1:2004/A1:2014",
            "fc' = 25 MPa | ACI 318-19",
        ):
            try:
                mat4 = factory.create("ns0:material")
                clearAttributes(mat4)
                mat4.no = 4
                mat4.name = conc_name
                mat4.comment = "Concreto C25/30 para Bloco de Fundação e Placa de Base"
                deleteEmptyAttributes(mat4)
                service.set_material(mat4)
                print(f"  - Material 4 configurado: {service.get_material(4).name}")
                break
            except Exception:
                continue

        # 3. Configurar Seção 4 (Barras 31 e 32 - Base fechada nas 4 faces + cunhas) como RHS fechado:
        cs4 = factory.create("ns0:cross_section")
        clearAttributes(cs4)
        cs4.no = 4
        cs4.material = 2
        cs4.type = "TYPE_STANDARDIZED_STEEL"
        cs4.manufacturing_type = "MANUFACTURING_TYPE_COLD_FORMED"
        cs4.name = "RHS 160x60x3 | EN 10219-2 | Condesa"
        cs4.warping_stiffness_deactivated = False
        cs4.comment = (
            "Base Fechada 4 Faces + Cunhas (Ue 150x60 fechado até a chapa + espuma PU): compatível c/ Steel Joints"
        )
        deleteEmptyAttributes(cs4)
        service.set_cross_section(cs4)
        print(f"  - Seção 4 (Barras 31 e 32) atualizada: {service.get_cross_section(4).name}")

        if model_name == "Garagem_2.2x4.0m-cópia":
            el1 = service.get_steel_effective_lengths(1)
            for frow in el1.factors.steel_effective_lengths_factors:
                if frow.no == 1:
                    frow.row.flexural_buckling_u = 0.85
                    frow.row.flexural_buckling_v = 0.85
                    frow.row.torsional_buckling = 0.85
                    frow.row.lateral_torsional_buckling = 0.85
            deleteEmptyAttributes(el1)
            service.set_steel_effective_lengths(el1)
    finally:
        service.finish_modification()

    print(f"  - Recalculando '{model_name}' no RFEM 6...")
    res = service.calculate_all(False)
    print(f"  - Cálculo concluído: succeeded={res.succeeded}")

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
        if r_val >= max_by_member.get(m_no, (0.0, "", ""))[0]:
            max_by_member[m_no] = (r_val, loading, check)

    for m_no in sorted(max_by_member):
        r_val, loading, check = max_by_member[m_no]
        status = "OK" if r_val <= 1.0 else "REPROVADO"
        print(f"    Barra {m_no:2d}: {r_val * 100:6.1f}% [{status:9s}] | Comb={loading:4s} | Verif={check}")


def main() -> None:
    connectToServer()
    model_vct = connectionGlobals.client.service.get_model_list()
    names = list(getattr(model_vct, "name", []))
    for idx, m_name in enumerate(names):
        if m_name in ("Garagem_2.2x4.0m", "Garagem_2.2x4.0m-cópia"):
            configure_model_for_base_detailing(idx, m_name)


if __name__ == "__main__":
    main()
