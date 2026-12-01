"""Low-level BLE protocol codec for Growatt portable power stations.

Two wire formats exist:

* v7 (e.g. VITA 500 PRO): header word 0 = frame length, version 0x0007,
  payload AES-CBC encrypted.
* v5 (e.g. Infinity 2000 Pro, GATT FF02 reads "GRT3"): header word 0 = 0x0001,
  version 0x0005, payload XOR-masked with the ASCII string "Growatt". The key
  request carries a 32-char token instead of the v7 shared secret.

v5 was reverse-engineered from a btsnoop capture of the official app talking
to an Infinity 2000 Pro. The inner layout (data area, Modbus payload, CRC) is
identical in both formats. PROTOCOL selects the wire format.

This module intentionally has no Home Assistant / bleak dependency so it can be
unit-tested on its own.
"""

from __future__ import annotations

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from .const import (
    AES_IV,
    AES_KEY,
    DATALOG_SN,
    DEVICE_ADDRESS,
    SECRET_KEY_PARAM_NO,
    SECRET_KEY_VALUE,
)

# Wire format: 5 (XOR "Growatt") or 7 (AES). Infinity 2000 Pro needs 5.
PROTOCOL = 5

FUN_MODBUS = 0x17
FUN_SETTING = 0x18

# Modbus function codes inside the payload
FC_READ = 0x04
FC_READ_HOLDING = 0x03
FC_WRITE = 0x06

# v5 constants (from a captured app session)
V5_XOR_KEY = b"Growatt"
V5_KEY_SN = b"aaaaaaaaaa"
V5_KEY_TOKEN = b"cd6dc3533541539ff399a6517c79341e"


def crc16(data: bytes) -> int:
    """Modbus CRC16 (poly 0xA001, init 0xFFFF)."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc & 0xFFFF


def _i2b(value: int) -> bytes:
    return bytes([(value >> 8) & 0xFF, value & 0xFF])


def _aes_encrypt(data: bytes) -> bytes:
    enc = Cipher(algorithms.AES(AES_KEY), modes.CBC(AES_IV)).encryptor()
    return enc.update(data) + enc.finalize()


def _aes_decrypt(data: bytes) -> bytes:
    dec = Cipher(algorithms.AES(AES_KEY), modes.CBC(AES_IV)).decryptor()
    return dec.update(data) + dec.finalize()


def _xor_mask(data: bytes) -> bytes:
    """v5 payload mask: XOR with the repeating ASCII key "Growatt"."""
    key = V5_XOR_KEY
    return bytes(b ^ key[i % len(key)] for i, b in enumerate(data))


def _modbus_read(fc: int, start: int, count: int) -> bytes:
    body = bytes([DEVICE_ADDRESS, fc]) + _i2b(start) + _i2b(count)
    crc = crc16(body)
    return body + bytes([crc & 0xFF, crc >> 8])


def _wrap(fun_code: int, modbus: bytes, data_length: int) -> bytes:
    """Wrap a Modbus payload in a frame (v5 or v7 depending on PROTOCOL)."""
    length = len(modbus)
    if PROTOCOL == 5:
        data_area = DATALOG_SN + _i2b(length) + modbus
        body = (
            b"\x00\x01\x00\x05"
            + _i2b(data_length)
            + bytes([DEVICE_ADDRESS, fun_code])
            + _xor_mask(data_area)
        )
        return body + _i2b(crc16(body))
    pad = (-(length + 12)) % 16
    data_area = DATALOG_SN + _i2b(length) + modbus + b"\x00" * pad
    aes = _aes_encrypt(data_area)
    body = (
        _i2b(8 + len(aes))
        + b"\x00\x07"
        + _i2b(data_length)
        + bytes([DEVICE_ADDRESS, fun_code])
        + aes
    )
    return body + _i2b(crc16(body))


def build_read(fc: int, start: int, count: int) -> bytes:
    """Build an FC3/FC4 read request."""
    modbus = _modbus_read(fc, start, count)
    return _wrap(FUN_MODBUS, modbus, len(modbus) + 14)


def _modbus_write_fc06(register: int, value: int) -> bytes:
    body = bytes([DEVICE_ADDRESS, FC_WRITE]) + _i2b(register) + _i2b(value & 0xFFFF)
    crc = crc16(body)
    return body + bytes([crc & 0xFF, crc >> 8])


def build_write_fc06(register: int, value: int) -> bytes:
    """Build an FC6 (write single register) request."""
    modbus = _modbus_write_fc06(register, value)
    return _wrap(FUN_MODBUS, modbus, len(modbus) + 14)


def build_key_request() -> bytes:
    """Build the BLE-key handshake request (0x18, param 54)."""
    if PROTOCOL == 5:
        bean = _i2b(SECRET_KEY_PARAM_NO) + _i2b(len(V5_KEY_TOKEN)) + V5_KEY_TOKEN
        data_area = V5_KEY_SN + _i2b(1) + _i2b(len(bean)) + bean
        body = (
            b"\x00\x01\x00\x05"
            + _i2b(len(bean) + 16)
            + bytes([DEVICE_ADDRESS, FUN_SETTING])
            + _xor_mask(data_area)
        )
        return body + _i2b(crc16(body))
    bean = _i2b(SECRET_KEY_PARAM_NO) + _i2b(len(SECRET_KEY_VALUE)) + SECRET_KEY_VALUE
    pad = (-(len(bean) + 14)) % 16
    data_area = DATALOG_SN + _i2b(1) + _i2b(len(bean)) + bean + b"\x00" * pad
    aes = _aes_encrypt(data_area)
    body = (
        _i2b(8 + len(aes))
        + b"\x00\x07"
        + _i2b(len(bean) + 16)
        + bytes([DEVICE_ADDRESS, FUN_SETTING])
        + aes
    )
    return body + _i2b(crc16(body))


def decode_plain(frame: bytes) -> bytes | None:
    """Verify the outer CRC and return the decoded data area."""
    if len(frame) < 10:
        return None
    if frame[-2:] != _i2b(crc16(frame[:-2])):
        return None
    if PROTOCOL == 5:
        return _xor_mask(frame[8:-2])
    try:
        return _aes_decrypt(frame[8:-2])
    except ValueError:
        return None


def decode_registers(frame: bytes) -> list[int] | None:
    """Decode an FC3/FC4 read reply into a list of 16-bit register values."""
    plain = decode_plain(frame)
    if plain is None or len(plain) < 14:
        return None
    if plain[13] not in (FC_READ_HOLDING, FC_READ):
        return None
    modbus_len = int.from_bytes(plain[10:12], "big")
    modbus = plain[12 : 12 + modbus_len]
    if len(modbus) < 3:
        return None
    byte_count = modbus[2]
    data = modbus[3 : 3 + byte_count]
    return [int.from_bytes(data[i : i + 2], "big") for i in range(0, len(data) - 1, 2)]


def decode_write_reply(frame: bytes) -> tuple[int, int] | None:
    """Decode an FC6 write reply into the echoed (register, value) pair.

    A Modbus FC6 reply echoes the request: ``[addr][06][reg hi][reg lo]
    [value hi][value lo][crc]``. Returns None if it is not an FC6 reply.
    """
    plain = decode_plain(frame)
    if plain is None or len(plain) < 18:
        return None
    if plain[13] != FC_WRITE:
        return None
    register = int.from_bytes(plain[14:16], "big")
    value = int.from_bytes(plain[16:18], "big")
    return register, value


def decode_key_success(frame: bytes) -> bool | None:
    """Return True/False for a 0x18 key reply, or None if it can't be decoded."""
    plain = decode_plain(frame)
    if plain is None or len(plain) < 13:
        return None
    return plain[12] == 0


def datalog_sn(frame: bytes) -> str | None:
    """Return the datalog SN echoed in a reply, if decodable."""
    plain = decode_plain(frame)
    if plain is None:
        return None
    return plain[0:10].decode("ascii", "ignore")


def fun_code(frame: bytes) -> int | None:
    if len(frame) < 8:
        return None
    return frame[7]


class FrameAssembler:
    """Reassemble v5 frames that the device splits across several notifications.

    A v5 frame is ``0001 0005 <data_length> ...`` and its total size is
    ``data_length + 8``.  Long replies exceed the notification size (~244 bytes)
    and arrive in 2+ chunks; only the first chunk carries the header.  Anything
    that does not start with the v5 header while no frame is pending (for
    example the 15-byte hello ``00 01 02 .. 0e``) is passed through unchanged.
    """

    HEADER = b"\x00\x01\x00\x05"

    def __init__(self) -> None:
        self._buf = b""

    def reset(self) -> None:
        self._buf = b""

    def feed(self, chunk: bytes) -> list[bytes]:
        if PROTOCOL != 5:
            return [chunk]
        if not self._buf:
            if chunk[:4] != self.HEADER:
                return [chunk]
            self._buf = chunk
        else:
            self._buf += chunk
        frames: list[bytes] = []
        while len(self._buf) >= 6:
            total = int.from_bytes(self._buf[4:6], "big") + 8
            if len(self._buf) < total:
                break
            frames.append(self._buf[:total])
            self._buf = self._buf[total:]
            if self._buf and self._buf[:4] != self.HEADER:
                self._buf = b""
        return frames
