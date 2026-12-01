# Deficit-Directed Selective Reconstruction for Resource-Degraded 3D FPGA Routing

**Abstract.** Reconnecting every damaged sink after vertical routing supply is reduced can produce a physically legal route that exceeds a cross-layer resource budget. We study fixed-placement repair on a multilayer FPGA routing-resource graph with distinct switch-block (SB) pair and connection-block (CB) source budgets. After native reconnection, we open a damaged net for reconstruction when an alternative tree can reduce an actually exceeded resource. The remaining nets retain their native trees. We select under shared-node capacities and verify the materialized route with full physical checks and fresh timing analysis. On the previously frozen seed cohort, four of five damaged roots supported a common-pool comparison. Deficit-directed selection recovered all four, criticality selection at the same participant count recovered one, and all-open selection recovered three. On a separate four-root comparison panel, an all-open deficit-aware ordering reduced capacity checks on every root, yet returned the same routed bytes as the original all-open ordering. It recovered both TPU roots and missed the critical-path limit on both development witnesses. Deficit-directed restriction recovered all four. These results identify a benefit of preserving selected native trees during heuristic reconstruction on the evaluated Hybrid-O fabric, for deficits of one to three CB sources with available SB budget.

## I. Introduction

A routing database specifies whether a programmable connection exists. A design's operating envelope specifies how much of a resource class the routed circuit may consume. The distinction matters when an implementation must retain its placement after a loss of vertical routing supply. A router can reconnect a sink by entering the destination layer through a different class of connection. Every edge may be legal and every wire may be within capacity even as the complete design consumes more crossing sources than its budget permits.

Consider a TPU routing with eight damaged nets. After native reconnection, the design uses 29 vertical SB pairs against a budget of 37, but 1,643 CB sources against a budget of 1,641. Two nets each have an alternative that saves one CB source at the cost of one SB pair. The two highest-criticality nets include just one of these contributors. With either pair of participants the search works on the same graph, uses the same verified trees for fixed nets and opens exactly two nets. Only the deficit-directed pair returns a route at the original critical-path delay. This example motivates choosing *which nets can change* separately from choosing *which candidate should be examined first*.

This paper makes three contributions. First, it formulates fixed-layout repair with separate budgets for the two crossing classes and explicit capacities for shared RR nodes. Second, it uses candidate resource changes measured from the physically checked reconnection to select participants, and tests membership against a criticality ranking at equal scope size. Third, it evaluates this decision in a multilayer flow that materializes each candidate assignment and audits physical legality and endpoint timing. A resource-aware all-open baseline isolates the effect of candidate ordering under the same forward search.

Table I places the decision relative to the closest routing mechanisms.

<!-- TABLE I -->

**Table I. Prior mechanisms, resource units and decisions.**

| Mechanism | Unit and shared resource | Decision used by the cited work | Adaptation examined here |
| --- | --- | --- | --- |
| VTR 9 incremental | RR tree, connections, occupied nodes | Retain/prune existing tree and reroute missing sinks | Measure the post-reconnection budget excess on a reduced multilayer graph |
| AIR | Timing-critical and congested connections | Adapt work and preserve useful routes | Use candidate sensitivity to the exceeded axis to decide membership |
| Bump-and-Refit | Track assignments in switchboxes | Displace owners and refit when necessary | Account for indirect capacity dependencies as a limitation of direct scope |
| SAT rerouting | Jointly constrained assignments | Search for fault repair across conflicting nets | Use verified finite tree options with bounded, incomplete forward search |
| Connection routing | Individual source–sink paths | Rip up selected connections during congestion negotiation | Retain shared branches in each complete option |
| Partial tree reuse | A pruned tree with retained branches | Reconnect remaining endpoints | Use the reconnected tree as an option and as fixed background |
| Multi-die routing | Inter-die connectivity and delay | Optimize placement, graph, lookahead and architecture | Freeze placement and operate inside root-relative SB and CB budgets |
| 3D global routing | Global layers/channels | Co-design placement and global routes | Materialize a detailed route and compare endpoint slack |
| Resource-aware routing | RR node prices and capacity | Balance usage, timing and resource contention | Enforce separate hard class budgets after reconnection |
| Congestion-aware rip-up | Overused wires and implicated nets | Increase costs and rip up competing assignments | A physically uncongested route can still need a different global resource mix |

<!-- END TABLE I -->

## II. Background and Motivation

The routing-resource (RR) graph represents conductors and pins as nodes, connected by directed switch-labeled edges. On the evaluated Hybrid-O fabric a vertical SB transfer joins a pair of CHANX half-nodes on different layers. A vertical CB transfer leaves an output pin (OPIN) for a routing channel on another layer. The accounting unit for the former is a distinct half-node pair, and for the latter a distinct crossing output source. Counting programmable edges or vias would charge a shared source differently. Within a net, multiple sink paths can share the same resource. Planar wirelength excludes the SB half-nodes.

![Figure 1. Actual hops from CLSTM25 net 12053. Horizontal positions are schematic. Labels below each hop give its source grid coordinates. The disabled SB, native crossing and replacement SB belong to different routes of the same net.](FIGURES/1_fabric.png)

Native incremental routing can retain valid branches, prune damaged sink suffixes and reconnect from a surviving tree [1]. Our native prefix restricts vertical supply with a mask certified equivalent to deleting the switch-labeled edges. The resulting route is independently evaluated on the reduced graph. When this route still exceeds a resource budget, keeping its unaffected branches avoids discarding connectivity already recovered by native routing. Selecting all damaged nets for additional modification can change routes with no potential to reduce the specific excess. Conversely, allowing these nets to move can free a contested node or improve wirelength. Which policy yields an acceptable *first* assignment is an empirical question.

## III. Problem Formulation

Let $G'=(V,E')$ denote the reduced directed RR graph. Packing, pin mapping, placement, net order and unaffected route trees are fixed. Let $N$ be the damaged nets. For a comparable root, net $i$ has a complete native tree $T_i^0$ and a finite set of legal candidate trees $\mathcal T_i$ containing that tree. Every option connects the same sinks and preserves the required branches. For axis $k$ let $B_k$ be its operating budget, $u_k$ the native design use and $r_{ik}(T)$ the use attributed to net $i$ under tree $T$. We write

$$ d_k=\max(0,u_k-B_k),\qquad \Delta_{ik}(T)=r_{ik}(T)-r_{ik}(T_i^0). $$

With a fixed background and counts additive across legal net assignments, every feasible assignment obeys

$$ \sum_{i\in N}\Delta_{ik}(T_i)\le B_k-u_k. $$

For $d_k>0$, some changed tree must have a strictly negative term on that axis. This necessary condition is specific to a separately observed deficit. If several nets shared a class-counted object under a single global charge, a union-based accounting model would be required. A decrease on one exceeded axis alone also does not guarantee feasibility on another.

Let $b_v$ be unaffected occupancy at node $v$, $c_v$ its capacity and $q_{iv}(T)$ the indicator that tree $T$ uses the node. The complete assignment must satisfy

$$ b_v+\sum_{i\in N}q_{iv}(T_i)\le c_v\quad (v\in V). $$

All trees, including the fixed native ones, contribute to this bound. Per-tree legality, complete sink connectivity, retained branches, legal edges and switches, required architecture-specific connections, budget compliance and joint capacity suffice for modeled structural feasibility. Timing depends on the emitted routing. We require critical-path delay (CPD) no greater than the original root and no worsening of negative hold slack at any comparable endpoint. We report changes in setup slack separately.

## IV. Deficit-Directed Selective Reconstruction

![Figure 2. Decision sequence after vertical supply degradation. The native and final assignments each receive an independent physical and timing observation in the online flow when materialized.](FIGURES/2_algorithm.png)

For each damaged net the generator attempts unconstrained, SB-preserving and CB-preserving suffixes, then explores a midpoint deviation of initial alternatives. A complete tree retains shared branches and gives one topology identifier for composition. We include the native option, deduplicate by net and topology, and profile candidate wirelength and vertical use. The scope is

$$ S=\{i\in N:\exists T\in\mathcal T_i,\ \exists k\text{ with }d_k>0,\ \Delta_{ik}(T)<0\}. $$

The frozen implementation checks wirelength as well as SB and CB; all deficits in the scope comparison are on CB alone. An implementation can compute the membership test in time linear in the number of tree profiles for a fixed number of axes. The costly steps can be reconnection, generation and verification, so this bound gives no end-to-end speed guarantee.

**Algorithm 1. Frozen first-choice repair.**

1. Reconnect the damaged sinks of the root under the supply mask. Return immediately if the native route passes all checks.
2. Generate candidate trees. If the native transaction yielded a complete physical route, add its trees. If its use exceeds a budget, open $S$ and fix all other native trees. For a timing-only rejection, open all damaged nets. Without a physical native solution, the controller uses the original pool over all damaged nets.
3. Visit nets in frozen order. For each option, test capacity against the committed prefix. For each unassigned net, find its prefix-compatible options and their minimum consumption on each axis. Reject an option if a remaining net has no option or if any optimistic lower bound exceeds its cap. Commit the first surviving option.
4. If no option survives, return a stalled prefix. Otherwise materialize the selected tuple, run full physical verification and fresh static timing analysis (STA), and return the first accepted route or the observed rejection. Enforce the 600-second online deadline.

Independent minima need not describe mutually compatible trees, and committed choices are never revisited. A stall therefore has a different interpretation from an exhaustive infeasibility certificate. Restriction preserves an existing feasible witness when its changed nets belong to $S$. A sufficient alternative is that restoring all nets outside $S$ leaves every physical, budget and timing condition satisfied. An indirect participant can violate that premise: on a historical CLSTM23 assignment, changing back a tree of net 2659 with identical SB/CB counts makes it compete with net 2676 for unit-capacity planar node 978096. The rule has no minimum-scope guarantee.

**A comparator that leaves the scope open.** M4 admits every option of every damaged net. For the SB/CB axes with positive native deficit it computes gains $g_{ik}=-\Delta_{ik}$. It orders axes by descending deficit with an axis-name tie-break. The lexicographic key prefers a candidate meeting the entire native deficit on every exceeded axis, then one with positive gain on the largest deficit, then greater gains componentwise in that fixed axis order. Remaining ties use the frozen order of total crossings, SB, wirelength and tree ID. Gains are static during the pass. All methods use identical hard capacity and budget tests. Every exact M1 solution is in the full M4 domain because any newly opened net may select its native tree. M3 and M4 even have identical exact domains. A difference in returned quality can arise from the heuristic prefix, without any change in exact feasibility.

## V. Experimental Evaluation

**Setup and accounting.** We use one Hybrid-O architecture and one spatial SB mask. The reduced graph retains 2,523 of 3,364 SB locations after 158,188 directed arcs are removed. The CB supply is held fixed. Every method within a root sees identical packing, placement, RR graph, net order, resource limits, native trees and augmented candidate identities. SB and CB limits equal root use. The planar wirelength limit is the ceiling of 1.001 times root wirelength. Fresh STA compares full-precision CPD, clock constraints and endpoint slacks; acceptance requires that the negative part of each hold slack is no worse than its root value. Positive slack may decrease. A separate audit checks sinks, edges, switches, retained branches and node occupancy alongside VPR FULL. Table II describes the targeted comparison panel; N denotes damaged nets.

<!-- TABLE II -->

**Table II. Hybrid-O panel. One common mask retains 2,523 of 3,364 SB locations. Tree counts include native options.**

| Root | N | Trees | SB cap | CB cap | W cap | CPD cap (ns) |
| --- | --- | --- | --- | --- | --- | --- |
| CLSTM25 | 8 | 22 | 29 | 1218 | 234721 | 6.5571 |
| robot21 | 7 | 27 | 10 | 653 | 251413 | 13.3546 |
| TPU190027 | 8 | 22 | 37 | 1641 | 362727 | 7.8282 |
| TPU190029 | 11 | 39 | 51 | 1430 | 355568 | 7.5641 |

<!-- END TABLE II -->

**Native controls and pool ablation.** N0 is a single native repair. N1 adds a calibrated CB penalty to native exploration. A uses the original finite pool with all participants, B adds native tree options, and C also restricts the participant domain. The frozen online controller R reproduces eight accepted development routes. On the five previously frozen damaged roots it recovers four; both native controls recover zero. CLSTM190029 lacks a complete native transaction and cannot supply a matched native background. Of the ten originally registered design/seed configurations one was intact, three failed root generation and one root timed out. These have separate denominators. On development TPU25, an independent finite-pool certificate supports resource infeasibility; that diagnosis is specific to its pool.

<!-- TABLE III -->

**Table III. Archived recovery by cohort. The experimental unit is a damaged root.**

| Cohort | Arm | Restored | Damaged roots |
| --- | --- | --- | --- |
| Development | A | 6 | 9 |
| Development | B | 6 | 9 |
| Development | C | 8 | 9 |
| Development | R | 8 | 9 |
| Frozen | N0 | 0 | 5 |
| Frozen | N1 | 0 | 5 |
| Frozen | R | 4 | 5 |

<!-- END TABLE III -->

**Equal-size selection.** M1 uses deficit membership. M2 opens the same number of nets ranked by maximum original setup criticality over damaged connections, breaking ties by net ID. M3 opens all damaged nets with the frozen candidate ordering. On two preselected development witnesses (CLSTM25 and robot21), M1 succeeded, while criticality and fanout selection stalled. Uniform single-net selection succeeded on 2 of 20 preregistered draws per root, consistent with one successful net among eight and seven, respectively. These draws do not increase the number of circuits. In the held-out mechanism confirmation on the previously frozen seed cohort, M1 and M2 tied on CLSTM190027, even producing identical route bytes. M1 won on robot190027 and both TPU OS roots. Those four comparable roots span three designs. Previous overall R outcomes were known before this mechanism comparison.

![Figure 3. Native and M1 final counts against the relevant caps on the four M4-panel roots. Circles denote native use and diamonds the selected route. Labels give the participant net IDs.](FIGURES/3_exchange.png)

**Scope and ranking.** The new panel comprises the two development witnesses and the two frozen TPU roots. Each arm made one deterministic selection in mode A from a verified native state. An independently supervised mode B ran from the input root through native reconnection, generation, selection, materialization and verification. Each fresh execution had a 600-second deadline. We separated the two modes because identical selected trees do not imply identical online cost. The 32 runs produced 40 independent FULL/STA observations. All 24 M1–M3 control-arm outcomes reproduced their archived statuses and, where emitted, their original route SHA256.

<!-- TABLE IV -->

**Table IV. Accepted first choices in mode A and complete recoveries in mode B. The cohorts overlap.**

| Group | M1 | M2 | M3 | M4 |
| --- | --- | --- | --- | --- |
| Frozen comparable | 4/4 | 1/4 | 3/4 | unmeasured |
| A four-root panel | 4/4 | 0/4 | 2/4 | 2/4 |
| B four-root panel | 4/4 | 0/4 | 2/4 | 2/4 |

<!-- END TABLE IV -->

![Figure 4. Four roots across three designs in mode B. Only M1 and M2 are matched on K. A stall has no emitted final route; CPD marks a physically legal route rejected for timing.](FIGURES/4_scope.png)

![Figure 5. Mode B results on four paired roots. C25, R21, T27 and T29 denote the roots of Table II in order. Budgets are subtracted before plotting QoR. Missing points indicate no final tuple or no accepted solution, as identified in Fig. 4.](FIGURES/5_outcomes.png)

M4 changed the candidate order on one, three, two and three nets respectively in the order of Table V. It evaluated fewer capacity predicates than M3 on every root, yet emitted byte-identical routes to M3 in all four cases. Every M4 tuple satisfied node capacities and all resource budgets. On CLSTM25, M4 changed two additional nets with no CB gain. On robot21, it changed an additional net that saved one SB but freed no CB. Both routes missed the CPD limit. M1 froze those additional nets and accepted the first tuple on both roots. This isolates the practical consequence of domain restriction under the frozen ordering and shows why the tested resource-aware ordering alone does not recover these witnesses.

<!-- TABLE V -->

**Table V. M4 results on four roots in mode B. A dash means no accepted first solution.**

| Root | M4 | M1/M4 changed | Checks M1/M3/M4 | M1/M4 first (s) | M4 SB/CB | M4 W | M4 CPD (ns) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| CLSTM25 | CPD | 1/3 | 60/101/98 | 116.3/— | 27/1218 | 234478 | 6.9058 |
| robot21 | CPD | 1/2 | 42/148/111 | 112.1/— | 8/653 | 251152 | 13.6931 |
| TPU190027 | Pass | 2/3 | 62/147/90 | 126.3/122.6 | 31/1641 | 362344 | 7.8282 |
| TPU190029 | Pass | 3/8 | 159/365/196 | 131.7/129.7 | 42/1430 | 355309 | 7.5641 |

<!-- END TABLE V -->

**Quality and runtime.** On TPU190027, M4 saved 12 units of wirelength at equal CPD and cross-layer usage relative to M1. On TPU190029, it saved three SB pairs at the expense of 154 wirelength units. M1 changed fewer nets and required fewer capacity checks on every root. On the two jointly successful roots M4 nevertheless returned a first solution earlier in the measured online runs. This difference is descriptive on a shared host. Where M4 missed CPD there was no feasible first-solution time to compare. Positive hold slack and individual setup endpoints may regress under the common acceptance contract.



**Representation and external validity.** In a separate equal-information experiment, whole-tree candidates and reconstructions from complete native sink paths both recovered two of two development roots with identical route bytes. In the case containing a 185-sink participant, partial-tree enumeration produced 10,364 additional trees and took 243.64 seconds versus 159.88 seconds for whole-tree reuse. This supports compact representation on that instance. All directly selected replacements in the M4 panel exchange one additional SB pair for one fewer CB source; combinations repair deficits of size one, two or three. There is no measured extension here to SB-only or simultaneous deficits, another deletion pattern or another architecture. Multiple seeds of the same design are related observations. The panel was selected for mechanism contrast, so its success fractions do not estimate a population rate.

## VI. Related Work

VPR tree pruning and partial rerouting [1], AIR's adaptive incremental work [2], and connection-level rip-up [5] already support preserving legal routing. RWRoute demonstrates practical partial, timing-driven routing on commercial FPGAs [6]. Bump-and-Refit [3] and SAT-based incremental rerouting [4] show the importance of other owners when reconciling assignments. PathFinder [9] uses congestion history and present usage in routing costs. These methods motivate both the shared-capacity checks and the value of restricting work. The comparison here changes a decision taken after legal reconnection, based on candidates' ability to offset excess on a particular hardware resource class.

Multi-die routing work models scarce, delay-sensitive die crossings and evaluates architectural supply [7]. Earlier 3D global routing couples placement and layer-aware channel use [8]. Table I summarizes the differences in decision and resource unit. The scope experiments compare policies in one implementation; they do not rank the performance of the published routers.


## VII. Conclusion

A physically valid repair on a supply-degraded multilayer graph can exceed its CB-source budget while retaining SB headroom. On a previously frozen cohort, selecting nets that could reduce this excess beat equal-size criticality selection on three paired roots and tied on one. On the targeted comparison panel, an all-open deficit-aware ordering cut capacity checks but reproduced both timing-rejected all-open first choices. Fixing native trees on nets unable to reduce CB use can therefore have value beyond this ordering for bounded heuristic reconstruction. The evidence supports that conclusion for one architecture, one supply mask and the observed SB-for-CB exchanges.

## References

1. Verilog-to-Routing Project. [VPR 9.0.0: Native Incremental Routing Implementation](https://github.com/verilog-to-routing/vtr-verilog-to-routing/blob/v9.0.0/vpr/src/route/route_net.cpp). Tagged release, route_net.cpp, 2024.
2. Murray, Zhong, Betz. [AIR: A Fast but Lazy Timing-Driven FPGA Router](https://csuncle.com/uploads/aspdac2020/pdf/p338_5C-2.pdf). ASP-DAC, 2020.
3. Dutt, Verma, Arslan. [A Search-Based Bump-and-Refit Approach to Incremental Routing for ECO Applications in FPGAs](https://doi.org/10.1145/605440.605449). ACM Trans. Design Automation of Electronic Systems, 2002.
4. Nam, Sakallah, Rutenbar. [A Boolean Satisfiability-Based Incremental Rerouting Approach with Application to FPGAs](https://doi.org/10.1109/DATE.2001.915079). DATE, 2001.
5. Vansteenkiste, Bruneel, Stroobandt. [A Connection-Based Router for FPGAs](https://backoffice.biblio.ugent.be/download/4254446/4254463). FPT, 2013.
6. Zhou, Maidee, Lavin, Kaviani, Stroobandt. [RWRoute: An Open-Source Timing-Driven Router for Commercial FPGAs](https://doi.org/10.1145/3491236). ACM Trans. Reconfigurable Technology and Systems, 2022.
7. Poolad, Gholami Shahrouz, Boutros, Betz. [Modeling, Optimizing and Exploring Multi-Die FPGA Routing Architectures](https://arxiv.org/html/2606.06421v3). arXiv:2606.06421v3, 2026.
8. Karro, Cohoon. [A Spiffy Tool for the Simultaneous Placement and Global Routing for Three-Dimensional Field-Programmable Gate Arrays](https://doi.org/10.1109/GLSV.1999.757418). GLSVLSI, 1999.
9. McMurchie, Ebeling. [PathFinder: A Negotiation-Based Performance-Driven Router for FPGAs](https://janders.eecg.utoronto.ca/1387_2015/readings/pathfinder.pdf). ACM/SIGDA FPGA, 1995.
