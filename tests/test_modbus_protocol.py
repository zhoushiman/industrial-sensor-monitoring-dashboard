"""Unit tests for the Modbus-TCP helpers used by the collector."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path


BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND))

from modbus_tcp import (  # noqa: E402
    build_read_holding_register_request,
    parse_read_holding_register_response,
)


class ModbusProtocolTests(unittest.TestCase):
    def test_request_bytes_for_holding_register(self):
        request = build_read_holding_register_request(2000)
        self.assertEqual(request.hex(), "000100000006010307d00001")
        self.assertEqual(len(request), 12)

    def test_request_rejects_invalid_address(self):
        with self.assertRaises(ValueError):
            build_read_holding_register_request(65536)
        with self.assertRaises(ValueError):
            build_read_holding_register_request(-1)

    def test_parse_normal_response(self):
        # MBAP: trans=1, proto=0, len=5, unit=1; PDU: func=03, bytes=2, value=2301.
        response = bytes.fromhex("00010000000501030208fd")
        value, error = parse_read_holding_register_response(response)
        self.assertEqual(value, 2301)
        self.assertIsNone(error)

    def test_parse_exception_response(self):
        # Exception 0x83 for "illegal data address" (0x02).
        value, error = parse_read_holding_register_response(bytes.fromhex("000100000003018302"))
        self.assertIsNone(value)
        self.assertEqual(error, "非法数据地址")

    def test_parse_truncated_response(self):
        value, error = parse_read_holding_register_response(b"\x00\x01")
        self.assertIsNone(value)
        self.assertEqual(error, "响应过短")

    def test_read_register_uses_protocol_helpers(self):
        class FakeClient:
            def __init__(self):
                self.sent = None

            def send(self, payload):
                self.sent = payload

            def recv(self, _size):
                return bytes.fromhex("00010000000501030208fd")

        # operations.py parses an optional JSON argument at import time; keep
        # unittest's own command-line arguments out of that legacy parser.
        original_argv = sys.argv
        sys.argv = [sys.argv[0]]
        try:
            import operations
        finally:
            sys.argv = original_argv

        client = FakeClient()
        self.assertEqual(operations.read_register(client, 2000), 2301)
        self.assertEqual(client.sent.hex(), "000100000006010307d00001")


if __name__ == "__main__":
    unittest.main()
