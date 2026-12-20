#!/usr/bin/env python3
"""Check what the patch claims, against the patched module itself.

Applying cleanly only says the hunks still line up. This loads the patched
pytuya and exercises the protocol 3.5 path: a 0x6699 frame packed and unpacked
again, the GCM round trip, and the two failures GCM is chosen for in the first
place, a tampered ciphertext and a tampered header.

Takes the patched file as its only argument, so it runs against a tree the
patch has just been applied to rather than carrying a copy of it.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

KEY = b"0123456789abcdef"  # 16 bytes, as a real local_key is


def load(path: Path):
    spec = importlib.util.spec_from_file_location("pytuya_patched", path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_constants(pytuya) -> None:
    assert pytuya.PROTOCOL_VERSION_BYTES_35 == b"3.5"
    assert pytuya.PROTOCOL_35_HEADER == b"3.5" + 12 * b"\x00"
    assert len(pytuya.PROTOCOL_35_HEADER) == 15
    assert pytuya.PREFIX_6699_BIN == b"\x00\x00\x66\x99"
    assert pytuya.SUFFIX_6699_BIN == b"\x00\x00\x99\x66"


def test_gcm_round_trip(pytuya) -> None:
    cipher = pytuya.AESCipher(KEY)
    payload = json.dumps({"dps": {"1": True}}).encode()
    header = b"additional authenticated data"

    enc = cipher.encrypt_gcm(payload, iv=True, header=header)
    assert len(enc) == 12 + len(payload) + 16, "expected iv(12) + ciphertext + tag(16)"
    # tag passed explicitly: without it decrypt_gcm takes its documented
    # unauthenticated CTR path, which would pass this assertion for the wrong
    # reason.
    assert (
        cipher.decrypt_gcm(enc[12:-16], iv=enc[:12], tag=enc[-16:], header=header)
        == payload
    )


def test_gcm_rejects_tampering(pytuya) -> None:
    """The reason 3.5 uses GCM rather than CTR plus a CRC.

    The tag is passed explicitly in every case: decrypt_gcm falls back to
    unauthenticated CTR when tag is None, by design and documented, so a test
    that omitted it would prove the opposite of what it set out to.
    """
    cipher = pytuya.AESCipher(KEY)
    payload = b'{"dps":{"1":true}}'
    header = b"aad"
    enc = cipher.encrypt_gcm(payload, iv=True, header=header)
    iv, ciphertext, tag = enc[:12], enc[12:-16], enc[-16:]

    # Sanity: the untampered frame decrypts, so a rejection below means the
    # tampering was caught and not that the arguments were wrong.
    assert cipher.decrypt_gcm(ciphertext, iv, tag=tag, header=header) == payload

    bad_ciphertext = bytearray(ciphertext)
    bad_ciphertext[0] ^= 0x01
    bad_tag = bytearray(tag)
    bad_tag[0] ^= 0x01

    cases = {
        "tampered ciphertext": (bytes(bad_ciphertext), iv, tag, header),
        "tampered tag": (ciphertext, iv, bytes(bad_tag), header),
        "tampered additional data": (ciphertext, iv, tag, b"aae"),
    }
    for case, (enc_arg, iv_arg, tag_arg, header_arg) in cases.items():
        try:
            cipher.decrypt_gcm(enc_arg, iv_arg, tag=tag_arg, header=header_arg)
        except Exception:  # noqa: BLE001 - any rejection is the point
            continue
        raise AssertionError(f"{case} was accepted")


def test_6699_frame_round_trip(pytuya) -> None:
    """Packed and unpacked again, as a frame coming back from the device.

    The two are not inverses and should not be expected to be: a 0x6699 frame
    from a device starts its encrypted body with a 4-byte return code, and
    unpack_message strips it. So the body is built the way a device sends it,
    and what comes out is everything after that return code.
    """
    body = pytuya.PROTOCOL_35_HEADER + b'{"dps":{"1":false}}'
    payload = b"\x00\x00\x00\x00" + body
    msg = pytuya.TuyaMessage(
        seqno=7,
        cmd=pytuya.CONTROL_NEW,
        retcode=0,
        payload=payload,
        crc=None,
        crc_good=True,
    )

    packed = pytuya.pack_message(msg, hmac_key=KEY, prefix_value=pytuya.PREFIX_6699_VALUE)
    assert packed[:4] == pytuya.PREFIX_6699_BIN, "frame does not start with the 6699 prefix"
    assert packed[-4:] == pytuya.SUFFIX_6699_BIN, "frame does not end with the 6699 suffix"

    unpacked = pytuya.unpack_message(
        packed, hmac_key=KEY, header=None, no_retcode=False
    )
    assert unpacked.seqno == msg.seqno, (unpacked.seqno, msg.seqno)
    assert unpacked.cmd == msg.cmd, (unpacked.cmd, msg.cmd)
    assert unpacked.payload == body, unpacked.payload
    assert unpacked.crc_good


def main() -> int:
    if len(sys.argv) != 2:
        print(f"usage: {sys.argv[0]} <path to patched pytuya/__init__.py>", file=sys.stderr)
        return 2

    pytuya = load(Path(sys.argv[1]))
    tests = [value for name, value in sorted(globals().items()) if name.startswith("test_")]
    for test in tests:
        test(pytuya)
        print(f"ok   {test.__name__}")
    print(f"\n{len(tests)} checks passed against {sys.argv[1]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
