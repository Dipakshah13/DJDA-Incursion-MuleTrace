"""Ring DNA clustering and Sleeper Watchlist discovery."""

from __future__ import annotations

from typing import Any, Optional

import networkx as nx
import pandas as pd

from detection.rules import _filter_as_of


def _classify_ring(
    members: list[str], pay_graph: nx.DiGraph, shared_devs: list[str]
) -> tuple[int, str]:
    """Compute payment depth and structural shape for a connected ring."""
    sub = pay_graph.subgraph(members)
    if sub.number_of_edges() == 0:
        return 0, "device_cluster" if shared_devs else "isolated"

    # Longest shortest-path across reachable pairs in the directed payment subgraph
    depth = 1
    for src in sub.nodes:
        lengths = nx.single_source_shortest_path_length(sub, src)
        if lengths:
            depth = max(depth, max(lengths.values()))

    max_out = max((d for _, d in sub.out_degree()), default=0)
    max_in = max((d for _, d in sub.in_degree()), default=0)

    if max_out >= 2 and max_in >= 2:
        shape = "hybrid"
    elif max_out >= 2:
        shape = "fan_out"
    elif max_in >= 2:
        shape = "fan_in"
    elif depth >= 2:
        shape = "chain"
    else:
        shape = "pair"
    return int(depth), shape


def detect_rings_and_watchlist(
    frames: dict[str, pd.DataFrame],
    alerted_accounts: set[str],
    as_of: Optional[pd.Timestamp] = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, str]]:
    """Identify connected rings among alerted accounts and unalerted sleeper watchlist.

    Returns ``(rings, watchlist, account_to_ring_id)``.
    """
    txns, acc_dev, _ = _filter_as_of(frames, as_of)

    # Map devices -> accounts and payees/beneficiaries -> senders
    dev_to_accs: dict[str, set[str]] = {}
    for row in acc_dev.itertuples(index=False):
        dev_to_accs.setdefault(str(row.device_id), set()).add(str(row.account_id))

    if not txns.empty:
        valid_dev = txns[txns["device_id"].notna() & (txns["device_id"].astype(str) != "")]
        for row in valid_dev.itertuples(index=False):
            dev_to_accs.setdefault(str(row.device_id), set()).add(str(row.sender_id))

    # Undirected graph for ring connectivity among alerted accounts
    undirected = nx.Graph()
    for acc in alerted_accounts:
        undirected.add_node(acc)

    pay_digraph = nx.DiGraph()
    pay_digraph.add_nodes_from(alerted_accounts)

    if not txns.empty:
        for row in txns.itertuples(index=False):
            s, r = str(row.sender_id), str(row.receiver_id)
            if s in alerted_accounts and r in alerted_accounts and s != r:
                undirected.add_edge(s, r)
                pay_digraph.add_edge(s, r)

    for dev, accs in dev_to_accs.items():
        alerted_on_dev = sorted(accs & alerted_accounts)
        for i in range(len(alerted_on_dev)):
            for j in range(i + 1, len(alerted_on_dev)):
                undirected.add_edge(alerted_on_dev[i], alerted_on_dev[j])

    # Extract components of size >= 2 as rings
    components = [
        sorted(list(comp))
        for comp in nx.connected_components(undirected)
        if len(comp) >= 2
    ]
    components.sort(key=lambda c: (-len(c), c[0]))

    rings: list[dict[str, Any]] = []
    acc_to_ring: dict[str, str] = {}
    ring_members_map: dict[str, set[str]] = {}

    for idx, members in enumerate(components, start=1):
        rid = f"RING{idx:03d}"
        member_set = set(members)
        ring_members_map[rid] = member_set
        for m in members:
            acc_to_ring[m] = rid

        shared_devs = sorted(
            dev
            for dev, accs in dev_to_accs.items()
            if len(accs & member_set) >= 2
        )
        depth, shape = _classify_ring(members, pay_digraph, shared_devs)
        rings.append(
            {
                "ring_id": rid,
                "size": len(members),
                "depth": depth,
                "shape": shape,
                "shared_devices": shared_devs,
                "members": members,
            }
        )

    # Watchlist: unalerted accounts sharing a device or payee with a ring
    watchlist_reasons: dict[str, tuple[str, str]] = {}

    # 1. Shared device with a ring
    for ring in rings:
        rid = ring["ring_id"]
        members = ring_members_map[rid]
        for dev, accs in dev_to_accs.items():
            if accs & members:
                for cand in sorted(accs - alerted_accounts):
                    if cand not in watchlist_reasons:
                        watchlist_reasons[cand] = (
                            f"Shares device {dev} with {rid}.",
                            rid,
                        )

    # 2. Shared payee (receiver/beneficiary) with a ring
    if not txns.empty:
        ring_payees: dict[str, set[str]] = {}
        for row in txns.itertuples(index=False):
            s, r = str(row.sender_id), str(row.receiver_id)
            if s in acc_to_ring and r not in alerted_accounts:
                ring_payees.setdefault(acc_to_ring[s], set()).add(r)
        for row in txns.itertuples(index=False):
            s, r = str(row.sender_id), str(row.receiver_id)
            if s not in alerted_accounts and s not in watchlist_reasons:
                for rid, payees in ring_payees.items():
                    if r in payees:
                        watchlist_reasons[s] = (
                            f"Shares payee {r} with {rid}.",
                            rid,
                        )
                        break

    watchlist = [
        {"account_id": acc, "reason": reason, "ring_id": rid}
        for acc, (reason, rid) in sorted(watchlist_reasons.items())
    ]

    return rings, watchlist, acc_to_ring
