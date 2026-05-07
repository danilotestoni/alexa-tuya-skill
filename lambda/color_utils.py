# -*- coding: utf-8 -*-
"""
Utilidades de color para la skill de Alexa.
Mapea nombres de colores en español a los parámetros HSV de Tuya.

Tuya usa el formato HSV:
  h: 0-360   (tono)
  s: 0-1000  (saturación)
  v: 10-1000 (valor / brillo en modo color)

Para color blanco la bombilla usa modo "white" con bright_value_v2 (10-1000).
"""

# Mapa de colores: nombre → {mode, h, s}
# El campo "v" (brillo) se aplica dinámicamente según lo que pida el usuario.
_COLOR_MAP = {
    "rojo":     {"mode": "colour", "h": 0,   "s": 1000},
    "roja":     {"mode": "colour", "h": 0,   "s": 1000},
    "carmesí":  {"mode": "colour", "h": 355, "s": 1000},
    "verde":    {"mode": "colour", "h": 120, "s": 1000},
    "esmeralda":{"mode": "colour", "h": 140, "s": 900},
    "azul":     {"mode": "colour", "h": 240, "s": 1000},
    "amarillo": {"mode": "colour", "h": 60,  "s": 1000},
    "amarilla": {"mode": "colour", "h": 60,  "s": 1000},
    "dorado":   {"mode": "colour", "h": 45,  "s": 900},
    "naranja":  {"mode": "colour", "h": 30,  "s": 1000},
    "rosa":     {"mode": "colour", "h": 340, "s": 700},
    "rosado":   {"mode": "colour", "h": 340, "s": 700},
    "rosada":   {"mode": "colour", "h": 340, "s": 700},
    "morado":   {"mode": "colour", "h": 270, "s": 1000},
    "morada":   {"mode": "colour", "h": 270, "s": 1000},
    "violeta":  {"mode": "colour", "h": 275, "s": 900},
    "púrpura":  {"mode": "colour", "h": 290, "s": 1000},
    "purpura":  {"mode": "colour", "h": 290, "s": 1000},
    "cian":     {"mode": "colour", "h": 180, "s": 1000},
    "turquesa": {"mode": "colour", "h": 174, "s": 900},
    "aguamarina": {"mode": "colour", "h": 160, "s": 800},
    "magenta":  {"mode": "colour", "h": 300, "s": 1000},
    "fucsia":   {"mode": "colour", "h": 310, "s": 1000},
    "lima":     {"mode": "colour", "h": 90,  "s": 1000},
    "índigo":   {"mode": "colour", "h": 240, "s": 900},
    "indigo":   {"mode": "colour", "h": 240, "s": 900},
    "coral":    {"mode": "colour", "h": 16,  "s": 690},
    "lavanda":  {"mode": "colour", "h": 240, "s": 400},
    "lila":     {"mode": "colour", "h": 255, "s": 500},
    "blanco":   {"mode": "white"},
    "blanca":   {"mode": "white"},
}

# Brillo por defecto: 50% → 500 en escala Tuya (10-1000)
DEFAULT_BRIGHTNESS_TUYA = 500


def get_color_commands(color_name: str, brightness_pct: int = None) -> list:
    """
    Devuelve la lista de comandos Tuya para aplicar un color y opcionalmente el brillo.

    Args:
        color_name:     Nombre del color en español (ej. "rojo", "azul").
        brightness_pct: Brillo de 1 a 100. Si es None se usa el valor por defecto.

    Returns:
        Lista de dicts {code, value} listos para enviar a Tuya, o None si el color
        no existe en el mapa.
    """
    if not color_name:
        return None

    key = color_name.lower().strip()
    color = _COLOR_MAP.get(key)
    if color is None:
        return None

    tuya_v = _pct_to_tuya(brightness_pct) if brightness_pct is not None else DEFAULT_BRIGHTNESS_TUYA

    if color["mode"] == "colour":
        return [
            {"code": "work_mode",       "value": "colour"},
            {"code": "colour_data_v2",  "value": {"h": color["h"], "s": color["s"], "v": tuya_v}},
        ]

    # Modo blanco
    return [
        {"code": "work_mode",       "value": "white"},
        {"code": "bright_value_v2", "value": tuya_v},
    ]


def get_brightness_commands(brightness_pct: int) -> list:
    """
    Devuelve comandos para cambiar solo el brillo.
    Cambia a modo blanco para garantizar compatibilidad.
    Si el usuario quiere mantener el color actual, debe usar get_color_commands
    con color + brightness.

    Args:
        brightness_pct: Brillo de 1 a 100.
    """
    tuya_v = _pct_to_tuya(brightness_pct)
    return [
        {"code": "work_mode",       "value": "white"},
        {"code": "bright_value_v2", "value": tuya_v},
    ]


def color_exists(color_name: str) -> bool:
    """Comprueba si el nombre de color es reconocido."""
    return color_name.lower().strip() in _COLOR_MAP if color_name else False


def _pct_to_tuya(pct: int) -> int:
    """Convierte un porcentaje 1-100 al rango Tuya 10-1000."""
    pct = max(1, min(100, int(pct)))
    return max(10, int(pct * 10))
