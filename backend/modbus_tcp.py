"""Minimal Modbus-TCP helpers used by the sensor collector.

Only the function needed by this project is implemented here:
function code 0x03 — Read Holding Registers (single 16-bit register per call).
The functions are pure and standard-library-only, so they can be unit tested
without a PLC or network connection.
"""

from __future__ import annotations

import struct


FUNCTION_READ_HOLDING_REGISTERS = 0x03
MBAP_HEADER_LENGTH = 7
EXCEPTION_CODE_MESSAGES = {
    1: "非法功能",
    2: "非法数据地址",
    3: "非法数据值",
    4: "从站设备故障",
}


def build_read_holding_register_request(
    address: int,
    *,
    transaction_id: int = 1,
    unit_id: int = 1,
    register_count: int = 1,
) -> bytes:
    """Build an MBAP + Modbus PDU request for function code 0x03."""
    for name, value, upper in (
        ("address", address, 0xFFFF),
        ("transaction_id", transaction_id, 0xFFFF),
        ("unit_id", unit_id, 0xFF),
        ("register_count", register_count, 0xFFFF),
    ):
        if not isinstance(value, int) or not 0 <= value <= upper:
            raise ValueError(f"{name} must be an integer in [0, {upper}]")
    if register_count == 0:
        raise ValueError("register_count must be positive")
    # MBAP: transaction id, protocol id (0), remaining length (6), unit id.
    # PDU: function code, starting address, register count.
    return struct.pack(
        ">HHHBBHH",
        transaction_id,
        0,
        6,
        unit_id,
        FUNCTION_READ_HOLDING_REGISTERS,
        address,
        register_count,
    )


def parse_read_holding_register_response(response: bytes) -> tuple[int | None, str | None]:
    """Return (register_value, error_message) for a single-register response."""
    if len(response) < 9:
        return None, "响应过短"
    function_code = response[7]
    if function_code == FUNCTION_READ_HOLDING_REGISTERS:
        byte_count = response[8]
        if byte_count != 2 or len(response) < 9 + byte_count:
            return None, "响应长度与寄存器数量不匹配"
        return struct.unpack(">H", response[9:11])[0], None
    if function_code == FUNCTION_READ_HOLDING_REGISTERS | 0x80:
        error_code = response[8] if len(response) > 8 else None
        return None, EXCEPTION_CODE_MESSAGES.get(error_code, "未知错误")
    return None, "响应功能码异常"
