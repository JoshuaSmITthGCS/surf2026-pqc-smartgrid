# SURF 2026 and Fall 2026 Final Report

**Title:** Benchmarking Homomorphic Encryption for Smart-Grid Telemetry Under a Quantum Threat
**Researcher:** Joshua Smith, College of Charleston (Computer Science, Honors College)
**Mentor:** Dr. Mohamed Baza
**Period covered:** March 31, 2026 to December 8, 2026
**Repository:** `JoshuaSmITthGCS/surf2026-pqc-smartgrid`

---

## 1. Executive summary

This project asks which encryption schemes let a utility aggregate smart-meter
readings **without decrypting them**, how much that costs, and which of those
schemes survive a quantum computer.

What now exists and can be shown:

* A reproducible benchmark harness with one CSV schema shared by every scheme.
* Three homomorphic schemes benchmarked head to head: **Paillier** (the
  baseline Dr. Baza asked for), **BFV** and **CKKS**, on real utility data
  (SGCC: 42,372 customers), plus AES-GCM and RSA as context-only references.
* A measured result: at degree 8192, BFV and CKKS encrypt one batched payload
  about 58x and 49x faster than Paillier-2048 encrypts a single value.
* A **genuine** Shor order-finding attack, run on a quantum simulator, that
  factored a real 10-bit Paillier key and decrypted a real smart-grid reading
  with the recovered private key.
* An LS-STAR banquet presentation delivered from that work.
* This semester's engineering milestone: a **Raspberry Pi edge benchmarking
  pipeline** (device profiler, guarded runner, comparison tool, bootstrap
  script) and the project's first **automated test suite (42 tests, all
  passing)**.

What is **not** done, stated plainly:

* **No measurements from physical Raspberry Pi hardware exist yet.** The
  pipeline is built and validated on x86 Linux; the board runs are the first task
  of next semester (Section 7). All Pi tables in this report are templates.
* **No NIST PQC algorithm (ML-KEM, ML-DSA, Falcon, SPHINCS+) is implemented.**
  The repository name is aspirational; BFV and CKKS are not "PQC replacements"
  for RSA or AES.
* The third homomorphic scheme (BGV) is planned, not built.

## 2. Research questions and scope

| # | Question | Status |
|---|---|---|
| RQ1 | How do Paillier, BFV and CKKS compare in latency and ciphertext size on smart-meter-style aggregation? | Answered on a workstation; edge pending |
| RQ2 | Are the schemes practical on meter-class hardware? | Tooling done; hardware runs pending |
| RQ3 | Which schemes survive a quantum adversary, and can that be demonstrated rather than asserted? | Paillier break demonstrated at toy scale; RLWE security cited, not tested |
| RQ4 | What protects the meter-to-aggregator channel? | Not started (ML-KEM, planned) |

**Scope decision (Meeting 2, Dr. Baza):** the comparison baseline must be a
homomorphic scheme, so RSA was dropped as the head-to-head baseline and
Paillier (PHE, `phe` library) was adopted. AES-GCM and RSA remain as
context-only references.

## 3. Timeline of work (from the git history)

| Date | Milestone |
|---|---|
| Mar 31 | Repository scaffold; benchmark harness, AES/RSA baselines, BFV/CKKS modules, toy Grover and scaled Shor demos |
| May 29 | Week 1 and 2 validation: real telemetry dataset, dataset validation, telemetry-derived payloads, notebook, smoke test, progress reports |
| Jun 8 | Paillier baseline and one-command comparison runner; Smart Meters in London loader; one-command bootstrap (`setup_and_run.py`) |
| Jun 9 | HE benchmark CSVs and slide-update materials |
| Jun 11 | SGCC electricity-theft and derived-dataframe benchmark support; pasteable rerun results |
| Jun 15 | SGCC trial sweep (50 to 300 trials) and charts |
| Oct 12 | Genuine Shor attack on a real Paillier key (8-bit, then 10-bit); LS-STAR 2026 deck and build guide |
| Dec 8 | Raspberry Pi pipeline, 42-test suite, this report |

## 4. Work completed by workstream

### 4.1 Benchmark infrastructure
* `benchmarks/runner.py`: `BenchmarkRunner` times callables with a warm-up
  phase and exports a fixed 11-column CSV (scheme, mode, key_size,
  payload_bytes, device, operation, mean/median/std/p95 ms, timestamp).
  Device metadata is captured automatically. The schema is locked by a test.
* `scripts/run_he_baseline_comparison.py`: one command runs Paillier always and
  BFV/CKKS when TenSEAL is installed, on built-in vectors or on real datasets.
* `scripts/setup_and_run.py`: pull, download the London dataset via kagglehub, run.
* `scripts/plot_sgcc_trial_sweep.py`: trial-count stability charts and
  calls-per-day projections.

### 4.2 Cryptographic implementations
| Module | Content |
|---|---|
| `src/classical/aes_baseline.py` | AES-CBC and AES-GCM, 128/256-bit, payload-size sweep |
| `src/classical/rsa_baseline.py` | RSA-OAEP and payload-size limits (context only) |
| `src/fhe/paillier_scheme.py` | Keygen, encrypt, decrypt, add, multiply-by-plaintext, encrypted meter-sum demo, ciphertext-expansion helper |
| `src/fhe/bfv_scheme.py` | BFV contexts at n = 4096/8192/16384, batched encrypt, add, multiply, encrypted sum |
| `src/fhe/ckks_scheme.py` | CKKS at n = 8192 and 16384, encrypted average |

### 4.3 Real data integration
| Dataset | Use |
|---|---|
| `data/smart_grid_dataset.csv` (50,000 rows x 16 columns, 15-minute sampling, no missing values) | Telemetry-derived payloads of exact size; Pi readings |
| Smart Meters in London (half-hourly, per household) | Multi-meter matrix loader and aggregation check |
| SGCC electricity-theft (42,372 customers, daily readings) | Primary benchmark workload |
| Derived `df.csv` feature matrix | Secondary workload |

### 4.4 Quantum security work
* `src/quantum/grover_attack.py`: toy Grover search plus the AES effective-strength
  helper (AES-128 to 64 bits, AES-256 to 128 bits under Grover).
* `src/quantum/shor_attack.py`: scaled educational surrogate that is **handed**
  the order. Explicitly not an attack.
* `src/quantum/shor_real_order_finding.py` and `scripts/real_shor_vs_paillier.py`:
  the genuine attack. A real `phe` key (n = 667 = 23 x 29, 10-bit) encrypts a real
  reading. A Qiskit Aer circuit (10 work plus 10 counting qubits, 2,048 shots)
  measures the period with **no classical shortcut supplying it**; continued
  fractions give order 308, gcd gives 23 and 29, and the key rebuilt from those
  factors decrypts the ciphertext to 136, matching the owner's decryption. Run
  time 155 s; the earlier 8-bit key (n = 187) took 62 s.

### 4.5 Dissemination
* Weekly reports (weeks 1 and 2) and the Meeting 1 write-up.
* 10-slide LS-STAR 2026 banquet deck and its build guide.

### 4.6 Raspberry Pi edge pipeline (new this semester)
Full detail in `docs/PI_DEPLOYMENT.md`.

| Piece | What it does |
|---|---|
| `src/edge/pi_profile.py` | Reads board model, CPU frequency, governor, SoC temperature and the firmware throttle bitmask; every reader degrades to `None` off-Pi |
| `scripts/run_pi_benchmarks.py` | Profiles `quick`/`standard`/`full`; real-data payloads; correctness gate per scheme; per-stage temperature, throttle and memory metadata in a JSON sidecar |
| `scripts/compare_pi_vs_workstation.py` | Joins Pi and workstation CSVs on (scheme, mode, key size, operation); slowdown for mean and p95; optional energy estimate from measured watts |
| `scripts/pi_setup.sh` | 64-bit check, edge-only dependencies, TenSEAL fallback, smoke run (syntax-checked, not run on hardware) |

Design choices a reviewer should know about:
1. The runner **refuses to write hardware results from a non-Pi** and sends dry
   runs to a gitignored folder, so x86 numbers cannot be mistaken for Pi data.
2. Runs with any throttle flag set are marked `tainted` and excluded.
3. Payload size equals the workstation run (50 readings = 400 B), so the
   comparison is like for like.

### 4.7 Automated tests (new this semester)
42 tests, all passing (`python -m pytest`, about 6 seconds).

| File | Tests | Covers |
|---|---|---|
| `test_classical.py` | 7 | AES round trips (CBC/GCM, 128/256), GCM tamper detection, key-size validation, benchmark export |
| `test_fhe.py` | 8 | Paillier round trip, homomorphic add, plaintext multiply, exact sum, expansion growth; BFV exact sum, add and multiply; CKKS error bound |
| `test_smartgrid.py` | 8 | Dataset schema and size, exact-size deterministic payloads, kW to Wh scaling |
| `test_benchmarks.py` | 7 | CSV schema lock, append without duplicate header, device label, invalid arguments, single-sample std |
| `test_quantum.py` | 4 | Grover strength halving, 2n+3 qubit estimate, order and factor post-processing, **real order-finding factors 15 = 3 x 5** |
| `test_edge_profile.py` | 5 | Fake-sysfs board detection, sensor parsing, throttle decoding, cleanliness |
| `test_pi_scripts.py` | 3 | Off-Pi refusal, dry-run schema and correctness gates, slowdown and energy arithmetic |

Not covered: the notebook, the Kaggle download path, the plotting script, and
any PQC code (none exists).

## 5. Results (workstation: Apple-silicon MacBook Pro, SGCC, 400 B payload)

Source: `benchmarks/results/workstation/he_comparison_sgcc_latest_*.csv`.

| Scheme | Mode | Encrypt ms | Decrypt ms | Multiply ms |
|---|---|---|---|---|
| Paillier | PHE-2048 | 125.842 | 33.223 | not supported (add and plaintext multiply only) |
| Paillier | PHE-3072 | 389.610 | 108.438 | not supported |
| BFV | n = 4096 | 0.824 | 0.201 | 2.243 |
| BFV | n = 8192 | 2.168 | 0.717 | 9.045 |
| BFV | n = 16384 | 7.724 | 3.101 | 44.963 |
| CKKS | balanced-8192 | 2.568 | 0.709 | 1.956 |
| CKKS | high-depth-16384 | 6.215 | 2.094 | 6.383 |

* Paillier-2048 vs BFV-8192: 58x faster encryption, 46x faster decryption.
* Paillier-2048 at 48 calls per household per day costs 6.03 s/day of CPU on the
  workstation; BFV-8192 costs 0.107 s/day per batched payload.
* **Trial-count stability (50 to 300 trials):** mean latency for BFV moved
  between -6.3% and +2.8% and for CKKS between -4.0% and +8.1%. Paillier's
  largest swing, -47%, is key generation, which is randomized; its per-operation
  numbers are the dependable ones.
* **Ciphertext size for the same 50 readings** (hardware independent):

| Scheme | Bytes | vs 400 B payload |
|---|---|---|
| Paillier-2048 | 25,600 | 64x |
| CKKS n=8192 | 331,593 | 829x |
| BFV n=8192 | 432,346 | 1,081x |

  The speed advantage of BFV and CKKS is paid for in bandwidth. The presentation
  led with time; the paper should show both.

## 6. Limitations and threats to validity

1. **Single workstation, single operating system.** All timings are from one
   MacBook Pro. The Pi work exists to remove exactly this limitation.
2. **The "58x" comparison is not per reading.** BFV batches the payload into one
   ciphertext; Paillier encrypts one value. The deck says so (Slide 6); the
   paper must keep that framing.
3. **BFV plaintext-modulus overflow (found while preparing this report).** The
   default BFV plaintext modulus is t = 1,146,881. The SGCC 50-customer total
   used on the slides, 1,153,960 Wh, exceeds it, so a BFV sum of that data
   wraps to 7,079 (1,153,960 mod t). The decrypted-equals-expected check on the
   slides was run by the Paillier path. Fix before publication: scale readings
   to kWh, choose a larger t, or aggregate in chunks, and add a BFV check on the
   real total. The Pi runner now reports `wrapped_mod_t` so this cannot hide.
4. **Key generation and key sizes are not benchmarked for BFV/CKKS.** TenSEAL
   context creation (Galois and relinearization keys) is untimed. On a Pi this
   is likely the dominant memory cost and must be measured.
5. **The Shor result is a toy.** A 10-bit key on a 20-qubit simulator proves the
   mechanism, not a threat to a 2048-bit key. A 2048-bit modulus needs about
   4,099 logical qubits by the textbook 2n+3 heuristic; the published
   resource-estimate citations on Slide 9 still need to be verified.
6. **Security of BFV/CKKS is believed, not proven,** under Ring-LWE, and they
   address computation, not the transport channel.
7. **Smart-grid framing is a data model**, not a simulator: real telemetry,
   payload sizes and aggregation patterns.

## 7. Plan for Spring 2027 (graduation May 2027)

Sixteen weeks, ordered so the paper-critical items finish first and every
stretch item is explicitly optional.

### Phase A: Hardware evidence (weeks 1 to 4)
| Week | Deliverable | Done when |
|---|---|---|
| 1 | Flash 64-bit OS, run `pi_setup.sh`, resolve the TenSEAL aarch64 install, run P0 | Clean smoke run; install notes added to `PI_DEPLOYMENT.md` |
| 2 | Experiments P1 and P3 (latency, per-stage memory), three repeats | `results/pi/` populated; all runs clean |
| 3 | P2 and P4 (full sweep, thermal soak) | Cold-vs-hot table; any OOM documented |
| 4 | P5 and P6 (energy, workstation comparison); fill Section 7 template in `PI_DEPLOYMENT.md` | `pi_vs_workstation.md` committed; weekly report to Dr. Baza |

### Phase B: Close the correctness gaps (weeks 3 to 6, overlaps A)
* Fix the BFV plaintext-modulus overflow and add a real-data BFV regression test.
* Time BFV/CKKS context and key generation; record serialized key sizes.
* Add the ciphertext-size table to the benchmark outputs, not only to prose.
* Add a GitHub Actions workflow running `pytest -m "not slow"`.

### Phase C: Third scheme and the channel (weeks 5 to 10)
* **BGV** via OpenFHE or SEAL for the depth-two demand-response workload; same
  CSV schema, same correctness-gate pattern.
* **ML-KEM** (and ML-DSA for authenticated meters) via `liboqs-python` for the
  meter-to-aggregator link. This is the first real NIST PQC code in the repo: per
  `CLAUDE.md`, document algorithm family, library, parameter set and rationale,
  then update `CLAUDE.md` and `README.md`. Benchmark key exchange plus HE
  encryption as a combined "secure upload" cost, on workstation and Pi.
* Stretch: TFHE for encrypted threshold checks (overload, transformer fault).

### Phase D: Analysis and paper (weeks 9 to 14)
* `notebooks/full_analysis.ipynb`; 5 to 7 publication figures (latency,
  device comparison, payload scaling, ciphertext size, calls-per-day budget,
  energy) exported to `docs/figures/`.
* Draft in LaTeX; related work with 20 to 30 citations.
* Target venue: IEEE SmartGridComm or IEEE CNS `[confirm submission deadline and
  page limit with Dr. Baza; not verified here]`.
* Mentor review in week 12; revise in weeks 13 to 14.

### Phase E: Wrap-up (weeks 15 and 16)
* Reproducibility pass from a clean clone; archive final results; polished README.
* Final presentation and repository release.

### Risk register
| Risk | Likelihood | Response |
|---|---|---|
| TenSEAL has no usable aarch64 wheel or fails to build | Medium | Build from source and report it; if impossible, benchmark BGV/BFV through OpenFHE on the Pi instead |
| Pi is thermally throttled or under-volted | Medium | Official PSU, heatsink or fan, tainted-run exclusion already enforced |
| 16384-degree schemes exhaust Pi memory | Medium | Report as a finding with the measured limit |
| BGV integration slips | Medium | Keep as literature comparison; the paper stands on Paillier, BFV and CKKS |
| Venue deadline earlier than the plan assumes | Unknown | Confirm with Dr. Baza in week 1 |

### Success criteria for May 2027
1. Three clean repeats of the Pi suite committed, with a workstation comparison.
2. BFV real-data aggregation verified correct.
3. At least one real PQC primitive (ML-KEM) benchmarked on both devices.
4. Paper draft reviewed by the mentor.
5. All tests passing in CI.

## 8. How to reproduce this report's evidence

```bash
pip install -r requirements.txt
python -m pytest                                   # 42 tests
python scripts/run_he_baseline_comparison.py --quick
python scripts/real_shor_vs_paillier.py            # genuine Shor attack, about 2.5 min
python scripts/run_pi_benchmarks.py --profile quick --allow-non-pi   # dry run anywhere
# on a Raspberry Pi:
bash scripts/pi_setup.sh
python scripts/run_pi_benchmarks.py --profile standard --label pi4-4gb-heatsink
python scripts/compare_pi_vs_workstation.py
```

## 9. Honest status table

| Item | Status | Evidence |
|---|---|---|
| Benchmark harness and CSV schema | Done, tested | `tests/test_benchmarks.py` |
| Paillier, BFV, CKKS, AES, RSA | Done, tested | `tests/test_fhe.py`, `tests/test_classical.py` |
| Real-data benchmarks and trial sweep | Done | `benchmarks/results/workstation/` |
| Genuine Shor on toy Paillier key | Done, 10-bit | `scripts/real_shor_vs_paillier.py`, `tests/test_quantum.py` |
| LS-STAR presentation | Delivered materials | `docs/presentation/` |
| Pi pipeline (code, safeguards, tests) | Done | `src/edge/`, `scripts/*pi*`, `tests/test_pi_scripts.py` |
| **Pi hardware measurements** | **Not done; needs the board** | `benchmarks/results/pi/` is empty |
| BGV / TFHE | Not started | Plan Phase C |
| NIST PQC (ML-KEM, ML-DSA) | Not started | Plan Phase C |
| CI | Not started | Plan Phase B |
| Paper draft | Not started | Plan Phase D |
