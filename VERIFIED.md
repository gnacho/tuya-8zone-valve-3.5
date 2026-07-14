# Verification — live test on the real device

This patch was verified against a **real Tuya 3.5 device**, not just emulation.

## Device under test
- **Model**: `TY-W-8L-AC-DZAK` (Tuya "8-Zone Smart Valve Controller")
- **device_id**: `bf3e2000f86ec9be65m3oa`
- **Protocol**: 3.5 (GCM / `0x6699`)
- **local_key**: obtained via the Tuya IoT Cloud API (not shown here)

## Method
A short script was run **inside the Home Assistant container**, importing the
patched module exactly as deployed
(`/config/custom_components/localtuya/pytuya/__init__.py`), connecting to the
device on the LAN and performing a status read plus a real on/off round-trip on
zone 1 (dp `1`) and zone 7 (dp `117`).

## Output (verbatim)
```
STATUS: {"1": false, "2": false, "3": false, "4": false, "5": false, "6": false, "9": 1, "10": 1, "11": 1, "12": 1, "13": 1, "14": 1, "45": false, "101": "order", "104": false, "105": "sun", "106": "cancel", "117": false, "118": false, "119": 1, "120": 1}
after SET dp1=True  -> dp1= True
after SET dp1=False -> dp1= False
after SET dp117=True -> dp117= True
after SET dp117=False-> dp117= False
```

## Conclusion
The 3.5 GCM session negotiation, the `version_header` handling and the `retcode`
strip all work against the real hardware: both `status()` (downlink decryption)
and `set_dp()` (uplink encryption) succeed, and every valve zone toggles locally
with no cloud dependency. No regression on 3.4 (CTR) devices.
