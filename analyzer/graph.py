"""Build a module dependency graph and render it as interactive HTML."""
from __future__ import annotations

from pathlib import Path

import networkx as nx
from pyvis.network import Network

from .imports import ModuleEdge


def _collapse(name: str, depth: int) -> str:
    if not name:
        return name
    if "." in name and "/" not in name:
        parts = name.split(".")
    else:
        parts = name.replace("\\", "/").split("/")
    return ".".join(parts[:depth]) if parts else name


def build_graph(edges: list[ModuleEdge], *, depth: int = 2) -> nx.DiGraph:
    g = nx.DiGraph()
    for e in edges:
        a = _collapse(e.src, depth)
        b = _collapse(e.dst, depth)
        if not a or not b or a == b:
            continue
        if g.has_edge(a, b):
            g[a][b]["weight"] += 1
        else:
            g.add_edge(a, b, weight=1)
    return g


def render_graph_html(g: nx.DiGraph, output_path: Path, *, height: str = "650px") -> Path:
    net = Network(
        height=height,
        width="100%",
        directed=True,
        notebook=False,
        cdn_resources="in_line",
        bgcolor="#ffffff",
        font_color="#222222",
    )
    net.barnes_hut(gravity=-8000, central_gravity=0.3, spring_length=120)

    in_deg = dict(g.in_degree())
    out_deg = dict(g.out_degree())
    for node in g.nodes:
        size = 10 + 4 * (in_deg.get(node, 0) + out_deg.get(node, 0)) ** 0.7
        title = (
            f"{node}\n"
            f"imported by: {in_deg.get(node, 0)}\n"
            f"imports: {out_deg.get(node, 0)}"
        )
        net.add_node(node, label=node, title=title, size=size)
    for src, dst, data in g.edges(data=True):
        net.add_edge(src, dst, value=data.get("weight", 1))

    net.set_options(
        """
    {
      "interaction": {"hover": true, "tooltipDelay": 100},
      "edges": {"arrows": {"to": {"enabled": true, "scaleFactor": 0.6}}, "smooth": false, "color": {"opacity": 0.5}},
      "physics": {"stabilization": {"iterations": 200}}
    }
    """
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    net.write_html(str(output_path), notebook=False, open_browser=False)
    return output_path
