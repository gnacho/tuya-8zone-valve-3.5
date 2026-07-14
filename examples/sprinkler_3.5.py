#!/usr/bin/env python3
"""
Control LOCAL de un irrigador Tuya de 8 zonas con protocolo 3.5 (GCM / 0x6699).

Requiere el modulo `pytuya` parcheado incluido en este repo
(custom_components/localtuya/pytuya/__init__.py). Tambien funciona con
tinytuya si se adapta la API (OutletDevice.set_version(3.5)).

Uso:
    1) Edita HOST / DEVID / KEY / VER con los datos de TU dispositivo.
    2) python3 sprinkler_3.5.py

El script conmuta cada zona (on/off) y muestra el estado real leido del
dispositivo, para verificar que el control local funciona de verdad.

Mapeo de DP del irrigador 8 zonas:
    zona 1..6 -> dp 1..6
    zona 7    -> dp 117
    zona 8    -> dp 118
(maestro de riego en dp 45, segun modelo)
"""
import asyncio
import importlib.util
import json
import os

# ---------------------------------------------------------------------------
# CREDENCIALES: sustituye por las de tu dispositivo.
#   HOST  : IP del dispositivo en tu LAN
#   DEVID : device_id de Tuya (se ve en la app / tuya IoT cloud)
#   KEY   : local_key (16 chars; se obtiene via Tuya IoT Cloud API o cloudcutter)
#   VER   : 3.5 para dispositivos nuevos con cifrado GCM
# ---------------------------------------------------------------------------
HOST = "192.168.1.X"
DEVID = "TU_DEVICE_ID"
KEY = "TU_LOCAL_KEY"
VER = 3.5

# Carga el modulo pytuya parcheado desde la ruta del repo.
HERE = os.path.dirname(os.path.abspath(__file__))
PYTUYA_PATH = os.path.abspath(
    os.path.join(HERE, "..", "custom_components", "localtuya", "pytuya", "__init__.py")
)
spec = importlib.util.spec_from_file_location("pytuya_patched", PYTUYA_PATH)
pt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pt)

# DP de las 8 zonas.
ZONES = [1, 2, 3, 4, 5, 6, 117, 118]


async def main():
    dev = await pt.connect(
        HOST, DEVID, KEY, VER, False, listener=pt.EmptyListener()
    )
    try:
        st = await asyncio.wait_for(dev.status(), 10)
        print("ESTADO INICIAL:", json.dumps(st))
        for dp in ZONES:
            await dev.set_dp(True, dp)
            st = await asyncio.wait_for(dev.status(), 10)
            print("  zona dp%-3s -> %s" % (dp, "ON" if st.get(str(dp)) else "off"))
            await dev.set_dp(False, dp)
            st = await asyncio.wait_for(dev.status(), 10)
            print("  zona dp%-3s -> %s" % (dp, "ON" if st.get(str(dp)) else "off"))
    finally:
        await dev.close()


if __name__ == "__main__":
    asyncio.run(main())
