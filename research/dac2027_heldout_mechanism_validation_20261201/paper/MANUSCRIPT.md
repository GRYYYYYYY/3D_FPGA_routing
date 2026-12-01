# Deficit-Directed Selective Reconstruction for Resource-Degraded 3D FPGA Routing

## Abstract

After vertical routing supply is reduced in a 3D FPGA, reconnecting every damaged sink can leave a physically legal route that exceeds a cross-layer resource budget. We study fixed-placement repair with separate budgets for switch-block (SB) pairs and connection-block (CB) sources. Starting from a native reconnection, we open a damaged net for reconstruction if one of its candidate trees can reduce an actual excess. Other nets retain their native trees. Selection checks shared routing-resource capacity; the emitted route undergoes full physical and fresh timing verification. In a held-out mechanism confirmation on the previously frozen seed cohort, four of five damaged roots had a common native candidate pool. Deficit-directed selection restored all four, equal-size root-criticality selection restored one, and opening every damaged net restored three. The three matched-size gains occurred on robot and TPU designs. The remaining comparable root produced identical routes under both equal-size rules. Successful repairs combined one to three exchanges of one extra SB pair for one fewer CB source. These results isolate a participant-selection benefit under CB pressure on the evaluated fabric.

## 1. Introduction

An FPGA engineer may need to preserve a placed design while vertical routing supply changes. The surviving RR graph determines which connections remain physically possible. A second constraint arises when the repaired design must stay within its prior operating envelope. A path that avoids a disabled vertical SB can enter another layer through a CB and use an additional output source. Reconnecting all sinks then answers the connectivity question while leaving a resource decision unresolved.

The two most timing-critical damaged nets need not be the two nets with alternatives that reduce CB use. On a TPU root with eight damaged nets and a two-source CB deficit, criticality and deficit selection agree on the first participant. They disagree on the second. The criticality selection stalls; opening the second CB contributor yields a full route at the original critical-path delay. Holding scope size, alternatives and selector fixed lets us attribute this difference to which nets were opened.

## 2. Relation to incremental and 3D routing

Adaptive incremental routing and partial rip-up already exploit the value of retaining working connections. Bump-and-Refit and SAT rerouting establish precedents for displacing competing assignments and enforcing joint compatibility. VPR can retain legal tree branches and reconnect damaged sinks, including on a multilayer fabric. Multi-die FPGA architecture work models inter-die wires, scarcity and delay; 3D global routing incorporates vertical resources earlier in physical design. We build on these capabilities. Our decision occurs after native reconnection, when the damaged connections have known full trees and their use of each cross-layer resource class can be measured. [Primary papers and implementation references](RELATED_WORK_FINAL.md)

## 3. Problem and method

Take a fixed packing, placement and previously routed design. Disable the registered vertical supply on its RR graph, keep unaffected nets and surviving branches, and attempt to reconnect the damaged sinks. Let u be the use vector of this complete native route and B its budgets. On the evaluated fabric SB use counts distinct crossing channel-node pairs and CB use counts distinct crossing output sources. A fanout branch using the same source twice in one tree consumes one such source. Wirelength is the registered planar metric. The SB and CB budgets equal the corresponding root counts. The wirelength limit is the ceiling of 1.001 times root wirelength.

For each damaged net i, the frozen generator attempts unrestricted and resource-preserving reconnections and deviations from the initial suffixes. It augments the resulting tree pool with the native tree and removes duplicate topologies. For an alternative T, define Δrᵢₖ as its use of axis k minus native use. We form S from all nets for which at least one candidate has Δrᵢₖ<0 for some k with uₖ>Bₖ. The implementation also checks the wirelength axis. A physically validated native tree remains fixed outside S. The forward selector uses the registered net order, rejects candidates violating shared-node capacity and applies bounds on the remaining budgets. A stalled prefix terminates the attempt.

A single scoring penalty on total vertical crossings would assign zero net count change to a (+1 SB, −1 CB) replacement. Separate budgets preserve both the direction of progress and the cost on the other axis. Conversely, neither budget says which physical wire the next net will occupy. For every RR node v we require the unaffected background plus the number of chosen trees using v to be at most its capacity. We materialize the combination, verify all sinks, legal edges, retained structure, shared occupancy and aggregate use, run VPR FULL and obtain a fresh endpoint timing vector. The acceptance gate compares CPD with the full-precision root value and forbids worsening negative hold slack. We also report changes in setup and hold, including new violations. [Frozen controller](../../budgeted_repair_convergence_20261130/algorithm_spec.md)

## 4. Experimental design

Prior independent development runs recovered eight of nine cases with the frozen controller. Two difficult roots, CLSTM25 and robot21, motivated a comparison with criticality, fanout, random and all-open scopes. On each of these two roots deficit selection succeeded, both deterministic equal-size alternatives stalled, and the all-open first choice violated CPD. With one active net a uniform draw picked the successful net with probability 1/8 or 1/7, respectively. These development cases informed the hypothesis. [Prior matched controls](../../dac2027_core_mechanism_validation_20261201/experiment1/analysis.md)

We registered all five damaged roots in the previously frozen seed cohort before running this comparison. The old end-to-end results were public; the seeds had been withheld from selection-rule development. One CLSTM root lacked the complete native transaction required for a common background. On each remaining root, three independent online executions regenerate and verify the same native tree and candidate identities. M1 opens S, M2 opens K=|S| nets by descending maximum root criticality among damaged connections with net ID breaking ties, and M3 opens all damaged nets. Each gets 600 seconds including native reconnection, generation, materialization, FULL, STA and failures. No new seed sampling or tuning enters this comparison. [Registration](../registration.json) · [Methods](../method_manifest.json)

## 5. Results

| Design and seed | CB deficit | Open nets M1 / M3 | M1 | M2 | M3 |
|---|---:|---:|---|---|---|
| CLSTM 190027 | 2 | 2 / 4 | accepted | accepted, identical SHA | accepted |
| CLSTM 190029 | — | — | unavailable | unavailable | unavailable |
| robot_rl 190027 | 1 | 1 / 4 | accepted | stalled | CPD rejected |
| TPU OS 190027 | 2 | 2 / 8 | accepted | stalled | accepted |
| TPU OS 190029 | 3 | 3 / 11 | accepted | stalled | accepted |

The size-matched arms differ on three roots and agree on one. At CB deficits of two and three on TPU, the ordinary ranking misses one required contributor each time. Each accepted M1 route changes exactly K trees and reproduces the historical controller's accepted route SHA. The four first solutions take 113–132 seconds including verification. Twenty-one private observations cover twelve native prefixes and nine final selections. No accepted final route introduced a setup violation or worsened negative hold slack. [Results and timings](../results.csv) · [Observation receipts](../sta_receipts/)

M3 admits every M1 solution, yet its first choice on robot has CPD 13.255494 ns against a 12.485922 ns limit. Wider scope also helps on two roots. On CLSTM190027 and TPU190027 it saves 12 wirelength units at the same CPD. In the TPU190029 case it recovers three SB pairs relative to M1 while spending 154 more wirelength units. Wall times on a shared host do not establish a speed advantage. The previous complete-tree versus equal-information connection experiment also returned byte-identical routes on both roots; the complete representation avoided generating 10,364 extra trees on its high-fanout instance. [Root-by-root analysis](../analysis.md) · [Representation control](../../dac2027_core_mechanism_validation_20261201/experiment2/analysis.md)

## 6. Scope and limitations

Additivity of the registered counts implies that a budget-feasible repair must contain a net with strictly negative Δr on each exceeded axis. This necessity does not establish sufficiency of S. In a historical CLSTM23 combination, restoring a resource-neutral participant to its original tree creates a conflict on a unit-capacity planar node. A direct-only scope can exclude such a repair. A selector stall cannot establish infeasibility of its entire finite pool. The node-wise structural argument also requires architecture-specific legality checks and independent timing verification. [Model and counterexample](../theory/FINAL_THEORETICAL_BOUNDARIES.md)

The confirmation includes three designs using one architecture. TPU contributes two roots. The data support larger aggregate CB deficits than in the development witnesses, but all M1 changes use the same unit exchange. Evidence for SB-only deficits, simultaneous excess of both resource classes, architectures with different vertical interconnect, and designs lacking a complete native background remains open.

## 7. Conclusion

An ordinary criticality ranking can select the right nets, as it did on one CLSTM root. On three other roots the same number of participants included too few nets capable of relieving the CB deficit. Measuring that deficit after native repair and opening its potential contributors changed the outcome under an otherwise identical selector and full acceptance contract. This is the supported algorithmic contribution of deficit-directed reconstruction.
