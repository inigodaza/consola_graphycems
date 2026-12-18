# Catálogo de tipos de máquina habituales en una imprenta, con valores
# característicos para proponer al añadir una máquina nueva.
#
# IMPORTANTE: son valores ORIENTATIVOS (inventados a partir de rendimientos
# típicos, redondeados y expresados en ejemplares terminados por día de
# trabajo, ya contando cambios de plancha, lavados y paradas). Cuando haya
# datos reales de GraphyCems se sustituyen en la propia pantalla de Máquinas.
#
# Cada tipo tiene:
#   - capacidad_diaria: ejemplares que produce en un día laborable.
#   - dias_preparacion: días laborables de puesta a punto (calado de
#     planchas, ajuste de registro, cambio de formato) antes de producir.
#   - ejemplo: un modelo conocido del sector, solo como referencia.
TIPOS_MAQUINA = {
    "Offset de pliegos (formato medio)": {
        "capacidad_diaria": 8000, "dias_preparacion": 1, "ejemplo": "Heidelberg Speedmaster SM 52",
    },
    "Offset de pliegos (formato grande)": {
        "capacidad_diaria": 15000, "dias_preparacion": 1, "ejemplo": "Heidelberg Speedmaster XL 106",
    },
    "Offset rotativa": {
        "capacidad_diaria": 60000, "dias_preparacion": 2, "ejemplo": "Manroland Lithoman",
    },
    "Digital (tóner)": {
        "capacidad_diaria": 2500, "dias_preparacion": 0, "ejemplo": "Konica Minolta AccurioPress C14000",
    },
    "Digital (HP Indigo)": {
        "capacidad_diaria": 4000, "dias_preparacion": 0, "ejemplo": "HP Indigo 7900",
    },
    "Plegadora": {
        "capacidad_diaria": 30000, "dias_preparacion": 0, "ejemplo": "Heidelberg Stahlfolder TH 82",
    },
    "Encuadernadora (hotmelt)": {
        "capacidad_diaria": 6000, "dias_preparacion": 1, "ejemplo": "Müller Martini Bolero",
    },
    "Guillotina": {
        "capacidad_diaria": 20000, "dias_preparacion": 0, "ejemplo": "Polar 115",
    },
    "Otra": {
        "capacidad_diaria": 5000, "dias_preparacion": 1, "ejemplo": "",
    },
}
