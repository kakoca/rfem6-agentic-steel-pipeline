"""Verifica resultados do dimensionamento AISI S100, gira as mãos-francesas e analisa otimização.

Inclui:
1. Leitura das taxas de utilização (Design Ratios) ELU e ELS por barra e por seção.
2. Leitura de esforços internos governantes (N, Vy, Vz, My, Mz) e flechas máximas.
3. Opção (--girar-maos-francesas) para rotacionar as mãos-francesas (barras 19 e 21)
   para aproveitar o maior momento de inércia no plano do pórtico.
4. Recomendação automática de otimização (redução/aumento de perfil) e análise comparativa
   do pilar atual (Ue 150x60x20x2.00) vs. coluna treliçada/pórtico em 'V' com perfis U simples
   na chapa 14 (2,00 mm): U 100x40x2,00 e U 75x40x2,00.

Uso:
    uv run --no-project --with RFEM==2.0.1 python verificar_resultados_e_otimizar.py
    uv run --no-project --with RFEM==2.0.1 python verificar_resultados_e_otimizar.py --girar-maos-francesas --angulo 90
"""

from __future__ import annotations

import argparse
import math
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from RFEM.initModel import Model, connectionGlobals
from RFEM.Results.resultTables import ResultTables

MODEL_ID: Final = "18439c2d-b83a-4747-beee-8aa45fa0737c"
MODEL_NAME: Final = "Garagem_2.2x4.0m"
MODEL_PATH: Final = Path(os.environ.get("RFEM_MODEL_PATH", "models/canopy_2.2x4.0m.rf6"))

BRACE_MEMBERS: Final[tuple[int, ...]] = (19, 21)
COLUMN_MEMBERS: Final[tuple[int, ...]] = (1, 3)
BEAM_MEMBERS: Final[tuple[int, ...]] = (5, 12)
PURLIN_MEMBERS: Final[tuple[int, ...]] = (23, 24, 26, 27, 28)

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
class ColdFormedSectionProps:
    name: str
    h_mm: float
    b_mm: float
    d_mm: float
    t_mm: float

    @property
    def area_cm2(self) -> float:
        # Aproximação de linha média para perfil U / Ue formado a frio
        t = self.t_mm / 10.0
        h = self.h_mm / 10.0 - t
        b = self.b_mm / 10.0 - t
        d = max(0.0, self.d_mm / 10.0 - t / 2.0) if self.d_mm > 0 else 0.0
        return (h + 2.0 * b + 2.0 * d) * t

    @property
    def mass_kg_m(self) -> float:
        return self.area_cm2 * 0.785

    @property
    def ix_cm4(self) -> float:
        t = self.t_mm / 10.0
        h = self.h_mm / 10.0 - t
        b = self.b_mm / 10.0 - t
        d = max(0.0, self.d_mm / 10.0 - t / 2.0) if self.d_mm > 0 else 0.0
        i_web = t * (h**3) / 12.0
        i_flanges = 2.0 * b * t * ((h / 2.0) ** 2)
        i_lips = (
            2.0 * (t * (d**3) / 12.0 + d * t * ((h / 2.0 - d / 2.0) ** 2))
            if d > 0
            else 0.0
        )
        return i_web + i_flanges + i_lips

    @property
    def iy_cm4(self) -> float:
        t = self.t_mm / 10.0
        h = self.h_mm / 10.0 - t
        b = self.b_mm / 10.0 - t
        d = max(0.0, self.d_mm / 10.0 - t / 2.0) if self.d_mm > 0 else 0.0
        area = self.area_cm2
        # CG em relação ao eixo da alma
        xg = (2.0 * (b * t) * (b / 2.0) + 2.0 * (d * t) * b) / area
        i_web = h * t * (xg**2)
        i_flanges = 2.0 * (t * (b**3) / 12.0 + b * t * ((b / 2.0 - xg) ** 2))
        i_lips = 2.0 * (d * t * ((b - xg) ** 2)) if d > 0 else 0.0
        return i_web + i_flanges + i_lips

    @property
    def rx_cm(self) -> float:
        return math.sqrt(self.ix_cm4 / self.area_cm2)

    @property
    def ry_cm(self) -> float:
        return math.sqrt(self.iy_cm4 / self.area_cm2)


def classify_ratio(ratio: float) -> str:
    if ratio > 1.0:
        return "REPROVADO (> 100%) -> Aumentar seção ou travar"
    if ratio > 0.85:
        return "ÓTIMO / NO LIMITE (85% a 100%) -> Manter seção"
    if ratio >= 0.50:
        return "BOM / CONFORTÁVEL (50% a 85%) -> Seção adequada"
    if ratio >= 0.25:
        return "FOLGADO (25% a 50%) -> Pode reduzir 1 bitola se flecha permitir"
    return "MUITO FOLGADO (< 25%) -> Forte candidato a redução de seção"


def inspect_brace_orientation(service: object) -> None:
    print("\n=== 1. ORIENTAÇÃO DAS MÃOS-FRANCESAS (BARRAS 19 E 21) ===")
    for m_no in BRACE_MEMBERS:
        mb = getattr(service, "get_member")(m_no)
        deg = math.degrees(float(getattr(mb, "rotation_angle", 0.0)))
        print(
            f"  Barra {m_no}: ângulo de rotação atual (beta) = {deg:.1f}° "
            + f"(seção {mb.cross_section_start})"
        )


def rotate_braces(service: object, angle_deg: float) -> None:
    angle_rad = math.radians(angle_deg)
    for m_no in BRACE_MEMBERS:
        mb = getattr(service, "get_member")(m_no)
        mb.rotation_specification_type = "COORDINATE_SYSTEM_ROTATION_VIA_ANGLE"
        mb.rotation_angle = angle_rad
        getattr(service, "set_member")(mb)
        updated = getattr(service, "get_member")(m_no)
        actual_deg = math.degrees(float(getattr(updated, "rotation_angle", 0.0)))
        print(f"  -> Mão-francesa {m_no} rotacionada para beta = {actual_deg:.1f}°")
    print("\nRecalculando modelo após girar as mãos-francesas...")
    getattr(service, "calculate_all")(False)
    print("Cálculo concluído!")


def read_steel_design_results(model: object) -> dict[int, float]:
    print("\n=== 2. TAXAS DE UTILIZAÇÃO (AISI S100 / AISC 360 - ELU & ELS) ===")
    max_ratios_by_member: dict[int, float] = {}
    try:
        rows = ResultTables.SteelDesignDesignRatiosMembersByMember(
            include_base=True, model=model
        )
    except Exception as exc:
        print(f"  [!] Não foi possível ler a tabela de dimensionamento de aço: {exc}")
        print("      Certifique-se de que o Dimensionamento de Aço foi calculado e feche janelas abertas no RFEM.")
        return max_ratios_by_member

    if not rows or isinstance(rows, str):
        print("  [!] Tabela de resultados vazia. Execute 'Calcular tudo' no RFEM.")
        return max_ratios_by_member

    for r in rows:
        if not isinstance(r, dict):
            continue
        member_raw = r.get("member") or r.get("member_no") or r.get("description")
        ratio = r.get("design_ratio")
        check_type = r.get("design_check_type", "")
        check_desc = r.get("design_check_description") or r.get("design_check_formula", "")
        loading = r.get("loading", "")
        if ratio is None:
            continue
        try:
            m_no = int(float(str(member_raw).strip()))
            ratio_val = float(ratio)
        except Exception:
            continue
        prev = max_ratios_by_member.get(m_no, 0.0)
        if ratio_val >= prev:
            max_ratios_by_member[m_no] = ratio_val
        grupo = MEMBER_GROUPS.get(m_no, "Barra")
        print(
            f"  Barra {m_no:2d} ({grupo:21s}): Taxa = {ratio_val * 100:6.1f}% | "
            + f"Comb={loading} | Verif={check_type} ({check_desc})"
        )

    print("\n--- Resumo por Barra e Diagnóstico de Otimização ---")
    for m_no in sorted(max_ratios_by_member):
        ratio_val = max_ratios_by_member[m_no]
        grupo = MEMBER_GROUPS.get(m_no, "Barra")
        print(
            f"  Barra {m_no:2d} ({grupo:21s}): Máx = {ratio_val * 100:6.1f}% -> {classify_ratio(ratio_val)}"
        )

    return max_ratios_by_member


def read_governing_forces(model: object) -> dict[int, dict[str, float]]:
    print("\n=== 3. ESFORÇOS INTERNOS GOVERNANTES NAS BARRAS ===")
    forces_by_member: dict[int, dict[str, float]] = {}
    try:
        rows = ResultTables.SteelDesignGoverningInternalForcesByMember(
            include_base=True, model=model
        )
        if not rows or isinstance(rows, str):
            return forces_by_member
        for r in rows:
            if not isinstance(r, dict):
                continue
            member_raw = r.get("member") or r.get("member_no") or r.get("description")
            try:
                m_no = int(float(str(member_raw).strip()))
            except Exception:
                continue
            n_val = abs(float(r.get("force_n", 0.0) or 0.0))
            vy_val = abs(float(r.get("force_vy", 0.0) or 0.0))
            vz_val = abs(float(r.get("force_vz", 0.0) or 0.0))
            my_val = abs(float(r.get("moment_my", 0.0) or 0.0))
            mz_val = abs(float(r.get("moment_mz", 0.0) or 0.0))
            cur = forces_by_member.setdefault(
                m_no, {"N": 0.0, "Vy": 0.0, "Vz": 0.0, "My": 0.0, "Mz": 0.0}
            )
            cur["N"] = max(cur["N"], n_val)
            cur["Vy"] = max(cur["Vy"], vy_val)
            cur["Vz"] = max(cur["Vz"], vz_val)
            cur["My"] = max(cur["My"], my_val)
            cur["Mz"] = max(cur["Mz"], mz_val)

        for m_no in sorted(forces_by_member):
            f = forces_by_member[m_no]
            grupo = MEMBER_GROUPS.get(m_no, "Barra")
            print(
                f"  Barra {m_no:2d} ({grupo:21s}): |N| = {f['N']:7.1f} N ({f['N']/1000:5.2f} kN) | "
                + f"|My| (eixo forte) = {f['My']:6.1f} N·m | |Mz| (eixo fraco) = {f['Mz']:6.1f} N·m"
            )
    except Exception as exc:
        print(f"  [!] Aviso ao ler esforços internos: {exc}")
    return forces_by_member


def analyze_v_truss_columns(forces_by_member: dict[int, dict[str, float]]) -> None:
    print(
        "\n=== 4. ESTUDO COMPARATIVO: PILAR ÚNICO Ue 150 vs. COLUNA EM 'V' COM PERFIL U SIMPLES (#14 / 2,00 mm) ==="
    )
    current_col = ColdFormedSectionProps("Ue 150x60x20x2,00 (Atual)", 150, 60, 20, 2.0)
    u100 = ColdFormedSectionProps("U 100x40x2,00 (Chapa 14)", 100, 40, 0, 2.0)
    u75 = ColdFormedSectionProps("U 75x40x2,00 (Chapa 14)", 75, 40, 0, 2.0)

    print("\n--- Propriedades Geométricas e Peso Linear ---")
    for s in (current_col, u100, u75):
        print(
            f"  {s.name:28s}: A = {s.area_cm2:4.2f} cm² | Peso = {s.mass_kg_m:4.2f} kg/m | "
            + f"Ix = {s.ix_cm4:6.2f} cm⁴ (rx={s.rx_cm:4.2f} cm) | "
            + f"Iy = {s.iy_cm4:5.2f} cm⁴ (ry={s.ry_cm:4.2f} cm)"
        )

    # Peso total por conjunto de pilar (h = 2,50 m):
    # - 1 perfil Ue 150x60x20x2,00 de 2,50 m
    # - Coluna em 'V' (2 pernas de ~2,55 m em U simples + travessas): ~5,30 m de perfil U simples
    w_atual = current_col.mass_kg_m * 2.50
    w_v_u100 = u100.mass_kg_m * 5.30
    w_v_u75 = u75.mass_kg_m * 5.30
    print("\n--- Comparativo de Consumo de Aço por Pilar (Altura = 2,50 m) ---")
    print(f"  1x Pilar único {current_col.name}: {w_atual:.1f} kg por pilar ({2*w_atual:.1f} kg nos 2 pilares)")
    print(f"  Coluna em 'V' (2 pernas) com {u100.name}: ~{w_v_u100:.1f} kg por pilar ({2*w_v_u100:.1f} kg nos 2 pilares)")
    print(f"  Coluna em 'V' (2 pernas) com {u75.name}:  ~{w_v_u75:.1f} kg por pilar ({2*w_v_u75:.1f} kg nos 2 pilares)")

    # Verificação de esbeltez e flambagem no plano e fora do plano (AISI S100):
    # Se o pilar é uma treliça/pórtico em 'V' aberto na base (ex.: 40 a 50 cm na base convergindo no topo, ou vice-versa):
    # - No plano do 'V' (eixo X longitudinal da garagem): o momento na base vira binário de tração/compressão nas 2 pernas!
    #   Para um espaçamento médio na base d_base = 0,40 m, N_perna ≈ M_base / d_base + N_total / 2.
    # - Porém, NO PLANO TRANSVERSAL (eixo Y, vão de 2,20 m entre os dois pilares):
    #   O 'V' é plano em X-Z, então para cargas laterais em Y ou instabilidade fora do plano do 'V',
    #   as duas pernas continuam em balanço livre de 2,50 m (K = 2,0 -> L_ef,y = 5,00 m), a menos que haja travamento!
    print("\n--- Análise Estrutural da Solução em 'V' (AISI S100) ---")
    print("  1. Efeito no Plano Longitudinal (Eixo X - plano da viga de 4,0 m):")
    print("     - O pilar em 'V' transforma o momento fletor longitudinal em força axial (binário tração/compressão nas duas pernas).")
    print("     - Porém, você JÁ TEM as mãos-francesas em 'V' (barras 19 e 21) que fazem exatamente esse papel de triangular o pórtico no plano X-Z!")
    print("  2. Ponto Crítico dos Perfis U Simples (sem enrijecedor de borda) na Chapa 14 (2,00 mm):")
    print(f"     - Raio de giração menor (ry) do U 100x40x2,00 = {u100.ry_cm:.2f} cm | U 75x40x2,00 = {u75.ry_cm:.2f} cm.")
    print("     - Pela AISI S100 / NBR 14762, o limite de esbeltez máxima de barras comprimidas é KL/r <= 200.")
    print(f"     - Com ry = {u100.ry_cm:.2f} cm (U 100x40x2,00), o comprimento efetivo máximo permitido sem travamento é:")
    print(f"       L_ef,máx = 200 * {u100.ry_cm:.2f} = {200 * u100.ry_cm:.0f} cm ({2.0 * u100.ry_cm:.2f} m).")
    print(f"     - Com ry = {u75.ry_cm:.2f} cm (U 75x40x2,00), o comprimento efetivo máximo permitido é:")
    print(f"       L_ef,máx = 200 * {u75.ry_cm:.2f} = {200 * u75.ry_cm:.0f} cm ({2.0 * u75.ry_cm:.2f} m).")
    print("     - Logo, para usar U 100x40x2,00 ou U 75x40x2,00 nas pernas do 'V' de 2,50 m de altura, é OBRIGATÓRIO soldar")
    print("       travessas/montantes horizontais ligando as duas pernas do 'V' a cada ~0,80 m a 1,00 m (para travar o eixo fraco ry)")
    print("       E posicionar os perfis U com a alma no plano que resiste à flexão fora do plano do 'V'!")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--girar-maos-francesas",
        action="store_true",
        help="Rotaciona as mãos-francesas (barras 19 e 21) e recalcula o modelo.",
    )
    parser.add_argument(
        "--angulo",
        type=float,
        default=90.0,
        help="Ângulo de rotação beta (em graus) para as mãos-francesas (padrão: 90.0).",
    )
    args = parser.parse_args()

    model = Model(new_model=False, model_name="")
    service = model.clientModel.service

    inspect_brace_orientation(service)

    if args.girar_maos_francesas:
        active_endpoint = connectionGlobals.client.service.get_active_model()
        if active_endpoint.rstrip("/") != model.clientModel.options.location.rstrip("/"):
            raise RuntimeError("O modelo ativo mudou; nenhuma alteração foi realizada.")
        rotate_braces(service, args.angulo)
        inspect_brace_orientation(service)

    ratios = read_steel_design_results(model)
    forces = read_governing_forces(model)
    analyze_v_truss_columns(forces)


if __name__ == "__main__":
    main()
