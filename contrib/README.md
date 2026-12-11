# mcp-email-server compatibility

`mcp-email-server` 1.9.1 constructs `aioimaplib` clients with the library's
10-second command timeout. A first BODY/FROM search can take longer because
the bridge must download uncached MIME, including attachments. HTTP session
renewal can also exceed 10 seconds. Account capability records such as
`can_receive` describe configuration, not a live connection health check.

Run the optional adapter with the Python interpreter that has
`mcp-email-server` installed:

```sh
/path/to/mcp-email-server-venv/bin/python /path/to/dooray-mail-bridge/contrib/mcp_email_bridge.py \
  --bridge-account kaist-bridge --imap-timeout 300 stdio
```

Use this as the MCP command, or as the upstream command of an existing MCP
proxy. Restart that MCP process after changing its command. The adapter leaves
account credentials, TLS verification, sender policies, result handling and
SMTP unchanged. Only named accounts receive the longer IMAP command timeout;
LOGOUT is limited to two seconds and always closes the transport. Failed
commands are never replayed. The MCP host's overall tool deadline must also
allow the requested operation to finish.

The adapter is a compatibility shim around `ClassicEmailHandler`'s connection
factory, verified with version 1.9.1. Recheck it when upgrading that package.
It is not part of the Go server or Docker image.

```sh
python3 -m unittest discover -s contrib -p 'test_*.py'
```
