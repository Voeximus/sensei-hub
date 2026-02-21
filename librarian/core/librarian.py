"""
The Librarian - Knowledge Graph Retrieval System

Deterministic operations over the Library of Alexandria.
The Librarian retrieves, traverses, filters, and orders knowledge.

Two sections:
- STACKS: The knowledge graph (concepts, prerequisites, fragments)
- RECORDS: The student profile (cognition, mastery, history)
"""

import json
from pathlib import Path
from collections import deque
from datetime import date, datetime, timedelta
from typing import Optional

from librarian.core.config import (
    MASTERY_THRESHOLD,
    DIMENSIONS,
    LEGACY_DIMENSIONS,
    REASONING_MOVES,
    MIN_REASONING_MOVES_PER_CONCEPT,
    GAP_THRESHOLDS,
    INITIAL_EASE_FACTOR,
    MIN_EASE_FACTOR,
    DEFAULT_REVIEW_INTERVAL,
    get_dimension_template,
    get_reasoning_move_template,
    get_blocking_dimensions,
    get_blocking_moves,
    get_retention_defaults,
)


class Librarian:
    """
    The Librarian of the Library of Alexandria.

    Responsibilities:
    - STACKS: Traverse the prerequisite graph, retrieve nodes and fragments
    - RECORDS: Query student profile, track mastery, log history
    - Order materials in teachable sequence
    - Find learning paths between concepts
    """

    def __init__(self, library_path: str = None, records_path: str = None):
        # Stacks (knowledge graph)
        if library_path is None:
            library_path = Path(__file__).parent / "library.json"
        self.library_path = Path(library_path)
        self._load_library()
        self._build_indices()

        # Records (student data)
        if records_path is None:
            records_path = Path(__file__).parent.parent / "records" / "student.json"
        self.records_path = Path(records_path)
        self._load_records()

    def _load_library(self):
        """Load the library JSON file."""
        with open(self.library_path, encoding='utf-8') as f:
            self.library = json.load(f)
        self.nodes = {n['id']: n for n in self.library['graph']['nodes']}
        self.edges = self.library['graph']['edges']

    def _build_indices(self):
        """Build lookup indices for fast traversal."""
        # Prerequisites: node_id -> list of nodes that must come before
        self.prerequisites = {nid: [] for nid in self.nodes}
        # Dependents: node_id -> list of nodes that depend on this
        self.dependents = {nid: [] for nid in self.nodes}

        for edge in self.edges:
            from_id, to_id = edge['from'], edge['to']
            if to_id in self.prerequisites and from_id in self.nodes:
                self.prerequisites[to_id].append(from_id)
            if from_id in self.dependents and to_id in self.nodes:
                self.dependents[from_id].append(to_id)

        # Layer index: layer -> list of node_ids
        self.layers = {}
        for nid, node in self.nodes.items():
            layer = node['layer']
            if layer not in self.layers:
                self.layers[layer] = []
            self.layers[layer].append(nid)

    def _load_records(self):
        """Load the student records file."""
        if self.records_path.exists():
            with open(self.records_path, encoding='utf-8') as f:
                self.records = json.load(f)
        else:
            # Initialize empty records if file doesn't exist
            self.records = {
                "schema_version": "1.0",
                "last_updated": None,
                "profile": {"name": "", "cognition_patterns": [], "teaching_notes": []},
                "mastery": {},
                "gaps": {"active": [], "resolved": []},
                "history": {"sessions": []},
                "patterns": {"detected": []}
            }

    def _save_records(self):
        """Save the student records file."""
        self.records["last_updated"] = datetime.now().isoformat()
        with open(self.records_path, 'w', encoding='utf-8') as f:
            json.dump(self.records, f, indent=2)

    def reload(self):
        """Reload library and records from disk. Call after Builder writes to ensure fresh data."""
        self._load_library()
        self._build_indices()
        self._load_records()

    # ==================== NODE OPERATIONS ====================

    def get_node(self, node_id: str) -> Optional[dict]:
        """Get a node by ID."""
        return self.nodes.get(node_id)

    def get_all_nodes(self) -> list[dict]:
        """Get all nodes."""
        return list(self.nodes.values())

    def get_nodes_by_layer(self, layer: int) -> list[dict]:
        """Get all nodes in a specific layer."""
        node_ids = self.layers.get(layer, [])
        return [self.nodes[nid] for nid in node_ids]

    def search_nodes(self, query: str) -> list[dict]:
        """Search nodes by title (case-insensitive substring match)."""
        query_lower = query.lower()
        results = []
        for node in self.nodes.values():
            if query_lower in node['title'].lower() or query_lower in node['id'].lower():
                results.append(node)
        return results

    # ==================== SUB-TOPIC OPERATIONS ====================

    def get_sub_topics(self, concept_id: str) -> list[dict]:
        """Get all sub-topics for a concept, ordered by 'order' field."""
        node = self.get_node(concept_id)
        if not node:
            return []
        sub_topics = node.get('sub_topics', [])
        return sorted(sub_topics, key=lambda x: x.get('order', 0))

    def get_sub_topic(self, concept_id: str, sub_topic_id: str) -> Optional[dict]:
        """Get a specific sub-topic by ID."""
        for st in self.get_sub_topics(concept_id):
            if st['id'] == sub_topic_id:
                return st
        return None

    def get_sub_topic_fragments(self, concept_id: str, sub_topic_id: str) -> list[dict]:
        """Get fragments for a specific sub-topic."""
        st = self.get_sub_topic(concept_id, sub_topic_id)
        if not st:
            return []

        node = self.get_node(concept_id)
        if not node:
            return []

        # Get fragment IDs from sub-topic
        frag_ids = set(st.get('fragment_refs', []))

        # Return matching fragments from pool
        return [f for f in node.get('pool', []) if f['id'] in frag_ids]

    def get_available_sub_topics(self, concept_id: str) -> list[str]:
        """
        Get sub-topics that are available (prerequisites completed).
        Returns list of sub-topic IDs.
        """
        sub_topics = self.get_sub_topics(concept_id)
        if not sub_topics:
            return []

        # Get completed sub-topics from mastery
        mastery = self.get_mastery(concept_id) or {}
        completed = mastery.get('sub_topics', {})
        completed_ids = {st_id for st_id, data in completed.items()
                        if data.get('completed', False)}

        available = []
        for st in sub_topics:
            st_id = st['id']
            # Skip if already completed
            if st_id in completed_ids:
                continue
            # Check if all prerequisites are completed
            prereqs = st.get('prerequisites', [])
            if all(p in completed_ids for p in prereqs):
                available.append(st_id)

        return available

    def get_next_sub_topic(self, concept_id: str) -> Optional[str]:
        """Get the next available sub-topic to work on."""
        available = self.get_available_sub_topics(concept_id)
        return available[0] if available else None

    def get_concept_progress(self, concept_id: str) -> float:
        """
        Get completion progress for a concept (0.0 to 1.0).
        Progress = completed sub-topics / total sub-topics.
        """
        sub_topics = self.get_sub_topics(concept_id)
        if not sub_topics:
            return 0.0

        mastery = self.get_mastery(concept_id) or {}
        completed = mastery.get('sub_topics', {})
        # Check both old format (completed: True) and new format (state: 'COMPLETE')
        completed_count = sum(1 for data in completed.values()
                            if data.get('completed', False) or data.get('state') == 'COMPLETE')

        return completed_count / len(sub_topics)

    def is_concept_complete(self, concept_id: str) -> bool:
        """Check if all sub-topics for a concept are completed."""
        return self.get_concept_progress(concept_id) >= 1.0

    def mark_subtopic_scored(self, concept_id: str, sub_topic_id: str,
                             dimension_scores: dict) -> dict:
        """
        Mark a sub-topic as scored and store its scores.

        Accepts both reasoning move scores and legacy dimension scores.
        Auto-detects based on key names.

        Args:
            concept_id: The concept ID
            sub_topic_id: The sub-topic ID that was scored
            dimension_scores: Dict of {move_or_dim: score} for this sub-topic

        Returns:
            Updated mastery data for the concept
        """
        mastery = self.records.get('mastery', {})

        # Initialize concept mastery if needed
        if concept_id not in mastery:
            mastery[concept_id] = {
                'state': 'LEARNING',
                'sub_topics': {},
                'dimension_scores': {},
                'reasoning_scores': {},
                'progress': 0.0
            }

        if 'sub_topics' not in mastery[concept_id]:
            mastery[concept_id]['sub_topics'] = {}

        if 'dimension_scores' not in mastery[concept_id]:
            mastery[concept_id]['dimension_scores'] = {}

        # Separate reasoning moves from legacy dimensions
        reasoning = {}
        legacy = {}
        for key, score in dimension_scores.items():
            if key in REASONING_MOVES:
                reasoning[key] = score
            else:
                legacy[key] = score

        # Build sub-topic record
        st_record = {
            'state': 'COMPLETE',
            'completed_at': datetime.now().isoformat(),
        }
        if reasoning:
            st_record['reasoning_scores'] = reasoning
        if legacy:
            st_record['dimension_scores'] = legacy

        mastery[concept_id]['sub_topics'][sub_topic_id] = st_record

        # Aggregate scores to concept level
        self._aggregate_concept_scores(concept_id, mastery)

        # Update progress
        mastery[concept_id]['progress'] = self.get_concept_progress(concept_id)

        # Update concept state to LEARNING if it was AVAILABLE
        if mastery[concept_id].get('state') == 'AVAILABLE':
            mastery[concept_id]['state'] = 'LEARNING'

        self.records['mastery'] = mastery
        self._save_records()

        return mastery[concept_id]

    def _aggregate_concept_scores(self, concept_id: str, mastery: dict = None):
        """
        Aggregate scores from all sub-topics to concept level.
        Handles both reasoning move scores and legacy dimension scores.
        Uses the latest score for each key across all completed sub-topics.
        """
        if mastery is None:
            mastery = self.records.get('mastery', {})

        concept_mastery = mastery.get(concept_id, {})
        sub_topics = concept_mastery.get('sub_topics', {})

        agg_reasoning = {}
        agg_legacy = {}

        # Sort sub-topics by completion time so latest scores win deterministically
        sorted_sts = sorted(sub_topics.items(),
                            key=lambda x: x[1].get('completed_at', '') or '')

        for st_id, st_data in sorted_sts:
            # Aggregate reasoning scores
            for key, score in st_data.get('reasoning_scores', {}).items():
                agg_reasoning[key] = score
            # Aggregate legacy dimension scores
            for key, score in st_data.get('dimension_scores', {}).items():
                agg_legacy[key] = score

        if agg_reasoning:
            concept_mastery['reasoning_scores'] = agg_reasoning
        if agg_legacy:
            concept_mastery['dimension_scores'] = agg_legacy

    # Backward compat alias
    def _aggregate_concept_dimensions(self, concept_id: str, mastery: dict = None):
        """Legacy alias for _aggregate_concept_scores."""
        self._aggregate_concept_scores(concept_id, mastery)

    def check_concept_operational(self, concept_id: str) -> dict:
        """
        Check if a concept is ready for OPERATIONAL state.

        Requirements:
        1. ALL sub-topics must be complete (state = 'COMPLETE')
        2. No active gaps
        3. All tested reasoning moves >= MASTERY_THRESHOLD (0.95)
        4. At least MIN_REASONING_MOVES_PER_CONCEPT (3) distinct moves tested

        Returns:
            Dict with 'ready' boolean and reason/details
        """
        # Must have all sub-topics complete
        if not self.is_concept_complete(concept_id):
            all_subs = self.get_sub_topics(concept_id)
            mastery = self.get_mastery(concept_id) or {}
            st_mastery = mastery.get('sub_topics', {})

            completed = [s['id'] for s in all_subs if st_mastery.get(s['id'], {}).get('state') == 'COMPLETE']
            remaining = [s['id'] for s in all_subs if s['id'] not in completed]

            return {
                'ready': False,
                'reason': 'sub_topics_incomplete',
                'completed': completed,
                'remaining': remaining,
                'progress': len(completed) / len(all_subs) if all_subs else 0
            }

        # Check for active gaps
        active_gaps = self.get_active_gaps(concept_id)
        if active_gaps:
            return {
                'ready': False,
                'reason': 'active_gaps',
                'gap_count': len(active_gaps),
                'gaps': [g.get('id') for g in active_gaps]
            }

        # Check scores against MASTERY_THRESHOLD (0.95)
        mastery = self.get_mastery(concept_id) or {}
        reasoning = mastery.get('reasoning_scores', {})
        dims = mastery.get('dimension_scores', {})
        scores = reasoning if reasoning else dims

        tested = {k: v for k, v in scores.items() if v is not None}
        if len(tested) < MIN_REASONING_MOVES_PER_CONCEPT:
            return {
                'ready': False,
                'reason': 'insufficient_moves_tested',
                'tested': len(tested),
                'required': MIN_REASONING_MOVES_PER_CONCEPT
            }

        blocking = [k for k, s in tested.items() if s < MASTERY_THRESHOLD]
        if blocking:
            return {
                'ready': False,
                'reason': 'moves_below_mastery',
                'blocking': blocking,
                'scores': scores,
                'threshold': MASTERY_THRESHOLD
            }

        return {'ready': True, 'scores': scores, 'threshold': MASTERY_THRESHOLD}

    def is_exam_ready(self, concept_id: str) -> dict:
        """
        Check if a concept is ready for the Mastery Exam.

        Prerequisites for exam:
        1. Concept must exist in knowledge graph
        2. All sub-topics must be COMPLETE
        3. No active gaps (all resolved at >= GAP_RESOLUTION_THRESHOLD)
        4. Current state must be TESTING

        Returns:
            Dict with 'ready' boolean, 'reason', and details
        """
        if concept_id not in self.nodes:
            return {'ready': False, 'reason': 'concept_not_found', 'concept_id': concept_id}

        mastery = self.get_mastery(concept_id)
        current_state = mastery.get('state', 'AVAILABLE') if mastery else 'AVAILABLE'

        # Must be in TESTING state
        if current_state != 'TESTING':
            return {
                'ready': False,
                'reason': 'wrong_state',
                'current_state': current_state,
                'required_state': 'TESTING',
                'concept_id': concept_id
            }

        # All sub-topics must be complete
        if not self.is_concept_complete(concept_id):
            all_subs = self.get_sub_topics(concept_id)
            st_mastery = mastery.get('sub_topics', {}) if mastery else {}
            completed = [s['id'] for s in all_subs if st_mastery.get(s['id'], {}).get('state') == 'COMPLETE']
            remaining = [s['id'] for s in all_subs if s['id'] not in completed]
            return {
                'ready': False,
                'reason': 'sub_topics_incomplete',
                'completed': completed,
                'remaining': remaining,
                'concept_id': concept_id
            }

        # No active gaps
        active_gaps = self.get_active_gaps(concept_id)
        if active_gaps:
            return {
                'ready': False,
                'reason': 'active_gaps',
                'gap_count': len(active_gaps),
                'gaps': [{'id': g.get('id'), 'move': g.get('reasoning_move') or g.get('dimension'), 'score': g.get('score')} for g in active_gaps],
                'concept_id': concept_id
            }

        # All conditions met
        reasoning = mastery.get('reasoning_scores', {}) if mastery else {}
        tested = {k: v for k, v in reasoning.items() if v is not None}
        return {
            'ready': True,
            'concept_id': concept_id,
            'current_state': current_state,
            'reasoning_moves_tested': len(tested),
            'scores': reasoning
        }

    def has_sub_topics(self, concept_id: str) -> bool:
        """Check if a concept has sub-topics defined."""
        node = self.get_node(concept_id)
        return bool(node and node.get('sub_topics'))

    # ==================== GRAPH TRAVERSAL ====================

    def get_direct_prerequisites(self, node_id: str) -> list[str]:
        """Get immediate prerequisites of a node."""
        return self.prerequisites.get(node_id, [])

    def get_direct_dependents(self, node_id: str) -> list[str]:
        """Get nodes that directly depend on this node."""
        return self.dependents.get(node_id, [])

    def get_all_prerequisites(self, node_id: str) -> list[str]:
        """
        Get ALL prerequisites (transitive closure).
        Returns nodes in topological order (foundations first).
        """
        if node_id not in self.nodes:
            return []

        visited = set()
        result = []

        def dfs(nid):
            if nid in visited:
                return
            visited.add(nid)
            for prereq in self.prerequisites.get(nid, []):
                dfs(prereq)
            result.append(nid)

        # Get prerequisites of the target (not including target itself)
        for prereq in self.prerequisites.get(node_id, []):
            dfs(prereq)

        return result

    def get_all_dependents(self, node_id: str) -> list[str]:
        """Get ALL nodes that depend on this node (transitive)."""
        if node_id not in self.nodes:
            return []

        visited = set()
        result = []

        def dfs(nid):
            if nid in visited:
                return
            visited.add(nid)
            result.append(nid)
            for dep in self.dependents.get(nid, []):
                dfs(dep)

        for dep in self.dependents.get(node_id, []):
            dfs(dep)

        return result

    def get_learning_path(self, from_id: str, to_id: str) -> Optional[list[str]]:
        """
        Find the shortest learning path from one concept to another.
        Returns None if no path exists (from must be prerequisite of to).
        """
        if from_id not in self.nodes or to_id not in self.nodes:
            return None

        if from_id == to_id:
            return [from_id]

        # BFS from target backwards through prerequisites
        queue = deque([(to_id, [to_id])])
        visited = {to_id}

        while queue:
            current, path = queue.popleft()

            for prereq in self.prerequisites.get(current, []):
                if prereq == from_id:
                    return [from_id] + path

                if prereq not in visited:
                    visited.add(prereq)
                    queue.append((prereq, [prereq] + path))

        return None  # No path exists

    def topological_sort(self, node_ids: list[str]) -> list[str]:
        """
        Sort nodes in topological order (prerequisites first).
        Only considers edges within the given node set.
        """
        node_set = set(node_ids)
        in_degree = {nid: 0 for nid in node_ids}

        # Count in-degrees (only from nodes in our set)
        for nid in node_ids:
            for prereq in self.prerequisites.get(nid, []):
                if prereq in node_set:
                    in_degree[nid] += 1

        # Kahn's algorithm
        queue = deque([nid for nid in node_ids if in_degree[nid] == 0])
        result = []

        while queue:
            current = queue.popleft()
            result.append(current)

            for dep in self.dependents.get(current, []):
                if dep in node_set:
                    in_degree[dep] -= 1
                    if in_degree[dep] == 0:
                        queue.append(dep)

        return result

    # ==================== FRAGMENT OPERATIONS ====================

    def get_fragments(self, node_id: str, fragment_type: Optional[str] = None) -> list[dict]:
        """
        Get fragments from a node, optionally filtered by type.
        Types: intuition, definition, derivation, equation, figure, example, exercise, code
        """
        node = self.nodes.get(node_id)
        if not node:
            return []

        fragments = node.get('pool', [])

        if fragment_type:
            fragments = [f for f in fragments if f.get('type') == fragment_type]

        return fragments

    def search_fragments(self, query: str) -> list[dict]:
        """
        Search all fragments by content (case-insensitive).
        Returns fragments with their parent node_id attached.
        """
        query_lower = query.lower()
        results = []

        for node_id, node in self.nodes.items():
            for frag in node.get('pool', []):
                if query_lower in frag.get('content', '').lower():
                    result = frag.copy()
                    result['node_id'] = node_id
                    result['node_title'] = node['title']
                    results.append(result)

        return results

    # ==================== MAIN GATHERING OPERATION ====================

    def gather_materials(
        self,
        target: str,
        known: list[str] = None,
        include_target: bool = True,
        fragment_types: list[str] = None
    ) -> dict:
        """
        THE MAIN LIBRARIAN FUNCTION.

        Gather all materials needed to teach a target concept,
        given what the student already knows.

        Args:
            target: The concept to teach
            known: Concepts the student already knows (skip these and their prereqs)
            include_target: Whether to include the target node itself
            fragment_types: Filter fragments to these types only

        Returns:
            {
                'target': target node,
                'known': list of known nodes,
                'gap': concepts between known and target,
                'materials': ordered list of nodes with fragments,
                'path': learning path,
                'stats': summary statistics
            }
        """
        known = known or []

        if target not in self.nodes:
            return {'error': f"Unknown concept: {target}"}

        # Get all prerequisites of target
        all_prereqs = self.get_all_prerequisites(target)

        # Calculate the "gap" - what's needed but not known
        known_set = set(known)

        # Also exclude prerequisites of known concepts (they're implicitly known)
        implicitly_known = set()
        for k in known:
            implicitly_known.update(self.get_all_prerequisites(k))
        implicitly_known.update(known_set)

        gap = [nid for nid in all_prereqs if nid not in implicitly_known]

        if include_target:
            gap.append(target)

        # Sort in topological order
        gap_sorted = self.topological_sort(gap)

        # Gather materials for each node
        materials = []
        total_fragments = 0

        for node_id in gap_sorted:
            node = self.nodes[node_id]
            fragments = node.get('pool', [])

            if fragment_types:
                fragments = [f for f in fragments if f.get('type') in fragment_types]

            materials.append({
                'id': node_id,
                'title': node['title'],
                'layer': node['layer'],
                'fragments': fragments,
                'fragment_count': len(fragments),
                'direct_prerequisites': [
                    p for p in self.prerequisites.get(node_id, [])
                    if p in set(gap_sorted)
                ]
            })
            total_fragments += len(fragments)

        return {
            'target': self.nodes[target],
            'known': [self.nodes[k] for k in known if k in self.nodes],
            'gap': gap_sorted,
            'gap_count': len(gap_sorted),
            'materials': materials,
            'stats': {
                'total_nodes': len(gap_sorted),
                'total_fragments': total_fragments,
                'layers_spanned': len(set(self.nodes[nid]['layer'] for nid in gap_sorted)) if gap_sorted else 0
            }
        }

    # ==================== VALIDATION OPERATIONS ====================

    def validate_completeness(self) -> dict:
        """
        Check graph for structural issues.

        Returns:
            dict with:
            - orphan_nodes: Nodes with no incoming edges (except layer 0)
            - dead_ends: Nodes with no outgoing edges (except max layer)
            - missing_intuitions: Nodes without intuition fragments
        """
        issues = {
            'orphan_nodes': [],
            'dead_ends': [],
            'missing_intuitions': []
        }

        # Find max layer (integration layer - allowed to be dead ends)
        if not self.layers:
            return issues
        max_layer = max(self.layers.keys())

        for node_id, node in self.nodes.items():
            layer = node['layer']

            # Check for orphan nodes (no incoming edges, not layer 0)
            if layer > 0 and len(self.prerequisites.get(node_id, [])) == 0:
                issues['orphan_nodes'].append(node_id)

            # Check for dead ends (no outgoing edges, not max layer)
            if layer < max_layer and len(self.dependents.get(node_id, [])) == 0:
                issues['dead_ends'].append(node_id)

            # Check for missing intuitions
            fragments = node.get('pool', [])
            has_intuition = any(f.get('type') == 'intuition' for f in fragments)
            if not has_intuition:
                issues['missing_intuitions'].append(node_id)

        return issues

    def check_fragment_order(self) -> list[str]:
        """
        Return nodes where equation appears before intuition.
        Intuition should come first for pedagogical reasons.
        """
        bad_ordering = []

        for node_id, node in self.nodes.items():
            fragments = node.get('pool', [])
            types_order = [f.get('type') for f in fragments]

            # Check if intuition comes before equation
            if 'intuition' in types_order and 'equation' in types_order:
                intuition_pos = types_order.index('intuition')
                equation_pos = types_order.index('equation')
                if intuition_pos > equation_pos:
                    bad_ordering.append(node_id)

        return bad_ordering

    # ==================== DIFFICULTY ESTIMATION ====================

    def estimate_difficulty(self, from_known: list[str], to_target: str) -> dict:
        """
        Estimate difficulty of learning path from known concepts to target.

        Args:
            from_known: List of concept IDs the student already knows
            to_target: The target concept to learn

        Returns:
            dict with:
            - concept_count: Number of concepts to learn
            - fragment_count: Total fragments in the learning path
            - layers_spanned: Number of layers crossed
            - math_intensity: Ratio of equations to total fragments (0-1)
            - difficulty_score: Weighted composite score
        """
        gap = self.gather_materials(target=to_target, known=from_known)

        if 'error' in gap:
            return {'error': gap['error']}

        # Count equations across all materials
        equation_count = 0
        derivation_count = 0
        for mat in gap.get('materials', []):
            for frag in mat.get('fragments', []):
                if frag.get('type') == 'equation':
                    equation_count += 1
                elif frag.get('type') == 'derivation':
                    derivation_count += 1

        total_frags = gap['stats']['total_fragments']
        math_intensity = (equation_count + derivation_count) / max(total_frags, 1)

        # Compute weighted difficulty score
        # Weights: concepts=0.5, fragments=0.1, layers=2.0, math_intensity=10
        difficulty_score = (
            gap['gap_count'] * 0.5 +
            total_frags * 0.1 +
            gap['stats']['layers_spanned'] * 2.0 +
            math_intensity * 10
        )

        return {
            'concept_count': gap['gap_count'],
            'fragment_count': total_frags,
            'layers_spanned': gap['stats']['layers_spanned'],
            'equation_count': equation_count,
            'derivation_count': derivation_count,
            'math_intensity': round(math_intensity, 3),
            'difficulty_score': round(difficulty_score, 1)
        }

    # ==================== ANALYSIS OPERATIONS ====================

    def analyze_concept(self, node_id: str) -> dict:
        """Get a full analysis of a concept."""
        if node_id not in self.nodes:
            return {'error': f"Unknown concept: {node_id}"}

        node = self.nodes[node_id]
        prereqs = self.get_all_prerequisites(node_id)
        deps = self.get_all_dependents(node_id)

        # Count fragment types
        fragment_types = {}
        for frag in node.get('pool', []):
            ftype = frag.get('type', 'unknown')
            fragment_types[ftype] = fragment_types.get(ftype, 0) + 1

        return {
            'node': node,
            'layer': node['layer'],
            'direct_prerequisites': self.get_direct_prerequisites(node_id),
            'all_prerequisites': prereqs,
            'prerequisite_count': len(prereqs),
            'direct_dependents': self.get_direct_dependents(node_id),
            'all_dependents': deps,
            'dependent_count': len(deps),
            'fragments': node.get('pool', []),
            'fragment_count': len(node.get('pool', [])),
            'fragment_types': fragment_types,
            'depth_to_learn': len(prereqs) + 1,  # How many concepts to learn from scratch
            'impact': len(deps)  # How many concepts this unlocks
        }

    def get_library_stats(self) -> dict:
        """Get overall library statistics."""
        total_fragments = sum(len(n.get('pool', [])) for n in self.nodes.values())

        fragment_types = {}
        for node in self.nodes.values():
            for frag in node.get('pool', []):
                ftype = frag.get('type', 'unknown')
                fragment_types[ftype] = fragment_types.get(ftype, 0) + 1

        return {
            'total_nodes': len(self.nodes),
            'total_edges': len(self.edges),
            'total_fragments': total_fragments,
            'layers': {l: len(nids) for l, nids in sorted(self.layers.items())},
            'fragment_types': fragment_types,
            'avg_fragments_per_node': total_fragments / len(self.nodes) if self.nodes else 0
        }


# ==================== RECORDS: PROFILE OPERATIONS ====================

    def get_student_data(self) -> dict:
        """Get the full student records (profile, mastery, retention, gaps, history).
        Reloads from disk to ensure fresh data."""
        self._load_records()
        return self.records

    def get_student_name(self) -> str:
        """Get the student's name."""
        return self.records.get("profile", {}).get("name", "Unknown")

    def get_student_profile(self) -> dict:
        """Get the full student profile (name, cognition, preferences)."""
        return self.records.get("profile", {})

    def get_cognition_patterns(self) -> list:
        """Get all cognitive patterns for the student."""
        profile = self.records.get("profile", {})
        # Support both flat format (profile.cognition_patterns) and nested (profile.cognition.patterns)
        return profile.get("cognition_patterns", profile.get("cognition", {}).get("patterns", []))

    def get_primary_patterns(self) -> list[str]:
        """Get the student's primary cognitive pattern IDs."""
        profile = self.records.get("profile", {})
        return profile.get("primary_patterns", profile.get("cognition", {}).get("primary_patterns", []))

    def get_teaching_notes(self) -> list[str]:
        """Get quick teaching notes for the student."""
        profile = self.records.get("profile", {})
        return profile.get("teaching_notes", profile.get("cognition", {}).get("teaching_notes", []))

    def set_student_name(self, name: str) -> bool:
        """Set the student's name."""
        if "profile" not in self.records:
            self.records["profile"] = {}
        self.records["profile"]["name"] = name
        self._save_records()
        return True

    def add_cognition_pattern(self, pattern: str) -> bool:
        """Add a cognition pattern to the student profile."""
        if "profile" not in self.records:
            self.records["profile"] = {}
        if "cognition_patterns" not in self.records["profile"]:
            self.records["profile"]["cognition_patterns"] = []
        if pattern not in self.records["profile"]["cognition_patterns"]:
            self.records["profile"]["cognition_patterns"].append(pattern)
            self._save_records()
        return True

    def add_teaching_note(self, note: str) -> bool:
        """Add a teaching note to the student profile."""
        if "profile" not in self.records:
            self.records["profile"] = {}
        if "teaching_notes" not in self.records["profile"]:
            self.records["profile"]["teaching_notes"] = []
        if note not in self.records["profile"]["teaching_notes"]:
            self.records["profile"]["teaching_notes"].append(note)
            self._save_records()
        return True

    def get_cognition_pattern(self, pattern_id: str) -> Optional[dict]:
        """Get a specific cognitive pattern by ID."""
        patterns = self.get_cognition_patterns()
        for p in patterns:
            if p.get("id") == pattern_id:
                return p
        return None

    # ==================== RECORDS: MASTERY OPERATIONS ====================

    def get_mastery(self, concept_id: str) -> Optional[dict]:
        """Get mastery state for a specific concept."""
        return self.records.get("mastery", {}).get(concept_id)

    def get_all_mastery(self) -> dict:
        """Get mastery state for all concepts (excludes schema/comment keys)."""
        mastery = self.records.get("mastery", {})
        return {k: v for k, v in mastery.items() if not k.startswith("_")}

    def get_gaps(self, concept_id: str = None, include_resolved: bool = False) -> list:
        """
        Get gaps, optionally filtered by concept.

        Args:
            concept_id: If provided, only return gaps for this concept
            include_resolved: If True, include resolved gaps as well

        Returns:
            List of gap dictionaries
        """
        gaps_data = self.records.get("gaps", {})
        gaps = list(gaps_data.get("active", []))

        if include_resolved:
            gaps.extend(gaps_data.get("resolved", []))

        if concept_id:
            return [g for g in gaps if g.get("concept") == concept_id]
        return gaps

    def get_mastered_concepts(self) -> list[str]:
        """Get list of concept IDs that are operational."""
        mastery = self.get_all_mastery()
        return [cid for cid, state in mastery.items()
                if str(state.get("state", "")).upper() == "OPERATIONAL"]

    def get_available_concepts(self) -> list[str]:
        """
        Get concepts that are available to learn.
        A concept is available if all its prerequisites are mastered.
        """
        mastered = set(self.get_mastered_concepts())
        available = []

        for node_id in self.nodes:
            # Skip already mastered
            if node_id in mastered:
                continue

            # Check if all prerequisites are mastered
            prereqs = self.get_direct_prerequisites(node_id)
            if all(p in mastered for p in prereqs):
                available.append(node_id)

        return available

    def get_concepts_by_state(self, state: str) -> list[str]:
        """Get all concepts in a given mastery state."""
        mastery = self.get_all_mastery()
        return [cid for cid, data in mastery.items()
                if data.get("state") == state]

    def update_mastery(self, concept_id: str, state_data: dict) -> bool:
        """
        Update mastery state for a concept.

        Args:
            concept_id: The concept to update
            state_data: Dict with any of: state, probability, dimension_scores, etc.

        Returns:
            True if successful, False if concept doesn't exist
        """
        if concept_id not in self.nodes:
            return False

        if "mastery" not in self.records:
            self.records["mastery"] = {}

        if concept_id not in self.records["mastery"]:
            # Default to LOCKED if concept has prerequisites, AVAILABLE if not
            prereqs = self.prerequisites.get(concept_id, [])
            default_state = "LOCKED" if prereqs else "AVAILABLE"
            self.records["mastery"][concept_id] = {
                "state": default_state,
                "probability": 0.0,
                "last_seen": None,
                "attempts": 0,
                "dimension_scores": {}
            }

        # Enforce prerequisite check: block LEARNING if prerequisites not OPERATIONAL
        new_state = str(state_data.get("state", "")).upper()
        if new_state == "LEARNING":
            prereqs = self.prerequisites.get(concept_id, [])
            if prereqs:
                mastered = set(self.get_mastered_concepts())
                unmet = [p for p in prereqs if p not in mastered]
                if unmet:
                    return False  # Cannot enter LEARNING without prerequisites

        # Update fields
        self.records["mastery"][concept_id].update(state_data)
        self.records["mastery"][concept_id]["last_seen"] = datetime.now().isoformat()

        self._save_records()
        return True

    # ==================== RECORDS: HISTORY OPERATIONS ====================

    def get_session_history(self) -> list[dict]:
        """Get all session history."""
        return self.records.get("history", {}).get("sessions", [])

    def get_recent_sessions(self, count: int = 5) -> list[dict]:
        """Get the N most recent sessions."""
        sessions = self.get_session_history()
        return sessions[-count:] if sessions else []

    def get_session_by_lesson(self, lesson_id: str) -> Optional[dict]:
        """
        Find a session by lesson_id.
        Returns the most recent session for that lesson, or None if not found.
        """
        sessions = self.get_session_history()
        # Search in reverse (most recent first)
        for session in reversed(sessions):
            # Check various possible field names for lesson ID
            if session.get("lesson_id") == lesson_id:
                return session
            if lesson_id in session.get("concepts", []):
                return session
        return None

    def get_responses_for_concept(self, concept_id: str, limit: int = 10) -> list[dict]:
        """
        Get recent gate responses for a specific concept.
        Searches through all sessions and returns matching responses.

        Args:
            concept_id: The concept to find responses for
            limit: Maximum number of responses to return

        Returns:
            List of gate responses, most recent first
        """
        sessions = self.get_session_history()
        responses = []

        # Search sessions in reverse (most recent first)
        for session in reversed(sessions):
            # Match by session's lesson_id (the concept)
            session_lesson = session.get("lesson_id", "")
            if session_lesson != concept_id:
                continue

            gates = session.get("gate_responses", [])
            for gate in gates:
                responses.append({
                    "session_id": session.get("session_id"),
                    "session_date": session.get("date"),
                    **gate
                })
                if len(responses) >= limit:
                    return responses

        return responses

    def add_session(self, session_data: dict) -> str:
        """
        Add a new session to history.

        Args:
            session_data: Dict with concepts_covered, phase, outcome, notes, etc.

        Returns:
            The session_id of the created session
        """
        if "history" not in self.records:
            self.records["history"] = {"sessions": []}

        sessions = self.records["history"]["sessions"]
        session_id = f"session_{len(sessions) + 1:04d}"

        session = {
            "session_id": session_id,
            "date": datetime.now().isoformat(),
            **session_data
        }

        sessions.append(session)
        self._save_records()
        return session_id

    def upsert_session(self, session_data: dict) -> str:
        """
        Update existing session or insert new one.

        Frontend owns the session_id. If a session with that ID exists,
        update it. Otherwise, insert as new.

        Args:
            session_data: Dict that MUST include 'session_id'

        Returns:
            The session_id
        """
        if "history" not in self.records:
            self.records["history"] = {"sessions": []}

        session_id = session_data.get("session_id")
        if not session_id:
            raise ValueError("session_data must include 'session_id'")

        sessions = self.records["history"]["sessions"]

        # Look for existing session
        for i, existing in enumerate(sessions):
            if existing.get("session_id") == session_id:
                # Update existing session (merge data)
                sessions[i] = {**existing, **session_data}
                self._save_records()
                return session_id

        # Not found - insert new
        sessions.append(session_data)
        self._save_records()
        return session_id

    def purge_session_gates(self, session_id: str, keep_prefix: str = None, remove_prefix: str = None) -> dict:
        """
        Remove gate responses from a session by prefix filter.

        Args:
            session_id: The session to modify
            keep_prefix: If set, only KEEP gates whose gate_id starts with this prefix
            remove_prefix: If set, REMOVE gates whose gate_id starts with this prefix

        Returns:
            Dict with removed count and kept count
        """
        sessions = self.records.get("history", {}).get("sessions", [])

        for session in sessions:
            if session.get("session_id") == session_id:
                gates = session.get("gate_responses", [])
                original_count = len(gates)

                if keep_prefix:
                    session["gate_responses"] = [
                        g for g in gates if g.get("gate_id", "").startswith(keep_prefix)
                    ]
                elif remove_prefix:
                    session["gate_responses"] = [
                        g for g in gates if not g.get("gate_id", "").startswith(remove_prefix)
                    ]

                kept = len(session["gate_responses"])
                self._save_records()
                return {"removed": original_count - kept, "kept": kept}

        return {"error": f"Session not found: {session_id}"}

    def complete_session(self, session_id: str) -> dict:
        """
        Mark a session as completed by setting completed_at.

        Uses the timestamp of the last gate response as the completion time,
        since that represents when the student actually finished the work.
        Falls back to current time if no gate responses exist.

        Returns:
            Dict with session_id, completed_at, and source of timestamp
        """
        sessions = self.records.get("history", {}).get("sessions", [])

        for session in sessions:
            if session.get("session_id") == session_id:
                if session.get("completed_at"):
                    return {"already_complete": True, "completed_at": session["completed_at"]}

                # Derive completion time from last gate response
                gate_responses = session.get("gate_responses", [])
                if gate_responses:
                    last_gate = gate_responses[-1]
                    completed_at = last_gate.get("submitted_at", datetime.now().isoformat())
                    source = "last_gate_response"
                else:
                    completed_at = datetime.now().isoformat()
                    source = "current_time"

                session["completed_at"] = completed_at
                self._save_records()
                return {"completed_at": completed_at, "source": source}

        return {"error": f"Session not found: {session_id}"}

    def delete_session(self, session_id: str) -> bool:
        """Remove an entire session from history."""
        sessions = self.records.get("history", {}).get("sessions", [])

        for i, session in enumerate(sessions):
            if session.get("session_id") == session_id:
                sessions.pop(i)
                self._save_records()
                return True

        return False

    def migrate_to_reasoning_moves(self) -> dict:
        """
        Migrate student records from dimension-based to reasoning-move-based schema.

        Strategy:
        1. For concepts with dimension_scores: move to legacy_dimension_scores
        2. Add empty reasoning_scores dict
        3. Keep state OPERATIONAL for concepts that were already OPERATIONAL
        4. Old gaps keep 'dimension' field, new gaps will use 'reasoning_move'
        5. Bump schema version to 3.0

        Returns:
            Migration summary
        """
        if self.records.get("schema_version") == "3.0":
            return {"already_migrated": True, "schema_version": "3.0"}

        changes = []
        mastery = self.records.get("mastery", {})

        for concept_id, data in mastery.items():
            if not isinstance(data, dict):
                continue

            # Move dimension_scores to legacy_dimension_scores
            dim_scores = data.get("dimension_scores", {})
            if dim_scores and "legacy_dimension_scores" not in data:
                data["legacy_dimension_scores"] = dict(dim_scores)
                changes.append(f"{concept_id}: dimension_scores → legacy_dimension_scores")

            # Add empty reasoning_scores if not present
            if "reasoning_scores" not in data:
                data["reasoning_scores"] = {}
                changes.append(f"{concept_id}: added empty reasoning_scores")

            # Migrate sub-topics too
            for st_id, st_data in data.get("sub_topics", {}).items():
                if not isinstance(st_data, dict):
                    continue
                st_dims = st_data.get("dimension_scores", {})
                if st_dims and "legacy_dimension_scores" not in st_data:
                    st_data["legacy_dimension_scores"] = dict(st_dims)

        # Bump schema version
        self.records["schema_version"] = "3.0"
        self._save_records()

        return {
            "migrated": True,
            "schema_version": "3.0",
            "changes": changes,
            "concepts_affected": list(mastery.keys())
        }

    def reset_subtopic(self, concept_id: str, sub_topic_id: str) -> dict:
        """
        Reset a sub-topic's scores and state, then re-aggregate concept dimensions.
        Used when scoring was based on bad data and needs to be redone.

        Returns:
            Dict with reset status and updated concept dimensions
        """
        mastery = self.records.get('mastery', {})
        concept = mastery.get(concept_id)
        if not concept:
            return {"error": f"Concept not found: {concept_id}"}

        sub_topics = concept.get('sub_topics', {})
        if sub_topic_id not in sub_topics:
            return {"error": f"Sub-topic not found: {sub_topic_id}"}

        # Remove the sub-topic entry entirely
        del sub_topics[sub_topic_id]

        # Re-aggregate concept dimensions from remaining sub-topics
        self._aggregate_concept_dimensions(concept_id, mastery)

        # Recalculate progress
        concept['progress'] = self.get_concept_progress(concept_id)

        self._save_records()

        return {
            "concept_id": concept_id,
            "sub_topic_id": sub_topic_id,
            "reset": True,
            "remaining_sub_topics": list(sub_topics.keys()),
            "concept_dimensions": concept.get('dimension_scores', {}),
            "progress": concept['progress']
        }

    # ==================== COMBINED OPERATIONS ====================

    def gather_for_student(self, target: str) -> dict:
        """
        Gather materials for a target concept using student's current mastery.
        Combines Stacks (knowledge) with Records (what student knows).
        """
        mastered = self.get_mastered_concepts()
        return self.gather_materials(target=target, known=mastered)

    def get_next_concepts(self, count: int = 3) -> list[dict]:
        """
        Get recommended next concepts to learn.
        Returns available concepts sorted by layer (easiest first).
        """
        available = self.get_available_concepts()

        # Sort by layer
        available_with_info = []
        for cid in available:
            node = self.nodes[cid]
            available_with_info.append({
                "id": cid,
                "title": node["title"],
                "layer": node["layer"],
                "fragment_count": len(node.get("pool", []))
            })

        available_with_info.sort(key=lambda x: (x["layer"], x["title"]))
        return available_with_info[:count]

    def get_student_summary(self) -> dict:
        """Get a summary of the student's current state."""
        mastery = self.get_all_mastery()
        total_concepts = len(self.nodes)

        states = {}
        for key, data in mastery.items():
            # Skip schema/comment keys
            if key.startswith("_"):
                continue
            if isinstance(data, dict):
                state = data.get("state", "unknown")
                states[state] = states.get(state, 0) + 1

        return {
            "name": self.get_student_name(),
            "total_concepts": total_concepts,
            "mastery_counts": states,
            "operational_count": states.get("OPERATIONAL", 0),
            "progress_percent": round(100 * states.get("OPERATIONAL", 0) / total_concepts, 1) if total_concepts > 0 else 0.0,
            "available_to_learn": len(self.get_available_concepts()),
            "session_count": len(self.get_session_history()),
            "primary_patterns": self.get_primary_patterns()
        }

    # ==================== MASTERY: DIMENSION OPERATIONS ====================

    def update_mastery_dimensions(self, concept_id: str, dimensions: dict) -> bool:
        """
        Update scores for a concept. Accepts both legacy dimension scores
        and reasoning move scores.

        Args:
            concept_id: The concept to update
            dimensions: Dict of {move_or_dim: score}. Keys are auto-detected
                       as reasoning moves or legacy dimensions.

        Returns:
            True if successful
        """
        if concept_id not in self.nodes:
            return False

        if "mastery" not in self.records:
            self.records["mastery"] = {}

        if concept_id not in self.records["mastery"] or isinstance(self.records["mastery"].get(concept_id), str):
            self.records["mastery"][concept_id] = {
                "state": "LEARNING",
                "dimensions": {},
                "reasoning_scores": {},
                "threshold": MASTERY_THRESHOLD,
                "blocking": [],
                "state_history": []
            }

        # Separate reasoning moves from legacy dimensions
        reasoning = {}
        legacy = {}
        for key, score in dimensions.items():
            if key in REASONING_MOVES:
                reasoning[key] = score
            else:
                legacy[key] = score

        # Update reasoning scores
        if reasoning:
            current_reasoning = self.records["mastery"][concept_id].get("reasoning_scores", {})
            current_reasoning.update(reasoning)
            self.records["mastery"][concept_id]["reasoning_scores"] = current_reasoning
            # Calculate blocking reasoning moves
            blocking = get_blocking_moves(current_reasoning)
            self.records["mastery"][concept_id]["blocking"] = blocking

        # Update legacy dimensions (backward compat)
        if legacy:
            current_dims = self.records["mastery"][concept_id].get("dimensions", {})
            current_dims.update(legacy)
            self.records["mastery"][concept_id]["dimensions"] = current_dims
            # Keep dimension_scores in sync for backward compat
            if "dimension_scores" not in self.records["mastery"][concept_id]:
                self.records["mastery"][concept_id]["dimension_scores"] = {}
            self.records["mastery"][concept_id]["dimension_scores"].update(legacy)
            # If no reasoning scores, use legacy blocking
            if not reasoning and not self.records["mastery"][concept_id].get("reasoning_scores"):
                blocking = get_blocking_dimensions(current_dims)
                self.records["mastery"][concept_id]["blocking"] = blocking

        self._save_records()
        return True

    # Alias for backward compatibility
    def update_reasoning_scores(self, concept_id: str, scores: dict) -> bool:
        """Update reasoning move scores for a concept."""
        return self.update_mastery_dimensions(concept_id, scores)

    def get_dimension_scores(self, concept_id: str) -> Optional[dict]:
        """Get scores for a concept. Returns reasoning_scores if available, else legacy dimensions."""
        mastery = self.get_mastery(concept_id)
        if mastery:
            # Prefer reasoning_scores, fall back to legacy
            reasoning = mastery.get("reasoning_scores", {})
            if reasoning:
                return reasoning
            return mastery.get("dimension_scores", mastery.get("dimensions", {}))
        return None

    def get_reasoning_scores(self, concept_id: str) -> Optional[dict]:
        """Get reasoning move scores for a concept."""
        mastery = self.get_mastery(concept_id)
        if mastery:
            return mastery.get("reasoning_scores", {})
        return None

    def get_legacy_dimension_scores(self, concept_id: str) -> Optional[dict]:
        """Get legacy dimension scores for a concept (pre-reasoning-engine data)."""
        mastery = self.get_mastery(concept_id)
        if mastery:
            return mastery.get("legacy_dimension_scores",
                             mastery.get("dimension_scores",
                                        mastery.get("dimensions", {})))
        return None

    def get_blocking_dimensions(self, concept_id: str) -> list[str]:
        """Get blocking items (reasoning moves or legacy dimensions) for a concept."""
        mastery = self.get_mastery(concept_id)
        if mastery:
            return mastery.get("blocking", [])
        return []

    def _has_reasoning_scores(self, concept_id: str) -> bool:
        """Check if a concept uses reasoning move scoring (vs legacy dimensions)."""
        mastery = self.get_mastery(concept_id)
        if not mastery:
            return False
        reasoning = mastery.get("reasoning_scores", {})
        return bool(reasoning)

    def check_and_transition_state(self, concept_id: str) -> dict:
        """
        Check scores and apply state machine rules.
        Transitions state if conditions are met.

        State Machine:
            LEARNING -> TESTING: (manual, when lesson complete)
            TESTING -> OPERATIONAL: Mastery Exam passed, all reasoning moves >= 0.95 (min 3 moves)
            OPERATIONAL -> UNSTABLE: review due or gap detected (checked elsewhere)
            UNSTABLE -> TESTING: after review completed

        Returns:
            dict with concept_id, previous_state, new_state, transitioned, reason
        """
        mastery = self.get_mastery(concept_id)
        if not mastery:
            return {
                "concept_id": concept_id,
                "previous_state": None,
                "new_state": None,
                "transitioned": False,
                "reason": "no_mastery_record"
            }

        current_state = str(mastery.get("state", "AVAILABLE")).upper()
        new_state = current_state
        reason = "no_transition_needed"

        # Check TESTING -> OPERATIONAL
        if current_state == "TESTING":
            ready = self.check_concept_operational(concept_id)
            if ready["ready"]:
                new_state = "OPERATIONAL"
                reason = "mastery_exam_passed_all_moves_above_threshold"
            else:
                reason = f"not_ready: {ready.get('reason', 'unknown')}"

        # Check OPERATIONAL -> UNSTABLE (review due)
        elif current_state == "OPERATIONAL":
            due_reviews = self.get_due_reviews()
            is_due = any(r["concept"] == concept_id for r in due_reviews)
            if is_due:
                new_state = "UNSTABLE"
                reason = "review_due"
            # Also check for active gaps
            active_gaps = self.get_active_gaps(concept_id)
            if active_gaps:
                new_state = "UNSTABLE"
                reason = f"active_gaps: {len(active_gaps)}"

        # Check UNSTABLE -> TESTING (after review)
        elif current_state == "UNSTABLE":
            # This transition happens after a review is completed
            # Check if review is no longer due and no active gaps
            due_reviews = self.get_due_reviews()
            is_due = any(r["concept"] == concept_id for r in due_reviews)
            active_gaps = self.get_active_gaps(concept_id)
            if not is_due and not active_gaps:
                new_state = "TESTING"
                reason = "review_completed_no_gaps"

        # Apply transition if state changed
        transitioned = new_state != current_state
        if transitioned:
            self.update_mastery(concept_id, {"state": new_state})

        return {
            "concept_id": concept_id,
            "previous_state": current_state,
            "new_state": new_state,
            "transitioned": transitioned,
            "reason": reason
        }

    # ==================== RETENTION OPERATIONS ====================

    def get_retention(self, concept_id: str) -> Optional[dict]:
        """Get retention schedule for a concept."""
        retention = self.records.get("retention", {})
        return retention.get(concept_id) if not concept_id.startswith("_") else None

    def update_retention(self, concept_id: str, data: dict) -> bool:
        """
        Update retention schedule for a concept.

        Args:
            concept_id: The concept
            data: Dict with interval, ease, next_review, etc.
        """
        if "retention" not in self.records:
            self.records["retention"] = {}

        if concept_id not in self.records["retention"]:
            # Use config defaults for retention initialization
            self.records["retention"][concept_id] = get_retention_defaults()

        self.records["retention"][concept_id].update(data)
        self._save_records()
        return True

    def get_due_reviews(self) -> list[dict]:
        """
        Get concepts due for review (next_review <= today).
        Returns list sorted by priority (most overdue first).
        """
        today = datetime.now().date().isoformat()
        due = []

        retention = self.records.get("retention", {})
        for concept_id, data in retention.items():
            if concept_id.startswith("_"):
                continue

            next_review = data.get("next_review")
            if next_review and next_review <= today:
                # Calculate days overdue
                review_date = date.fromisoformat(next_review)
                today_date = date.fromisoformat(today)
                overdue = (today_date - review_date).days

                # Calculate priority based on overdue and dependents
                dependents = len(self.get_all_dependents(concept_id))
                priority = overdue * 0.5 + dependents * 0.1

                due.append({
                    "concept": concept_id,
                    "title": self.nodes.get(concept_id, {}).get("title", concept_id),
                    "next_review": next_review,
                    "overdue_days": overdue,
                    "dependents": dependents,
                    "priority": round(priority, 2)
                })

        due.sort(key=lambda x: -x["priority"])
        return due

    def record_review_result(self, concept_id: str, result: str) -> dict:
        """
        Record result of a review and update schedule.
        Returns the calculated values so caller can see what changed.

        Args:
            concept_id: The concept reviewed
            result: "success" | "partial" | "fail"

        Returns:
            dict with previous values, new values, and what changed
        """
        retention = self.get_retention(concept_id)
        if not retention:
            self.update_retention(concept_id, {})
            retention = self.get_retention(concept_id)

        # Use config defaults for fallback values
        current_interval = retention.get("interval", DEFAULT_REVIEW_INTERVAL)
        current_ease = retention.get("ease", INITIAL_EASE_FACTOR)
        streak = retention.get("streak", 0)
        review_count = retention.get("review_count", 0)
        history = retention.get("history", [])

        # Calculate new values based on result (SM-2 algorithm)
        if result == "success":
            new_interval = int(current_interval * current_ease)
            new_ease = min(current_ease + 0.1, 3.0)
            new_streak = streak + 1
        elif result == "partial":
            new_interval = max(int(current_interval * 0.5), 1)
            new_ease = current_ease
            new_streak = 0
        else:  # fail
            new_interval = 1
            new_ease = max(current_ease - 0.2, MIN_EASE_FACTOR)
            new_streak = 0

        # Calculate next review date
        next_review = (datetime.now() + timedelta(days=new_interval)).date().isoformat()

        # Add to history
        history.append({
            "date": datetime.now().date().isoformat(),
            "result": result,
            "interval_after": new_interval
        })

        self.update_retention(concept_id, {
            "interval": new_interval,
            "ease": round(new_ease, 2),
            "next_review": next_review,
            "review_count": review_count + 1,
            "streak": new_streak,
            "history": history
        })

        # Return values so caller can see what happened
        return {
            "concept_id": concept_id,
            "result": result,
            "previous": {
                "interval": current_interval,
                "ease": current_ease,
                "streak": streak
            },
            "new": {
                "interval": new_interval,
                "ease": round(new_ease, 2),
                "streak": new_streak,
                "next_review": next_review
            },
            "review_count": review_count + 1
        }

    # ==================== GAP OPERATIONS ====================

    def add_gap(self, gap_data: dict) -> str:
        """
        Add a new gap to active gaps.

        Args:
            gap_data: Dict with gap_type, concept, description, etc.

        Returns:
            The gap_id
        """
        if "gaps" not in self.records:
            self.records["gaps"] = {"active": [], "resolved": []}

        # Generate gap ID
        active = self.records["gaps"].get("active", [])
        resolved = self.records["gaps"].get("resolved", [])
        gap_id = f"gap_{len(active) + len(resolved) + 1:04d}"

        gap = {
            "id": gap_id,
            "detected_date": datetime.now().date().isoformat(),
            "resolved": False,
            "resolved_date": None,
            "remediation_tried": [],
            **gap_data
        }

        self.records["gaps"]["active"].append(gap)
        self._save_records()
        return gap_id

    def resolve_gap(self, gap_id: str, score: float = None) -> bool:
        """Mark a gap as resolved and move to resolved list.

        Enforces GAP_RESOLUTION_THRESHOLD — will refuse to resolve if score
        is provided and below threshold.
        """
        from librarian.core.config import GAP_RESOLUTION_THRESHOLD

        if "gaps" not in self.records:
            return False

        # Enforce threshold if score is provided
        if score is not None and score < GAP_RESOLUTION_THRESHOLD:
            return False

        active = self.records["gaps"].get("active", [])
        for i, gap in enumerate(active):
            if gap.get("id") == gap_id or gap.get("gap_id") == gap_id:
                gap["resolved"] = True
                gap["resolved_date"] = datetime.now().date().isoformat()
                if score is not None:
                    gap["final_score"] = score
                self.records["gaps"]["resolved"].append(gap)
                active.pop(i)
                self._save_records()
                return True

        return False

    def update_gap_status(self, gap_id: str, status: str) -> bool:
        """
        Update the status of an active gap.

        Args:
            gap_id: The gap ID to update
            status: New status - "active", "in_remediation"
                    Note: "resolved" is blocked here. Use resolve_gap() or
                    complete_remediation() which enforce score thresholds.

        Returns:
            True if gap was found and updated
        """
        if "gaps" not in self.records:
            return False

        # Block resolve via status update — must go through threshold-checked path
        if status == "resolved":
            return False

        active = self.records["gaps"].get("active", [])
        for gap in active:
            if gap.get("id") == gap_id or gap.get("gap_id") == gap_id:
                gap["status"] = status
                gap["status_updated"] = datetime.now().isoformat()

                # Track remediation attempts
                if status == "in_remediation":
                    if "remediation_attempts" not in gap:
                        gap["remediation_attempts"] = []
                    gap["remediation_attempts"].append({
                        "started": datetime.now().isoformat(),
                        "status": "in_progress"
                    })

                self._save_records()
                return True

        return False

    def complete_remediation(self, gap_id: str, success: bool, new_score: float = None) -> bool:
        """
        Complete a remediation attempt for a gap.

        Enforces GAP_RESOLUTION_THRESHOLD when success=True: if new_score is
        provided and below threshold, success is overridden to False.

        Args:
            gap_id: The gap ID
            success: True if the remediation was successful
            new_score: The new score after remediation

        Returns:
            True if gap was found and updated
        """
        from librarian.core.config import GAP_RESOLUTION_THRESHOLD

        if "gaps" not in self.records:
            return False

        # Enforce threshold: can't succeed below resolution threshold
        if success and new_score is not None and new_score < GAP_RESOLUTION_THRESHOLD:
            success = False

        active = self.records["gaps"].get("active", [])
        for gap in active:
            if gap.get("id") == gap_id or gap.get("gap_id") == gap_id:
                # Update the latest remediation attempt
                attempts = gap.get("remediation_attempts", [])
                if attempts:
                    attempts[-1]["completed"] = datetime.now().isoformat()
                    attempts[-1]["status"] = "success" if success else "failed"
                    if new_score is not None:
                        attempts[-1]["new_score"] = new_score

                if success:
                    # Move to resolved
                    gap["status"] = "resolved"
                    gap["resolved"] = True
                    gap["resolved_date"] = datetime.now().isoformat()
                    gap["resolution_type"] = "remediation"
                    if new_score is not None:
                        gap["final_score"] = new_score
                    self.records["gaps"]["resolved"].append(gap)
                    active.remove(gap)
                else:
                    # Keep active but mark the attempt as failed
                    gap["status"] = "active"
                    if new_score is not None:
                        gap["score"] = new_score

                self._save_records()
                return True

        return False

    def get_active_gaps(self, concept_id: str = None) -> list[dict]:
        """Get active gaps, optionally filtered by concept."""
        gaps = self.records.get("gaps", {}).get("active", [])
        if concept_id:
            gaps = [g for g in gaps if g.get("concept") == concept_id]
        return gaps

    def get_remediation_history(self, concept_id: str) -> list[dict]:
        """Get all remediation attempts for a concept."""
        all_gaps = (self.records.get("gaps", {}).get("active", []) +
                   self.records.get("gaps", {}).get("resolved", []))

        remediations = []
        for gap in all_gaps:
            if gap.get("concept") == concept_id:
                for rem in gap.get("remediation_attempts", []):
                    remediations.append({
                        "gap_id": gap.get("id"),
                        "gap_type": gap.get("gap_type"),
                        **rem
                    })

        return remediations

    # ==================== PATTERN OPERATIONS ====================

    def add_pattern(self, pattern_data: dict) -> bool:
        """Add a detected learning pattern."""
        if "patterns" not in self.records:
            self.records["patterns"] = {"detected": []}

        pattern = {
            "detected_date": datetime.now().date().isoformat(),
            **pattern_data
        }

        self.records["patterns"]["detected"].append(pattern)
        self._save_records()
        return True

    def get_patterns(self) -> list[dict]:
        """Get all detected learning patterns."""
        return self.records.get("patterns", {}).get("detected", [])

    # ==================== ARCHITECT CONTEXT ====================

    def get_full_context(self, concept_id: str) -> dict:
        """
        Get everything the Architect needs to know about a concept.
        Combines Stacks (knowledge) with Records (student history).
        """
        node = self.get_node(concept_id)
        if not node:
            return {"error": f"Unknown concept: {concept_id}"}

        # Get prerequisite solidity
        prereqs = self.get_all_prerequisites(concept_id)
        prereq_status = {}
        for p in prereqs:
            mastery = self.get_mastery(p)
            prereq_status[p] = {
                "state": mastery.get("state") if mastery else "available",
                "dimensions": mastery.get("dimensions", {}) if mastery else {}
            }

        return {
            "concept": node,
            "prerequisites": {
                "ids": prereqs,
                "status": prereq_status,
                "all_solid": all(
                    str(prereq_status.get(p, {}).get("state", "")).upper() == "OPERATIONAL"
                    for p in prereqs
                )
            },
            "mastery": self.get_mastery(concept_id),
            "dimensions": self.get_dimension_scores(concept_id),
            "blocking": self.get_blocking_dimensions(concept_id),
            "gaps": self.get_active_gaps(concept_id),
            "remediation_history": self.get_remediation_history(concept_id),
            "retention": self.get_retention(concept_id),
            "patterns": self.get_patterns(),
            "cognition": {
                "primary_patterns": self.get_primary_patterns(),
                "teaching_notes": self.get_teaching_notes()
            }
        }

    def get_prerequisite_solidity(self, concept_id: str) -> dict:
        """
        Check if all prerequisites are solid (operational).
        Returns details about any weak prerequisites.
        """
        prereqs = self.get_all_prerequisites(concept_id)

        solid = []
        weak = []

        for p in prereqs:
            mastery = self.get_mastery(p)
            state = str(mastery.get("state", "")).upper() if mastery else "AVAILABLE"

            if state == "OPERATIONAL":
                solid.append(p)
            else:
                weak.append({
                    "concept": p,
                    "title": self.nodes.get(p, {}).get("title", p),
                    "state": state,
                    "blocking": self.get_blocking_dimensions(p)
                })

        return {
            "all_solid": len(weak) == 0,
            "solid_count": len(solid),
            "weak_count": len(weak),
            "weak": weak
        }


# ==================== CLI INTERFACE ====================

if __name__ == "__main__":
    import sys

    lib = Librarian()

    print("=" * 60)
    print("THE LIBRARIAN - Library of Alexandria")
    print("=" * 60)

    # STACKS info
    stats = lib.get_library_stats()
    print(f"\n[STACKS] {stats['total_nodes']} nodes, {stats['total_edges']} edges, {stats['total_fragments']} fragments")
    print(f"Layers: {stats['layers']}")

    # RECORDS info
    print("\n" + "-" * 60)
    print("[RECORDS] Student Profile")
    print("-" * 60)
    summary = lib.get_student_summary()
    print(f"Name: {summary['name']}")
    print(f"Progress: {summary['operational_count']}/{summary['total_concepts']} concepts ({summary['progress_percent']}%)")
    print(f"Available to learn: {summary['available_to_learn']} concepts")
    print(f"Sessions completed: {summary['session_count']}")
    print(f"Primary patterns: {', '.join(summary['primary_patterns'])}")

    # Teaching notes
    notes = lib.get_teaching_notes()
    if notes:
        print(f"\nTeaching notes:")
        for note in notes[:3]:
            print(f"  - {note}")

    # Next concepts
    print("\n" + "-" * 60)
    print("Next concepts to learn:")
    print("-" * 60)
    for concept in lib.get_next_concepts(5):
        print(f"  Layer {concept['layer']}: {concept['title']} ({concept['fragment_count']} fragments)")
