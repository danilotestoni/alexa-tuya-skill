# -*- coding: utf-8 -*-
"""
Utilidad LOCAL para descubrir los dispositivos de tu cuenta Tuya.
Ejecutar UNA VEZ en tu máquina para obtener los Device IDs y nombres.

Uso:
    pip install tinytuya
    python find_devices.py

La salida muestra el nombre y el ID de cada dispositivo. Copia esos datos
para configurar la variable de entorno TUYA_DEVICE_MAP en AWS Lambda:

    TUYA_DEVICE_MAP = {"lampara derecha": "bf1a2b3c...", "salon": "bf4d5e6f..."}

IMPORTANTE: No incluyas credenciales en este script. Introdúcelas cuando
el script las pida por consola, o usa variables de entorno de tu sistema.
"""

import json
import os

import tinytuya


def main():
    access_id     = os.environ.get("TUYA_ACCESS_ID")     or input("Access ID    : ").strip()
    access_secret = os.environ.get("TUYA_ACCESS_SECRET") or input("Access Secret: ").strip()
    region        = os.environ.get("TUYA_REGION")        or input("Región (eu/us/cn/in) [eu]: ").strip() or "eu"

    print(f"\nConectando a la región '{region}'...\n")

    cloud = tinytuya.Cloud(
        apiRegion=region,
        apiKey=access_id,
        apiSecret=access_secret,
    )

    # Descubrimiento clásico compatible con todas las versiones de tinytuya
    devices = cloud.getdevices() or []

    if not devices:
        print("No se encontraron dispositivos. Comprueba las credenciales y la región.")
        return

    print(f"{'NOMBRE':<35}  {'DEVICE ID':<25}  CATEGORÍA")
    print("-" * 75)
    device_map = {}
    for d in devices:
        name     = d.get("name", "—")
        dev_id   = d.get("id", "—")
        category = d.get("category", "—")
        print(f"{name:<35}  {dev_id:<25}  {category}")
        device_map[name.lower()] = dev_id

    print("\n\nCopia esto como valor de TUYA_DEVICE_MAP en las variables de entorno de Lambda:")
    print(json.dumps(device_map, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
