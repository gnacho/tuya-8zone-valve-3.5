# localtuya 3.5 (GCM / 0x6699) — protocol support for newer Tuya devices

Patch for **localtuya** (Home Assistant integration) adding support for the
Tuya **3.5** protocol, used by recent devices with **GCM** encryption (instead
of the CTR used in 3.1–3.4). Without this patch, 3.5 devices only work via the
cloud and localtuya fails to negotiate the session key.

> Based on `localtuya` 5.2.3 (`github.com/rospogrigio/localtuya`). Respect its
> license; this patch is a contribution to that project (see the original `LICENSE`).

## What it does

Lets you control Tuya 3.5 devices **locally** (LAN, no cloud), e.g. 8-zone
sprinklers, sensors, etc. The 8 zones of the test sprinkler toggle 100% locally
once the patch is applied.

## Tested device

The patch is **generic** for any Tuya 3.5 device (GCM encryption), but it has
been specifically validated with:

- **Model**: `TY-W-8L-AC-DZAK` (Tuya "8-Zone Smart Valve Controller" / 8-zone
  sprinkler, manufacturer Tuya / OEM white-label)
- **device_id**: `bf3e2000f86ec9be65m3oa`
- **Protocol**: 3.5

## The problem

localtuya 5.2.3 only understands up to protocol 3.4 (CRC + CTR). 3.5 devices:

- use command `0x6699` for session-key negotiation (vs `0x0003`),
- derive the session key with **GCM** over the XOR of nonces (not CTR),
- prepend a **version header** (`b"3.5"` + 12 bytes `0x00`) before the encrypted
  payload in `0x6699` frames and in data requests.

## Protocol 3.5 findings (summary)

### Session-key negotiation (`0x6699`)
1. The client sends `0x000A` (hello) and receives the server nonce.
2. The client sends `0x6699` with GCM-encrypted payload:
   `ciphertext = encrypt_gcm(xor(local_nonce, remote_nonce), iv=local_nonce[:12])[12:28]`
3. The resulting session key is used for AES-CTR (3.3-style) for the rest of
   the traffic.

### Version header (version_header)
In 3.5, the payload of `0x6699` frames and data requests is preceded by
`version_header = b"3.5" + 12*b"\x00"` (15 bytes) before GCM. When decoding, it
is stripped if the payload starts with `version_bytes`.

### retcode in 0x6699
The `0x6699` response payload starts with 4 bytes of `retcode` that must be
discarded before decrypting.

## How to apply the patch

### A) Copy the module (quick, for users)
Replace your `config/custom_components/localtuya/pytuya/__init__.py` with the
`custom_components/localtuya/pytuya/__init__.py` file from this repo (make a
backup of the original first).

### B) Patch for contributing (PR)
Apply `pytuya_3.5.patch` on top of the `localtuya` branch:
```bash
cd custom_components/localtuya
patch -p1 < pytuya_3.5.patch
```

### Mandatory extra steps
1. **config_flow.py**: add `"3.5"` to the `vol.In([...])` lists (they had
   `["3.1","3.2","3.3","3.4"]`; change to `["3.1","3.2","3.3","3.4","3.5"]`).
2. **Select 3.5** for the device:
   - If the localtuya UI already shows "3.5" after step 1: reconfigure the
     integration and pick it.
   - Otherwise: edit `.storage/core.config_entries` and change
     `"protocol_version": "3.3"` -> `"3.5"` for the device's entry, then
     restart HA. (Back up `.storage` first.)
3. Restart Home Assistant.

## Example

`examples/sprinkler_3.5.py` connects locally, reads the state and toggles the 8
zones (dp 1-6, 117, 118). Edit HOST/DEVID/KEY/VER with your data.

```bash
python3 examples/sprinkler_3.5.py
```

## 8-zone sprinkler — DP mapping

| Zone | DP |
|------|----|
| 1..6 | 1..6 |
| 7    | 117 |
| 8    | 118 |

(irrigation master on dp 45, model-dependent).

## Notes / warnings

- **This is not flashing.** It gives local control while keeping the stock
  firmware. Cloudcutter does not flash ESPHome/OpenBeken; it only extracts the
  `local_key`. If your goal is to remove the cloud entirely, block the device at
  your router (you already control the traffic) and use it locally with the key
  you already have.
- The `local_key` is obtained via the Tuya IoT Cloud API (client_id/secret) or
  cloudcutter. This repo does NOT include real keys.
- Tested with an 8-zone sprinkler (3.5) and a car charger (3.4); no regression
  on 3.4 (CTR).
- **Device SoC:** this specific 8-zone controller is a **Beken BK7231N (Tuya CBU)
  module, not an ESP32**. Fully-local flashing (if you ever want it) would use
  **OpenBeken** via `ltchiptool`, not ESPHome/esptool. The 3.5 protocol patch
  above is SoC-agnostic and works regardless of the chip.

## Safety automation (optional)

`examples/ha_automation_riego_seguridad.yaml`: on HA startup, if any irrigation
switch is on, it turns it off (prevents unwanted watering after a restart).
Adjust the `entity_id`s to your setup and reload automations.
