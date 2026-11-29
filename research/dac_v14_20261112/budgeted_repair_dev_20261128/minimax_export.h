#pragma once
#include "route_budgets.h"
#include "vpr_utils.h"

static void export_minimax(const Netlist<>& nets, NetPinsMatrix<float>& delays,
                          std::shared_ptr<SetupTimingInfo> timing, t_router_opts opts,
                          bool flat) {
    const char* path = std::getenv("REPAIR_MINIMAX_EXPORT");
    if (!path) return;
    IntraLbPbPinLookup pb(g_vpr_ctx.device().logical_block_types);
    ClusteredPinAtomPinsLookup pins(g_vpr_ctx.clustering().clb_nlist,
                                    g_vpr_ctx.atom().netlist(), pb);
    route_budgets budgets(nets, flat);
    opts.routing_budgets_algorithm = MINIMAX;
    budgets.load_route_budgets(delays, timing, pins, opts);
    VTR_ASSERT(budgets.if_set());
    std::ofstream output(path);
    if (!output) VPR_FATAL_ERROR(VPR_ERROR_ROUTE, "Cannot open Minimax budget export");
    output << std::setprecision(17) << "net,pin,delay_s,min_s,max_s\n";
    for (auto net : nets.nets()) {
        for (auto sink : nets.net_sinks(net)) {
            int pin = nets.pin_net_index(sink);
            output << size_t(net) << ',' << pin << ',' << delays[net][pin] << ','
                   << budgets.get_min_delay_budget(net,pin) << ','
                   << budgets.get_max_delay_budget(net,pin) << '\n';
        }
    }
    if (!output) VPR_FATAL_ERROR(VPR_ERROR_ROUTE, "Incomplete Minimax budget export");
}
