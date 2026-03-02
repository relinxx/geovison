from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Tuple


@dataclass
class LayoutGraph:
    nodes: Dict[str, Tuple[float, float]]
    edges: Dict[str, List[str]]


def build_layout_graph(parcel_centroids: Dict[str, Tuple[float, float]], adjacency: Dict[str, List[str]]) -> LayoutGraph:
    # v1: thin wrapper - parcels are nodes, adjacency are edges
    return LayoutGraph(nodes=parcel_centroids, edges=adjacency)
