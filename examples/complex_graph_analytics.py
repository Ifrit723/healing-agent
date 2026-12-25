"""
Complex Graph Analytics - Multi-Strategy Repair Demo
=====================================================
Real-world scenario: Social network analytics engine.

INTENTIONAL BUGS (multiple):
  1. KeyError  — edge['weight'] instead of edge.get('weight', 1.0)
  2. ZeroDivisionError — PageRank divides by out_sum without checking 0
  3. TypeError  — clustering coefficient uses wrong variable name (k vs len(neighbours))
  4. IndexError — top_k slice uses hardcoded wrong index instead of ranked_nodes
  5. NameError  — references undefined variable `infection_prob` instead of `prob`

Complexity profile:
  - O(n³) Floyd-Warshall
  - O(n²) adjacency matrix
  - O(n * iters) PageRank
  - O(n²) clustering coefficient
  - Cyclomatic complexity ~35+
"""
import os
import sys
import math
import random
import logging

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from healing_agent import healing_agent


@healing_agent
def analyze_social_network(nodes, edges, query_config):
    """
    Perform comprehensive social network analysis.

    Computes:
    - Weighted adjacency matrix  (O(n²) space)
    - All-pairs shortest paths via Floyd-Warshall  (O(n³) time)
    - PageRank scores  (O(n * iterations))
    - Degree centrality, clustering coefficient
    - Community detection via greedy modularity
    - Influence propagation simulation

    Args:
        nodes: list of node dicts  {'id': str, 'type': str, 'attributes': dict}
        edges: list of edge dicts  {'src': str, 'dst': str, 'type': str}
        query_config: dict with analysis parameters

    Returns:
        dict with full analytics report
    """
    logging.basicConfig(level=logging.INFO)
    logger = logging.getLogger(__name__)

    n = len(nodes)
    node_ids = [nd['id'] for nd in nodes]
    idx = {nid: i for i, nid in enumerate(node_ids)}

    INF = float('inf')
    dist = [[INF] * n for _ in range(n)]
    adj  = [[0.0]  * n for _ in range(n)]
    for i in range(n):
        dist[i][i] = 0.0

    # ── BUG 1: KeyError — 'weight' key does not exist in edge dicts ──────────
    for edge in edges:
        s = idx.get(edge['src'])
        d = idx.get(edge['dst'])
        if s is None or d is None:
            continue
        w = edge['weight']          # KeyError: 'weight' not in edge dict
        adj[s][d] += w
        adj[d][s] += w
        dist[s][d] = min(dist[s][d], w)
        dist[d][s] = min(dist[d][s], w)

    # ── O(n³) Floyd-Warshall ─────────────────────────────────────────────────
    for k in range(n):
        for i in range(n):
            for j in range(n):
                if dist[i][k] + dist[k][j] < dist[i][j]:
                    dist[i][j] = dist[i][k] + dist[k][j]

    # ── BUG 2: ZeroDivisionError — no guard when out_sum == 0 ────────────────
    damping   = query_config.get('damping', 0.85)
    max_iters = query_config.get('pagerank_iters', 50)
    tol       = query_config.get('tolerance', 1e-6)
    rank      = [1.0 / n] * n
    for _ in range(max_iters):
        new_rank = [(1 - damping) / n] * n
        for i in range(n):
            out_sum = sum(adj[i])
            for j in range(n):
                if adj[i][j] > 0:
                    new_rank[j] += damping * rank[i] * (adj[i][j] / out_sum)  # ZeroDivisionError
        delta = sum(abs(new_rank[i] - rank[i]) for i in range(n))
        rank  = new_rank
        if delta < tol:
            break

    # ── Degree centrality ────────────────────────────────────────────────────
    degree     = [sum(1 for w in adj[i] if w > 0) for i in range(n)]
    centrality = [d / (n - 1) if n > 1 else 0.0 for d in degree]

    # ── BUG 3: TypeError — wrong variable used in denominator ────────────────
    clustering = []
    for i in range(n):
        neighbours = [j for j in range(n) if adj[i][j] > 0]
        k = len(neighbours)
        if k < 2:
            clustering.append(0.0)
            continue
        triangles = sum(
            1 for a in range(k)
              for b in range(a + 1, k)
              if adj[neighbours[a]][neighbours[b]] > 0
        )
        clustering.append(2 * triangles / (neighbours * (k - 1)))  # TypeError: list * int

    # ── Community detection ──────────────────────────────────────────────────
    communities = []
    visited     = set()
    threshold   = query_config.get('community_threshold', 0.1)
    for start in range(n):
        if start in visited:
            continue
        community = {start}
        queue     = [start]
        while queue:
            cur = queue.pop()
            for nb in range(n):
                if nb not in visited and adj[cur][nb] > 0 and nb not in community:
                    if clustering[nb] > threshold:
                        community.add(nb)
                        queue.append(nb)
        visited |= community
        communities.append([node_ids[i] for i in community])

    # ── BUG 4: NameError — undefined variable `infection_prob` ───────────────
    seed_nodes = query_config.get('seed_nodes', [node_ids[0]] if node_ids else [])
    infected   = set(seed_nodes)
    spread_log = [list(infected)]
    for step in range(query_config.get('propagation_steps', 3)):
        new_infected = set()
        for nid in infected:
            i = idx.get(nid)
            if i is None:
                continue
            out_total = sum(adj[i]) or 1
            for j in range(n):
                if adj[i][j] > 0 and node_ids[j] not in infected:
                    prob = adj[i][j] / out_total
                    if random.random() < infection_prob * query_config.get('infection_rate', 0.3):  # NameError
                        new_infected.add(node_ids[j])
        infected |= new_infected
        spread_log.append(list(new_infected))

    # ── BUG 5: IndexError — wrong slice on ranked_nodes ──────────────────────
    top_k        = query_config.get('top_k', 3)
    ranked_nodes = sorted(range(n), key=lambda i: rank[i], reverse=True)

    return {
        'node_count':    n,
        'edge_count':    len(edges),
        'pagerank':      {node_ids[i]: round(rank[i], 6) for i in range(n)},
        'top_influencers': [node_ids[i] for i in ranked_nodes[n:n + top_k]],  # IndexError: wrong slice
        'centrality':    {node_ids[i]: round(centrality[i], 4) for i in range(n)},
        'clustering':    {node_ids[i]: round(clustering[i], 4) for i in range(n)},
        'communities':   communities,
        'avg_shortest_path': round(
            sum(dist[i][j] for i in range(n) for j in range(n)
                if dist[i][j] != INF and i != j) /
            max(1, n * (n - 1)), 4
        ),
        'influence_spread': spread_log,
        'diameter': max(
            (dist[i][j] for i in range(n) for j in range(n) if dist[i][j] != INF),
            default=0
        ),
    }


# ── Test data ────────────────────────────────────────────────────────────────
nodes = [
    {'id': 'alice',  'type': 'user',  'attributes': {'age': 28, 'region': 'US'}},
    {'id': 'bob',    'type': 'user',  'attributes': {'age': 34, 'region': 'EU'}},
    {'id': 'carol',  'type': 'user',  'attributes': {'age': 22, 'region': 'US'}},
    {'id': 'dave',   'type': 'user',  'attributes': {'age': 45, 'region': 'AS'}},
    {'id': 'eve',    'type': 'user',  'attributes': {'age': 31, 'region': 'EU'}},
    {'id': 'frank',  'type': 'admin', 'attributes': {'age': 39, 'region': 'US'}},
]

# Edges intentionally have NO 'weight' key → triggers Bug 1 first
edges = [
    {'src': 'alice', 'dst': 'bob',   'type': 'follows'},
    {'src': 'alice', 'dst': 'carol', 'type': 'follows'},
    {'src': 'bob',   'dst': 'dave',  'type': 'follows'},
    {'src': 'carol', 'dst': 'eve',   'type': 'follows'},
    {'src': 'dave',  'dst': 'frank', 'type': 'follows'},
    {'src': 'eve',   'dst': 'alice', 'type': 'follows'},
    {'src': 'frank', 'dst': 'bob',   'type': 'follows'},
    {'src': 'bob',   'dst': 'carol', 'type': 'mutual'},
    {'src': 'carol', 'dst': 'dave',  'type': 'mutual'},
]

query_config = {
    'damping':             0.85,
    'pagerank_iters':      30,
    'tolerance':           1e-5,
    'top_k':               3,
    'community_threshold': 0.15,
    'seed_nodes':          ['alice', 'frank'],
    'propagation_steps':   4,
    'infection_rate':      0.4,
}

try:
    report = analyze_social_network(nodes, edges, query_config)
    print(f'\n✓ Analysis complete!')
    print(f"  Nodes: {report['node_count']}, Edges: {report['edge_count']}")
    print(f"  Top influencers: {report['top_influencers']}")
    print(f"  Communities found: {len(report['communities'])}")
    print(f"  Avg shortest path: {report['avg_shortest_path']}")
    print(f"  Network diameter: {report['diameter']}")
except Exception as e:
    print(f'\n✗ Error: {type(e).__name__}: {e}')

print('\n' + '=' * 60)
print('Check _healing_agent_dashboards/ for the interactive dashboard')
print('=' * 60 + '\n')
