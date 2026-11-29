# Black Hole Protocol — Specification v0
## BH v0.1 · Specification for the MVP messenger

> 🌐 Русская версия: [black-hole-protocol-spec-v0.ru.md](black-hole-protocol-spec-v0.ru.md)

| | |
|---|---|
| **Status** | Draft (M1) |
| **Scope** | MVP: one relay server, Android/Web/iOS clients, E2EE |
| **Related to** | `black-hole-mvp-plan.md` (phase M1), `black-hole-whitepaper.md` (the full vision) |
| **Crypto basis** | MLS (IETF RFC 9420), OpenMLS; Ed25519/X25519; AES-256-GCM |

---

## 1. Goals and scope

The specification describes a minimal working protocol: phone-number registration, private 1:1 chats and groups, files, delivery statuses, contact discovery. Everything related to the blockchain, the token, mining and AI is out of scope (phase 2, the whitepaper).

Design principles:
1. **Privacy by default**: the server cannot read the message content and does not store phone numbers in the clear.
2. **Client simplicity**: the protocol must not require anything from the client beyond a cryptographic library and HTTP.
3. **Forward compatibility**: all structures are versioned (`v` in every object) — federation and phase-2 extensions do not break v0.
4. **The identifier is the key, not the number.** The phone is the door and the discovery, not the delivery address.

## 2. Terminology

- **DID** — a user identifier: `bh:1:<base58(32-byte Ed25519 pubkey)>`.
- **Device** — an instance of the client with a key pair. A user has 1..N devices.
- **Relay** — the delivery server (in the MVP, a single one, "the first server").
- **Room** — a 1:1 chat or a group; an internal `room_id`.
- **MLS group** — an MLS cryptographic group with epochs and a member tree.
- **Envelope** — an encrypted message envelope (see §7).
- **KeyPackage** — an MLS structure for adding a device to a group.

## 3. Identity and devices

### 3.1. Keys
- **Identity key** (Ed25519) — the user's long-term key. The DID is derived from it.
- **Device**: its own pair of Ed25519 (signing) + X25519 (exchange). A device signs its own messages.
- **MLS**: every device generates a KeyPackage (leaf node) — the basis for being added to groups.

### 3.2. Multi-device
- All of a user's devices are members of the MLS groups of each of their rooms. A message is visible to all of the user's devices.
- Adding a device: an existing device signs the invitation of the new one (authentication by login + OTP confirmation on the old device).

### 3.3. Backup and recovery
- A recovery phrase (BIP-39, 24 words) is generated at first install; the identity keys and device secrets are encrypted with the phrase (Argon2id + AES-256-GCM).
- Exporting an encrypted state backup (local databases) to the server is an option; the file is encrypted by the client, and the server stores the blob with no access to it.

## 4. Registration and authentication

### 4.1. Flow
```
1. The client generates an identity keypair → computes the DID.
2. POST /auth/otp/request {phone_number, did, device_pubkey}
   The server: rate limiting (5/hour/number), generates an OTP (6 digits, TTL 5 min),
   sends the SMS, stores the peppered hash of the number + the OTP hash.
3. The client: the user enters the code.
4. POST /auth/otp/verify {did, device_pubkey, otp}
   The server: OTP verification → creates the account {did, phone_hash, created_at},
   issues the token pairs:
     access_token  (JWT, TTL 1 hour)
     refresh_token (TTL 30 days, rotated on every refresh)
5. The client generates a recovery phrase and shows it to the user once.
```

- **Number re-binding**: changing the number = a new verification cycle + a `phone_moved` event (contacts holding the old number receive a discovery update).
- **Tokens**: bound to `device_id`; revoking a device invalidates the tokens.

### 4.2. Storing the number on the server
- `phone_hash = HMAC-SHA256(pepper, the E.164 number)`, where the pepper is a rotating server secret.
- Hash enumeration without the pepper is impossible; the pepper never leaves the HSM/KMS.
- Discovery uses a separate salt, `disc_salt` (see §5) — so that the verification hash and the discovery hash do not correlate.

## 5. Contact discovery

```
POST /contacts/lookup
Authorization: Bearer <access_token>
Body: { "phone_hashes": [ "<client_hash(n)>", ... ] }   // up to 1000 per request
Response: { "results": [
    { "client_hash": "...", "present": true,
      "did": "bh:1:...", "display_name": "…", "avatar_url": "…" }
]}
```

- `client_hash = HMAC-SHA256(disc_salt, the E.164 number)`, computed on the client.
- The client syncs the address book periodically (by default every 24 h and at startup); the server does not maintain a persistent map of "whose contact is whose" — only answers to requests; request logging is disabled except for anti-abuse counters.
- The user can disable discovery (their number stops appearing in other people's responses) — a "stealth" mode in the settings.

## 6. Transport

- **REST (HTTPS, TLS 1.3)** — management: authentication, groups, keys, media, settings.
- **WebSocket (WSS)** — realtime: new-message events, statuses, typing, presence.
  - Heartbeat ping/pong every 30 s; reconnection with exponential backoff.
  - After reconnect: `GET /sync?since=<cursor>` — a catch-up of missed events (the server keeps events in a queue for up to 30 days).
- **WS frame size**: ≤ 256 KB; media goes through §10, not through the WS.

## 7. Message format

### 7.1. The envelope
The content is encrypted with the MLS layer; only the envelope is visible to the server:

```json
{
  "v": 1,
  "msg_id": "uuidv7",
  "room_id": "uuid",
  "sender_device_id": "did:bh:…:…/device-…",
  "mls_epoch": 12,
  "ciphertext": "<base64 MLS application message>",
  "sent_at": 1763896800,
  "kind": "app"          // app | control
}
```

- **kind=app** — substantive messages (text, media, reactions, receipts) — encrypted with MLS.
- **kind=control** — MLS service commands (commit, welcome, handshake) — handled by the MLS layer.

### 7.2. Decrypted content (client plaintext)
```json
{
  "type": "text",             // text | media | reaction | receipt | edit | delete | system
  "body": "…",
  "reply_to": "msg_id|null",
  "mentions": ["did:…"],
  "created_at": 1763896800,
  "props": { }
}
```

- `text` — text ≤ 8192 bytes of UTF-8.
- `media` — a blob reference + metadata (see §10).
- `reaction` — a reaction to a msg_id.
- `receipt` — a receipt status (see §9).
- `edit`/`delete` — editing/revoking a message (by msg_id; the server sees only a re-encrypted message).

### 7.3. Sending
```
POST /rooms/{room_id}/send   (or over the WS: {type:"msg.send"})
Body: { "msg_id": "...", "ciphertext": "...", "mls_epoch": 12 }
```
The server: verifies the sending permission, enqueues for the recipients (if online — WS push), replies with `msg.ack`.

## 8. Rooms and groups

- **room_id** — UUIDv7; the room creator is the owner of the settings.
- **Groups on MLS**: the creator collects the participants' KeyPackages (via `/keys`), forms the group, and sends a Welcome message to each. Everything happens on the clients — the server sees only envelopes.
- **Roles**: `owner`, `admin`, `member`. The server only knows the did ↔ room_id mapping (for routing) and the roles (for rate limits); these are MVP-stage metadata — when moving to federation, metadata privacy is strengthened (onion mode).
- **Adding/removing a participant** — an MLS commit; `kind=control`.
- **Public invite links** — v1.1.

## 9. Delivery statuses

Receipts are generated by the clients, not the server (the server does not know when something was read):

```
Sender: the msg is sent → the server ack (sent)
Recipient: the envelope is accepted by the client → receipt{delivered}
Recipient: the screen displays the chat → receipt{read}
```

- `receipt` — an encrypted message of type `receipt` inside the MLS group: `{receipt_for: [msg_id...], state: "delivered"|"read"}`.
- Batching: receipts are aggregated (no more than 1 per 2 s per room) — saving traffic and metadata.
- "Typing" — a server event without encryption (`{type:"typing", room_id, device_id}`) — a deliberate MVP compromise: flagged in the privacy policy as metadata.

## 10. Media

1. The client generates a `media_key` (32 bytes), encrypts the file with AES-256-GCM (chunked, 1 MB per chunk, the chunk key = HKDF(media_key, seq)).
2. The client requests `POST /media/upload` → a signed URL (TTL 15 min) for the object storage, and uploads the blob.
3. A `media` message is sent to the chat: `{blob_url, media_key_ciphertext (in the MLS message), mime, size, sha256, thumbnail}`.
4. The recipients download the blob and decrypt it with the key from the MLS message.
5. Retention: the blob is stored for 30 days after the last download (a room setting); the server cannot decrypt it.

## 11. Push notifications

- The push payload is **empty of content**: only `room_id` and an unread counter. The client decrypts the content locally after waking up.
- A badge/"New message" text without content — privacy even from the push services.

## 12. Relay-server API

| Method | Path | Purpose |
|---|---|---|
| POST | /auth/otp/request | requesting an SMS code |
| POST | /auth/otp/verify | confirmation, token issuance |
| POST | /auth/token/refresh | refresh-token rotation |
| GET | /me | the current user's profile |
| PATCH | /me | name/avatar/privacy settings |
| POST | /devices | registering a new device |
| DELETE | /devices/{id} | revoking a device |
| POST | /contacts/lookup | hash-based discovery (§5) |
| GET | /keys/{did} | the device's KeyPackages |
| POST | /keys | publishing a new KeyPackage |
| POST | /rooms | creating a room |
| GET | /rooms | the user's room list |
| POST | /rooms/{id}/members | (control-plaintext) — mirroring the MLS membership for routing |
| POST | /rooms/{id}/send | sending an envelope |
| GET | /sync?since= | catching up on missed events |
| POST | /media/upload | a signed URL |
| POST | /reports | reporting a user (abuse) |
| WSS | /stream | realtime events |

WS events: `msg.new`, `msg.ack`, `receipt.new`, `typing`, `presence.update`, `room.update`, `contact.changed`.

## 13. Errors

| Code | Meaning |
|---|---|
| 4001 | The OTP has expired |
| 4002 | Rate limit (SMS/registration) |
| 4010 | The token is invalid |
| 4030 | No permission in the room |
| 4040 | Room/user not found |
| 4090 | An epoch conflict (MLS commit) — the client should re-sync |
| 4290 | The discovery limit has been exceeded |

All errors use the format `{"error": {"code": 4001, "message": "…"}}`; the client localizes them.

## 14. Privacy and retention

| Data | Where | Retention |
|---|---|---|
| Message content | clients only (E2EE) | forever (with the users) |
| Envelopes | the relay | 30 days in the offline queue, deleted after delivery |
| The number (hash+pepper) | the relay | while the account is active |
| Discovery-request hashes | the relay | not logged, except for abuse counters |
| Media blobs | object storage | 30 days after the last download |
| Metadata (room_id ↔ did, roles) | the relay | required for routing; phase 2 — onion mode |

## 15. Versioning

- Every object carries a `v`. The client must be able to reject unsupported versions (not crash).
- Protocol changes — only via BHIP (draft → review → accepted).
- Backward compatibility: at least 2 previous minor versions at the moment a new release ships.

## 16. Open questions

1. The details of cross-server federation (v1.1): the sync format between relay nodes, trust in third-party servers (MLS groups require delivery to everyone — a receipt protocol between servers is needed).
2. Push privacy: a proxy-notification option (as with Signal's iOS proxies) — a future direction.
3. Groups of > 1000 participants: the MLS tree copes, but OpenMLS performance on large groups should be measured.
4. Anti-spam: when to enable ring verification for suspicious numbers.

## 17. References

- MLS: IETF RFC 9420 (Messaging Layer Security).
- OpenMLS — the reference MLS implementation in Rust.
- Signal: the phone-based discovery model (salted hashes) — a practical reference.
- The Black Hole v0.1 whitepaper — the full vision (phase 2).

---

*The BH v0.1 specification is a working document for M1. Changes go through BHIP.*
