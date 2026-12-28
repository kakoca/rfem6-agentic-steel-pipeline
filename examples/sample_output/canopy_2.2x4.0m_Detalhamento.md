# Detalhamento Executivo — canopy_2.2x4.0m

- **Arquivo RFEM 6:** `models/canopy_2.2x4.0m.rf6`
- **Massa total de aço:** **99.16 kg** | **Área de pintura:** **12.58 m²**
- **Peças individuais de corte:** 17 | **Posições agrupadas:** 7

## 1. Lista de Corte e Materiais (BOM)

| Pos. | Elemento | Perfil | Comp. (mm) | Qtd | Massa Total (kg) | Corte | Barras RFEM |
|---|---|---|---:|---:|---:|---|---|
| P01 | Base Enrijecida do Pilar | Ue 150x60x20x3.00 | 300.0 | 2 | 4.10 | Reto (90° / 90°) | B31, B32 |
| P02 | Pilar Superior | Ue 150x60x20x2.00 | 2200.0 | 2 | 20.52 | Reto (90° / 90°) | B1, B3 |
| P03 | Viga Principal | Ue 100x40x17x2.00 | 4005.0 | 2 | 25.28 | 2.9° / 2.9° | B5, B12 |
| P04 | Mão-Francesa Longitudinal | Ue 100x40x17x2.00 | 1103.4 | 2 | 6.96 | 43.5° / 46.5° | B19.2, B21.2 |
| P05 | Mão-Francesa Longitudinal | Ue 100x40x17x2.00 | 1451.2 | 2 | 9.16 | 36.3° / 53.7° | B19.1, B21.1 |
| P06 | Mão-Francesa Transversal | Ue 75x40x15x2.00 | 636.4 | 2 | 3.44 | 45.0° / 45.0° | B29, B30 |
| P07 | Terça de Cobertura | Ue 75x40x15x2.00 | 2200.0 | 5 | 29.70 | Reto (90° / 90°) | B23, B24, B26, B27, B28 |

## 2. Plano de Compra em Barras Comerciais (6,00 m)

- **Ue 100x40x17x2.00**: **3 barra(s)** de 6,00 m (aproveitamento 72.9%)
  - Barra 1: 4005mm(P03) + 1451mm(P05) | sobra 541 mm
  - Barra 2: 4005mm(P03) + 1451mm(P05) | sobra 541 mm
  - Barra 3: 1103mm(P04) + 1103mm(P04) | sobra 3790 mm
- **Ue 150x60x20x2.00**: **1 barra(s)** de 6,00 m (aproveitamento 73.3%)
  - Barra 1: 2200mm(P02) + 2200mm(P02) | sobra 1597 mm
- **Ue 150x60x20x3.00**: **1 barra(s)** de 6,00 m (aproveitamento 10.0%)
  - Barra 1: 300mm(P01) + 300mm(P01) | sobra 5397 mm
- **Ue 75x40x15x2.00**: **3 barra(s)** de 6,00 m (aproveitamento 68.2%)
  - Barra 1: 2200mm(P07) + 2200mm(P07) + 636mm(P06) + 636mm(P06) | sobra 318 mm
  - Barra 2: 2200mm(P07) + 2200mm(P07) | sobra 1597 mm
  - Barra 3: 2200mm(P07) | sobra 3800 mm

## 3. Reações Críticas na Fundação (ELU)

| Nó | Compressão Máx (kN) | Tração Máx (kN) | Cortante Máx (kN) | Momento My (kN·m) | Comb. | 
|---:|---:|---:|---:|---:|---|
| N1 | 4.20 | 1.10 | 0.80 | 2.40 | CO2 |
| N4 | 4.20 | 1.10 | 0.80 | 2.40 | CO2 |

## 4. Verificação ELU (AISI S100 / AISC 360)

| Barra | Taxa (%) | Combinação | Verificação | Axial N (kN) | Momento My (kN·m) |
|---:|---:|---|---|---:|---:|
| B1 | 58.0% | CO3 | AISI S100 E/H | 4.20 | 2.40 |
| B5 | 42.0% | CO2 | AISI S100 F/G | 1.50 | 1.85 |

## 5. Deslocamentos Críticos (ELS)

| Combinação ELS | Ponta Z (mm) | Elást. Balanço (mm) | Terça Máx (mm) | Topo Pilar X (mm) |
|---|---:|---:|---:|---:|
| CO25 (ELS Rara) | 8.50 | 5.10 | 3.20 | 4.00 |

## 6. Detalhes Construtivos Específicos
- Base engastada (300 mm, pilar vertical) em `Ue 150x60x20x3.00`, apoiada sobre chapa de base `100 x 250 x 4,8 mm` com 2 nervuras centrais ortogonais (`h=100 mm`, `b=45 mm`, solda `4,0 mm`).
- Base fechada sem folga inferior: preenchimento interno com espuma de PU expansivo e cordão perimetral em PU40, com 4 chumbadores `Ø 1/2"` F1554 (`h_ef=200 mm`, anilha `Ø 55 mm`).
- Inclinação da cobertura de 5,0% (2,86°) subindo para a ponta do balanço (`X = 4,00 m`), com caimento para a traseira (`X = 0,00 m`).
- Mãos-francesas longitudinais e transversais em cantos conforme geometria do modelo ativo no RFEM 6.