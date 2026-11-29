# Black Hole Protocol
## Whitepaper v0.1 (discussion draft)

> 🌐 Русская версия: [black-hole-whitepaper.ru.md](black-hole-whitepaper.ru.md)

**Date:** 23.11.2026 · **Status:** concept · **Language:** EN
**Slogan candidates:** "Communication falls into a black hole — and never comes out" / "A decentralized messenger with collective AI"

---

## 1. Executive Summary

Black Hole is an open decentralized protocol and messenger in which:

1. **Communication belongs to users**: there is no central server; an account is a key pair; conversations are end-to-end encrypted (E2EE).
2. **Artificial intelligence is built into the protocol**, not bolted on top: every user can run inference tasks (text generation, translation, summarization, transcription) through a network of decentralized nodes.
3. **Computation is provided by network participants** ("miners") who run AI models on their GPUs and earn rewards in the native token **BHT (Black Hole Token)**.
4. **A native blockchain** maintains the ledger: identities, the node registry, escrow settlement for compute, reputation, and voting.

The key novelty compared to existing projects: we are not building "yet another GPU marketplace" (Render, Akash) or "yet another machine-learning network" (Bittensor), but connecting a messenger to the compute market in a way that the messenger creates **continuous internal demand** for inference. This addresses the core ailment of AI networks — the absence of a real consumer of compute.

> **⚠ Important decision of 23.11.2026:** the launch proceeds in stages. First comes the **MVP messenger without a token, mining, or AI** (phone-number registration, E2EE, familiar UX) — the plan is in a separate document, `black-hole-mvp-plan.md`. This whitepaper describes the full vision (phase 2+): it is not cancelled, only postponed beyond the MVP horizon. In case of discrepancies, the MVP plan takes priority.

---

## 2. Problem and vision

### 2.1. Market problems
- Centralized messengers (WhatsApp, Telegram) own metadata and can change the rules at any moment.
- Decentralized protocols (Matrix, XMPP, SimpleX, Session) solve privacy but offer no built-in AI — users have to go to corporate APIs (OpenAI, Google), where prompts end up with third parties.
- Decentralized AI networks (Bittensor, Render, Akash, io.net) have compute but weak mass-market demand: their economics run on speculation.
- The user pays twice: in money for the subscription and in data for the "free" AI.

### 2.2. The Black Hole vision
- **Privacy by default**: E2EE for all messages and all AI requests. A model request is encrypted so that the executing node receives a minimum of metadata.
- **AI as a utility**: a network of GPU nodes "under the hood" of the messenger. The user pays in tokens for generated tokens; the GPU owner earns tokens for useful work.
- **A free basic tier**: small requests are covered by the network's internal subsidy pool, so the product remains free for the average user.
- **An open protocol**: the specification is public; clients and nodes may be built by any team.

### 2.3. Why "Black Hole"
The metaphor: information falls into a black hole — toward the recipient, but not toward an observer. The event horizon is the E2EE boundary: beyond it, physics (mathematics) forbids leakage.

---

## 3. General architecture

The protocol consists of six layers:

```
┌─────────────────────────────────────────────────────────────┐
│  L6  APPLICATIONS   clients: mobile, desktop, web, bots     │
├─────────────────────────────────────────────────────────────┤
│  L5  MESSAGING      rooms, groups, histories, calls (later) │
├─────────────────────────────────────────────────────────────┤
│  L4  ENCRYPTION     MLS sessions, metadata isolation        │
├─────────────────────────────────────────────────────────────┤
│  L3  TRANSPORT      P2P + relay nodes, onion optional       │
├─────────────────────────────────────────────────────────────┤
│  L2  IDENTITY       DID keys, aliases, no-phone-no-email    │
├─────────────────────────────────────────────────────────────┤
│  L1  SETTLEMENT     BHT blockchain: node registry, escrow, PoUW │
└─────────────────────────────────────────────────────────────┘
        + L2.5  AI-COMPUTE LAYER (cross-cutting compute layer)
```

---

## 4. Layer 1. Blockchain and settlement

### 4.1. Foundation
- **We are not writing a blockchain from scratch.** The base is the **Substrate** framework (Rust): ready-made consensus, networking, accounts, runtime modules. An alternative is the Cosmos SDK. The decision is fixed at the MVP stage; the default is Substrate (this is what Bittensor is built on, production-proven).
- **Consensus**: PoS (BABE+GRANDPA in Substrate) for chain security plus **a separate layer accounting for useful work (PoUW)**: rewards for AI inference are recorded in the "compute" runtime pallet.

### 4.2. What is stored on-chain
| Object | Example | Size |
|---|---|---|
| Identities | DID + public key | bytes |
| Node registry | address, GPU profile, stake, attestations | kilobytes |
| Compute tasks | prompt-commitment hash, price, status | bytes |
| Settlements | transfer, escrow, burn | bytes |
| Reputation | root score hash of nodes | bytes |

Message texts, prompts and responses **never go on-chain** — only hashes and commitments. This is critical for privacy and for chain size.

### 4.3. Runtime modules (Substrate pallets)
1. `pallet-identity` — DID registry, key rotation, anti-spam deposit.
2. `pallet-nodes` — compute-node registration, staking, attestations, slashing.
3. `pallet-compute-market` — intake of inference requests, escrow, settlement, disputes (see §8).
4. `pallet-rewards` — emission for useful work, distribution.
5. `pallet-gov` — on-chain voting: fee parameters, model registry, chain upgrades.
6. `pallet-subsidy` — the free-inference pool for basic user actions.

---

## 5. Layer 2. Identity

- **No phone, no e-mail.** An account = a key pair (Ed25519 / X25519). Display name and avatar are optional.
- **DID format**: `did:bh:<chain-id>:<pubkey-hash>` — W3C DID compatible.
- **Cross-device**: a recovery phrase (BIP-39-compatible) + export of an encrypted backup of MLS group state.
- **Key rotation**: the protocol supports replacing the signing key without losing the account (the rotation event is written to the chain).
- **Anti-spam**: a micro-deposit per account (refunded when the account is "burned") + reputation-based rate limits. There are no SIM cards — protection against fake farms is economic rather than phone-based.
- **Name aliases**: optionally bind a human-readable name `@alice` to a DID via paid registration (with a burned fee) — an option, not an obligation.

---

## 6. Layer 3. Transport and routing

### 6.1. Node roles
| Role | What it does | Requirements |
|---|---|---|
| **Relay node** | forwards and caches encrypted messages; delivery queue for offline recipients | minimal (1 CPU, 2 GB) |
| **Compute node (miner)** | runs AI inference | GPU (8 GB VRAM or more) |
| **Archival node** | stores the full chain and room history with the participants' consent | large disk |
| **Bridge node** | bridges to Matrix/XMPP/SMTP | CPU |
| **Bootstrap node** | discovery points for new nodes (an analogue of DNS seeds) | static IP |

Any node may combine roles. The network fee is distributed across roles proportionally to the work.

### 6.2. Message delivery
- Default transport: QUIC over libp2p (NAT resilience, cross-platform).
- **The "mailbox" model**: if the recipient is offline, the message rests encrypted on their relay node (retention is paid in BHT; a basic quota is free).
- **Onion mode (optional)**: routing through 3 relay nodes so that the home relay cannot see the correspondent. Metadata is minimized: a relay knows only the previous and the next hop.
- **Offline feature**: P2P transfer over Bluetooth/LAN (as in Briar) — messages go into a queue and are delivered once a connection appears.

### 6.3. Discovery
1. A bootstrap list is baked into the client.
2. DHT (Kademlia) for finding nodes by public key.
3. An on-chain registry of relay nodes (with reputation) — resistant to spoofing.

---

## 7. Layer 4. Encryption

- **The base standard: MLS (Messaging Layer Security, IETF RFC 9420)** — modern group E2EE with efficient key rotation for large groups. A deliberate choice instead of a homegrown ratchet: MLS is already being adopted by the industry (rolling out across the Apple/Google ecosystems).
- **Private chats**: 1:1 sessions are MLS-compatible, with Perfect Forward Secrecy.
- **AI requests**: the prompt is encrypted twice — (1) with the E2EE session key (for history), (2) with an ephemeral key for the compute node. The compute node receives a one-time encrypted request and has no access to the conversation history.
- **Node attestation**: the client verifies the attestation (see §8) before sending a prompt.
- **No homemade cryptography**: only audited primitives (X25519, Ed25519, AES-256-GCM / ChaCha20-Poly1305, HKDF). Post-quantum key exchange (ML-KEM) is on the roadmap.

---

## 8. AI-Compute Layer (the heart of the project)

### 8.1. Task lifecycle

```
User                Client            Network              Blockchain
    │  writes to the bot/assistant │              │                      │
    ├────────────────────────►              │                      │
    │                        ├─ builds a ComputeTask (JSON)        │
    │                        ├────────────► the scheduler picks a node │
    │                        │              ├─ escrow BHT ────────►│
    │                        │              ├─ encrypts the prompt with the node key
    │                        │◄─ result + attestation ── node     │
    │  ◄── response (E2EE) ──┤              │                      │
    │                        │              │ settlement (3 min)──►│
    │                        │              │   dispute? ─► challenge │
```

**ComputeTask (JSON, sketch):**
```json
{
  "task_id": "0x…",
  "model_hash": "b3:sha256:…",
  "prompt_ciphertext": "…",
  "max_tokens": 512,
  "temp": 0.7,
  "escrow": "12.5 BHT",
  "verification": "tee | opml | zkml",
  "ttl": 300
}
```

### 8.2. Models and the registry
- Models are published as containers with a weights hash. The hash is written to the on-chain model registry (via governance).
- A miner queues a model for tasks; the client chooses: lowest price / highest speed / TEE-only nodes.
- Model policy at launch: **open-weights only** (Llama, Mistral, Qwen, Whisper, etc.) — zero licensing cost, a public weights hash, no developer telemetry. Closed/paid models do not enter the MVP registry; in the future — a separate channel with contracts and weights escrow.

### 8.3. Verification — three modes
The problem: how to make sure a node actually ran the claimed model rather than returning a forgery?

| Mode | Mechanics | Overhead cost | Where applied |
|---|---|---|---|
| **TEE** | the node runs the model in a trusted environment (e.g., NVIDIA H100/H200 confidential computing or Intel TDX) and attaches a hardware attestation; the client verifies the quote before sending the prompt | ~5% latency | the basic mode for paid tasks |
| **opML (optimistic)** | the result is published with a 3-minute dispute window; 2–3 random checker nodes re-run the task on demand; on a mismatch — the node's stake is slashed | nearly zero; only checkers are paid | cheap/mass tasks |
| **zkML (spot checks)** | selective zk-proofs of inference correctness for small models (up to ~10M parameters is practical today) | high proving costs | critical tasks, audits |

**Dispute economics:** the executing node freezes a stake. A false result → 50% of the stake is burned, 50% goes to the checkers and the injured party. A false accusation → the accuser is penalized. A task is flagged as "disputed" with probability p (a governance parameter).

**The practical compromise:** for large LLMs, zkML is still impractical (proofs for a 13B model take tens of minutes; for 70B+ it is beyond near-term reach), so the working combination for the MVP is **TEE for expensive tasks + opML for mass tasks + zkML for small models and spot checks**. As the zkML tooling matures, the share of zk checks grows.

### 8.4. Privacy of AI requests
- The prompt is encrypted with the node's one-time key (X25519 ECDH) → the node sees the request but not the history.
- Metadata is additionally blurred: a request lands in a batch of N≥8 concurrent tasks; the node cannot tell whose it is.
- **TEE strict-privacy mode**: the prompt is decrypted only inside the enclave — even the node never sees it in the clear (for sensitive tasks).

### 8.5. Compute Pools

A miner works in one of two modes: a **solo node** or a **pool member**. A pool is a coordinated group of compute nodes under a single operator; it is analogous to a PoW mining pool, but for useful computation.

**Pool anatomy:**
- **Pool operator** — runs a coordinator node: accepts tasks from the network scheduler, distributes them across the pool's nodes, aggregates results, publishes proofs of work.
- **Pool nodes** — work through the operator and receive a share of the reward proportional to verified work (share-based accounting, as in classic pools).
- **On-chain pool registration**: an on-chain record with a profile (models, GPU types, privacy policy: TEE-only / region / SLA), the operator's stake, and the pool fee (capped at 5%, a governance parameter).

**Why pool capacities together:**
- **Large models**: inference of 70B+ LLMs is sharded across the pool's nodes (tensor/pipeline parallelism) — a solo node with 8 GB of VRAM participates in a cluster it could never sustain alone.
- **Batching**: the pool aggregates small user requests into batches — GPU utilization rises and the per-token inference price falls.
- **SLA and failover**: a task that a node fails is instantly retried within the pool — for the user, a node failure is invisible.
- **Caching**: shared KV-prefix caches and weights caches at the pool level.

**Pool economics:**
- Reward per task: escrow → pool → distribution proportional to verified work over the period, minus the operator's fee.
- Honesty: network checkers verify a pool's results as they would any node's; in case of falsification, the operator's stake is slashed along with the shares of the nodes implicated by the share log.

**Protection against pool centralization:** a cap on any single pool's share of epoch rewards (initially 15%, a governance parameter) — above the threshold, the pool's reward is reduced by a decreasing multiplier. Plus one-click switching between pools for a miner, with no loss of node reputation.

**Join someone else's pool or create your own:**
- Joining: zero scheduling overhead, minus the pool fee (1–5%) — the path of a solo miner.
- An own pool: the operator recruits nodes, maintains the coordinator infrastructure and earns a fee on other people's work — a business role; the entry threshold: an operator stake + SLA commitments.

### 8.6. Idle Work Layer: idle capacity works for the project

When demand for inference is below supply (nights, weekends, the early stage of the network), miners' GPUs stand idle — and the miner's economics collapse. Instead of "empty mining", the network's idle capacity is directed at developing Black Hole itself: analyzing and improving the protocol, the blockchain, the clients and the models.

**The idle-layer task catalog:**
1. **Security**: fuzzing of the consensus and runtime code, static analysis, vulnerability hunting in clients and nodes, attacks on the testnet with payment for a confirmed exploit.
2. **Code**: LLM review of pull requests, test generation, refactoring proposals, finding discrepancies between the code and BHIP specifications.
3. **Models**: distillation and quantization of models for cheap GPUs, node performance benchmarks, fine-tuning on public data with the participants' consent (opt-in + differential privacy).
4. **Protocol**: economics simulations (scheduler, burn-and-mint, auctions), verification of specifications, scheduling optimization.
5. **Ecosystem**: translation and proofreading of documentation, validation of client builds.

**Verification of idle work is mandatory — otherwise this is a way of minting tokens:**
- *Deterministic tasks* (fuzzing, tests, static analysis): the result is reproducible; checkers repeat it in minutes — verification is cheap.
- *Creative tasks* (LLM reviews, improvement proposals): a double loop — other idle nodes rank the findings; final acceptance goes through human review and on-chain governance (a miners-competition / validator-scoring model, as in Bittensor). We do not pay for the process — only for an accepted result: a confirmed bug, a merged PR, a passed benchmark.

**The idle layer's economic discipline:**
- The idle reward is ≤ 35% of the inference rate: real user requests always take priority for a node.
- The annual idle budget of the emission is capped (initially 10% of the annual emission, a governance parameter) — self-improvement must not turn into an endless emission pump.
- Utility is re-evaluated by governance: task types that produce no accepted results for N consecutive months are removed from the reward loop.

**Hard limits on AI autonomy:**
- The AI analyzes, proposes, optimizes and verifies — but any patch to the protocol, clients or the model registry goes through PR + human review + on-chain governance.
- Access to production infrastructure, keys and the master weights of the foundational models — humans only.
- Training on user conversations is forbidden without an explicit opt-in; message privacy is a core principle of the protocol, and the idle layer cannot bypass it.

---

## 9. Tokenomics: BHT (Black Hole Token)

### 9.1. The role of the token
1. **A settlement unit** for inference (the network's mandatory settlement token).
2. **A reward** for miners and relay nodes for useful work.
3. **A stake** for nodes (SLA guarantees and slashing).
4. **Voting** in governance.

### 9.2. Emission and burning
- **A fixed maximum**: 1,000,000,000 BHT.
- **Emission** — only for verified useful work (inference, relay work), on a decreasing curve (analogous to Bittensor: halving cycles).
- **Burn-and-mint**: part of the inference fee is burned. The rule: when demand for compute exceeds the supply of capacity → the fee is burned more aggressively → deflationary pressure; when capacity is in surplus → emission for work is suspended. This is the protection against "empty emission" and the main economic circuit.
- **The subsidy pool**: 5% of the emission is reserved for free basic inference for ordinary users.

### 9.3. Distribution (sketch, finalized by governance)
| Share | To whom | Vesting |
|---|---|---|
| 40% | miners and relay nodes (emission over 10 years) | as work is done |
| 15% | the protocol foundation (development, audits, grants) | 4 years, linear |
| 10% | the team | 4 years, 1-year cliff |
| 15% | early investors / private sale | 2–3 years |
| 10% | liquidity reserve and DEX | progressive |
| 10% | the community (airdrop, bounties, beta testers) | immediately |

### 9.4. Economic balance
The price of inference in BHT is tied to the miner's real costs (electricity, GPU depreciation) through a market auction of requests, rather than to a fixed exchange rate — this protects against a gap between "the cost of compute" and "the speculative token price".

---

## 10. Security model

### 10.1. Threats and countermeasures
| Threat | Countermeasure |
|---|---|
| Node spoofing / Sybil | staking + TEE attestation + reputation |
| Falsified inference | escrow + checkers + slashing |
| Message interception | E2EE MLS, PFS |
| Metadata correlation | onion mode, batching, minimal logging |
| A 51% attack on the chain | PoS stake + slashing |
| Client compromise | signed builds, reproducible builds, public code |
| Spam | an account micro-deposit, reputation quotas |
| Prompt leakage through the model | open-weights models only, with a guarantee of no telemetry; TEE for sensitive tasks |

### 10.2. Principles
- No telemetry by default. Analytics — opt-in and anonymized only.
- Open source for clients and nodes. A node without open source gets no TEE trust.
- An external audit before mainnet: cryptography, smart contracts, the node protocol.

---

## 11. Comparison with peers

| Criterion | Black Hole | Matrix/Element | Session | Bittensor | Render/Akash |
|---|---|---|---|---|---|
| Decentralization | yes | yes (federation) | yes (nodes) | yes | yes |
| E2EE by default | yes | yes (private chats) | yes | — | — |
| Registration | in the MVP — by phone number (the number is not exposed in chats); the phone is the "door", the identifier is the key | depends on the server | no phone | — | — |
| Built-in AI | yes, via the network | no | no | AI without a messenger | no |
| Token for work | yes (PoUW) | no | yes (Oxen) | yes (TAO) | yes |
| Mass demand for compute | yes (the messenger) | — | — | weak | medium |

---

## 12. Roadmap

### Phase 1 (current): the MVP messenger — see `black-hole-mvp-plan.md`
| Phase | Timeline | Result |
|---|---|---|
| **M1. Specification** | M1–M2 | Protocol BH v0, relay prototype + CLI client |
| **M2. Client core** | M3–M4 | Android + Web: OTP registration, 1:1 E2EE chats |
| **M3. Full MVP** | M5–M6 | Groups, files, push, media |
| **M4. Closed beta** | M7–M8 | 500–1000 invited users, metrics |
| **M5. Public launch** | M9–M10 | Release, privacy policy |
| **M6. Federation** | M11–M12 | Opening the relay-server registry |

### Phase 2 (after a stable MVP): the full vision — this whitepaper
| Phase | Timeline | Content |
|---|---|---|
| **F1. Protocol spec v1** | after M5 | BHIP documents, SDK |
| **F2. Blockchain** | after M6 | A Substrate chain, pallets identity/nodes/market/rewards, a test network |
| **F3. Compute network** | next | A miner node (CUDA/OpenCL, llama.cpp/ONNX), scheduler, TEE mode, solo nodes |
| **F4. An AI assistant on the network** | next | Inference via the compute network, elastic emission (see §9) |
| **F5. Testnet** | next | A public test network, bounties, an external audit, compute pools |
| **F6. Mainnet** | next | Token launch, the miner program, marketing |
| **F7. Growth** | next | iOS features, the zkML share, bridges, developer grants |

---

## 13. Open questions (to be worked out in F0–F1)

1. An exact slashing model for false LLM inference results (how do you measure the "correctness" of nondeterministic generation? Option: verification by verifiable properties — format, length, hashes of temperature=0 samples).
2. The jurisdiction of token issuance and the foundation structure.
3. The minimum GPU size for economically justified participation.
4. The content moderation policy in a decentralized network (relay nodes see only ciphertext; the "moderation by clients" rule).
5. The request-auction pricing model (first-price vs sealed-bid).

---

## 14. Glossary

- **Compute Pool** — a coordinated group of compute nodes under an operator; the reward is distributed in proportion to verified work.
- **Idle Work Layer** — the idle-capacity mode of the network: performing tasks that develop the project itself (audit, tests, optimization) instead of standing empty.
- **BHT** — the Black Hole Token, the native token of the network.
- **Compute node (miner)** — a participant providing GPUs for AI inference.
- **Relay node** — a routing node for encrypted messages.
- **MLS** — Messaging Layer Security, the IETF group-encryption standard (RFC 9420).
- **TEE** — Trusted Execution Environment, an isolated hardware environment with attestation.
- **opML** — optimistic verification: a result counts as correct if it is not disputed within the time window.
- **zkML** — a zero-knowledge proof of inference correctness.
- **PoUW** — Proof of Useful Work: a consensus reward for useful computation instead of hash puzzles.
- **BHIP** — Black Hole Improvement Proposal, the protocol standardization process.

---

*This document is a working draft. All parameters (emission shares, timelines, security flags) are subject to approval through governance after launch.*
