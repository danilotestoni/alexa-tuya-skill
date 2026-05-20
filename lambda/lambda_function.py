# -*- coding: utf-8 -*-
"""
Handler principal de la Alexa Custom Skill «Mi Lámpara Smart».

Características:
  - Identifica la lámpara por NOMBRE (no por Device ID hardcodeado).
  - Combina color + brillo en una sola orden.
  - Modo amanecer: sube de amarillo 1 % a 100 % en 10 minutos,
    ejecutado de forma asíncrona (el Lambda se auto-invoca).

Ejemplos:
  «Alexa, abre mi lámpara»
  «pon la lámpara derecha en color rojo al cincuenta por ciento»
  «lámpara derecha modo cine»
  «modo amanecer en la lámpara derecha»
  «enciende la lámpara izquierda»
"""

import json
import logging
import os
import time
from typing import Optional

import boto3

from color_utils import color_exists, get_brightness_commands, get_color_commands
from presets import AVAILABLE_PRESETS, get_preset
from tuya_client import TuyaLampClient

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

# ──────────────────────────────────────────────────────────────────────────────
# Entry point de AWS Lambda
# ──────────────────────────────────────────────────────────────────────────────

def lambda_handler(event: dict, context) -> dict:
    logger.info("Request: %s", json.dumps(event))

    # ── Modo worker de amanecer (invocado asíncronamente por sí mismo) ────────
    if event.get("__sunrise_worker"):
        _run_sunrise_worker(event)
        return {}

    request = event.get("request", {})
    request_type = request.get("type", "")

    if request_type == "LaunchRequest":
        return _launch_response()

    if request_type == "IntentRequest":
        intent = request.get("intent", {})
        return _dispatch_intent(
            intent.get("name", ""),
            intent.get("slots", {}),
            context,
        )

    if request_type == "SessionEndedRequest":
        return _simple_response("", end_session=True)

    return _error_response("Tipo de petición no reconocida.")


# ──────────────────────────────────────────────────────────────────────────────
# Dispatching de intents
# ──────────────────────────────────────────────────────────────────────────────

def _dispatch_intent(name: str, slots: dict, context) -> dict:
    handlers = {
        "TurnOnIntent":      lambda s: _handle_turn_on(s),
        "TurnOffIntent":     lambda s: _handle_turn_off(s),
        "ControlLampIntent": lambda s: _handle_control(s),
        "SetPresetIntent":   lambda s: _handle_preset(s, context),
        "AMAZON.HelpIntent": lambda s: _handle_help(s),
        "AMAZON.StopIntent": lambda s: _handle_stop(s),
        "AMAZON.CancelIntent": lambda s: _handle_stop(s),
    }
    handler = handlers.get(name)
    if handler:
        return handler(slots)
    return _error_response("No reconocí ese comando.")


# ──────────────────────────────────────────────────────────────────────────────
# Handlers de cada intent
# ──────────────────────────────────────────────────────────────────────────────

def _handle_turn_on(slots: dict) -> dict:
    lamp = TuyaLampClient()
    device_name = _slot_value(slots.get("device_name"))
    device_id = lamp.resolve_device(device_name)
    if not device_id:
        return _no_device_response(device_name)
    ok = lamp.turn_on(device_id)
    target = f"la {device_name}" if device_name else "la lámpara"
    speech = f"{target.capitalize()} encendida." if ok else f"No pude encender {target}."
    return _simple_response(speech)


def _handle_turn_off(slots: dict) -> dict:
    lamp = TuyaLampClient()
    device_name = _slot_value(slots.get("device_name"))
    device_id = lamp.resolve_device(device_name)
    if not device_id:
        return _no_device_response(device_name)
    ok = lamp.turn_off(device_id)
    target = f"la {device_name}" if device_name else "la lámpara"
    speech = f"{target.capitalize()} apagada." if ok else f"No pude apagar {target}."
    return _simple_response(speech)


def _handle_control(slots: dict) -> dict:
    lamp         = TuyaLampClient()
    color_name   = _slot_value(slots.get("color"))
    brightness_s = _slot_value(slots.get("brightness"))
    device_name  = _slot_value(slots.get("device_name"))

    brightness: Optional[int] = None
    if brightness_s:
        try:
            brightness = max(1, min(100, int(float(brightness_s))))
        except ValueError:
            brightness = None

    device_id = lamp.resolve_device(device_name)
    if not device_id:
        return _no_device_response(device_name)

    target = f"la {device_name}" if device_name else "la lámpara"

    # ── Color + brillo combinados ─────────────────────────────────────────────
    if color_name and brightness is not None:
        if not color_exists(color_name):
            return _simple_response(f"No reconozco el color {color_name}.")
        commands = get_color_commands(color_name, brightness)
        commands.insert(0, {"code": "switch_led", "value": True})
        ok = lamp.apply_commands(device_id, commands)
        speech = (
            f"Poniendo {target} en color {color_name} al {brightness} por ciento."
            if ok else f"No pude aplicar los cambios en {target}."
        )
        return _simple_response(speech)

    # ── Solo color ────────────────────────────────────────────────────────────
    if color_name:
        if not color_exists(color_name):
            return _simple_response(f"No reconozco el color {color_name}.")
        commands = get_color_commands(color_name)
        commands.insert(0, {"code": "switch_led", "value": True})
        ok = lamp.apply_commands(device_id, commands)
        speech = (
            f"Poniendo {target} en color {color_name}."
            if ok else f"No pude cambiar el color de {target}."
        )
        return _simple_response(speech)

    # ── Solo brillo ───────────────────────────────────────────────────────────
    if brightness is not None:
        commands = get_brightness_commands(brightness)
        ok = lamp.apply_commands(device_id, commands)
        speech = (
            f"Brillo de {target} al {brightness} por ciento."
            if ok else f"No pude cambiar el brillo de {target}."
        )
        return _simple_response(speech)

    # ── No se entendió ningún parámetro ───────────────────────────────────────
    return _ask_response(
        "No entendí qué ajuste aplicar. Prueba con: "
        "pon el color rojo al cincuenta por ciento, o brillo al ochenta.",
        reprompt="¿Qué ajuste quieres?",
    )


def _handle_preset(slots: dict, context) -> dict:
    lamp        = TuyaLampClient()
    preset_name = _slot_value(slots.get("preset"))
    device_name = _slot_value(slots.get("device_name"))

    if not preset_name:
        return _ask_response(
            "No escuché el nombre del modo. "
            "Los modos disponibles son: " + ", ".join(AVAILABLE_PRESETS) + ".",
            reprompt="¿Qué modo quieres activar?",
        )

    preset = get_preset(preset_name)
    if not preset:
        return _simple_response(
            f"No conozco el modo {preset_name}. "
            "Los modos disponibles son: " + ", ".join(AVAILABLE_PRESETS) + "."
        )

    device_id = lamp.resolve_device(device_name)
    if not device_id:
        return _no_device_response(device_name)

    target = f"la {device_name}" if device_name else "la lámpara"

    # ── Modo amanecer: animación asíncrona ───────────────────────────────────
    if preset.get("type") == "sunrise":
        params = preset["sunrise_params"]
        # Apagar la lámpara antes de empezar la animación
        lamp.turn_off(device_id)
        # Auto-invocar este mismo Lambda de forma asíncrona
        _invoke_sunrise_async(
            function_name=context.invoked_function_arn,
            device_id=device_id,
            params=params,
        )
        return _simple_response(
            f"Iniciando modo amanecer en {target}. "
            f"La luz subirá de amarillo al uno por ciento hasta el cien por cien "
            f"en diez minutos."
        )

    # ── Presets normales ──────────────────────────────────────────────────────
    ok = lamp.apply_commands(device_id, preset["commands"])
    speech = (
        f"Activando {preset['description']} en {target}."
        if ok else f"No pude activar el modo {preset_name}."
    )
    return _simple_response(speech)


def _handle_help(_slots: dict) -> dict:
    return _ask_response(
        "Puedo controlar tus lámparas inteligentes por nombre. "
        "Prueba con: enciende la lámpara derecha, "
        "pon la lámpara del salón en color rojo al cincuenta por ciento, "
        "lámpara derecha modo cine, "
        "o modo amanecer en la lámpara izquierda. "
        "¿Qué quieres hacer?",
        reprompt="¿Qué quieres hacer con la lámpara?",
    )


def _handle_stop(_slots: dict) -> dict:
    return _simple_response("Hasta luego.")


# ──────────────────────────────────────────────────────────────────────────────
# Helpers de respuesta
# ──────────────────────────────────────────────────────────────────────────────

def _launch_response() -> dict:
    return _ask_response(
        "¡Hola! Control de lámparas inteligentes listo. "
        "Puedes decirme: enciende la lámpara derecha, "
        "modo cine en la lámpara del salón, "
        "o modo amanecer en la lámpara izquierda.",
        reprompt="¿Qué quieres hacer?",
    )


def _simple_response(speech: str, end_session: bool = True) -> dict:
    return {
        "version": "1.0",
        "response": {
            "outputSpeech": {"type": "PlainText", "text": speech},
            "shouldEndSession": end_session,
        },
    }


def _ask_response(speech: str, reprompt: str) -> dict:
    return {
        "version": "1.0",
        "response": {
            "outputSpeech": {"type": "PlainText", "text": speech},
            "reprompt": {"outputSpeech": {"type": "PlainText", "text": reprompt}},
            "shouldEndSession": False,
        },
    }


def _error_response(message: str) -> dict:
    return _simple_response(message)


def _no_device_response(device_name: Optional[str]) -> dict:
    if device_name:
        return _simple_response(
            f"No encontré ninguna lámpara llamada {device_name}. "
            "Comprueba que el nombre coincide exactamente con el de la app Smart Life, "
            "o configura el mapa de dispositivos en las variables de entorno."
        )
    return _simple_response(
        "No hay ninguna lámpara configurada por defecto. "
        "Di el nombre de la lámpara que quieres controlar."
    )


# ──────────────────────────────────────────────────────────────────────────────
# Animación asíncrona de amanecer
# ──────────────────────────────────────────────────────────────────────────────

def _invoke_sunrise_async(function_name: str, device_id: str, params: dict) -> None:
    """
    Invoca este mismo Lambda de forma asíncrona (fire-and-forget) para que
    ejecute la animación de amanecer sin bloquear la respuesta a Alexa.
    Requiere que la función tenga permiso lambda:InvokeFunction sobre sí misma.
    """
    payload = {
        "__sunrise_worker": True,
        "device_id": device_id,
        **params,
    }
    try:
        boto3.client("lambda").invoke(
            FunctionName=function_name,
            InvocationType="Event",       # asíncrono: no espera respuesta
            Payload=json.dumps(payload).encode(),
        )
        logger.info("Worker de amanecer lanzado para device_id=%s", device_id)
    except Exception:
        logger.exception("No se pudo lanzar el worker de amanecer")


def _run_sunrise_worker(event: dict) -> None:
    """
    Ejecutado asíncronamente. Sube el brillo de amarillo 1 % → 100 %
    de forma gradual para simular un amanecer.

    Parámetros del evento:
      device_id    : ID del dispositivo Tuya
      steps        : número de pasos (defecto 60)
      step_delay_s : segundos entre pasos (defecto 10 → 10 min total)
      h_start      : tono HSV inicial (defecto 50 = amarillo)
      h_end        : tono HSV final   (defecto 55)
      s_start      : saturación inicial (defecto 1000)
      s_end        : saturación final   (defecto 500)
    """
    device_id    = event["device_id"]
    steps        = int(event.get("steps", 60))
    step_delay_s = int(event.get("step_delay_s", 10))
    h_start      = int(event.get("h_start", 50))
    h_end        = int(event.get("h_end", 55))
    s_start      = int(event.get("s_start", 1000))
    s_end        = int(event.get("s_end", 500))

    lamp = TuyaLampClient()

    # Encender antes de empezar la subida
    lamp.turn_on(device_id)
    time.sleep(1)

    for step in range(steps):
        # Progresión lineal 0.0 → 1.0
        progress = step / max(steps - 1, 1)

        # Brillo Tuya: 10 (1 %) → 1000 (100 %)
        brightness = int(10 + progress * 990)

        # Color: interpola entre h_start y h_end, y s_start y s_end
        hue        = int(h_start + progress * (h_end - h_start))
        saturation = int(s_start + progress * (s_end - s_start))

        commands = [
            {"code": "work_mode",      "value": "colour"},
            {"code": "colour_data_v2", "value": {"h": hue, "s": saturation, "v": brightness}},
        ]
        ok = lamp.apply_commands(device_id, commands)
        logger.info(
            "Amanecer paso %d/%d → brillo=%d h=%d s=%d ok=%s",
            step + 1, steps, brightness, hue, saturation, ok,
        )

        if step < steps - 1:
            time.sleep(step_delay_s)


# ──────────────────────────────────────────────────────────────────────────────
# Resolución de slots (prioriza valores resueltos sobre valor bruto)
# ──────────────────────────────────────────────────────────────────────────────

def _slot_value(slot: Optional[dict]) -> Optional[str]:
    """
    Extrae el valor de un slot dando prioridad a las resoluciones de entidad
    (ER_SUCCESS_MATCH) sobre el valor literal reconocido por ASR.
    """
    if not slot:
        return None

    resolutions = (
        slot.get("resolutions", {})
            .get("resolutionsPerAuthority", [])
    )
    for resolution in resolutions:
        if resolution.get("status", {}).get("code") == "ER_SUCCESS_MATCH":
            values = resolution.get("values", [])
            if values:
                return values[0]["value"]["name"]

    raw = slot.get("value")
    return raw.strip() if raw and raw.strip() else None
