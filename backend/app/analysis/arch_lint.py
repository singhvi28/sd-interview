import re
from typing import Any, Dict, List

CLIENT_TERMS = {"client", "browser", "frontend", "mobile", "ios", "android", "user", "web"}
DB_TERMS = {"db", "database", "postgres", "postgresql", "mysql", "mongo", "mongodb", "dynamodb", "cassandra", "sql"}


def _matches_any(label: str, terms: set) -> bool:
    clean = re.sub(r"[^a-zA-Z0-9 ]", " ", label.lower())
    words = set(clean.split())
    return bool(words & terms or any(t in clean for t in terms))


def lint_architecture(graph: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Deterministic Architecture Rules Engine.
    Evaluates system topology for anti-patterns:
    - Direct Client-to-Database coupling
    - Single Points of Failure (SPOFs)
    - Disconnected orphan components
    - Circular synchronous service dependencies
    """
    nodes = graph.get("nodes", [])
    edges = graph.get("edges", [])
    adjacency = graph.get("adjacency", {})
    diagnostics: List[Dict[str, Any]] = []

    if not nodes:
        return diagnostics

    node_map = {n["id"]: n for n in nodes}
    in_degree: Dict[str, int] = {n["id"]: 0 for n in nodes}
    out_degree: Dict[str, int] = {n["id"]: 0 for n in nodes}

    for e in edges:
        src = e.get("from")
        dst = e.get("to")
        if src in out_degree:
            out_degree[src] += 1
        if dst in in_degree:
            in_degree[dst] += 1

    # Rule 1: Direct Client to Database Connection
    for e in edges:
        src_label = e.get("from_label", "")
        dst_label = e.get("to_label", "")
        if _matches_any(src_label, CLIENT_TERMS) and _matches_any(dst_label, DB_TERMS):
            diagnostics.append({
                "rule_id": "DIRECT_CLIENT_TO_DB",
                "severity": "error",
                "component": f"{src_label} -> {dst_label}",
                "message": f"Security Anti-Pattern: '{src_label}' connects directly to database '{dst_label}'.",
                "suggestion": "Route requests through an API Gateway and Backend Service layer with authentication."
            })

    # Rule 2: Orphan Components (Unconnected in architecture)
    if len(nodes) > 1:
        for n in nodes:
            nid = n["id"]
            if in_degree.get(nid, 0) == 0 and out_degree.get(nid, 0) == 0:
                diagnostics.append({
                    "rule_id": "ORPHAN_COMPONENT",
                    "severity": "warning",
                    "component": n["label"],
                    "message": f"Component '{n['label']}' is disconnected from the rest of the architecture.",
                    "suggestion": f"Connect '{n['label']}' with an arrow indicating ingress/egress data flow."
                })

    # Rule 3: Single Point of Failure (SPOF)
    # A single node with high in-degree that is not flagged as a cluster/replicated pool
    for n in nodes:
        nid = n["id"]
        label = n["label"]
        is_spof_candidate = in_degree.get(nid, 0) >= 2 and not any(
            term in label.lower() for term in ("cluster", "lb", "load balancer", "replica", "pool", "group")
        )
        if is_spof_candidate and _matches_any(label, DB_TERMS):
            diagnostics.append({
                "rule_id": "SPOF_DETECTED",
                "severity": "warning",
                "component": label,
                "message": f"Single Point of Failure: Database '{label}' handles all ingress without visible replicas.",
                "suggestion": f"Consider adding a Read Replica or Multi-AZ Primary/Standby configuration for '{label}'."
            })

    # Rule 4: Circular Dependency Detection (2-cycles)
    for src_id, neighbors in adjacency.items():
        for dst_id in neighbors:
            if src_id in adjacency.get(dst_id, []):
                src_lbl = node_map.get(src_id, {}).get("label", src_id)
                dst_lbl = node_map.get(dst_id, {}).get("label", dst_id)
                # Avoid duplicate pair reporting
                if src_id < dst_id:
                    diagnostics.append({
                        "rule_id": "CIRCULAR_DEPENDENCY",
                        "severity": "warning",
                        "component": f"{src_lbl} <-> {dst_lbl}",
                        "message": f"Circular synchronous dependency detected between '{src_lbl}' and '{dst_lbl}'.",
                        "suggestion": "Decouple synchronous bidirectional calls using an event-driven queue or pub/sub broker."
                    })

    return diagnostics
