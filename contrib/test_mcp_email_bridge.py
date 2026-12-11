import asyncio
import sys
import types
import unittest
from unittest.mock import patch

import mcp_email_bridge


class CompatibilityTests(unittest.IsolatedAsyncioTestCase):
    async def test_timeout_is_scoped_and_logout_closes_failed_session(self):
        class Connection:
            def __init__(self, host, port, timeout=10, **kwargs):
                self.timeout = timeout
                self.closed = False
                self.protocol = types.SimpleNamespace(transport=self)

            def close(self):
                self.closed = True

            async def logout(self):
                raise ConnectionError("disconnected")

        class Handler:
            def __init__(self, settings):
                self.incoming_client = types.SimpleNamespace(imap_class=Connection)
                self.outgoing_client = object()

        module = types.ModuleType("mcp_email_server.emails.classic")
        module.ClassicEmailHandler = Handler
        with patch.dict(sys.modules, {module.__name__: module}):
            mcp_email_bridge.install(["bridge"], 300)
            bridge = Handler(types.SimpleNamespace(account_name="bridge"))
            other = Handler(types.SimpleNamespace(account_name="other"))
            connection = bridge.incoming_client.imap_class("example.invalid", 993)
            self.assertEqual(connection.timeout, 300)
            self.assertIs(other.incoming_client.imap_class, Connection)
            with self.assertRaises(ConnectionError):
                await connection.logout()
            self.assertTrue(connection.closed)

    async def test_stalled_logout_is_bounded_and_closes_transport(self):
        class Connection:
            def __init__(self, **kwargs):
                self.closed = False
                self.protocol = types.SimpleNamespace(transport=self)

            def close(self):
                self.closed = True

            async def logout(self):
                await asyncio.Event().wait()

        class Handler:
            def __init__(self, settings):
                self.incoming_client = types.SimpleNamespace(imap_class=Connection)

        module = types.ModuleType("mcp_email_server.emails.classic")
        module.ClassicEmailHandler = Handler
        with patch.dict(sys.modules, {module.__name__: module}):
            mcp_email_bridge.install(["bridge"], 300)
            handler = Handler(types.SimpleNamespace(account_name="bridge"))
            connection = handler.incoming_client.imap_class()
            started = asyncio.get_running_loop().time()
            with self.assertRaises(asyncio.TimeoutError):
                await asyncio.wait_for(connection.logout(), timeout=5)
            self.assertLess(asyncio.get_running_loop().time() - started, 4)
            self.assertTrue(connection.closed)

    def test_invalid_timeout_is_rejected_before_patching(self):
        class Handler:
            pass

        module = types.ModuleType("mcp_email_server.emails.classic")
        module.ClassicEmailHandler = Handler
        with patch.dict(sys.modules, {module.__name__: module}):
            for timeout in (0, -1, 601, float("inf"), float("nan")):
                with self.assertRaises(ValueError):
                    mcp_email_bridge.install(["bridge"], timeout)


if __name__ == "__main__":
    unittest.main()
