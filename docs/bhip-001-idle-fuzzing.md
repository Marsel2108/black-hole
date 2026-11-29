# BHIP-1: Verifiable Fuzzing Task
## The specification of the first idle task of the Black Hole network

> 🌐 Русская версия: [bhip-001-idle-fuzzing.ru.md](bhip-001-idle-fuzzing.ru.md)

| | |
|---|---|
| **Status** | Draft |
| **Type** | Standards Track · Compute Layer (Idle Work) |
| **Related to** | Whitepaper v0.1, §8.6 (the Idle Work Layer), §8.3 (verification) |
| **Authors** | The Black Hole project |
| **Date** | 22.11.2026 |

---

## 1. Motivation

The Idle Work Layer starts with a task that **cannot be faked undetected and can be verified cheaply**. Fuzzing is the ideal candidate:

- the result is deterministic: a crash either reproduces on a given input or it does not;
- verification takes minutes, not hours (unlike LLM inference);
- the benefit is direct: the network hunts for vulnerabilities in its own code (the node, the client, the runtime pallets) instead of paying outside auditors for every release.

The first implementation addresses three things at once: it tests the viability of the idle loop, loads the verification and slashing mechanics with real tasks, and produces a measurable product (crash reports).

## 2. Scope

The targets are only modules from the **approved source registry** (a governance-controlled list of public repositories with a pinned commit):

- `bh-node` (the Substrate runtime + pallets);
- `bh-relay` (the transport node);
- client message parsers (formats, where historically most vulnerabilities live);
- the scheduler's integration code.

Fuzzing third-party libraries is outside the scope of BHIP-1 (they are fuzzed upstream); getting into the registry is a separate governance decision.

## 3. The task format (ComputeTask, the `idle/fuzz/v1` profile)

```json
{
  "bhip": 1,
  "profile": "idle/fuzz/v1",
  "task_id": "0x…",
  "target": {
    "repo": "github.com/blackhole/bh-node",
    "commit": "9f4e2a…",
    "build_artifact_hash": "sha256:…",
    "entrypoint": "fuzz_targets/messages_fuzz"
  },
  "fuzzer": {
    "engine": "libFuzzer",          // libFuzzer | AFL++ | honggfuzz
    "engine_version": "16.0",
    "sanitizers": ["ASAN", "UBSAN"],
    "seed_corpus_hash": "sha256:…",
    "dict_hash": "sha256:…"
  },
  "budget": {
    "cpu_seconds": 3600,
    "ram_mb": 4096,
    "net_access": false,
    "sandbox": "nsjail"
  },
  "limits": {
    "max_crash_reports": 10,
    "max_input_blob_kb": 256
  },
  "economics": {
    "escrow": "0.4 BHT",
    "reward_base": "0.05 BHT",
    "reward_per_crash": "0.15 BHT"
  }
}
```

The task is signed by the scheduler; the escrow is locked on-chain until settlement.

## 4. The result format (FuzzResult)

```json
{
  "task_id": "0x…",
  "node_id": "did:bh:…:…",
  "stats": {
    "executions": 1240000,
    "cpu_seconds_used": 3600,
    "coverage_files": 89,
    "coverage_pct": 61.4
  },
  "coverage": {
    "format": "lcov",
    "map_hash": "sha256:…",
    "per_file_merkle": ["sha256:…", "…"]
  },
  "crash_reports": [
    {
      "crash_hash": "sha256:…",
      "dedup_key": "sha256:…",
      "input_blob_hash": "sha256:…",
      "input_blob": "<base64, ≤256 KB>",
      "sanitizer": "ASAN",
      "stack_hash": "sha256:…",
      "minimized": true,
      "engine_log_tail_hash": "sha256:…"
    }
  ],
  "environment": {
    "base_image_digest": "docker://…",
    "compiler": "clang-17.1",
    "flags": "-O1 -g -fsanitize=address"
  },
  "signature": "node's ed25519 over canonical JSON"
}
```

`dedup_key` = sha256(the first 8 stack frames + the sanitizer + the crash type) — the deduplication key against the registry of already-known findings.

## 5. Verification

Three checkers (random idle nodes, distinct from the executor and not from one pool), a quorum of 2 out of 3:

| Check | Method | Cost |
|---|---|---|
| **Crash reproducibility** | the checker builds the target from the pinned commit + the same flag set, feeds the `input_blob`, waits for the crash | ~2–5 min |
| **Coverage** | running the seed corpus + the inputs from the report, comparing Merkle branches over the touched files | minutes |
| **Budget** | comparing `cpu_seconds_used` with the executor's log (plan: an offline audit by sampling) | trivial |

An admissible threshold of discrepancies: sanitizer flags and environment ordering may introduce nondeterminism of ≤ ε; a crash that reproduces for at least one honest checker on a clean build counts. A contradiction of "one has it / two do not" → the task moves into escalated mode: 3 additional checkers, a dispute commission.

## 6. Rewards

- `reward_base` — for executing the budget with a correct report (even with no findings; it covers electricity).
- `reward_per_crash` × k(criticality) — for each **unique** crash: k=1 (low), 3 (medium), 10 (critical). Criticality is determined by a governance committee based on the deduplicated report.
- A first-mover bonus: the first report for a new target +50%.
- Findings in **testnet targets** are rewarded at a lower coefficient (a training phase), in mainnet targets — at the full one.

## 7. Slashing and anti-gaming

| Violation | Penalty |
|---|---|
| Fabricating a crash (the input does not reproduce for ≥2 of 3 checkers on a clean build) | 50% of the executor's stake is burned, 50% goes to the checkers |
| Spamming duplicates (one dedup_key, different "wrappers") | 0.1× reward_per_crash per each repeat attempt goes to burn |
| A discrepancy between the coverage map and reality | distrust of the report; the task is re-run by another node |
| Collusion between the executor and the checkers | caught by escalated mode; full slashing of the participants |

Protection against random noise: suppressing crashes that depend on the environment (time, randomness, timings) — they are validated when a target is registered in the registry; such inputs are excluded from the reward loop.

## 8. Privacy and execution hygiene

- The targets are public code with a pinned hash only; closed modules do not enter idle fuzzing.
- Execution is strictly in a sandbox (nsjail/container): the network is forbidden (`net_access: false`), RAM/CPU/time limits.
- The result contains no sources or secrets — only hashes, inputs of ≤256 KB and stacks.
- The checkers verify the environment by digests — the build is reproducible.

## 9. The task state machine

```
Offered → Claimed → Executing → Submitted → Verified(2/3) → Settled
                                  │                  │
                                  └→ TimedOut        └→ Disputed → Escalated → Settled/Slashed
```

TimedOut (no result within 2×budget) — the escrow is returned; the node receives a reputation penalty (not a token one).

## 10. Governance parameters (initial)

| Parameter | Initial | Comment |
|---|---|---|
| `reward_base` | 0.05 BHT | calibrated against the inference rate (the ≤35% rule) |
| `reward_per_crash` | 0.15 BHT | × criticality |
| `checkers` | 3 (a quorum of 2) | +3 on escalate |
| `challenge_window` | 300 s | the settlement dispute window |
| `idle_budget_share` | ≤10% of the annual emission | the overall ceiling of the idle loop (whitepaper §8.6) |
| `pool_share_cap` | 15% | also applies to idle rewards |

## 11. The rollout plan

1. **A prototype (off-chain)**: a scheduler mock + 3–5 nodes; the targets are client parsers; manual verification.
2. **Testnet**: the full cycle with a fake token, pallet-compute-market integration, slashing mechanics on live violators (a ready-made "target" — a deliberately vulnerable test build).
3. **Mainnet**: the first idle loop with real rewards, reporting to governance.

## 12. Open questions

- The format of "escalating" nondeterministic crashes (an ε threshold across environments).
- Stochastic crashes in multithreaded code (TSAN): a separate profile, `idle/fuzz-conc/v1` — in BHIP-2.
- Integration with upstream reports (how to count the reward if the crash already exists upstream).
- Economics: does reward_per_crash create an incentive to delay fixes (a crash "feeds" forever) — the resolution: a finding counts once; after the fix the target is updated and the registry resets the dedup.

## 13. References

- The Black Hole v0.1 whitepaper, §8.3 (verification modes), §8.5 (pools), §8.6 (the Idle Work Layer).
- libFuzzer / AFL++ / honggfuzz — the public engine documentation.
- OSS-Fuzz practices (corpus management, crash deduplication, minimization).

---

*BHIP-1 is the first standards-track document of the protocol. Changes follow the BHIP procedure: draft → review → accepted via governance.*
