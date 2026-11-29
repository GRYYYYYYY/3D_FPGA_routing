// Directed residual search. A failed call certifies only this filtered graph.
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <vector>

extern "C" int find_suffix(int n, int stride, const int64_t* offset,
                          const uint64_t* edges, const int8_t* layer,
                          const int8_t* kind, const uint8_t* blocked,
                          const int32_t* seeds, int seed_count, int sink,
                          int allow_sb, int allow_cb, int32_t* reverse_nodes,
                          int32_t* reverse_switches, int32_t* frontier,
                          int frontier_limit, int32_t* stats) {
    std::vector<int32_t> parent(n, -1), incoming(n, -1), queue;
    auto start = std::chrono::steady_clock::now();
    for (int i = 0; i < seed_count; ++i) {
        int u = seeds[i];
        if (blocked[u]) return -3;
        parent[u] = u;
        queue.push_back(u);
    }
    for (size_t head = 0; head < queue.size(); ++head) {
        int u = queue[head];
        if (u == sink) {
            int len = 0;
            while (true) {
                reverse_nodes[len] = u;
                reverse_switches[len++] = incoming[u];
                if (parent[u] == u) return len;
                u = parent[u];
            }
        }
        if ((head & 8191) == 0 && std::chrono::steady_clock::now()-start > std::chrono::seconds(10))
            return -2;
        ++stats[0];
        for (auto i = offset[u]; i < offset[u+1]; ++i) {
            int v = edges[i] / stride % n;
            if (parent[v] != -1) continue;
            if (layer[u] != layer[v] && !(kind[u] == 3 ? allow_cb : allow_sb)) continue;
            if (blocked[v]) {
                if (kind[v] >= 4 && stats[1] < frontier_limit) {
                    auto end = frontier + stats[1];
                    if (std::find(frontier,end,v)==end) frontier[stats[1]++] = v;
                }
                continue;
            }
            parent[v] = u;
            incoming[v] = edges[i] % stride;
            queue.push_back(v);
        }
    }
    return -1;
}
