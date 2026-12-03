# Subsystem: `shield`

`aegis-shield` (`rust/crates/shield`) will decide, for each Domain Name System (DNS) lookup that
the Network Shield receives, whether to block it or pass it on, and will build the packets that
answer it. It will guarantee that it reads only DNS lookups sent to the Shield and never other
traffic, as ADR-0016 (the Network Shield blocks at DNS only: no certificate, no decryption)
requires; that when anything goes wrong inside it, the lookup is passed on unchanged rather than
dropped, so other apps keep working; and that no packet makes it panic or do unbounded work. It
does no input or output of its own: the platform code owns the tunnel and the sockets, and calls
this crate with bytes. It will depend on `aegis-core` and `aegis-intel` only. Nothing is built yet:
the spike in M5.1 settles the open questions below, and M5.2 builds the crate and its fuzz targets.
M5.3 and M5.4 wire it into Android's `VpnService` and the iOS ShieldTunnel extension.

## Why this design

Most malware, phishing, and scam sites are reached by name, so refusing to look up a known-bad name
stops the connection before it starts, in every app at once. Both platforms let an app do this
only through their VPN APIs: the app creates a virtual network interface (a tunnel) and tells the
system which traffic to route into it.

- **Only DNS goes into the tunnel.** The Shield's tunnel claims one virtual DNS server address,
  and routes only that address, so the system sends lookups to the tunnel and every other packet
  takes its normal path. The Shield never sees a web page or a message, and never needs a
  certificate (ADR-0016).
- **One implementation for both platforms.** The packet handling and the blocking decisions are in
  Rust, so Android and iOS block the same names, and tests on the host cover both (ADR-0010: Rust
  owns detection and data).
- **No input or output in the crate.** The platform code reads packets from the tunnel, sends the
  lookups that pass to the real resolver, and writes answers back. Keeping sockets out of the crate
  keeps it small for the iOS extension's memory budget (`docs/00-overview.md`, "Budgets") and lets
  tests feed it packets directly.

What it trades away: apps that use their own encrypted DNS, such as DNS over HTTPS (DoH) in a
browser, or Android's Private DNS set to a named provider, send their lookups past the tunnel, and
the Shield can't see them. The toggle's risks say so (`docs/permissions.md`).

## Packets and forwarding

The tunnel hands the platform code whole IP packets. The crate's API takes those bytes and returns
what to do with them:

```rust
pub enum Decision {
    Answer(Vec<u8>),                         // an IP packet to write back into the tunnel
    Forward { id: ForwardId, query: Vec<u8> }, // DNS message bytes to send to the real resolver
    Ignore(IgnoreReason),                    // not a DNS packet addressed to the Shield
}

pub struct Shield { /* the blocklist, the allow list, the pending lookups, the events */ }

impl Shield {
    pub fn new(blocklist: Blocklist, allow: AllowList, limits: Limits) -> Shield;
    pub fn on_packet(&mut self, packet: &[u8], app: Option<AppId>, now_ms: i64) -> Decision;
    pub fn on_reply(&mut self, id: ForwardId, reply: &[u8], now_ms: i64) -> Option<Vec<u8>>;
    pub fn expire(&mut self, now_ms: i64);   // drops lookups whose reply never came
    pub fn take_events(&mut self) -> Vec<ShieldEvent>; // blocks and alerts, for the log
}
```

- `on_packet` reads the IPv4 or IPv6 header and the User Datagram Protocol (UDP) header, and
  accepts only UDP packets to port 53 of the Shield's DNS address. It remembers the sender's
  address and port under a `ForwardId`, so `on_reply` can wrap the resolver's reply in a packet
  back to the app that asked.
- `app` is the app that sent the lookup, when the platform can tell. On Android, M5.3 asks
  `ConnectivityManager.getConnectionOwnerUid` for it; iOS gives no such answer, so it stays `None`.
  The crate only records it in events.
- Rust reads no clock: the platform code passes `now_ms`, which `expire` uses to drop lookups
  that waited too long.
- **Questions for M5.1:** how DNS over the Transmission Control Protocol (TCP) to the Shield's
  address is handled, since a resolver's truncated reply makes the asking app retry over TCP; and
  which resolver unblocked lookups go to: the one the phone's network provides, or one the owner
  chooses.

## DNS parsing

A DNS message, as RFC 1035 defines it, is a 12-byte header followed by the question and, in a
reply, the answers. The crate parses only what a decision needs:

- **The header:** the 16-bit ID, the flags, and the four section counts. A query must have the
  query flag clear and exactly one question; anything else is passed on unchanged (see "Failing
  open").
- **The question:** the name, the type (such as A for an IPv4 address, AAAA for IPv6, or HTTPS,
  type 65), and the class.
- **Names:** a name is a sequence of labels, each 1–63 bytes, and at most 255 bytes in all. To
  save space, a name can end with a compression pointer to a name earlier in the message. The parser
  follows a pointer only to an earlier offset, and stops after a fixed number of jumps, so a
  pointer that loops back on itself can't trap it.
- **EDNS:** the OPT record of the Extension Mechanisms for DNS (EDNS, RFC 6891), which advertises a
  larger UDP size, is read from the additional section and copied into an answer the Shield builds.

Names are compared in lowercase ASCII without the final dot. International names already travel
in their ASCII form (`xn--` labels), so no Unicode handling is needed here.

## Blocking decisions

For a parsed query, the decision follows these steps in order:

1. **The allow list wins.** If the name, or a parent domain of it, is on the user's allow list
   (`docs/specs/store.md`, "Settings"), the query is passed on.
2. **The blocklist.** If the name, or a parent domain of it, is on the bundle's list of malicious,
   phishing, and scam domains (`docs/specs/intel.md`), the query is blocked: listing `example.com`
   also blocks `login.example.com`. Matching checks the name and each parent in turn, so it takes
   at most one lookup per label.
3. **Everything else** is passed on with its bytes unchanged.

A blocked query gets an answer built from its own ID and question. Whether that answer is an
address that leads nowhere (`0.0.0.0` for A, `::` for AAAA, and an empty answer for other types) or
a "no such name" reply (NXDOMAIN) is decided by the spike in M5.1, after testing how browsers and
apps react to each. Each block adds a `ShieldEvent` with the name, the query type, the app when
known, and the time the platform passed, which M5.5 shows in the blocked-domain log.

The blocklist's form in memory, such as a sorted table of reversed names, is chosen in M5.1 to fit
the iOS extension's memory budget at the list size that M0.5's sources give.

## Failing open

When the Shield can't decide, it passes the lookup on, so a fault in Aegis never cuts a phone off
the internet (ADR-0016):

- A DNS message that fails to parse, or that the crate doesn't support, such as one with two
  questions, is forwarded unchanged.
- An internal error while deciding, such as a full pending-lookup table, forwards the query
  unchanged and adds an alert event, which the platform code turns into the visible alert.
- A packet whose IP or UDP header doesn't parse isn't a lookup the Shield can answer or pass on,
  so it gets `Ignore`.
- If the crate stops answering altogether, for example because the extension crashed, the platform
  code removes the tunnel so lookups go back to the phone's own resolver
  (`docs/specs/android.md`, "The VPN service"; `docs/specs/ios.md`, "The ShieldTunnel
  extension").

## Limits

| Constant | Bounds | Value |
| :- | :- | :- |
| `MAX_DNS_MESSAGE` | Bytes of one DNS message | Starting value 4,096, which M5.1 confirms |
| `MAX_NAME` | Bytes of a name, and of one label | 255 and 63, from RFC 1035 |
| `MAX_POINTER_JUMPS` | Compression pointers followed in one name | Set in M5.2 |
| `MAX_PENDING` | Lookups waiting for a reply | Set in M5.1 from the memory budget |
| `PENDING_TIMEOUT_MS` | How long a lookup waits before `expire` drops it | Set in M5.1 |
| `MAX_EVENTS` | Events held until `take_events` | Set in M5.2; when full, the oldest are dropped and counted |

## Invariants

1. No byte sequence makes the crate panic, and the work per packet is bounded by the limits above.
2. Only a UDP packet to port 53 of the Shield's address can produce `Answer` or `Forward`.
3. A lookup that isn't blocked is forwarded with its DNS bytes unchanged.
4. A name on the allow list is never blocked, even when the blocklist has it.
5. An answer the crate builds is a valid DNS message with the query's ID and question, and parses
   back through the crate's own parser.
6. An internal error forwards the query unchanged and adds an alert event.
7. The pending table and the event buffer never grow past their limits.
8. The same packets, lists, and times always give the same decisions.
9. The crate reads no clock and opens no socket.

## Tests

- **Unit tests** beside the parser and the decision code (M5.2).
- **`tests/dns.rs`** (M5.2): hand-built messages from RFC 1035 and RFC 6891, including names at
  their length limits, pointers that loop or point forward, wrong section counts, and truncated
  messages (invariants 1 and 5).
- **`tests/decisions.rs`** (M5.2): blocked names and their subdomains, allowed names, names in mixed
  case, each query type's answer, and failure cases that must forward (invariants 3, 4, 6, and 8).
- **`tests/packets.rs`** (M5.2): IPv4 and IPv6 packets to and from the Shield's address, other
  ports, and other protocols (invariant 2), and a full pending table (invariant 7).
- **A fuzz target**, `rust/fuzz/fuzz_targets/shield_packet.rs` (M5.2), feeds random packets and
  replies to `on_packet` and `on_reply` (invariant 1).
- **Memory and time:** the spike in M5.1 measures the blocklist's memory at the expected list size,
  M5.2 adds a host benchmark of the work for each packet, and M9.4 measures the latency budget on
  the Developer Device Platform phones (`docs/04-quality.md`, "Performance budgets").
- **On devices:** M5.3 and M5.4 check, on the Android emulator and on an iPhone, that a blocked
  name fails to load in a browser, that other sites load, and that killing the Shield restores
  lookups.
