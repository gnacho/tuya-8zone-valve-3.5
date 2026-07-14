# localtuya 3.5 (GCM / 0x6699) — soporte de protocolo para dispositivos Tuya nuevos

Versión en castellano de `README.md`.

Parche para **localtuya** (integracion de Home Assistant) que anade soporte al
protocolo **3.5** de Tuya, usado por dispositivos recientes con cifrado **GCM**
(en lugar del CTR de las versiones 3.1-3.4). Sin este parche, los dispositivos
3.5 solo funcionan en la nube y localtuya falla al negociar la clave de sesion.

> Basado en `localtuya` 5.2.3 (`github.com/rospogrigio/localtuya`). Respeta su
> licencia; este parche es aportacion a ese proyecto (ver `LICENSE` original).

## Que hace

Permite controlar **en local** (LAN, sin nube) dispositivos Tuya 3.5, p.ej.
irrigadores de 8 zonas, sensores, etc. Las 8 zonas del irrigador de prueba se
conmutan de forma 100% local tras aplicar el parche.

## Dispositivo de prueba

El parche es **generico** para cualquier dispositivo Tuya 3.5 (cifrado GCM), pero
se ha validado concreto con:

- **Modelo**: `TY-W-8L-AC-DZAK` (Tuya "8-Zone Smart Valve Controller" / irrigador
  de 8 zonas, fabricante Tuya / OEM white-label)
- **device_id**: `bf3e2000f86ec9be65m3oa`
- **Protocolo**: 3.5

## El problema

localtuya 5.2.3 solo entiende hasta el protocolo 3.4 (CRC + CTR). Los equipos
3.5:

- usan el comando `0x6699` para la negociacion de clave de sesion (vs `0x0003`),
- derivan la clave de sesion con **GCM** sobre el XOR de nonces (no CTR),
- anaden una **cabecera de version** (`b"3.5"` + 12 bytes `0x00`) delante del
  payload cifrado en los frames `0x6699` y en las peticiones de datos.

## Hallazgos del protocolo 3.5 (resumen)

### Negociacion de clave de sesion (`0x6699`)
1. El cliente envia `0x000A` (hello) y recibe el nonce del servidor.
2. El cliente envia `0x6699` con payload GCM cifrado:
   `ciphertext = encrypt_gcm(xor(local_nonce, remote_nonce), iv=local_nonce[:12])[12:28]`
3. La clave de sesion resultante se usa para AES-CTR (estilo 3.3) en el resto
   del trafico.

### Cabecera de version (version_header)
En 3.5, el payload de los frames `0x6699` y de las peticiones de datos va
precedido de `version_header = b"3.5" + 12*b"\x00"` (15 bytes) antes del GCM.
Al decodificar se elimina si el payload empieza por `version_bytes`.

### retcode en 0x6699
El payload de respuesta `0x6699` lleva 4 bytes de `retcode` al inicio que hay
que descartar antes de desencriptar.

## Como aplicar el parche

### A) Copiar el modulo (rapido, para usuarios)
Sustituye tu `config/custom_components/localtuya/pytuya/__init__.py` por el
archivo `custom_components/localtuya/pytuya/__init__.py` de este repo
(haz backup del original primero).

### B) Parcheo para contribuir (PR)
Aplica `pytuya_3.5.patch` sobre la rama de `localtuya`:
```bash
cd custom_components/localtuya
patch -p1 < pytuya_3.5.patch
```

### Pasos adicionales obligatorios
1. **config_flow.py**: anade `"3.5"` a las listas `vol.In([...])` (habia
   `["3.1","3.2","3.3","3.4"]`; dejalo `["3.1","3.2","3.3","3.4","3.5"]`).
2. **Seleccionar 3.5** para el dispositivo:
   - Si la UI de localtuya ya muestra "3.5" tras el paso 1: reconfigura la
     integracion y eligelo.
   - Si no: edita `.storage/core.config_entries` y cambia
     `"protocol_version": "3.3"` -> `"3.5"` para la entrada del dispositivo,
     y reinicia HA. (Haz backup de `.storage` antes.)
3. Reinicia Home Assistant.

## Ejemplo

`examples/sprinkler_3.5.py` conecta en local, lee el estado y conmuta las 8
zonas (dp 1-6, 117, 118). Edita HOST/DEVID/KEY/VER con tus datos.

```bash
python3 examples/sprinkler_3.5.py
```

## Irrigador 8 zonas — mapeo de DP

| Zona | DP |
|------|----|
| 1..6 | 1..6 |
| 7    | 117 |
| 8    | 118 |

(maestro de riego en dp 45, segun modelo).

## Notas / advertencias

- **No es flasheo.** Esto da control local conservando el firmware de fabrica.
  Cloudcutter no flashea ESPHome/OpenBeken; solo extrae la `local_key`. Si tu
  objetivo es eliminar la nube del todo, bloquea el dispositivo en el router
  (ya controlas el trafico) y usalo en local con la clave que ya tienes.
- El `local_key` se obtiene via Tuya IoT Cloud API (client_id/secret) o
  cloudcutter. Este repo NO incluye claves reales.
- Probado con un irrigador 8 zonas (3.5) y un cargador (3.4); sin regresion en
   3.4 (CTR).
- **SoC del dispositivo:** este controlador de 8 zonas concreto lleva un modulo
   **Beken BK7231N (Tuya CBU), NO un ESP32**. Si algun dia quisieras flasheo 100%
   local, la via es **OpenBeken** con `ltchiptool`, no ESPHome/esptool. El parche
   de protocolo 3.5 de arriba es agnostic al SoC y funciona sea cual sea el chip.

## Automatizacion de seguridad (opcional)

`examples/ha_automation_riego_seguridad.yaml`: al arrancar HA, si algun riego
esta encendido lo apaga (evita riego no deseado tras un reinicio). Ajusta los
`entity_id` a tu instalacion y recarga automatizaciones.
