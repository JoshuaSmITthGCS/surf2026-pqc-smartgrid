# SURF 2026 and Fall 2026 Final Report

**Title:** Benchmarking Homomorphic Encryption for Smart-Grid Telemetry Under a Quantum Threat
**Researcher:** Joshua Smith, College of Charleston (Computer Science, Honors College)
**Mentor:** Dr. Mohamed Baza
**Period covered:** March 31, 2026 to December 8, 2026
**Repository:** `JoshuaSmITthGCS/surf2026-pqc-smartgrid`

## How to read this report

Every number carries one of three labels. Do not mix them.

| Label | Meaning | Where it comes from |
|---|---|---|
| **MEASURED** | Timed on a real machine | Apple-silicon MacBook Pro results under `benchmarks/results/workstation/` |
| **SIMULATED** | Timed on an x86 Linux container under CPU and memory caps; **not** Raspberry Pi hardware | `benchmarks/results/simulated_pi/` |
| **PENDING** | Needs a physical Raspberry Pi; no data exists | `benchmarks/results/pi/` (empty by design) |

---

## 1. Executive summary

The project asks which encryption schemes let a utility add up smart-meter
readings **without decrypting them**, what that costs, and which schemes
survive a quantum computer.

**What exists and can be shown today**

1. A benchmark harness with one CSV schema shared by every scheme.
2. Paillier (the baseline Dr. Baza asked for), BFV and CKKS benchmarked on real
   utility data (SGCC, 42,372 customers), with AES-GCM and RSA as context only.
3. A **genuine** Shor order-finding attack on a real 10-bit Paillier key, run on
   a quantum simulator, that recovered the private key and decrypted a real
   smart-grid reading. Delivered as an LS-STAR banquet talk.
4. A Raspberry Pi benchmarking pipeline with integrity safeguards, validated
   end to end off-device.
5. **A simulated edge study** (8 resource envelopes, 10 runs) that already
   produced two actionable findings (Section 5.5).
6. **85 automated tests, all passing, 70% line coverage** of `src/` and
   `benchmarks/`.
7. A dated, hour-budgeted Spring 2027 plan (Section 9).

**Six findings** (details in Section 7)

| # | Finding | Label |
|---|---|---|
| F1 | BFV/CKKS encrypt a 50-reading report 58x/49x faster than Paillier-2048 encrypts **one** value. On a like-for-like report, Paillier-2048 costs 6.3 s against 2.2 ms. | MEASURED |
| F2 | The speed is bought with bandwidth: BFV n=8192 sends 17x and CKKS 13x more bytes per report than Paillier-2048 (about 40 MB vs 2.3 MB per meter per day at 96 reports/day). | MEASURED |
| F3 | The BFV default plaintext modulus silently wrapped the 1,153,960 Wh total used on the talk slides (to 7,079). Found, regression-tested, fixed. | MEASURED |
| F4 | Paillier-2048 has only about 1.4x CPU headroom at 96 reports/day of 50 readings under a 1% duty budget; Paillier-3072 is already over budget on a laptop. | MEASURED + model |
| F5 | The full parameter sweep (BFV/CKKS at n=16384) needs about 1.7 GB; it was OOM-killed in a 1 GB envelope, while the standard suite peaks near 410 MB and fits. | SIMULATED |
| F6 | TenSEAL silently accepts more values than slots (4,097 into 4,096) and splits them across extra ciphertexts, growing the payload more than 1.5x. | MEASURED |

**What is not done, stated plainly**

* **No measurements from physical Raspberry Pi hardware exist.** The simulated
  study answers memory-fit and CPU-sensitivity questions; it cannot answer
  "how fast is a Pi". That is the first task of Spring 2027.
* **No NIST PQC algorithm (ML-KEM, ML-DSA, Falcon, SPHINCS+) is implemented.**
  BFV and CKKS are not post-quantum replacements for RSA or AES.
* BGV, the planned third homomorphic scheme, is not built.

## 2. Research questions and scope

| # | Question | Status |
|---|---|---|
| RQ1 | How do Paillier, BFV and CKKS compare in latency and ciphertext size on smart-meter aggregation? | Answered on a workstation |
| RQ2 | Are they practical on meter-class hardware? | Memory fit and CPU sensitivity simulated; hardware pending |
| RQ3 | Which schemes survive a quantum adversary, and can that be demonstrated? | Paillier break demonstrated at toy scale; RLWE security cited, not tested |
| RQ4 | What protects the meter-to-aggregator channel? | Not started (ML-KEM, planned) |

**Scope decision (Meeting 2, Dr. Baza):** the comparison baseline must be a
homomorphic scheme, so RSA was dropped as the head-to-head baseline and Paillier
(`phe`) adopted. AES-GCM and RSA remain as context-only references.

## 3. Timeline

### 3.1 What the repository records

| Date | Milestone |
|---|---|
| Mar 31 | Scaffold: harness, AES/RSA, BFV/CKKS, toy Grover and scaled Shor |
| May 29 | Weeks 1-2: real dataset, validation, notebook, smoke test, progress reports |
| Jun 8 | Paillier baseline, one-command runner, London loader, bootstrap script |
| Jun 9-11 | Benchmark CSVs; SGCC and derived-dataframe support |
| Jun 15 | SGCC trial sweep (50 to 300 trials) and charts |
| Oct 12 | Genuine Shor attack (8-bit, then 10-bit); LS-STAR deck and build guide |
| Dec 8 | Pi pipeline, simulated edge study, 85 tests, this report |

### 3.2 Honest accounting of the semester

The git history has **no commits between June 15 and October 12**, and weekly
reports exist only for weeks 1 and 2 (the plan called for ten). Work done
off-repository (coursework, the IT role, leadership commitments) is not
recorded and is not claimed here. Two process fixes for Spring 2027 are built
into the plan: a weekly Thursday report committed to `docs/weekly_reports/`, and
an hour log kept in the same folder, so the next report can show how time was
actually split.

## 4. Work completed by workstream

### 4.1 Benchmark infrastructure
`benchmarks/runner.py` times callables with warm-up and exports an 11-column CSV
(scheme, mode, key_size, payload_bytes, device, operation, mean/median/std/p95
ms, timestamp); device metadata is captured automatically and the schema is
locked by a test. Around it: the Phase 1 comparison runner, the one-command
bootstrap, the trial-sweep plotter.

### 4.2 Cryptographic implementations
| Module | Content |
|---|---|
| `src/classical/aes_baseline.py` | AES-CBC/GCM, 128/256-bit, payload sweep |
| `src/classical/rsa_baseline.py` | RSA-OAEP and size limits (context only) |
| `src/fhe/paillier_scheme.py` | Keygen, encrypt, decrypt, add, plaintext multiply, encrypted sum, expansion |
| `src/fhe/bfv_scheme.py` | BFV n = 4096/8192/16384; **new:** `LARGE_BFV_PLAIN_MODULUS`, `sum_wraps()` |
| `src/fhe/ckks_scheme.py` | CKKS n = 8192/16384, encrypted average |

### 4.3 Real data
| Dataset | Use |
|---|---|
| `data/smart_grid_dataset.csv` (50,000 rows x 16 columns, 15-minute, no missing values) | Payloads; Pi readings; test fixtures |
| Smart Meters in London | Multi-household matrix loader |
| SGCC electricity-theft (42,372 customers, daily) | Primary benchmark workload |
| Derived `df.csv` | Secondary workload |

### 4.4 Quantum security
`grover_attack.py` (toy search; AES-128 to 64 bits, AES-256 to 128 under Grover)
and `shor_attack.py` (educational surrogate, **handed** the order, not an
attack). The genuine attack (`shor_real_order_finding.py`,
`real_shor_vs_paillier.py`): a real `phe` key n = 667 = 23 x 29 encrypts a real
reading; a Qiskit Aer circuit (10 work + 10 counting qubits, 2,048 shots)
measures the period with no classical shortcut; continued fractions give order
308; gcd gives 23 and 29; the rebuilt key decrypts to 136, matching the owner.
155 s (the 8-bit key n = 187 took 62 s). Toy scale on a simulator.

### 4.5 Dissemination
Weekly reports (weeks 1-2), the Meeting 1 write-up, the 10-slide LS-STAR 2026
deck and its build guide.

### 4.6 Raspberry Pi and simulated-edge tooling (new)
| Piece | Role |
|---|---|
| `src/edge/pi_profile.py` | Board model, CPU frequency/governor, temperature, firmware throttle flags |
| `src/edge/budget.py` | Duty-cycle, tolerable-slowdown, max-reports-per-day, uplink-bytes, ciphertext-size arithmetic |
| `scripts/run_pi_benchmarks.py` | Guarded edge runner: refuses off-Pi hardware output, taints throttled runs, gates timings on correctness |
| `scripts/run_simulated_pi.py` | cgroup-enforced single-core, CPU-quota and memory-cap envelopes; OOM recorded as a result |
| `scripts/compare_pi_vs_workstation.py` | Slowdown factors and optional energy estimate |
| `scripts/summarize_simulated_pi.py`, `make_report_figures.py`, `semester_schedule.py` | Tables, figures and the dated plan, all generated from data |
| `scripts/pi_setup.sh` | aarch64 bootstrap (syntax-checked, **not run on hardware**) |

Integrity rules: hardware results go only to `results/pi/` and only from a real
Pi; simulated runs go to `results/simulated_pi/` with `SIMULATED` and
"not Raspberry Pi hardware" in every CSV device label.

## 5. Results

### 5.1 Workstation latency (MEASURED)

Apple-silicon MacBook Pro, SGCC, 50 readings = 400 B, source
`benchmarks/results/workstation/he_comparison_sgcc_latest_*.csv`.

| Scheme | Mode | Encrypt ms | Decrypt ms | Multiply ms |
|---|---|---|---|---|
| Paillier | PHE-2048 | 125.842 | 33.223 | not supported |
| Paillier | PHE-3072 | 389.610 | 108.438 | not supported |
| BFV | n=4096 | 0.824 | 0.201 | 2.243 |
| BFV | n=8192 | 2.168 | 0.717 | 9.045 |
| BFV | n=16384 | 7.724 | 3.101 | 44.963 |
| CKKS | balanced-8192 | 2.568 | 0.709 | 1.956 |
| CKKS | high-depth-16384 | 6.215 | 2.094 | 6.383 |

![Encryption latency](figures/fig_encrypt_latency.png)

### 5.2 Like-for-like: one 50-reading report (MEASURED)

The headline "58x" compares BFV's one batched ciphertext with Paillier's one
**value**. Paillier has no batching, so a 50-reading report needs 50 encryptions:
50 x 125.842 ms = **6,292 ms** (computed, not separately timed) against **2.168
ms** for BFV n=8192, about 2,900x. The deck states this on Slide 6; the paper
must keep it.

### 5.3 Bandwidth: the cost on the other side (MEASURED, device independent)

Serialized ciphertext for the same 50 readings (raw payload 400 B):

| Scheme | Bytes | Expansion | KiB per meter per day at 96 reports |
|---|---|---|---|
| Paillier-2048 | 25,600 | 64x | 2,400 |
| Paillier-3072 | 38,400 | 96x | 3,600 |
| CKKS n=8192 | 331,593 | 829x | 31,023 |
| BFV n=8192 | 432,346 | 1,081x | 40,548 |
| BFV n=16384 | 1,825,774 | 4,564x | 171,179 |

![Ciphertext size](figures/fig_ciphertext_size.png)

At n=8192, BFV sends 16.9x and CKKS 13.0x the bytes of Paillier-2048. For a
fleet on a low-rate meter link this can outweigh the CPU advantage, which the
LS-STAR deck did not show. The paper should plot both axes.

### 5.4 Edge headroom model (MEASURED latency, MODELLED threshold)

Question: how much slower than the laptop can the meter's CPU be before
encrypting 96 fifty-reading reports a day (every 15 minutes) uses more than 1%
of one core? The 1% budget is an assumption, not a standard.

| Scheme | Mode | ms per report | Duty % at 96/day | Tolerable slowdown | Max reports/day at 5x slower |
|---|---|---|---|---|---|
| Paillier | PHE-2048 | 6,292.1 | 0.6991 | **1.4x** | 27 |
| Paillier | PHE-3072 | 19,480.5 | 2.1645 | **0.5x (over budget)** | 8 |
| BFV | n=4096 | 0.8 | 0.0001 | 10,921x | 209,677 |
| BFV | n=8192 | 2.2 | 0.0002 | 4,152x | 79,711 |
| BFV | n=16384 | 7.7 | 0.0009 | 1,165x | 22,370 |
| CKKS | balanced-8192 | 2.6 | 0.0003 | 3,504x | 67,276 |
| CKKS | high-depth-16384 | 6.2 | 0.0007 | 1,448x | 27,802 |

![Edge headroom](figures/fig_edge_headroom.png)

Reading it: if a Raspberry Pi-class core is, say, 3 to 6 times slower than the
laptop for this arithmetic, Paillier fails the budget at 50 readings per
report while BFV and CKKS pass by three orders of magnitude. **The 5x line in
the chart is illustrative, not measured.** Real Pi numbers replace it in
Spring. If a meter encrypts only its own single reading, Paillier-2048 is 72x
under budget, so the conclusion depends on the reporting design, which the
paper must state.

### 5.5 Simulated edge study (SIMULATED, not Pi hardware)

**Method.** `run_simulated_pi.py` pins the suite to one core, applies a cgroup
CPU quota and a cgroup memory cap on an x86 Xeon container (4 cores, 16 GB),
and records OOM kills as results. 8 envelope configurations, 10 runs (9 completed, 1 OOM-killed), same
payload (50 real readings) and correctness gates as the Pi runner. All 9
completed runs passed every correctness check; none tainted; all are recorded
as `is_hardware_result: false`.

**Outcomes**

| Envelope | Profile | Memory cap | CPU quota | Outcome | Peak memory (MB) |
|---|---|---|---|---|---|
| sim-1gb-cpu100 | full | 1 GB | 100% | **OOM-killed** (during BFV stage; AES and Paillier finished) | 1,024 (cap) |
| sim-1gb-standard | standard | 1 GB | 100% | ok | 407.6 |
| sim-2gb-cpu100 | full | 2 GB | 100% | ok | 1,720.8 |
| sim-4gb-cpu100 | full | 4 GB | 100% | ok | 1,722.9 |
| sim-8gb-cpu100 | full | 8 GB | 100% | ok | 1,722.7 |
| sim-4gb-cpu50 | standard | 4 GB | 50% | ok | 407.3 |
| sim-4gb-cpu25 | standard | 4 GB | 25% | ok | 407.5 |
| sim-4gb-cpu100-repeats (x3) | standard | 4 GB | 100% | ok | 407.5 to 407.8 |

**F5, the memory cliff.** The full sweep adds Paillier-3072 and BFV/CKKS at
n=16384. Its process high-water mark was 1,370 MB after the BFV stage and
1,750 MB after CKKS; the cgroup peak was about 1.72 GB. In a 1 GB envelope it
was killed in the BFV stage. The standard suite (BFV 4096/8192, CKKS 8192) peaks
near 410 MB and finished inside 1 GB. This is consistent with the n=16384
contexts being the cause, but the failing parameter set was not isolated; that
is experiment P3. Practical reading: a 1 GB board can run the standard suite but
not the full sweep.

**CPU sensitivity.** Mean encrypt latency at 100%, 50% and 25% of a core:

| Scheme | 100% | 50% | 25% | Ratio 50% / 25% vs 100% |
|---|---|---|---|---|
| Paillier PHE-2048 | 74.57 ms | 152.78 ms | 309.60 ms | 2.05x / 4.15x |
| BFV n=8192 | 3.73 ms | 6.48 ms | 13.22 ms | 1.74x / 3.55x |
| CKKS balanced-8192 | 4.19 ms | 12.51 ms | 19.84 ms | 2.99x / 4.74x |

![Simulated CPU sensitivity](figures/fig_sim_cpu_sensitivity.png)

Halving the quota roughly doubles latency, as expected. The CKKS 50% point
(3.0x) is an outlier I attribute to the 100 ms CFS scheduling period; the
cgroup reported 99.7% of periods throttled, so quota jitter is large. It was
not investigated further.

**Run-to-run variability** (3 repeats, 100% quota, encrypt mean): Paillier CV
3.5%, BFV 9.0%, CKKS 21.9%. A shared container is noisy; the Pi study needs
three clean repeats for the same reason.

**What this study does not show.** Absolute latency: the container's Xeon
**beat** the MacBook on Paillier (74.6 ms vs 125.8 ms) and lost on BFV (3.7 ms
vs 2.2 ms), so x86 timings must never be quoted as Pi results. It also cannot
show ARM-specific behaviour, cache and memory-bandwidth effects, thermal
throttling, or power. QEMU and Docker emulation were checked and are
unavailable here.

### 5.6 Trial-count stability (MEASURED)
Mean latency from 50 to 300 trials moved between -6.3% and +2.8% for BFV and
-4.0% and +8.1% for CKKS. Paillier's -47% swing is key generation, which is
randomized; its per-operation numbers are the dependable ones.

## 6. Testing

### 6.1 Suite
**85 tests, all passing (about 20 s; `python -m pytest`).**

| File | Tests | What it protects |
|---|---|---|
| `test_benchmarks.py` | 7 | CSV schema lock, append behaviour, argument validation, statistics |
| `test_classical.py` | 7 | AES round trips, GCM tamper detection, key validation |
| `test_classical_extended.py` | 13 | Nonce uniqueness, wrong-key failure, CBC padding at 9 sizes, RSA OAEP limit, RSA is not homomorphic |
| `test_fhe.py` | 8 | Paillier/BFV/CKKS basics and exact sums |
| `test_fhe_extended.py` | 17 | Paillier randomization and signed values; **BFV overflow regression**; batching constraint; oversized-vector behaviour; CKKS error bounds; **all three schemes agree on real telemetry** |
| `test_smartgrid.py` | 8 | Dataset schema, exact-size deterministic payloads, kW to Wh scaling |
| `test_data_quality.py` | 5 | No NaN, strictly increasing 15-minute timestamps, physical ranges, loader rejection |
| `test_budget.py` | 8 | Duty-cycle and headroom arithmetic, ciphertext-size ordering |
| `test_quantum.py` | 4 | Grover halving, 2n+3 estimate, order post-processing, **real order-finding factors 15 = 3 x 5** |
| `test_edge_profile.py` | 5 | Fake-sysfs board detection, sensor parsing, throttle decoding |
| `test_pi_scripts.py` | 3 | Off-Pi refusal, dry-run schema and correctness gates, slowdown/energy math |

### 6.2 Coverage (line, `src/` + `benchmarks/`): 70% overall

| Area | Coverage |
|---|---|
| `benchmarks/runner.py` | 98% |
| `src/classical/aes_baseline.py` | 96% |
| `src/edge/budget.py`, `pi_profile.py` | 93%, 82% |
| `src/smartgrid/workloads.py` | 89% |
| `src/quantum/shor_real_order_finding.py` | 89% |
| `src/fhe/` (BFV, CKKS, Paillier) | 73%, 76%, 66% |
| `src/classical/rsa_baseline.py` | 54% |
| `src/quantum/shor_attack.py`, `grover_attack.py` | 49%, 34% |
| `src/smartgrid/london_meters.py`, `electricity_theft.py` | 36%, 36% |

The weakest areas are the dataset loaders for the two large external datasets
(they need multi-hundred-MB downloads) and the educational quantum demos. These
are Spring Phase B targets.

### 6.3 What testing found
* The test written to demonstrate the BFV overflow **reproduced the bug**: 50
  readings totalling 1,153,950 Wh decrypt to 7,069 under the default modulus and
  exactly under the new one.
* Two of my own new tests failed on first run because of wrong assumptions
  (the AES field is `nonce_or_iv`; TenSEAL does not reject oversized vectors).
  The second became finding F6.
* The suite does not yet cover: the notebook, the Kaggle download path, plotting
  code, Pi behaviour on real hardware, or any PQC code (none exists).

## 7. Findings

1. **F1 Batching dominates the latency gap.** The per-ciphertext ratio is 58x;
   the per-report ratio is about 2,900x. Both are correct; they answer
   different questions.
2. **F2 Bandwidth reverses part of the story.** The scheme that is fastest is
   among the heaviest on the wire. Choose by link, not CPU alone.
3. **F3 A real correctness defect existed in the benchmarked BFV default.** It
   did not change any timing, but it would have invalidated an
   aggregation-correctness claim. The Pi runner now gates on it
   (`bfv_large_t_sum_exact`).
4. **F4 Paillier is marginal at the edge for multi-reading reports.** Whether it
   is acceptable depends on whether a meter reports one value or a batch.
5. **F5 Memory, not CPU, sets the Pi model floor for the full sweep.** Plan for
   at least 2 GB for n=16384; 1 GB for the standard suite.
6. **F6 TenSEAL degrades quietly past the slot limit.** Keep readings per report
   at or below the polynomial degree.

## 8. Limitations and threats to validity

1. **No Pi hardware data.** Section 5.5 is a simulation of resource limits only.
2. **One workstation.** All MEASURED timings are from one MacBook Pro.
3. **The 1% duty budget and the 96 reports/day rate are assumptions.** Both are
   parameters of `src/edge/budget.py`, not standards.
4. **BFV/CKKS key generation and key sizes are not benchmarked.** TenSEAL
   context creation (Galois and relinearization keys) is untimed; on a Pi it is
   probably the largest memory cost.
5. **The Shor result is a toy** (10-bit key, 20-qubit simulator). A 2048-bit
   modulus needs about 4,099 logical qubits by the textbook 2n+3 heuristic. The
   two resource-estimate citations on Slide 9 were not verified here.
6. **RLWE security is believed, not proven**, and BFV/CKKS protect computation,
   not the transport channel.
7. **The smart-grid framing is a data model**, not a simulator.
8. **Simulation noise.** CV up to 22% between repeats and CFS quota jitter.

## 9. Spring 2027 plan (graduation May 2027)

Dates assume classes start Mon Jan 11, spring break the week of Mar 8, finals
the week of May 3, and about 8 research hours per week; **confirm against the
College of Charleston calendar**. The table is generated by
`scripts/semester_schedule.py`; edit the data there, not here.

![Spring 2027 schedule](figures/fig_gantt.png)

| Track | Weeks | Dates |
|---|---|---|
| A  Pi hardware campaign | 1 to 5 | Jan 11 to Feb 12 |
| B  Correctness and measurement gaps | 2 to 6 | Jan 18 to Feb 19 |
| C  BGV third scheme | 5 to 8 | Feb 08 to Mar 05 |
| D  ML-KEM / ML-DSA (liboqs) | 7 to 11 | Feb 22 to Mar 26 |
| E  Combined secure-upload benchmark | 10 to 11 | Mar 15 to Mar 26 |
| F  Analysis and figures | 9 to 12 | Mar 08 to Apr 02 |
| G  Paper draft | 10 to 14 | Mar 15 to Apr 16 |
| H  Mentor review and revision | 12 to 15 | Mar 29 to Apr 23 |
| I  Release, reproducibility, presentation | 15 to 17 | Apr 19 to May 07 |

### Week by week (126 hours total)

| Week | Dates | Focus | Deliverable | Exit criterion | Hrs |
|---|---|---|---|---|---|
| 1 | Jan 11 to Jan 15 | Pi bring-up | OS flashed, `pi_setup.sh` run, TenSEAL aarch64 install resolved or documented; P0 smoke run | `tainted: false` smoke run committed | 8 |
| 2 | Jan 18 to Jan 22 | Pi baseline + fixes begin | P1 baseline latency x3 repeats; start BFV large-modulus adoption and key/context timing | 3 clean P1 repeats in `results/pi/` | 8 |
| 3 | Jan 25 to Jan 29 | Pi memory + sweep | P3 per-stage peak memory; P2 full sweep incl. n=16384 | OOM limits recorded as findings | 8 |
| 4 | Feb 01 to Feb 05 | Thermal + energy | P4 thermal soak cold vs hot; P5 USB-meter energy readings | Cooling and watts logged per run | 8 |
| 5 | Feb 08 to Feb 12 | Pi write-up; BGV start | P6 comparison table; BGV library chosen (OpenFHE or SEAL) and installed | `pi_vs_workstation.md` committed; BGV hello-world | 8 |
| 6 | Feb 15 to Feb 19 | Gaps closed; CI | Ciphertext-size and keygen columns in benchmark output; GitHub Actions running `pytest -m 'not slow'` | CI green on main | 8 |
| 7 | Feb 22 to Feb 26 | BGV benchmarks; PQC start | BGV encrypt/decrypt/add/multiply, depth-2 workload; liboqs-python installed | BGV CSVs + correctness gate; ML-KEM keygen runs | 8 |
| 8 | Mar 01 to Mar 05 | BGV on Pi; ML-KEM | BGV on workstation and Pi; ML-KEM encaps/decaps benchmarks | BGV and ML-KEM rows in schema | 8 |
| 9 | Mar 08 to Mar 12 | Spring break (light) | Reading and figure sketches only | No new code required | 2 |
| 10 | Mar 15 to Mar 19 | ML-DSA; secure upload; draft start | ML-DSA sign/verify; combined ML-KEM + HE encrypt benchmark; paper outline and method section | Secure-upload CSV; outline approved | 8 |
| 11 | Mar 22 to Mar 26 | PQC on Pi; analysis | ML-KEM/ML-DSA on Pi; load all CSVs into `full_analysis.ipynb` | All benchmark data frozen | 8 |
| 12 | Mar 29 to Apr 02 | Figures; mentor review #1 | 6 publication figures to `docs/figures/`; results section; send draft to Dr. Baza | Draft v1 delivered | 8 |
| 13 | Apr 05 to Apr 09 | Draft v2 | Discussion, related work (20-30 citations), threat-model section | Complete draft | 8 |
| 14 | Apr 12 to Apr 16 | Revise from review | Incorporate mentor feedback; re-run any requested experiment | Draft v3 | 8 |
| 15 | Apr 19 to Apr 23 | Reproducibility | Clean-clone reproduction of every table and figure; archive results | One command reproduces results | 8 |
| 16 | Apr 26 to Apr 30 | Release + presentation | Polished README; final presentation prepared and rehearsed | Repo tagged; slides done | 8 |
| 17 | May 03 to May 07 | Finals buffer | Submit paper to chosen venue if open; hand-off notes | Buffer used or released | 4 |

### Decision gates
| Gate | Week | Decision | If it fails |
|---|---|---|---|
| G1 | 1 | TenSEAL installs on the Pi (wheel or source) | Benchmark BFV/CKKS through OpenFHE on the Pi instead; record the build effort |
| G2 | 5 | BGV library installs and runs on the workstation | BGV becomes a literature comparison; free weeks 7-8 for PQC depth |
| G3 | 11 | All benchmark data frozen | Cut Track E (secure upload); keep ML-KEM standalone |
| G4 | 12 | Draft v1 reaches Dr. Baza | Compress revision to one round; use the week-17 buffer |

### Risk register
| Risk | Likelihood | Response |
|---|---|---|
| No usable TenSEAL aarch64 build | Medium | Gate G1 |
| Pi throttles or under-volts | Medium | Official PSU, heatsink or fan; tainted runs already excluded |
| n=16384 exhausts Pi memory | **High** (F5) | Report as a finding with the measured limit; buy the 4 GB or 8 GB board |
| No Pi board available in week 1 | Unknown | Order immediately; Track B and C do not depend on it |
| Venue deadline earlier than planned | Unknown | Confirm with Dr. Baza in week 1 |
| Hours fall below 8 per week | Medium | Drop stretch items first: TFHE, then Track E |

### Success criteria for May 2027
1. Three clean Pi repeats committed, with a workstation comparison and energy
   estimate.
2. BFV aggregation of the real SGCC total verified in a test (the regression
   exists; the Pi run must pass it on hardware).
3. At least one NIST PQC primitive (ML-KEM) benchmarked on both devices.
4. Coverage of `src/` at or above 80%, CI green.
5. Paper draft reviewed by the mentor.

## 10. Reproduce the evidence

```bash
pip install -r requirements.txt
python -m pytest                                      # 85 tests
python scripts/make_report_figures.py                 # all figures from CSVs
python scripts/semester_schedule.py --figure          # plan tables and Gantt
python scripts/summarize_simulated_pi.py              # simulated-edge tables
sudo python scripts/run_simulated_pi.py --matrix      # re-run the envelopes (needs cgroups, about 10 min)
python scripts/real_shor_vs_paillier.py               # genuine Shor attack, about 2.5 min
# on a Raspberry Pi:
bash scripts/pi_setup.sh
python scripts/run_pi_benchmarks.py --profile standard --label pi4-4gb-heatsink
python scripts/compare_pi_vs_workstation.py
```

## 11. Status

| Item | Status | Evidence |
|---|---|---|
| Harness, schema, baselines | Done, tested | `tests/test_benchmarks.py`, `test_fhe*.py` |
| Real-data benchmarks and trial sweep | Done | `results/workstation/` |
| Genuine Shor on toy Paillier key | Done (10-bit) | `scripts/real_shor_vs_paillier.py` |
| BFV overflow | Found, fixed, regression-tested | `tests/test_fhe_extended.py` |
| LS-STAR presentation | Delivered materials | `docs/presentation/` |
| Pi pipeline | Done, validated off-device | `src/edge/`, `scripts/*pi*` |
| Simulated edge study | Done (8 envelopes, 10 runs) | `results/simulated_pi/` |
| **Pi hardware measurements** | **Not done; needs the board** | `results/pi/` empty |
| BGV / TFHE | Not started | Plan Track C |
| NIST PQC (ML-KEM, ML-DSA) | Not started | Plan Track D |
| CI | Not started | Plan week 6 |
| Paper draft | Not started | Plan Track G |

## Appendix A. Five-minute demo script

1. `python -m pytest` : 85 passed. Mention the BFV regression test by name.
2. Open `docs/figures/fig_edge_headroom.png` : "Paillier barely fits a
   50-reading report; BFV and CKKS have thousands of times the headroom."
3. Open `docs/figures/fig_ciphertext_size.png` : "but they send up to 17x more
   bytes. Speed has a price."
4. `python scripts/run_pi_benchmarks.py --profile quick` : show it **refuse**
   to write hardware results off-Pi, then rerun with `--allow-non-pi` to show
   the dry run, the correctness gates and the JSON metadata.
5. Open the simulated outcomes table : "1 GB OOM-killed the full sweep;
   the standard suite fit." State clearly this is simulated.
6. `python scripts/real_shor_vs_paillier.py` (or the slide) : toy-scale Shor
   breaking a real Paillier key.
7. Close on `docs/figures/fig_gantt.png` : the plan, with the Pi board as week 1.

## Appendix B. Glossary

* **PHE / Paillier:** partially homomorphic encryption; adds ciphertexts, one
  value per ciphertext; hardness is factoring, so Shor breaks it.
* **BFV:** exact integer homomorphic encryption over Ring-LWE; batches a vector
  per ciphertext.
* **CKKS:** approximate real-number homomorphic encryption over Ring-LWE.
* **BGV:** exact integer scheme similar to BFV; planned third scheme.
* **Duty cycle:** fraction of one CPU core busy with a task over a day.
* **Tainted run:** a Pi run during which the firmware reported under-voltage or
  throttling; excluded from results.
* **Envelope:** a simulated resource limit set (cores, CPU quota, memory cap).
