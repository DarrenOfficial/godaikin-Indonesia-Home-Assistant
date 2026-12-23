"""
Local network protocol for GO DAIKIN air conditioners (TCP port 7002).

Every message is framed as ``<{json}>``. Status requests and Commands are
AES-128-CBC encrypted with the per-unit key from the cloud (key == IV, PKCS#7,
hex), as ``<{"payload":"<hex>"}>``.

One status request is answered with about 12 frames, each carrying a slice of
the unit's state. The first has only the basic settings; the readings (Sta_*)
and capabilities (Ena_*) come in later frames, so all of them must be read.

Protocol reference: https://github.com/smurmann/godaikin (docs/PROTOCOL.md).

This module has no Home Assistant imports so it can be tested on its own.
"""

from __future__ import annotations

import asyncio
import contextlib
from dataclasses import dataclass
import json
import re
from typing import Any

from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

LOCAL_PORT = 7002
CONNECT_TIMEOUT = 3.0
REPLY_TIMEOUT = 3.0  # wait for the first bytes of a reply
IDLE_TIMEOUT = 0.8  # no more data for this long means the reply is complete

# Field seen only in the last frame; ends the read without waiting for idle.
LAST_FRAME_FIELD = "Inf_IDModel"
# A field that is only present when the unit shares its readings locally.
READINGS_FIELD = "Sta_ODPwrCon"

_FRAME = re.compile(rb"<\s*(\{.*?\})\s*>", re.S)


class LocalError(Exception):
    """The unit could not be reached, or did not answer, over the local network."""


@dataclass
class LocalReply:
    """The merged frames of one reply."""

    state: dict[str, Any]
    bad_frames: int = 0

    @property
    def has_readings(self) -> bool:
        return READINGS_FIELD in self.state


def _key_bytes(key: str) -> bytes:
    try:
        raw = bytes.fromhex(key)
    except ValueError as err:
        raise LocalError("the unit key is not valid hex") from err
    if len(raw) != 16:
        raise LocalError("the unit key has the wrong length")
    return raw


def encode(message: dict[str, Any], key: str) -> bytes:
    """Encrypt and frame a message."""
    raw_key = _key_bytes(key)
    padder = padding.PKCS7(128).padder()
    plain = json.dumps(message, separators=(",", ":")).encode()
    plain = padder.update(plain) + padder.finalize()
    encryptor = Cipher(algorithms.AES(raw_key), modes.CBC(raw_key)).encryptor()
    payload = (encryptor.update(plain) + encryptor.finalize()).hex()
    return f'<{{"payload":"{payload}"}}>'.encode()


def decode_frame(frame: bytes, key: str) -> dict[str, Any]:
    """Decrypt the JSON body of one frame. Raises ValueError if it is damaged."""
    raw_key = _key_bytes(key)
    data = bytes.fromhex(json.loads(frame)["payload"])
    decryptor = Cipher(algorithms.AES(raw_key), modes.CBC(raw_key)).decryptor()
    plain = decryptor.update(data) + decryptor.finalize()
    unpadder = padding.PKCS7(128).unpadder()
    message = json.loads(unpadder.update(plain) + unpadder.finalize())
    if not isinstance(message, dict):
        raise ValueError("not a JSON object")
    return message


async def _exchange(
    host: str, message: dict[str, Any], key: str, port: int, single_frame: bool
) -> LocalReply:
    """Send one message and merge the frames that come back."""
    request = encode(message, key)
    try:
        reader, writer = await asyncio.wait_for(
            asyncio.open_connection(host, port), CONNECT_TIMEOUT
        )
    except (OSError, TimeoutError) as err:
        raise LocalError(f"cannot connect: {err or type(err).__name__}") from err

    reply = LocalReply({})
    buffer = b""
    got_data = False
    try:
        writer.write(request)
        await writer.drain()
        while True:
            try:
                chunk = await asyncio.wait_for(
                    reader.read(8192), IDLE_TIMEOUT if got_data else REPLY_TIMEOUT
                )
            except TimeoutError:
                break
            if not chunk:
                break
            got_data = True
            buffer += chunk
            end = 0
            for match in _FRAME.finditer(buffer):
                end = match.end()
                try:
                    reply.state.update(decode_frame(match.group(1), key))
                except (ValueError, KeyError, TypeError):
                    # The unit occasionally sends a damaged frame.
                    reply.bad_frames += 1
            buffer = buffer[end:]
            if reply.state and (single_frame or LAST_FRAME_FIELD in reply.state):
                break
    except OSError as err:
        raise LocalError(f"connection lost: {err}") from err
    finally:
        writer.close()
        with contextlib.suppress(OSError, TimeoutError):
            await asyncio.wait_for(writer.wait_closed(), 1)
    return reply


async def get_status(
    host: str, thing_name: str, key: str, port: int = LOCAL_PORT
) -> LocalReply:
    """Read the unit's settings and readings."""
    reply = await _exchange(
        host,
        {"action": "getStatus", "version": -1, "thingName": thing_name},
        key,
        port,
        single_frame=False,
    )
    if not reply.state:
        # The unit silently drops requests it can't decrypt.
        raise LocalError("no usable answer (wrong unit or outdated key?)")
    if str(reply.state.get("thingName", thing_name)).lower() != thing_name.lower():
        raise LocalError("a different unit answered")
    return reply


async def set_status(
    host: str,
    thing_name: str,
    key: str,
    state: dict[str, Any],
    port: int = LOCAL_PORT,
) -> None:
    """Send a Command. Raises LocalError unless the unit is known to have it."""
    reply = await _exchange(
        host,
        {
            "action": "setStatus",
            "version": -1,
            "state": state,
            "thingName": thing_name,
        },
        key,
        port,
        single_frame=True,
    )
    if reply.state:
        return
    # The unit doesn't answer a Command that changes nothing, so check whether
    # the settings are already what was asked for.
    current = (await get_status(host, thing_name, key, port)).state
    if any(current.get(field) != value for field, value in state.items()):
        raise LocalError("the unit did not confirm the command")
