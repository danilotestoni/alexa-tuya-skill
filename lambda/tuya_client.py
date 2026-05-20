# -*- coding: utf-8 -*-
"""
Cliente para la API en la nube de Tuya.
Resuelve dispositivos por NOMBRE (como aparecen en Smart Life),
sin necesidad de hardcodear el Device ID.

Cadena de resolución de nombre → Device ID:
  1. TUYA_DEVICE_MAP (JSON env var, sin llamada a API, la más rápida)
  2. API Tuya /iot-03/devices para listar dispositivos del proyecto
  3. Fallback a TUYA_DEFAULT_DEVICE_ID

Variables de entorno en AWS Lambda:
  TUYA_ACCESS_ID           → Access ID del proyecto (platform.tuya.com)
  TUYA_ACCESS_SECRET       → Access Secret del proyecto
  TUYA_REGION              → Región (eu / us / cn / in) — defecto: eu
  TUYA_DEFAULT_DEVICE_ID   → (Opcional) Device ID para comandos sin nombre
  TUYA_DEVICE_MAP          → (Opcional) JSON nombre→id, ej:
                              {\"lampara derecha\":\"bf1a2b...\",\"salon\":\"bf3c4d...\"}
"""

import json
import logging
import os
from typing import Optional

import tinytuya

logger = logging.getLogger(__name__)


class TuyaLampClient:
    """Wrapper sobre tinytuya.Cloud con resolución de dispositivos por nombre."""
    # ------------------------------------------------------------------
    # EJEMPLO de TUYA_DEVICE_MAP para variables de entorno:
    # {
    #   "lámpara dani": "5008067240f520e65d58",
    #   "lámpara lectura": "bfcd153d3a49e9f24ebgvp",
    #   "la cale": "12585108dc4f22a18e61",
    #   "lámpara pequeña": "32770304dc4f22a8c3f8",
    #   "lámpara escritorio": "3665081224a1600263c0",
    #   "calefacción": "bf5cc0374bee2cbb59r5zu",
    #   "lámpara derecha": "500806728cce4e0d30d6",
    #   "lámpara izquierda": "500806725002910f253d",
    #   "lámpara andi": "500806725002910f40cf",
    #   "lámparas aparador": "bf23f3d00599d71738ajdf",
    #   "puerta terraza": "77174375ecfabc340f37",
    #   "puerta principal": "77174375ecfabc340a58"
    # }
    #
    # Pega este JSON como valor de la variable de entorno TUYA_DEVICE_MAP en Lambda.
    # ------------------------------------------------------------------

    def __init__(self):
        self._cloud = tinytuya.Cloud(
            apiRegion=os.environ.get("TUYA_REGION", "eu"),
            apiKey=os.environ["TUYA_ACCESS_ID"],
            apiSecret=os.environ["TUYA_ACCESS_SECRET"],
        )
        self._default_device_id = os.environ.get("TUYA_DEFAULT_DEVICE_ID", "")

        # Mapa estático nombre (minúsculas) → device_id
        raw_map = os.environ.get("TUYA_DEVICE_MAP", "{}")
        try:
            self._device_map: dict = {
                k.lower().strip(): v
                for k, v in json.loads(raw_map).items()
            }
        except (json.JSONDecodeError, AttributeError, TypeError):
            self._device_map = {}

    # ------------------------------------------------------------------
    # Resolución de dispositivos
    # ------------------------------------------------------------------

    def resolve_device(self, name: Optional[str]) -> Optional[str]:
        """
        Devuelve el device_id para el nombre pronunciado por el usuario.
        Sin nombre → usa TUYA_DEFAULT_DEVICE_ID.
        """
        if not name:
            return self._default_device_id or None

        key = name.lower().strip()

        # 1. Mapa estático (sin llamada a API)
        if key in self._device_map:
            return self._device_map[key]
        for map_name, device_id in self._device_map.items():
            if key in map_name or map_name in key:
                return device_id

        # 2. Descubrimiento vía API
        device_id = self._find_by_name_api(key)
        if device_id:
            return device_id

        # 3. Fallback al dispositivo por defecto
        return self._default_device_id or None

    def _find_by_name_api(self, name_lower: str) -> Optional[str]:
        """Busca el dispositivo por nombre usando la API Tuya."""
        try:
            # Usar el método getdevices() de tinytuya, más compatible
            devices = self._cloud.getdevices()
            for device in devices:
                device_name = device.get("name", "").lower().strip()
                if name_lower in device_name or device_name in name_lower:
                    logger.info("Dispositivo '%s' → id: %s", device_name, device.get("id"))
                    return device.get("id")
        except Exception:
            logger.exception("Error en descubrimiento de dispositivos por API")
        return None

    # ------------------------------------------------------------------
    # Operaciones de control
    # ------------------------------------------------------------------

    def turn_on(self, device_id: str) -> bool:
        return self._send(device_id, [{"code": "switch_led", "value": True}])

    def turn_off(self, device_id: str) -> bool:
        return self._send(device_id, [{"code": "switch_led", "value": False}])

    def apply_commands(self, device_id: str, commands: list) -> bool:
        """
        Envía múltiples comandos en una sola llamada, permitiendo combinar
        color + brillo simultáneamente (lo que las rutinas de Alexa no permiten).
        """
        return self._send(device_id, commands)

    # ------------------------------------------------------------------
    # Privado
    # ------------------------------------------------------------------

    def _send(self, device_id: str, commands: list) -> bool:
        logger.info("Enviando a %s: %s", device_id, commands)
        try:
            result = self._cloud.sendcommand(device_id, {"commands": commands})
            logger.info("Respuesta Tuya: %s", result)
            return bool(result and result.get("success", False))
        except Exception:
            logger.exception("Error al comunicarse con la API de Tuya")
            return False
