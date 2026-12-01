# Scope versus candidate priority

M4 recovered both TPU roots and failed CPD on both development roots. In mode A the four methods M1/M2/M3/M4 accepted 4/0/2/2 first choices out of four each. In mode B the independent 600 s online executions recovered 4/0/2/2. All 32 arms terminated inside their deadline. Each materialized tuple passed the physical audit. The eight M2 stalls across both modes had no final candidate. The 40 private observations comprise 16 mode-B native observations and 12 final observations in each mode. No STA was borrowed across arms. All 24 control-arm statuses and emitted route identities matched their archived comparators. [Results](results.csv) · [Verification](verification.json)

| Root | Different order on how many nets, M4 vs M3 | M4 verdict | Changed trees M1 / M4 | Capacity predicate calls M1 / M3 / M4 |
|---|---:|---|---:|---:|
| CLSTM25 | 1 | CPD, 6.9058 ns > 6.5571 ns | 1 / 3 | 60 / 101 / 98 |
| robot21 | 3 | CPD, 13.6931 ns > 13.3546 ns | 1 / 2 | 42 / 148 / 111 |
| TPU190027 | 2 | accepted | 2 / 3 | 62 / 147 / 90 |
| TPU190029 | 3 | accepted | 3 / 8 | 159 / 365 / 196 |

M4 changes the investigation order and reduces checks on all four roots. It nevertheless returns the **same route SHA as M3 on every root**. In the two timing failures it finds a CB-reducing net and passes W/SB/CB and node capacity. On CLSTM25 it additionally changes 2394 and 2563, and on robot21 it changes 3140; these changes give no further CB relief. The CPD rejection is a measurement on the whole tuple. These runs cannot assign its delay penalty to an individual changed branch. [Candidate ranking keys](candidate_rankings.json) · [STA witnesses](sta_receipts/)

On TPU190027, M4 saves 12 wirelength units relative to M1 at equal SB, CB and CPD. On TPU190029 it saves 3 SB pairs and consumes 154 more wirelength units at equal CB and CPD. Its measured first-solution times on those roots were 122.6 and 129.7 seconds versus 126.3 and 131.7 for M1. Only these two roots have paired successful first-solution times. On the other two, M4 returned after a rejection. Failure latency is a separate metric. The checks advantage for M1 does not establish an end-to-end speedup.

This ranking alone cannot explain the two M1-only first-choice successes. M1/M3 isolates restriction under the frozen rank; M3/M4 isolates rank at full scope. M1/M2 isolates net identity under equal K. M1's benefit is a bias of an incomplete selector that preserves otherwise unnecessary native replacements. Exact all-open selection still contains every M1 solution. The evidence does not isolate an interaction under a fourth combination of the two factors (restricted scope plus M4 ranking), establish superiority over all full-scope priorities, or show that every extra change is harmful. Both development roots were chosen for known difficulty. TPU is one design contributing two seeds. The four-root panel deliberately omits the held-out CLSTM criticality tie; the paper reports it separately. The stopping rule leaves the optional second supply mask unrun.
