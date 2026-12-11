# Verification

The automated suite uses synthetic messages and local fake HTTP providers. Live
checks are performed separately against configured accounts and never run in CI.

## Automated coverage

On 2026-11-17, all **51 top-level tests** passed under `go test -race ./...`.
The explicitly opt-in live-login test was skipped by this normal suite.
`go vet ./...`, a static Linux build, and `govulncheck ./...` also passed; the
vulnerability check reported no findings.

- Protocol authentication and SMTP relay rejection.
- IMAP MIME/attachment fetches, read-state handling, search, persistent UID state,
  and concurrent mailbox views.
- Dooray request payloads, folder hierarchy, pagination, import identity, SMTP
  recipient mapping, Korean MIME decoding, and ambiguous-send handling.
- HTTP login/session handling, fresh verification codes, and private cookies.
- Direct IMAP verification over validated TLS, read-only/PEEK wire commands,
  pre-request UID filtering, Naver's zero UIDVALIDITY, counter regression,
  reconnects, cancellation, Korean MIME and exact message identity checks.
- One-use SAML handoff after the optional device-notice skip.
- Listener configuration and loopback-only plaintext restrictions.
- Metadata-only subject search without downloading unrelated MIME/attachments.
- Draft import, append-replacement/delete-old saves, unfinished headers, exact
  attachment bytes, and UID/body persistence across a bridge restart.

## Live verification

Completed on 2026-11-17 with a configured KAIST account and a separate Naver
account, using the running bridge and the connected mail MCP:

| Check | Observed result |
| --- | --- |
| HTTP login | ID/PW, email verification, optional device-notice skip, and SAML handoff completed without a browser or JavaScript runtime |
| Direct IMAP verification | With the code-service URL empty, the bridge read a fresh code from Naver over IMAP/TLS, completed KAIST login, and accessed six Dooray mailboxes; newly received verification mail remained unread |
| Session reuse | Service restart reused persisted cookies and reached the same account |
| IMAP receive | A Naver test mail was read from KAIST through the bridge |
| MIME/attachments | Downloaded binary attachment SHA-256 matched the original |
| Read state | PEEK preserved unread state; normal FETCH marked read; read/unread and favorite changes were visible in a second session |
| Mailbox operations | CREATE, RENAME, COPY, MOVE, staged deletion, EXPUNGE, and DELETE passed using temporary test folders |
| APPEND | Imported synthetic MIME was downloaded byte-for-byte unchanged; temporary imported mail was removed |
| Draft saving | The deployed TLS endpoint accepted `APPEND (\Seen \Draft)` without recipients; a replacement draft preserved Korean text, a binary attachment and a CID image byte-for-byte; targeted deletion removed the superseded version |
| Draft persistence | After restarting the deployed container, a fresh IMAP connection retrieved the same draft UID, UIDVALIDITY, INTERNALDATE and original MIME; the synthetic draft was then removed |
| SMTP delivery | A message submitted to the bridge arrived at Naver with Korean text and the expected attachment |
| PNG attachments and inline images | Ordinary PNG and HTML CID image were submitted over TLS SMTP; both Naver attachment downloads matched the source SHA-256, and the Sent-folder MIME contained the matching CID reference |
| Round trip | The file actually received at Naver was attached to a reply; the bridge retrieved it via IMAP and the hash still matched |
| UID persistence | Restart preserved the test message's UID and mailbox UIDVALIDITY |
| TLS | IMAP read and SMTP authentication passed over certificate-validated TLS connections; SMTP negotiated TLS 1.3 |
| Relay rejection | An unauthenticated SMTP MAIL command was rejected before any delivery |
| Docker Compose | The multi-stage image built and ran as UID 10001 with a read-only root filesystem and persistent data volume on Docker 20.10 / Compose 2.9; direct IMAP verification succeeded from the container |
| Public deployment | From outside the server LAN, both forwarded ports negotiated certificate-validated TLS 1.3; IMAP login, read-only INBOX access, SMTP authentication and unauthenticated-relay rejection passed |
| Certificate renewal helper | A synthetic certificate was copied, unchanged files caused no restart, and a mismatched replacement key was rejected before changing the installed pair |

The synthetic mail subjects identify them as bridge tests. Original unrelated
mail was not modified. All temporary test folders and their copied/imported
messages were removed; the delivered test conversations remain in the accounts.

A stripped, static Linux/amd64 build including direct IMAP support was 10,240,160
bytes. One earlier RSS sample after
restart and the TLS checks was 16,376 KiB. This is a local observation, not a
memory ceiling; large MIME messages and concurrent clients increase usage.

## Outlook forwarding regression (2026-12-03)

Revision `f4607e6` fixes expunging superseded drafts. Live Dooray requests
rejected permanent deletion outside Trash/Junk with code `-13201039`, even
though the replacement draft had already been imported successfully. The
adapter now handles that explicit rejection by moving only the supplied IDs
to Trash and permanently deleting those same IDs.

All **54 top-level automated tests** passed under `go test -race ./...`; the
opt-in live-login test was skipped. `go vet ./...` and the Docker image build
also passed. New coverage checks the exact deletion targets and stopping after
transport errors, HTTP errors, authentication failures, malformed responses,
or unrelated rejections at each stage.

The updated image was deployed to the existing CLOUD Compose service. Checks
against its public TLS endpoint and a Galaxy S22 running Outlook confirmed:

| Check | Observed result |
| --- | --- |
| Draft replacement over IMAP | An unfinished draft and a replacement containing Korean text, a binary attachment and a CID image were saved; targeted EXPUNGE removed the superseded draft and PEEK returned the replacement bytes unchanged |
| Outlook draft saving | After reconnecting the account, a new forward displayed “초안 저장됨”; reopening, editing, saving and reopening again succeeded |
| Old-version cleanup | After synchronization, only the latest version of the edited test draft remained on the server |
| Outlook SMTP forwarding | The edited forward was sent from the KAIST account to the user's DGIST account and independently retrieved through the mail MCP |
| Inline image integrity | The received PNG was 181,669 bytes, its SHA-256 matched the original message's image, and the received HTML referenced its MIME Content-ID |

Temporary diagnostic and failed test drafts were removed by their specific
identifiers. The delivered test message remains in the accounts. Original mail,
credentials and private test artifacts are excluded from the repository.

## Mail MCP discovery regression (2026-12-11)

A stalled BODY search previously held its mailbox lock throughout MIME
downloads. Folder synchronization also needs that lock, so unrelated clients'
LOGIN, LIST and SELECT commands stalled behind the search. A deterministic
wire-level regression test reproduced this before the fix and passes after
SEARCH snapshots metadata and releases the lock before loading MIME. It also
checks that concurrent flag changes do not alter the initial search view.
Loaded MIME is not retained in the snapshot across messages.

All **55 top-level automated tests** passed with `go test -race ./...`; the
opt-in live-login test was skipped. `go vet ./...` passed. The optional MCP
compatibility adapter's three tests passed, including timeout scoping and
bounded cleanup of stalled logout. An additional local IMAP fixture delayed
LIST by 11 seconds; the installed `mcp-email-server` 1.9.1 completed it through
the adapter, exceeding its previous 10-second command timeout.

The reported live incident had already recovered before changes were applied.
Available server logs do not establish the exact command that stalled then;
the regression above is a reproduced failure mechanism, not a reconstruction
of that individual request. Account `can_receive` values are configuration
capabilities, not live connection health checks.

Revision `5f28a24` was built into the Docker image and deployed to CLOUD while
preserving the existing data volume and session cookies. Both the already
connected mail MCP and a freshly launched MCP process using the timeout
adapter completed these read-only checks against the real bridge account:

| Check | Observed result |
| --- | --- |
| Mailbox discovery | Six folders returned successfully |
| INBOX subject `Slack` | 11 matches |
| INBOX subject `슬랙` | Zero matches, successful response |
| INBOX sender `slack.com` | 18 matches |
| INBOX body `join.slack.com` | Zero matches, successful response |
| Content retrieval | Two previously discovered UIDs returned their bodies with no failed IDs; PEEK preserved read state |
| Concurrent requests | Mailbox discovery and the four searches completed from concurrent MCP calls |

The fresh MCP process used a 300-second IMAP command timeout for the bridge
account. Its BODY query completed in approximately 10 seconds; the connected
MCP's BODY query completed in approximately 11 seconds. These are whole-tool
durations, not timings of individual IMAP commands. Existing MCP processes
must reconnect to load changed launch settings; the server lock fix takes
effect immediately after deployment. No mail was sent, moved or deleted.
Original message content, account identifiers and discovered URLs are kept out
of this public report.

## Unverified or unsupported behavior

Changes to `\Answered`/`\Draft` through STORE, arbitrary SMTP header preservation,
UIDPLUS, and COPY of bridge-only imported-date/deleted overlays are not claimed.
Automatic expiry recovery was exercised with fake HTTP sessions; real fresh
login and real persisted-session reuse were verified separately.

No credentials, cookies, original mailbox content, or private test artifacts are
published with this report.
