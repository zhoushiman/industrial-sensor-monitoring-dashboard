"""Tests for the original read_register implementation in backend/operations.py.

These tests use an in-memory fake socket; no PLC or MySQL is needed.
"""

from __future__ import annotations

import struct
import sys
import unittest
from pathlib import Path


BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND))

# operations.py parses an optional JSON argument at import time; keep
# unittest's own command-line arguments out of that legacy parser.
original_argv = sys.argv
sys.argv = [sys.argv[0]]
try:
    import operations
finally:
    sys.argv = original_argv


class FakeClient:
    def __init__(self, response=b"", error=None):
        self.response = response
        self.error = error
        self.sent = None
        self.receives = 0

    def send(self, payload):
        if self.error:
            raise self.error
        self.sent = payload

    def recv(self, _size):
        self.receives += 1
        return self.response


class OriginalReadRegisterTests(unittest.TestCase):
    def test_request_bytes_for_holding_register(self):
        client = FakeClient(bytes.fromhex("00010000000501030208fd"))
        self.assertEqual(operations.read_register(client, 2000), 2301)
        self.assertEqual(client.sent.hex(), "000100000006010307d00001")
        self.assertEqual(len(client.sent), 12)

    def test_normal_response_big_endian_value(self):
        client = FakeClient(bytes.fromhex("00010000000501030200e6"))
        self.assertEqual(operations.read_register(client, 2020), 230)

    def test_exception_response_returns_none(self):
        # Exception 0x83 + illegal data address (0x02).
        client = FakeClient(bytes.fromhex("000100000003018302"))
        self.assertIsNone(operations.read_register(client, 2000))

    def test_truncated_response_returns_none(self):
        client = FakeClient(b"\x00\x01")
        self.assertIsNone(operations.read_register(client, 2000))

    def test_socket_error_returns_none(self):
        client = FakeClient(error=OSError("connection refused"))
        self.assertIsNone(operations.read_register(client, 2000))
        self.assertEqual(client.receives, 0)

    def test_out_of_range_address_rejected_by_struct(self):
        with self.assertRaises(struct.error):
            operations.read_register(FakeClient(), 70000)


if __name__ == "__main__":
    unittest.main()
