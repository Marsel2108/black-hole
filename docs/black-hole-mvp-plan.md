# Black Hole — MVP: The Messenger
## Launch plan v0.1 (without a token, AI, or mining)

> 🌐 Русская версия: [black-hole-mvp-plan.ru.md](black-hole-mvp-plan.ru.md)

| | |
|---|---|
| **Date** | 23.11.2026 |
| **Decision** | The MVP is a pure messenger with phone-number registration. Monetization, mining and AI are postponed to later phases (the full vision is in the whitepaper). |
| **Related to** | docs/black-hole-whitepaper.md (the full vision) |

---

## 1. Strategy: why this way

A token, mining and AI are what make a project rich in ambition and dead at launch if there is no product or users. The economics in the whitepaper (§9) show: the network pays back the miners only with hundreds of thousands of active users. So the first stage needs exactly one thing — **to get users**.

The MVP formula:
1. **A familiar entry**: phone-number registration (an SMS code) — as in Signal/Telegram. Zero learning for the user.
2. **A tangible difference**: conversations are genuinely end-to-end encrypted, the number is not exposed in chats, open source code.
3. **Zero crypto in the UX**: no wallets, tokens or "go mining" promises — that is what scares ordinary people away.

Decentralization in the MVP is implemented the grown-up way, but quietly: an open protocol and the ability to run your own relay server. Federation is switched on after the MVP stabilizes.

## 2. What goes into the MVP

| Feature | Priority |
|---|---|
| Phone registration (SMS OTP) | must |
| **Address-book contact discovery**: "which of my contacts is already in Black Hole" | must |
| Number privacy: hidden by default, visibility is a choice (contacts/everyone) | must |
| 1:1 chats with end-to-end encryption (MLS) | must |
| Group chats (MLS groups) | must |
| File and photo sharing | must |
| Push notifications | must |
| An encrypted media store | must |
| History and cross-device sync | should |
| Voice/video calls | v1.1 |
| Federation of relay servers | v1.1 (before the launch — one server) |
| Onion routing of metadata | after the MVP |
| An AI assistant, blockchain, token | phase 2 (the whitepaper) |

## 3. MVP architecture

```
Client (Android/Web/iOS)           Relay server v0 (Rust/Go)
┌───────────────────────┐          ┌──────────────────────────┐
│ MLS sessions (OpenMLS)│◄──TLS───►│ Message delivery         │
│ Local storage         │          │ Offline-recipient queue  │
│ Keys stay local       │          │ Media store (S3-like)    │
└───────────────────────┘          │ OTP verification         │
                                   │ Contact discovery (opt-in)│
                                   └──────────────────────────┘
```

- **Protocol BH v0** — a simplified version of layers L3–L5 from the whitepaper: sessions, rooms, delivery statuses. The specification is documented from day one — this is the foundation of the future federation and compatibility.
- **MLS (Messaging Layer Security, RFC 9420)** — group encryption; the OpenMLS library (Rust) with bindings. A proven solution instead of homemade cryptography.
- **Transport**: HTTPS/WebSocket at v0 (simplicity), libp2p/QUIC — when moving to federation.
- **Push**: FCM (Android), APNs (iOS), Web Push. Push-provider tokens are a known compromise point; we minimize the metadata in the payload.
- **Storage**: Postgres (metadata), S3-compatible storage (media, encrypted on the client).

## 4. The phone: binding for convenience, privacy for peace of mind

The key scenario: the user installs the app, grants access to contacts — and immediately sees which acquaintances are already in Black Hole, and writes to them. No "key addresses" for the sake of the first message. Phone binding is the core of convenience.

**How discovery works (on by default):**
- At install, the client asks for access to contacts and offers to "find acquaintances" (you can decline — then adding manually by number/QR).
- The client sends the server salt+hashes of the numbers from the address book; the server returns "on the network / not". The numbers themselves are not stored — only hashes (peppered, irreversible).
- This is the primary way to start a conversation, as in Signal/Telegram — no learning required.

**The visibility of your own number is a user setting:**
- By default: **the number is hidden** — correspondents see the name and the avatar, but not the number.
- Three modes in the settings: "hidden" / "visible to contacts only" / "visible to everyone".
- Message delivery goes by keys, not by the number: with the number "hidden", communication is fully functional; the phone is needed only for discovery and sign-in.

**The rest:**
- The number is a channel for re-verification and anti-spam: rate limits, risk scoring (repeat registrations from one IP, farm patterns), reports.
- Blocking/changing the SIM ≠ losing the account: the keys and the backup live with the user; the phone is merely the "door".
- Storage: a salted hash + pepper, irreversible; the option "delete the number from the server" in the settings — the binding persists until the next sign-in.

## 5. The MVP stack and budget

| Item | Estimate |
|---|---|
| A Russian SMS gateway | ~0.5–1 ₽/SMS → 10,000 registrations ≈ RUB 5–10K; international ones are 2–20× more expensive — budget a cap of free SMS by region |
| Startup hosting | 3 VPS + S3 + a DB ≈ RUB 10–20K/month (up to 5–10K DAU) |
| Push | free (FCM/APNs) |
| A security audit of the MLS implementation | mandatory before the public launch; budget for it |
| The minimum team | 1 backend (Rust/Go) + 1 mobile (Flutter) + a designer on contract |

## 6. The MVP roadmap

| Phase | Timeline | Result |
|---|---|---|
| **M1. Specification** | M1–M2 | Protocol BH v0 (a spec of formats, sessions, statuses), a relay prototype + a CLI client for tests |
| **M2. The client core** | M3–M4 | Android + Web: OTP registration, 1:1 E2EE chats, local storage |
| **M3. The full MVP** | M5–M6 | Groups, files, push, media, stability |
| **M4. A closed beta** | M7–M8 | 500–1000 invited users, metrics, bug fixing, UX adjustments |
| **M5. The public launch** | M9–M10 | Release, privacy policy, the project page |
| **M6. Federation** | M11–M12 | Opening the relay-server registry, a second source of servers, onion mode in development |

## 7. MVP success metrics

- D30 retention ≥ 25% (the threshold for a messenger to be alive);
- DAU/MAU ≥ 25%;
- median message delivery < 300 ms;
- crash-free sessions ≥ 99.5%;
- ≤ 0.1% of registrations — spam accounts after anti-spam.

## 8. MVP risks

1. **SMS fraud and fake farms** — cheap SIM farms; countermeasures: risk scoring, limits, a captcha for suspicious cases, voice-call verification for high risk.
2. **The network effect** — a messenger without conversation partners is dead. Countermeasure: focus on a single starting niche (teams/communities for whom privacy is a pain point) + easy whitelist contact import.
3. **The legal side of a messenger in Russia** — operator-of-communications/messenger-registry obligations, data retention (Federal Law 152). A legal analysis is needed before the public launch. This is one of the reasons why "own servers" (federation) is a strategic advantage.
4. **MLS complexity** — real, but solved by choosing OpenMLS; an audit is mandatory.

## 9. What comes back later

The blockchain, the BHT token, miners with pools, the idle layer and the AI assistant — all are described in the whitepaper as phase 2. The key change versus the first version of the plan: **elastic emission** (rewards tied to the actual demand for inference) instead of a fixed schedule — based on the results of an equilibrium calculation. The AI network switches on when the messenger has a live audience creating demand for compute.

---

*The MVP plan is a working document. The whitepaper is preserved as the full vision; in case of discrepancies, this file takes priority.*
