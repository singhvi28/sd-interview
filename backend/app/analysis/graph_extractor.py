import math
from typing import Any, Dict, List, Optional, Tuple


def _find_text_for_container(container_id: str, text_elements: List[Dict[str, Any]]) -> str:
    for t in text_elements:
        if t.get("containerId") == container_id:
            return t.get("text", "").strip()
    return ""


def _find_nearest_text(node: Dict[str, Any], text_elements: List[Dict[str, Any]]) -> str:
    nx = node.get("x", 0) + node.get("width", 0) / 2
    ny = node.get("y", 0) + node.get("height", 0) / 2
    best_dist = float("inf")
    best_text = ""

    for t in text_elements:
        if t.get("containerId"):
            continue
        tx = t.get("x", 0) + t.get("width", 0) / 2
        ty = t.get("y", 0) + t.get("height", 0) / 2
        dist = math.hypot(nx - tx, ny - ty)
        if dist < best_dist and dist < 120:
            best_dist = dist
            best_text = t.get("text", "").strip()

    return best_text


def extract_graph(elements: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Extracts a Directed Adjacency Graph from Excalidraw whiteboard elements.
    Preserves node identities, labels, directional arrow connectivity, and spatial metadata.
    """
    active = [el for el in elements if not el.get("isDeleted", False)]
    if not active:
        return {
            "nodes": [],
            "edges": [],
            "adjacency": {},
            "summary": "Whiteboard is currently empty."
        }

    text_elements = [el for el in active if el.get("type") == "text"]
    arrow_elements = [el for el in active if el.get("type") in ("arrow", "line")]
    node_elements = [el for el in active if el.get("type") in ("rectangle", "ellipse", "diamond")]

    # If no geometric shapes, treat standalone text elements as nodes
    standalone_text_as_nodes = False
    if not node_elements and text_elements:
        node_elements = text_elements
        standalone_text_as_nodes = True

    nodes: List[Dict[str, Any]] = []
    node_by_id: Dict[str, Dict[str, Any]] = {}

    for el in node_elements:
        el_id = el.get("id", "")
        if standalone_text_as_nodes:
            label = el.get("text", "").strip()
        else:
            label = _find_text_for_container(el_id, text_elements) or _find_nearest_text(el, text_elements) or el.get("name", el.get("type", "Component"))

        node_info = {
            "id": el_id,
            "label": label or "Unnamed Component",
            "type": el.get("type", "rectangle"),
            "x": round(el.get("x", 0), 1),
            "y": round(el.get("y", 0), 1),
            "width": round(el.get("width", 0), 1),
            "height": round(el.get("height", 0), 1)
        }
        nodes.append(node_info)
        node_by_id[el_id] = node_info

    # Extract edges
    edges: List[Dict[str, Any]] = []
    adjacency: Dict[str, List[str]] = {n["id"]: [] for n in nodes}

    for arrow in arrow_elements:
        start_bind = arrow.get("startBinding") or {}
        end_bind = arrow.get("endBinding") or {}
        src_id = start_bind.get("elementId")
        dst_id = end_bind.get("elementId")

        # Edge label
        edge_label = _find_text_for_container(arrow.get("id", ""), text_elements) or ""

        if src_id and dst_id and src_id in node_by_id and dst_id in node_by_id:
            edge = {
                "from": src_id,
                "from_label": node_by_id[src_id]["label"],
                "to": dst_id,
                "to_label": node_by_id[dst_id]["label"],
                "label": edge_label
            }
            edges.append(edge)
            if dst_id not in adjacency[src_id]:
                adjacency[src_id].append(dst_id)

    # Human-readable topological summary
    summary_lines = [
        f"Whiteboard Topology ({len(nodes)} components, {len(edges)} connections):"
    ]
    if edges:
        for e in edges:
            lbl = f" via {e['label']}" if e["label"] else ""
            summary_lines.append(f"  • {e['from_label']} -> {e['to_label']}{lbl}")
    else:
        labels = [n["label"] for n in nodes]
        summary_lines.append(f"  Components: {', '.join(labels)} (No connections drawn yet)")

    return {
        "nodes": nodes,
        "edges": edges,
        "adjacency": adjacency,
        "summary": "\n".join(summary_lines)
    }
