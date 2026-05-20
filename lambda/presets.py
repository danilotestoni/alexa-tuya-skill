# -*- coding: utf-8 -*-
"""
Modos preestablecidos para la lámpara.
Cada preset es una combinación de comandos Tuya que se aplican a la vez,
lo que soluciona la limitación de las rutinas de Alexa que solo permiten
un ajuste por acción.
"""

from typing import Optional


# Formato de preset:
#   "description": texto para respuesta de voz
#   "commands":    lista de dicts {code, value} para la API de Tuya
_PRESETS = {
    "cine": {
        "description": "modo cine",
        "commands": [
            {"code": "switch_led",      "value": True},
            {"code": "work_mode",       "value": "colour"},
            # Naranja cálido muy tenue: perfecto para no molestar viendo películas
            {"code": "colour_data_v2",  "value": {"h": 20, "s": 800, "v": 120}},
        ],
    },
    "relax": {
        "description": "modo relax",
        "commands": [
            {"code": "switch_led",      "value": True},
            {"code": "work_mode",       "value": "colour"},
            # Ámbar suave al 30%
            {"code": "colour_data_v2",  "value": {"h": 35, "s": 600, "v": 300}},
        ],
    },
    "trabajo": {
        "description": "modo trabajo",
        "commands": [
            {"code": "switch_led",      "value": True},
            {"code": "work_mode",       "value": "white"},
            # Blanco frío brillante para concentración
            {"code": "bright_value_v2", "value": 900},
            {"code": "temp_value_v2",   "value": 800},
        ],
    },
    "fiesta": {
        "description": "modo fiesta",
        "commands": [
            {"code": "switch_led",      "value": True},
            {"code": "work_mode",       "value": "colour"},
            # Magenta intenso al 80%
            {"code": "colour_data_v2",  "value": {"h": 300, "s": 1000, "v": 800}},
        ],
    },
    "romántico": {
        "description": "modo romántico",
        "commands": [
            {"code": "switch_led",      "value": True},
            {"code": "work_mode",       "value": "colour"},
            # Rojo rosado muy tenue
            {"code": "colour_data_v2",  "value": {"h": 350, "s": 900, "v": 180}},
        ],
    },
    "despertar": {
        "description": "modo amanecer",
        # type=sunrise: la subida de brillo se ejecuta asincrónicamente en Lambda.
        # No usa 'commands'; el handler invoca el worker de amanecer.
        "type": "sunrise",
        "sunrise_params": {
            "steps": 60,          # Número de pasos: 60 × 10 s = 10 minutos
            "step_delay_s": 10,   # Segundos entre pasos
            "h_start": 50,        # Amarillo (el usuario pidió color amarillo)
            "h_end": 55,          # Amarillo ligeramente más cálido al final
            "s_start": 1000,      # Saturación máxima al inicio
            "s_end": 500,         # Ligeramente desaturado al llegar al 100%
        },
    },
    "noche": {
        "description": "modo noche",
        "commands": [
            {"code": "switch_led",      "value": True},
            {"code": "work_mode",       "value": "colour"},
            # Rojo muy tenue al 5%: no activa los bastones de la retina
            {"code": "colour_data_v2",  "value": {"h": 0, "s": 1000, "v": 50}},
        ],
    },
    "lectura": {
        "description": "modo lectura",
        "commands": [
            {"code": "switch_led",      "value": True},
            {"code": "work_mode",       "value": "white"},
            # Blanco neutro al 70%: sin exceso ni escasez de luz
            {"code": "bright_value_v2", "value": 700},
            {"code": "temp_value_v2",   "value": 500},
        ],
    },
}

# Alias de sinónimos al nombre canónico
_ALIASES = {
    "película":    "cine",
    "pelicula":    "cine",
    "relajado":    "relax",
    "tranquilo":   "relax",
    "relajante":   "relax",
    "oficina":     "trabajo",
    "estudio":     "trabajo",
    "concentración": "trabajo",
    "celebración": "fiesta",
    "party":       "fiesta",
    "romantico":   "romántico",
    "romance":     "romántico",
    "cena":        "romántico",
    "mañana":      "despertar",
    "amanecer":    "despertar",
    "buenos días": "despertar",
    "dormir":      "noche",
    "nocturno":    "noche",
    "buenas noches": "noche",
    "leer":        "lectura",
    "libro":       "lectura",
}

# Lista de presets disponibles para el mensaje de ayuda
AVAILABLE_PRESETS = list(_PRESETS.keys())


def get_preset(name: str) -> Optional[dict]:
    """
    Devuelve el preset (description + commands) para el nombre dado,
    resolviendo aliases. Devuelve None si no existe.
    """
    if not name:
        return None
    key = name.lower().strip()
    canonical = _ALIASES.get(key, key)
    return _PRESETS.get(canonical)
