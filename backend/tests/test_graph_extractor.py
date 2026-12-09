import unittest
from app.analysis.graph_extractor import extract_graph
from app.analysis.arch_lint import lint_architecture


class TestGraphExtractorAndLint(unittest.TestCase):
    def test_extract_graph_topology(self):
        elements = [
            # Node 1: Client
            {"id": "box_client", "type": "rectangle", "x": 50, "y": 100, "width": 100, "height": 50},
            {"id": "text_client", "type": "text", "containerId": "box_client", "text": "Web Browser"},
            # Node 2: Gateway
            {"id": "box_gw", "type": "rectangle", "x": 250, "y": 100, "width": 120, "height": 60},
            {"id": "text_gw", "type": "text", "containerId": "box_gw", "text": "Kong API Gateway"},
            # Arrow: Client -> Gateway
            {
                "id": "arrow_1",
                "type": "arrow",
                "startBinding": {"elementId": "box_client"},
                "endBinding": {"elementId": "box_gw"}
            }
        ]

        graph = extract_graph(elements)
        self.assertEqual(len(graph["nodes"]), 2)
        self.assertEqual(len(graph["edges"]), 1)
        self.assertEqual(graph["edges"][0]["from_label"], "Web Browser")
        self.assertEqual(graph["edges"][0]["to_label"], "Kong API Gateway")
        self.assertIn("Web Browser -> Kong API Gateway", graph["summary"])

    def test_direct_client_to_db_anti_pattern(self):
        elements = [
            {"id": "b1", "type": "rectangle", "x": 10, "y": 10, "width": 80, "height": 40},
            {"id": "t1", "type": "text", "containerId": "b1", "text": "Mobile Client"},
            {"id": "b2", "type": "rectangle", "x": 200, "y": 10, "width": 80, "height": 40},
            {"id": "t2", "type": "text", "containerId": "b2", "text": "PostgreSQL Primary"},
            {
                "id": "a1",
                "type": "arrow",
                "startBinding": {"elementId": "b1"},
                "endBinding": {"elementId": "b2"}
            }
        ]
        graph = extract_graph(elements)
        diagnostics = lint_architecture(graph)

        rule_ids = [d["rule_id"] for d in diagnostics]
        self.assertIn("DIRECT_CLIENT_TO_DB", rule_ids)

    def test_orphan_component_detection(self):
        elements = [
            {"id": "b1", "type": "rectangle", "x": 10, "y": 10, "width": 80, "height": 40},
            {"id": "t1", "type": "text", "containerId": "b1", "text": "API Gateway"},
            {"id": "b2", "type": "rectangle", "x": 200, "y": 10, "width": 80, "height": 40},
            {"id": "t2", "type": "text", "containerId": "b2", "text": "Auth Service"},
            # Orphan
            {"id": "b3", "type": "rectangle", "x": 400, "y": 200, "width": 80, "height": 40},
            {"id": "t3", "type": "text", "containerId": "b3", "text": "Unused Redis Cache"},
            {
                "id": "a1",
                "type": "arrow",
                "startBinding": {"elementId": "b1"},
                "endBinding": {"elementId": "b2"}
            }
        ]
        graph = extract_graph(elements)
        diagnostics = lint_architecture(graph)

        orphan_rules = [d for d in diagnostics if d["rule_id"] == "ORPHAN_COMPONENT"]
        self.assertEqual(len(orphan_rules), 1)
        self.assertEqual(orphan_rules[0]["component"], "Unused Redis Cache")

    def test_circular_dependency_detection(self):
        elements = [
            {"id": "b1", "type": "rectangle", "x": 10, "y": 10, "width": 80, "height": 40},
            {"id": "t1", "type": "text", "containerId": "b1", "text": "Order Service"},
            {"id": "b2", "type": "rectangle", "x": 200, "y": 10, "width": 80, "height": 40},
            {"id": "t2", "type": "text", "containerId": "b2", "text": "Inventory Service"},
            {
                "id": "a1",
                "type": "arrow",
                "startBinding": {"elementId": "b1"},
                "endBinding": {"elementId": "b2"}
            },
            {
                "id": "a2",
                "type": "arrow",
                "startBinding": {"elementId": "b2"},
                "endBinding": {"elementId": "b1"}
            }
        ]
        graph = extract_graph(elements)
        diagnostics = lint_architecture(graph)

        circ = [d for d in diagnostics if d["rule_id"] == "CIRCULAR_DEPENDENCY"]
        self.assertEqual(len(circ), 1)


if __name__ == "__main__":
    unittest.main()
