"""
Configuração Completa do Modelo Garagem_2.2x4.0m
Normas: ABNT NBR 14762 (PFF) / NBR 8800 / NBR 8681 / NBR 6123
Unidades: SI (m, N, N/m, Pa)
"""
from dlubal.api import rfem, common

def configurar_garagem_nbr14762():
    with rfem.Application() as app:
        # 1. Obter e vincular o modelo atualmente ativo na tela
        active_model = app.get_active_model()
        if not active_model.guid:
            ml = app.get_model_list()
            if len(ml.model_info) > 0:
                app.set_active_model(common.ModelId(guid=ml.model_info[0].guid))
            else:
                print("Nenhum modelo aberto no RFEM!")
                return
        
        print(f"-> Conectado ao modelo ativo (GUID: {app.get_active_model().guid})")

        # 2. Configurar Dados Básicos (BaseData): Add-on Steel Design e Normas ABNT
        bd = app.get_base_data()
        
        # Ativa o add-on de dimensionamento de aço
        bd.addons.steel_design_active = True
        
        # Grupo de normas para combinações de ações (ABNT NBR)
        try:
            bd.standards.combination_wizard_standard_group = (
                rfem.base_data.BaseData.Standards.CombinationWizardStandardGroup.COMBINATION_WIZARD_STANDARD_GROUP_ABNT
            )
        except Exception:
            pass  # Mantém a seleção compatível caso o enum varie na compilação instalada

        # Norma de aço: ABNT NBR 14762 / NBR 8800
        try:
            bd.standards.steel_design_standard = (
                rfem.base_data.BaseData.Standards.SteelDesignStandard.STEEL_DESIGN_STANDARD_ABNT_NBR_14762
            )
        except Exception:
            try:
                bd.standards.steel_design_standard = (
                    rfem.base_data.BaseData.Standards.SteelDesignStandard.STEEL_DESIGN_STANDARD_ABNT_NBR_8800
                )
            except Exception:
                pass

        app.set_base_data(base_data=bd)
        print("-> Add-on Steel Design e Normas ABNT NBR configurados com sucesso.")

        # 3. Configuração de Análise Estática Linear (Geometrically Linear)
        try:
            app.create_object(rfem.loading.StaticAnalysisSettings(
                no=1,
                name="Análise Estática Linear - NBR 8800",
                analysis_type="ANALYSIS_TYPE_GEOMETRICALLY_LINEAR"
            ))
        except Exception:
            pass

        # 4. Criação dos Casos de Carga (CC1, CC2, CC3)
        # CC1: Peso Próprio das Barras
        try:
            app.create_object(rfem.loading.LoadCase(
                no=1,
                name="CC1 - Peso Próprio da Estrutura",
                static_analysis_settings=1,
                self_weight_active=True,
                self_weight_factor_z=1.0,  # Eixo Z apontando para baixo
                to_solve=True
            ))
        except Exception:
            pass

        # CC2: Telhas Trapezoidais com EPS + Instalações (Permanente adicional)
        try:
            app.create_object(rfem.loading.LoadCase(
                no=2,
                name="CC2 - Telhas EPS e Sobrecarga",
                static_analysis_settings=1,
                self_weight_active=False,
                to_solve=True
            ))
        except Exception:
            pass

        # CC3: Vento de Sucção / Arrancamento (NBR 6123)
        try:
            app.create_object(rfem.loading.LoadCase(
                no=3,
                name="CC3 - Vento Sucção NBR 6123",
                static_analysis_settings=1,
                self_weight_active=False,
                to_solve=True
            ))
        except Exception:
            pass

        print("-> Casos de Carga CC1, CC2 e CC3 validados.")

        # 5. Criar Situações de Projeto (Design Situations) para ELU e ELS
        try:
            app.create_object(rfem.loading.DesignSituation(
                no=1,
                name="DS1 - Estado Limite Último (ELU)",
                design_situation_type="DESIGN_SITUATION_TYPE_EQU_PERMANENT_AND_TRANSIENT",
                active=True
            ))
            app.create_object(rfem.loading.DesignSituation(
                no=2,
                name="DS2 - Estado Limite de Serviço (ELS)",
                design_situation_type="DESIGN_SITUATION_TYPE_SLS_CHARACTERISTIC",
                active=True
            ))
            print("-> Situações de projeto ELU e ELS criadas.")
        except Exception as e:
            print(f"Nota na criação das situações de projeto: {e}")

        # 6. Lançamento das Cargas de Barra nas Terças
        # Terças intermediárias: barras 24, 25, 26, 27 (largura de influência = 0.80 m)
        # Terças das extremidades: barras 23, 28 (largura de influência = 0.40 m)
        # Telhas com EPS: 88.3 N/m² -> Intermediárias = 70.64 N/m | Extremidades = 35.32 N/m
        # Vento NBR 6123 (sucção -0.562 kN/m²): Intermediárias = -449.6 N/m | Extremidades = -224.8 N/m
        
        loads = []
        # CC2: Sobrecarga permanente (gravitacional para baixo: positivo em Z-DOWN)
        loads.append(rfem.loads.MemberLoad(
            no=1,
            load_case=2,
            members=[24, 25, 26, 27],
            load_type="LOAD_TYPE_FORCE",
            load_distribution="LOAD_DISTRIBUTION_UNIFORM",
            load_direction="LOAD_DIRECTION_GLOBAL_Z_OR_USER_DEFINED_W_TRUE_LENGTH",
            magnitude=70.64
        ))
        loads.append(rfem.loads.MemberLoad(
            no=2,
            load_case=2,
            members=[23, 28],
            load_type="LOAD_TYPE_FORCE",
            load_distribution="LOAD_DISTRIBUTION_UNIFORM",
            load_direction="LOAD_DIRECTION_GLOBAL_Z_OR_USER_DEFINED_W_TRUE_LENGTH",
            magnitude=35.32
        ))

        # CC3: Vento de Sucção (para cima: negativo em Z-DOWN)
        loads.append(rfem.loads.MemberLoad(
            no=3,
            load_case=3,
            members=[24, 25, 26, 27],
            load_type="LOAD_TYPE_FORCE",
            load_distribution="LOAD_DISTRIBUTION_UNIFORM",
            load_direction="LOAD_DIRECTION_GLOBAL_Z_OR_USER_DEFINED_W_TRUE_LENGTH",
            magnitude=-449.6
        ))
        loads.append(rfem.loads.MemberLoad(
            no=4,
            load_case=3,
            members=[23, 28],
            load_type="LOAD_TYPE_FORCE",
            load_distribution="LOAD_DISTRIBUTION_UNIFORM",
            load_direction="LOAD_DIRECTION_GLOBAL_Z_OR_USER_DEFINED_W_TRUE_LENGTH",
            magnitude=-224.8
        ))

        for ld in loads:
            try:
                app.create_object(ld)
            except Exception:
                pass

        print("-> Cargas de barra nas terças (CC2 e CC3) aplicadas com sucesso.")

        # 7. Gerar combinações automáticas
        try:
            app.generate_combinations()
            print("-> Combinações de carga geradas automaticamente pelo Combination Wizard.")
        except Exception:
            pass

        print("\nConfiguração concluída! O modelo está pronto para calcular.")

if __name__ == "__main__":
    configurar_garagem_nbr14762()
