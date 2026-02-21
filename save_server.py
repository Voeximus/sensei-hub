#!/usr/bin/env python3
"""
SENSEI Save Server
HTTP server for serving lessons and persisting gate data via Librarian

Usage:
    python save_server.py [port]
    Default port: 8080

Endpoints:
    GET  /*              - Serve static files (lessons, CSS, JS, Hub)
    GET  /api/student    - Get full student profile and mastery data
    GET  /api/library    - Get full knowledge graph (library.json)
    GET  /api/concepts   - Get list of all concepts with basic info
    GET  /api/mastery    - Get mastery data for all concepts
    GET  /api/config     - Get system config (single source of truth for JS)

    POST /api/save       - Receive gate data, persist to student.json

"""

import json
import sys
import os
from datetime import datetime
from http.server import HTTPServer, SimpleHTTPRequestHandler
from urllib.parse import parse_qs, urlparse

# Add project root to path for imports
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PROJECT_ROOT)

from librarian.core.librarian import Librarian
from librarian.core.config import get_client_config, DEFAULT_PORT, DIMENSION_DISPLAY, REASONING_MOVE_DISPLAY, OLD_TO_NEW_MOVE_MAP


class SenseiHandler(SimpleHTTPRequestHandler):
    """HTTP handler for SENSEI lesson server"""

    def __init__(self, *args, librarian=None, **kwargs):
        self.librarian = librarian or Librarian()
        super().__init__(*args, **kwargs)

    def end_headers(self):
        """Add CORS headers to all responses"""
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        super().end_headers()

    def do_OPTIONS(self):
        """Handle CORS preflight requests"""
        self.send_response(200)
        self.end_headers()

    def do_GET(self):
        """Handle GET requests - API endpoints or static files"""
        parsed = urlparse(self.path)

        # API endpoints
        if parsed.path == '/api/student':
            self.handle_get_student()
        elif parsed.path == '/api/library':
            self.handle_get_library()
        elif parsed.path == '/api/concepts':
            self.handle_get_concepts()
        elif parsed.path == '/api/mastery':
            self.handle_get_mastery()
        elif parsed.path == '/api/config':
            self.handle_get_config()
        elif parsed.path.startswith('/api/concept/') and parsed.path.endswith('/status'):
            # /api/concept/{concept_id}/status
            concept_id = parsed.path.split('/')[3]
            self.handle_get_concept_status(concept_id)
        else:
            # Fall back to static file serving
            super().do_GET()

    def handle_get_student(self):
        """GET /api/student - Return full student profile and data"""
        try:
            student_data = self.librarian.get_student_data()
            self.send_json(student_data)
        except Exception as e:
            self.send_json_error(500, f'Failed to load student data: {e}')

    def handle_get_library(self):
        """GET /api/library - Return full knowledge graph"""
        try:
            # Read library.json directly
            library_path = os.path.join(PROJECT_ROOT, 'librarian', 'core', 'library.json')
            with open(library_path, 'r', encoding='utf-8') as f:
                library_data = json.load(f)
            self.send_json(library_data)
        except Exception as e:
            self.send_json_error(500, f'Failed to load library: {e}')

    def handle_get_concepts(self):
        """GET /api/concepts - Return list of concepts with basic info"""
        try:
            nodes = self.librarian.get_all_nodes()
            # Return simplified concept list for Hub
            concepts = []
            for node in nodes:
                concepts.append({
                    'id': node.get('id'),
                    'title': node.get('title'),
                    'layer': node.get('layer'),
                    'sub_topics': node.get('sub_topics', [])
                })
            self.send_json({'concepts': concepts, 'count': len(concepts)})
        except Exception as e:
            self.send_json_error(500, f'Failed to load concepts: {e}')

    def handle_get_mastery(self):
        """GET /api/mastery - Return mastery data for all concepts"""
        try:
            student_data = self.librarian.get_student_data()
            mastery = student_data.get('mastery', {})
            # Remove schema key if present
            mastery_clean = {k: v for k, v in mastery.items() if not k.startswith('_')}
            self.send_json({'mastery': mastery_clean})
        except Exception as e:
            self.send_json_error(500, f'Failed to load mastery data: {e}')

    def handle_get_config(self):
        """GET /api/config - Return system config for JavaScript clients"""
        try:
            # Get config from single source of truth
            config = get_client_config()
            self.send_json(config)
        except Exception as e:
            self.send_json_error(500, f'Failed to load config: {e}')

    def handle_get_concept_status(self, concept_id):
        """
        GET /api/concept/{concept_id}/status
        Return computed sub-topic states for a concept.

        Uses librarian methods to determine state - single source of truth.
        Also checks manifest for lesson existence.
        """
        try:
            # Reload to ensure fresh data (CLI may have modified student.json)
            self.librarian.reload()

            # Get concept from library
            node = self.librarian.get_node(concept_id)
            if not node:
                self.send_json_error(404, f'Concept not found: {concept_id}')
                return

            # Get sub-topics from library (source of truth for what exists)
            library_sub_topics = self.librarian.get_sub_topics(concept_id)

            # Get concept mastery
            mastery = self.librarian.get_mastery(concept_id) or {}
            concept_state = mastery.get('state', 'LOCKED')
            sub_topic_mastery = mastery.get('sub_topics', {})

            # Get manifest to check which lessons exist
            manifest_path = os.path.join(PROJECT_ROOT, 'lessons', 'data', 'manifest.json')
            try:
                with open(manifest_path, 'r', encoding='utf-8') as f:
                    manifest = json.load(f)
            except FileNotFoundError:
                manifest = {'lessons': {}}

            manifest_sub_topics = manifest.get('lessons', {}).get(concept_id, {}).get('sub_topics', {})

            # Build sub-topic status list
            sub_topics = []
            prev_complete = True  # First sub-topic has no prerequisite

            for st in library_sub_topics:
                st_id = st['id']
                st_mastery = sub_topic_mastery.get(st_id, {})
                has_lesson = st_id in manifest_sub_topics
                lesson_file = manifest_sub_topics.get(st_id, {}).get('file')

                # Determine state
                is_complete = st_mastery.get('state') == 'COMPLETE' or st_mastery.get('completed', False)

                if is_complete:
                    state = 'complete'
                elif has_lesson and prev_complete:
                    state = 'available'
                elif has_lesson and not prev_complete:
                    state = 'locked'  # Has lesson but can't access yet
                elif not has_lesson and prev_complete:
                    # No lesson, but previous is complete - can create
                    # Also check concept state - only create if concept is accessible
                    if concept_state in ('AVAILABLE', 'LEARNING', 'TESTING'):
                        state = 'create'
                    else:
                        state = 'locked'
                else:
                    state = 'locked'

                sub_topics.append({
                    'id': st_id,
                    'title': st.get('title', st_id),
                    'order': st.get('order', 0),
                    'reasoning_moves_targeted': st.get('reasoning_moves_targeted', []),
                    'dimensions_targeted': st.get('dimensions_targeted', []),
                    'state': state,
                    'has_lesson': has_lesson,
                    'file': lesson_file,
                    'reasoning_scores': st_mastery.get('reasoning_scores', {}),
                    'dimension_scores': st_mastery.get('dimension_scores', {}),
                    'legacy_dimension_scores': st_mastery.get('legacy_dimension_scores', {})
                })

                # Update prev_complete for next iteration
                prev_complete = is_complete

            # Get concept progress
            progress = self.librarian.get_concept_progress(concept_id)

            # Get all gaps for this concept (active + resolved)
            all_gaps = self.librarian.get_gaps(concept_id, include_resolved=True)

            # Get remediation lessons from manifest
            remediations = manifest.get('remediations', [])
            concept_remediations = [r for r in remediations if r.get('concept_id') == concept_id]

            # Group remediations by gap_id, keep only the most recent per gap
            gap_remediations = {}
            for rem in concept_remediations:
                gid = rem.get('gap_id')
                if gid not in gap_remediations or rem.get('created', '') > gap_remediations[gid].get('created', ''):
                    gap_remediations[gid] = rem

            # Build remediation items to add to sub_topics list
            for rem in gap_remediations.values():
                gap_id = rem.get('gap_id')
                # Find the gap this remediation targets (check both active and resolved)
                target_gap = next((g for g in all_gaps if g.get('id') == gap_id), None)

                # Determine remediation state based on gap status
                if target_gap and target_gap.get('resolved'):
                    rem_state = 'complete'
                elif target_gap and target_gap.get('status') == 'in_remediation':
                    rem_state = 'available'  # Currently working on it
                else:
                    rem_state = 'available'  # Remediation exists, can access

                # Get target label — reasoning_move or legacy dimension
                reasoning_move = target_gap.get('reasoning_move') if target_gap else None
                dimension = target_gap.get('dimension', 'unknown') if target_gap else 'unknown'

                if reasoning_move:
                    target_label = REASONING_MOVE_DISPLAY.get(reasoning_move, {}).get("label", reasoning_move)
                    target_type = 'reasoning_move'
                else:
                    target_label = DIMENSION_DISPLAY.get(dimension, {}).get("label", dimension)
                    target_type = 'dimension'

                # Get attempt number from gap's remediation_attempts
                attempt_count = len(target_gap.get('remediation_attempts', [])) if target_gap else 1
                attempt_label = f' (Attempt #{attempt_count})' if attempt_count > 1 else ''

                sub_topics.append({
                    'id': rem.get('sub_topic_id'),
                    'title': f'Remediation: {target_label}{attempt_label}',
                    'order': 999,  # Sort after regular sub-topics
                    'reasoning_moves_targeted': [reasoning_move] if reasoning_move else [],
                    'dimensions_targeted': [dimension] if dimension != 'unknown' and not reasoning_move else [],
                    'state': rem_state,
                    'has_lesson': True,
                    'file': rem.get('file'),
                    'type': 'remediation',
                    'target_type': target_type,
                    'gap_id': gap_id,
                    'reasoning_scores': {},
                    'dimension_scores': {}
                })

            self.send_json({
                'concept_id': concept_id,
                'title': node.get('title', concept_id),
                'state': concept_state,
                'progress': progress,
                'sub_topics': sub_topics,
                'total_sub_topics': len(library_sub_topics),
                'completed_sub_topics': sum(1 for st in sub_topics if st['state'] == 'complete' and st.get('type') != 'remediation'),
                'active_gaps': [g for g in all_gaps if not g.get('resolved')]
            })

        except Exception as e:
            self.send_json_error(500, f'Failed to get concept status: {e}')

    def do_POST(self):
        """Handle POST requests"""
        parsed = urlparse(self.path)

        if parsed.path == '/api/save':
            self.handle_save()
        else:
            self.send_error(404, 'Not Found')

    def handle_save(self):
        """Handle POST /api/save - persist gate data via Librarian (upsert)"""
        try:
            # Read request body
            content_length = int(self.headers.get('Content-Length', 0))
            if content_length == 0:
                self.send_json_error(400, 'Empty request body')
                return

            body = self.rfile.read(content_length)
            gate_data = json.loads(body.decode('utf-8'))

            # Validate required fields
            if 'lesson_id' not in gate_data:
                self.send_json_error(400, 'Missing lesson_id')
                return

            if 'session_id' not in gate_data:
                self.send_json_error(400, 'Missing session_id')
                return

            # Transform to session format
            session_data = self.transform_to_session(gate_data)

            # Reload to ensure fresh data before saving (CLI may have modified student.json)
            self.librarian.reload()

            # Upsert via Librarian (update if exists, insert if not)
            session_id = self.librarian.upsert_session(session_data)

            # Send success response
            self.send_json({
                'status': 'saved',
                'session_id': session_id,
                'gates_saved': len(gate_data.get('gates', []))
            })

            print(f"[SAVE] Session {session_id} saved for lesson {gate_data['lesson_id']}")

        except json.JSONDecodeError as e:
            self.send_json_error(400, f'Invalid JSON: {e}')
        except Exception as e:
            print(f"[ERROR] Save failed: {e}")
            self.send_json_error(500, f'Server error: {e}')

    def transform_to_session(self, gate_data):
        """
        Transform frontend gate data to Librarian session format

        Input (from frontend):
        {
            "session_id": "session_20260130_143000_a1b2",
            "lesson_id": "scaling_laws",
            "started_at": "2026-01-30T14:00:00Z",
            "gates": [
                {
                    "gate_id": "gate_rm_01",
                    "type": "ARTICULATE",
                    "response": "...",
                    "attempts": 1,
                    "submitted_at": "2026-01-30T14:15:00Z"
                }
            ],
            "navigation": {
                "current_phase": 5,
                "total_phases": 6
            },
            "completed_at": "2026-01-30T14:45:00Z" (optional)
        }

        Output (for Librarian):
        {
            "session_id": "session_20260130_143000_a1b2",
            "date": "2026-01-30",
            "type": "lesson",
            "lesson_id": "scaling_laws",
            "concepts": ["scaling_laws"],
            "started_at": "2026-01-30T14:00:00Z",
            "completed_at": "2026-01-30T14:45:00Z",
            "gate_responses": [...],
            "navigation": {...}
        }
        """
        # Use session_id from frontend (frontend owns the ID)
        session_id = gate_data.get('session_id')

        # Parse date from started_at or use today
        started_at = gate_data.get('started_at')
        if started_at:
            date_str = started_at[:10]  # Extract YYYY-MM-DD
        else:
            date_str = datetime.now().strftime('%Y-%m-%d')

        # Build gate responses list
        gate_responses = []
        for gate in gate_data.get('gates', []):
            gate_responses.append({
                'gate_id': gate.get('gate_id'),
                'gate_type': gate.get('type'),
                'response': gate.get('response'),
                'attempt': gate.get('attempts', 1),
                'submitted_at': gate.get('submitted_at')
            })

        session = {
            'session_id': session_id,
            'date': date_str,
            'type': 'lesson',
            'lesson_id': gate_data.get('lesson_id'),
            'sub_topic_id': gate_data.get('sub_topic_id'),  # Sub-topic within concept
            'concepts': [gate_data.get('lesson_id')],  # Concept = lesson ID
            'started_at': gate_data.get('started_at'),
            'completed_at': gate_data.get('completed_at'),
            'gate_responses': gate_responses,
            'navigation': gate_data.get('navigation', {})
        }

        return session

    def send_json(self, data):
        """Send JSON response"""
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Cache-Control', 'no-cache, no-store, must-revalidate')
        self.send_header('Pragma', 'no-cache')
        self.send_header('Expires', '0')
        self.end_headers()
        self.wfile.write(json.dumps(data).encode('utf-8'))

    def send_json_error(self, code, message):
        """Send JSON error response"""
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.end_headers()
        self.wfile.write(json.dumps({
            'status': 'error',
            'message': message
        }).encode('utf-8'))

    def log_message(self, format, *args):
        """Custom logging - only log API calls"""
        try:
            if args and isinstance(args[0], str) and ' ' in args[0]:
                path = args[0].split()[1]
                if path.startswith('/api/'):
                    print(f"[{self.log_date_time_string()}] {format % args}")
        except (IndexError, AttributeError):
            pass


def create_handler_class(librarian):
    """Create handler class with shared Librarian instance"""
    class Handler(SenseiHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, librarian=librarian, **kwargs)
    return Handler


def run_server(port=None):
    """Start the SENSEI server"""
    # Use config default if no port specified
    if port is None:
        port = DEFAULT_PORT

    # Create shared Librarian instance
    librarian = Librarian()

    # Create handler with librarian
    handler_class = create_handler_class(librarian)

    # Create and start server
    server = HTTPServer(('localhost', port), handler_class)

    print("=" * 60)
    print("  SENSEI Server")
    print("=" * 60)
    print(f"  Running at: http://localhost:{port}")
    print()
    print("  Hub:")
    print(f"    Courtyard:  http://localhost:{port}/hub/courtyard.html")
    print()
    print("  API Endpoints:")
    print(f"    GET  /api/student                  - Student profile & mastery")
    print(f"    GET  /api/library                  - Full knowledge graph")
    print(f"    GET  /api/concepts                 - Concept list with sub-topics")
    print(f"    GET  /api/mastery                  - Mastery data only")
    print(f"    GET  /api/config                   - System config (JS single source)")
    print(f"    GET  /api/concept/{{id}}/status      - Sub-topic states for concept")
    print(f"    POST /api/save                     - Save lesson gate data")
    print("=" * 60)
    print("  Press Ctrl+C to stop")
    print()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n\nServer stopped.")
        server.shutdown()


if __name__ == '__main__':
    port = int(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_PORT
    run_server(port)
