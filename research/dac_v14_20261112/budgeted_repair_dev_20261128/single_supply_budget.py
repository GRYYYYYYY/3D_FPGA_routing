"""Low-cost per-connection budget control with explicit fresh-STA fallback."""
import math
from supply_timing_budget import BudgetTreeSelection
class SingleBudgetSelection(BudgetTreeSelection):
    def screen(self,choices):
        peak=0.
        for net,key in choices:
            for c in self.charges(net,key):
                if not c['atoms'] or not c['domains']:
                    return dict(admit=False,reason='unconstrained_connection')
                for d in c['domains']:
                    debit=d['fraction']
                    if not isinstance(debit,(float,int)) or not math.isfinite(debit):
                        return dict(admit=False,reason='adverse_change_without_finite_budget')
                    peak=max(peak,debit)
        return dict(admit=peak<=1,peak=peak,reason='individual_connection_headroom')
