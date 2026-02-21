"""
Library Builder - Write Operations for library.json

The Builder extends the Librarian with write capabilities.
It adds validated content to the knowledge graph.

The Builder ONLY accepts content that has passed ContentInspector validation.
It does NOT validate content itself — that is the ContentInspector's job.

Architecture:
    Quarry (extract) → ContentInspector (validate) → Builder (write)

All writes are atomic: the entire library.json is re-written on each save.
"""

import json
import re
from pathlib import Path
from datetime import datetime
from typing import Optional


class Builder:
    """
    Library Builder - write operations for library.json.

    Methods:
        add_node()           - Add a new concept node to the graph
        update_node_pool()   - Add/replace fragments in a node's pool
        update_sub_topics()  - Set sub-topics for a node
        add_edge()           - Add a prerequisite edge
        remove_node()        - Remove a node and its edges
        remove_edge()        - Remove a prerequisite edge
        replace_source()     - Update the source metadata block
        save()               - Write library to disk (atomic)

    Usage:
        builder = Builder()
        builder.add_node({"id": "my_concept", "title": "My Concept", "layer": 0})
        builder.add_edge("foundation_concept", "advanced_concept")
        builder.save()
    """

    def __init__(self, library_path: str = None):
        if library_path is None:
            library_path = Path(__file__).parent / "library.json"
        self.library_path = Path(library_path)
        self._load()
        self._dirty = False

    def _load(self):
        """Load library from disk."""
        if self.library_path.exists():
            with open(self.library_path, encoding='utf-8') as f:
                self.library = json.load(f)
        else:
            self.library = {
                "source": {},
                "graph": {"nodes": [], "edges": []}
            }
        self._build_node_index()

    def _build_node_index(self):
        """Build id → index map for fast lookups."""
        self._node_index = {}
        for i, node in enumerate(self.library["graph"]["nodes"]):
            self._node_index[node["id"]] = i

    def get_node(self, node_id: str) -> Optional[dict]:
        """Get a node by ID, or None if not found."""
        idx = self._node_index.get(node_id)
        if idx is not None:
            return self.library["graph"]["nodes"][idx]
        return None

    # ==================== WRITE OPERATIONS ====================

    def add_node(self, node_data: dict) -> dict:
        """
        Add a new concept node to the graph.

        Required keys: id, title, layer
        Optional keys: chapter, pool, sub_topics

        Returns: {"success": True, "node_id": "..."} or {"success": False, "error": "..."}
        """
        node_id = node_data.get("id")
        if not node_id:
            return {"success": False, "error": "Node must have an 'id' field"}

        if node_id in self._node_index:
            return {"success": False, "error": f"Node '{node_id}' already exists"}

        if "title" not in node_data:
            return {"success": False, "error": "Node must have a 'title' field"}

        if "layer" not in node_data:
            return {"success": False, "error": "Node must have a 'layer' field"}

        node = {
            "id": node_id,
            "title": node_data["title"],
            "layer": node_data["layer"],
            "chapter": node_data.get("chapter", ""),
            "pool": node_data.get("pool", []),
            "sub_topics": node_data.get("sub_topics", [])
        }

        self.library["graph"]["nodes"].append(node)
        self._node_index[node_id] = len(self.library["graph"]["nodes"]) - 1
        self._dirty = True

        return {"success": True, "node_id": node_id}

    def update_node_pool(self, node_id: str, fragments: list, mode: str = "replace") -> dict:
        """
        Update a node's fragment pool.

        mode="replace": Replace entire pool with new fragments
        mode="append":  Add fragments to existing pool
        mode="merge":   Update existing by ID, add new ones

        Returns: {"success": True, "fragment_count": N}
        """
        node = self.get_node(node_id)
        if node is None:
            return {"success": False, "error": f"Node '{node_id}' not found"}

        if mode == "replace":
            node["pool"] = fragments
        elif mode == "append":
            node["pool"].extend(fragments)
        elif mode == "merge":
            existing = {f["id"]: i for i, f in enumerate(node["pool"])}
            for frag in fragments:
                if frag["id"] in existing:
                    node["pool"][existing[frag["id"]]] = frag
                else:
                    node["pool"].append(frag)
        else:
            return {"success": False, "error": f"Invalid mode: '{mode}'. Use replace/append/merge"}

        self._dirty = True
        return {"success": True, "fragment_count": len(node["pool"])}

    def update_sub_topics(self, node_id: str, sub_topics: list) -> dict:
        """
        Set sub-topics for a node (replaces existing).

        Returns: {"success": True, "sub_topic_count": N}
        """
        node = self.get_node(node_id)
        if node is None:
            return {"success": False, "error": f"Node '{node_id}' not found"}

        node["sub_topics"] = sub_topics
        self._dirty = True
        return {"success": True, "sub_topic_count": len(sub_topics)}

    def add_edge(self, from_id: str, to_id: str) -> dict:
        """
        Add a prerequisite edge (from_id must be learned before to_id).

        Returns: {"success": True} or error if nodes missing or duplicate edge.
        """
        if from_id not in self._node_index:
            return {"success": False, "error": f"Source node '{from_id}' not found"}
        if to_id not in self._node_index:
            return {"success": False, "error": f"Target node '{to_id}' not found"}

        # Check for duplicate
        for edge in self.library["graph"]["edges"]:
            if edge["from"] == from_id and edge["to"] == to_id:
                return {"success": False, "error": f"Edge {from_id} → {to_id} already exists"}

        self.library["graph"]["edges"].append({"from": from_id, "to": to_id})
        self._dirty = True
        return {"success": True}

    def remove_node(self, node_id: str) -> dict:
        """
        Remove a node and all edges referencing it.

        Returns: {"success": True, "edges_removed": N}
        """
        if node_id not in self._node_index:
            return {"success": False, "error": f"Node '{node_id}' not found"}

        # Remove edges
        original_count = len(self.library["graph"]["edges"])
        self.library["graph"]["edges"] = [
            e for e in self.library["graph"]["edges"]
            if e["from"] != node_id and e["to"] != node_id
        ]
        edges_removed = original_count - len(self.library["graph"]["edges"])

        # Remove node
        idx = self._node_index[node_id]
        self.library["graph"]["nodes"].pop(idx)
        self._build_node_index()
        self._dirty = True

        return {"success": True, "edges_removed": edges_removed}

    def remove_edge(self, from_id: str, to_id: str) -> dict:
        """Remove a specific edge."""
        original_count = len(self.library["graph"]["edges"])
        self.library["graph"]["edges"] = [
            e for e in self.library["graph"]["edges"]
            if not (e["from"] == from_id and e["to"] == to_id)
        ]

        if len(self.library["graph"]["edges"]) == original_count:
            return {"success": False, "error": f"Edge {from_id} → {to_id} not found"}

        self._dirty = True
        return {"success": True}

    def replace_source(self, source_data: dict) -> dict:
        """Update the top-level source metadata block."""
        self.library["source"] = source_data
        self._dirty = True
        return {"success": True}

    # ==================== PERSISTENCE ====================

    def save(self) -> dict:
        """
        Write library to disk (atomic: write to temp, then rename).

        Returns: {"saved": True, "path": "...", "nodes": N, "edges": N}
        """
        if not self._dirty:
            return {"saved": False, "reason": "no_changes"}

        temp_path = self.library_path.with_suffix('.json.tmp')

        with open(temp_path, 'w', encoding='utf-8') as f:
            json.dump(self.library, f, indent=2, ensure_ascii=False)

        temp_path.replace(self.library_path)
        self._dirty = False

        return {
            "saved": True,
            "path": str(self.library_path),
            "nodes": len(self.library["graph"]["nodes"]),
            "edges": len(self.library["graph"]["edges"])
        }

    def get_stats(self) -> dict:
        """Return current library statistics."""
        nodes = self.library["graph"]["nodes"]
        total_frags = sum(len(n.get("pool", [])) for n in nodes)
        total_subs = sum(len(n.get("sub_topics", [])) for n in nodes)
        return {
            "nodes": len(nodes),
            "edges": len(self.library["graph"]["edges"]),
            "total_fragments": total_frags,
            "total_sub_topics": total_subs,
            "dirty": self._dirty
        }
