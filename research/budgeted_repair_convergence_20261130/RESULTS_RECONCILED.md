# P0 historical reconciliation

Quarter of SB sites disabled, CB supply unchanged. Nine damaged legal roots out of fifteen registered. Native accepted one. The other eight exceeded CB. Historical original forward accepted six and original exact seven. Native followed by restricted augmented forward or restricted exact recovered eight. Full augmented exact ran on eight and accepted five. Shared observations and unequal deadlines preclude independent timing.

| Case | Root | Native | Original forward | Original exact | Restricted forward | Full augmented exact |
|---|---|---|---|---|---|---|
| clstm_like.small_s21 | completed | accepted | accepted | accepted | native pass | native pass |
| clstm_like.small_s23 | completed | envelope_rejected | accepted | accepted | accepted | accepted |
| clstm_like.small_s25 | completed | envelope_rejected | stuck | infeasible_in_finite_pool | accepted | case_timeout |
| conv_layer_s21 | failed | — | — | — | — | — |
| conv_layer_s23 | failed | — | — | — | — | — |
| conv_layer_s25 | failed | — | — | — | — | — |
| robot_rl_s21 | completed | envelope_rejected | timing_rejected | accepted | accepted | case_timeout |
| robot_rl_s23 | completed | envelope_rejected | accepted | accepted | accepted | accepted |
| robot_rl_s25 | completed | envelope_rejected | accepted | accepted | accepted | accepted |
| tpu_like.small.os_s21 | completed | envelope_rejected | accepted | accepted | accepted | accepted |
| tpu_like.small.os_s23 | completed | envelope_rejected | accepted | accepted | accepted | accepted |
| tpu_like.small.os_s25 | completed | envelope_rejected | stuck | infeasible_in_finite_pool | stuck | infeasible_in_finite_pool |
| tpu_like.small.ws_s21 | failed | — | — | — | — | — |
| tpu_like.small.ws_s23 | timeout | — | — | — | — | — |
| tpu_like.small.ws_s25 | timeout | — | — | — | — | — |

CLSTM25 retained its original missing-template error. The bound retry accepted the restricted route at 6.557101084325723 ns and recorded seventeen full-scope timing rejections followed by timeout. Robot21 original exact accepted evaluation 20. TPU25 exhausted the resource model in both pools and in the tested owner expansion.

Historical first-solution wall times are unknown. Endpoint differences and last rejected candidates are indexed in results_reconciled.json.
