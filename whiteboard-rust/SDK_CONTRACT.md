# Rust SDK integration contract and evidence

Updated 2026-12-05. The example pins the published crates.io package
[`dittolive-ditto = "=5.4.0-dev.data-streams.1"`](https://crates.io/crates/dittolive-ditto/5.4.0-dev.data-streams.1).
`Cargo.lock` records registry checksums for that SDK and its exact matching
`dittolive-ditto-sys` and `dittolive-ditto-base` packages. There are no Git/path
SDK overrides or private-registry dependencies.

## Package selection and compatibility

- This replaces the earlier main-source pin
  `c65919f2b5a108a9429425639474ec887f53bd62` at the user's request to use the
  published Data Streams prerelease.
- The downloaded public package declares version `5.4.0-dev.data-streams.1` and
  MSRV **1.91**. The example retains Rust 1.91.0 and Tokio 1.52.1.
- Its public `src/data_streams/mod.rs` is byte-identical to the API module at the
  former source pin. The existing adapter's public types, owned candidates,
  endpoint lifetime, send tracking and closure calls require no migration.
- The SDK exposes no public `preview-datastreams` Cargo feature. Its internal
  base-crate features remain SDK implementation details; the example depends
  only on `dittolive-ditto`.

## Native library and access

The crates come from crates.io without GitHub or CodeArtifact authentication.
The SDK build script downloads the version-matched native library from
`https://software.ditto.live/rust/Ditto/5.4.0-dev.data-streams.1/<target>/release/libdittoffi.a`
on macOS/Linux. The Apple Silicon download returned HTTP 200 during inspection.
No local Ditto source checkout or manual native-library build is required.

When switching from a previous source build, unset `DITTOFFI_SEARCH_PATH`,
`DITTO_LOCAL_BUILD` and `LIBDITTO_STATIC` to avoid reusing a local artifact.
`scripts/check-sdk.py` no longer forces local-build mode, and the repository's
obsolete Git-fetch/CodeArtifact Cargo configuration has been removed.

The SDK's `DOCS_RS=1` mode supports type checking without a native library. It
skips native discovery/link setup and proves only Rust API/type compatibility.
The full SDK gate rejects that mode, selects the active Xcode SDKROOT on macOS,
and runs an actual linked build and executable tests.

## Public API mappings

All SDK calls are confined to `crates/whiteboard-transport/src/sdk.rs`; the real
SDK probe uses that adapter. Domain/recovery/session code owns no SDK handles.
The declarations were inspected in the published crate's
`src/data_streams/mod.rs` and checked against the adapter.

| Concern | Public API in the pinned published SDK |
|---|---|
| Initialize | `DittoConfig::new(database, DittoConfigConnect::SmallPeersOnly { private_key: None }).with_persistence_directory(path)`; `Ditto::open_sync(config)` |
| Enable streams | Native Small Peer default; no preview feature or NGN/replication startup override |
| License / LAN | `set_offline_only_license_token` before sync; mutate existing transport config, enable LAN and disable BLE/AWDL/Wi-Fi Aware |
| Start/pause | `ditto.sync().start()` / `.stop()` |
| Identity / discovery | `presence().graph().local_peer.peer_key`; retained observer publishes bounded remote key sets |
| Endpoint lifetime | Retain one `Ditto::data_streams()` endpoint throughout the active session; dropping it closes children. Endpoint is not cloned into connection tasks |
| Bind | `bind_topic(topic, reliability, callback)`; retain both `DittoDataStreamAcceptor` owners |
| Accept | Owned candidate; `candidate.open(None, receive_callback)` consumes it; `peer_pubkey()` identifies the remote |
| Connect | `connect_with_options(peer, topic, options)` returns an owned future; reliability and ten-second timeout are explicit. Await candidate, then `open(receive_callback)` |
| Receive | Owned `DittoDataStreamInbound`; inspect `payload().len()` before copying `into_payload()` to the bounded ingress queue; no decoding or await on callback threads |
| Send | Check `max_send_size()` for every encoded frame; `stream.send(frame)` eagerly submits and returns an owned operation. `await_status_change()` waits for a terminal status; only `Sent` counts as transport completion |
| Unknown / timeout | `Unknown` is terminal/indeterminate; cancel best effort, close/reconnect and reconcile instead of assuming application delivery |
| Cancellation | Dropping the connect future cancels. Dropping a send operation releases tracking without cancellation; explicit `cancel()` is best effort |
| Closure | `wait_until_closed()` only observes; `close_and_wait(self)` consumes the stream and initiates closure. Drop also closes |
| Teardown | Close admission, reject stale generation/inbox tasks, cancel presence, drop acceptors, abort/join connect/send workers, drop streams and endpoint, stop sync, `Ditto::close(self)` |
| Runtime | Tokio multithread runtime; SDK-enabled compile assertions check `Ditto`, endpoint, and stream `Send + Sync` |
| Compression | Disabled through `ConnectOptions::default()`; framing and hashes remain unchanged |

Lifecycle generations protect pause/resume and shutdown; per-peer inbox identity
also prevents a canceled connection's completion from reinstalling an old stream
after reconnect. Status events carry their generation. The lower sorted peer key
initiates both topics; each stream sends and receives in both directions.
Presence is discovery; only an installed state stream triggers Hello. Periodic
Hello re-advertisement repairs the initial binding-side message race.

Reliable in/out queues are bounded to 64 frames and 2 MiB per peer; live lanes
retain at most two frames with drop-oldest behavior. Overflow and failed or
indeterminate sends break that peer's streams and repair via Hello/snapshots.
Final snapshot decoding runs off ingress threads, and durable admission must
succeed before advertising its digest or acknowledging hydration.

## Validation on 2026-12-05

Host: Apple Silicon macOS; Rust/Cargo 1.91.0. The results below refer to the
published `5.4.0-dev.data-streams.1` packages, not the earlier source build.

| Check | Result |
|---|---|
| Main `Cargo.lock` update | Passed; SDK/sys/base are the exact crates.io release with checksums; no Git sources remain |
| SDK-free manifest mirrors and formatting | Passed |
| Published SDK native build | Passed via `scripts/check-sdk.py`; the SDK fetched its exact-version Apple Silicon static library automatically, without native-library overrides |
| SDK-enabled all-target tests | Passed: 38 tests; includes the threading assertion and linked probe test target |
| SDK-enabled strict all-target Clippy | Passed with the published SDK and native library; no `DOCS_RS` bypass |
| SDK-free tests | Passed: 37 tests, including canvas, protocol fixtures, recovery, persistence and fake-network convergence |
| Two-process probe / mixed-platform collaboration | Pending; no networking claim follows from build or pure-test results |

The SDK static-library metadata check reports a Rust edition difference (native
2024, consumer 2021) while both use Rust 1.91.0; the linked macOS build and tests
passed. No runtime peer exchange was attempted without collaboration credentials.

Historical Swift/Kotlin fixture producer checks passed on 2026-11-17. They are
not regenerated for this dependency-only update; Rust fixture tests use the
checked-in bytes. Linux and Windows native builds, radio support, real
cancellation/closure behavior and performance remain unverified. The SDK CI job
now uses the public packages and their native download without private access;
its hosted run has not been verified here.

## Probe and release gate

Following the published-SDK setup in the README, run `scripts/check-sdk.py`, then
run the real probe in two terminals with dedicated matching credentials:

```sh
cd whiteboard-rust
cargo run --locked -p whiteboard-transport --features ditto --example stream_probe -- \
  --env ../.env --data-dir /tmp/wb-probe-a
cargo run --locked -p whiteboard-transport --features ditto --example stream_probe -- \
  --env ../.env --data-dir /tmp/wb-probe-b
```

Each side must print distinct peer keys and receipt of at least three validated
reliable Hello and unreliable preview frames. The probe uses valid `wb_state`
and `wb_live` frames. For an Apple or Android peer, draw several gestures for at
least three seconds to emit previews and state updates. Probe success proves byte
exchange; follow `ACCEPTANCE.md` for board-level convergence and record actual
SDK version, devices and digests. Future SDK updates must change the exact
package pin, refresh the lockfile and validate the matching native library
together; never silently downgrade.
