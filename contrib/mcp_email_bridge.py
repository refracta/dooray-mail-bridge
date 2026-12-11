#!/usr/bin/env python3
"""Run mcp-email-server with a longer IMAP timeout for named bridge accounts.

Optional client-side compatibility adapter, tested with mcp-email-server 1.9.1.
The Go bridge itself does not require Python or this adapter.
"""

import argparse
import asyncio
import functools
import math
import sys


def install(account_names, timeout):
    from mcp_email_server.emails.classic import ClassicEmailHandler

    if not account_names or not math.isfinite(timeout) or not 10 <= timeout <= 600:
        raise ValueError("Specify bridge accounts and an IMAP timeout from 10 to 600 seconds")
    original_init = ClassicEmailHandler.__init__
    names = frozenset(account_names)

    @functools.wraps(original_init)
    def initialize(self, email_settings):
        original_init(self, email_settings)
        if email_settings.account_name not in names:
            return
        original_factory = self.incoming_client.imap_class

        def connect(*args, **kwargs):
            kwargs["timeout"] = timeout
            connection = original_factory(*args, **kwargs)
            logout = connection.logout

            async def bounded_logout():
                # A timed-out command may still own the IMAP connection. Do not
                # spend another full command timeout waiting to log out of it.
                try:
                    return await asyncio.wait_for(logout(), timeout=2)
                finally:
                    protocol = connection.protocol
                    if protocol is not None and protocol.transport is not None:
                        protocol.transport.close()

            connection.logout = bounded_logout
            return connection

        self.incoming_client.imap_class = connect

    ClassicEmailHandler.__init__ = initialize


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bridge-account", action="append", required=True)
    parser.add_argument("--imap-timeout", type=float, default=300)
    parser.add_argument("server_args", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    install(args.bridge_account, args.imap_timeout)
    from mcp_email_server.cli import app

    sys.argv = ["mcp-email-server", *(args.server_args or ["stdio"])]
    return app()


if __name__ == "__main__":
    main()
