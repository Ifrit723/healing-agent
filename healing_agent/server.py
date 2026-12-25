"""
Healing Agent Rethink Server
Lightweight HTTP server that handles rethink requests from the dashboard.

Usage:
    python -m healing_agent.server          # default port 7331
    python -m healing_agent.server --port 7331
"""

import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Dict, Any


def _load_config() -> Dict[str, Any]:
    import healing_agent.healing_agent_config as cfg
    return {k: getattr(cfg, k) for k in dir(cfg) if not k.startswith('_')}


def _rethink(payload: Dict[str, Any], config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Call the AI with the user's goal and the current winner code,
    return a new candidate code + summary.
    """
    from healing_agent.ai_broker import get_ai_response

    goal         = payload.get('goal', '')
    winner_code  = payload.get('winner_code', '')
    function_name = payload.get('function_name', 'unknown')
    error_type   = payload.get('error_type', '')
    error_message = payload.get('error_message', '')

    prompt = f"""You are a Python expert. A healing agent previously fixed a bug in the function
'{function_name}' (original error: {error_type}: {error_message}).

The user is not satisfied with the current fix and wants a different approach.

USER GOAL:
{goal}

CURRENT FIXED CODE:
```python
{winner_code}
```

Please rewrite the function to satisfy the user's goal while still fixing the original bug.
Return ONLY the complete Python function code, no explanations, no markdown fences."""

    new_code = get_ai_response(prompt, config, 'code_fixer')

    # Strip markdown fences if the model added them anyway
    import re
    new_code = re.sub(r'^```python\s*', '', new_code.strip())
    new_code = re.sub(r'^```\s*', '', new_code.strip())
    new_code = re.sub(r'\s*```$', '', new_code.strip())

    # One-line summary via a second quick call
    summary_prompt = f"In one sentence, describe what changed in this rewrite: {goal}"
    try:
        summary = get_ai_response(summary_prompt, config, 'analyzer').strip().split('\n')[0][:200]
    except Exception:
        summary = f"Rewritten to satisfy: {goal[:100]}"

    return {'code': new_code, 'summary': summary}


class RethinkHandler(BaseHTTPRequestHandler):
    config: Dict[str, Any] = {}

    def log_message(self, fmt, *args):
        print(f"♣ Rethink server: {fmt % args}")

    def _send_json(self, status: int, data: dict):
        body = json.dumps(data).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()

    def do_POST(self):
        if self.path != '/rethink':
            self._send_json(404, {'error': 'Not found'})
            return
        try:
            length = int(self.headers.get('Content-Length', 0))
            body   = self.rfile.read(length)
            payload = json.loads(body)
            result  = _rethink(payload, self.config)
            self._send_json(200, result)
        except Exception as e:
            self._send_json(500, {'error': str(e)})


def run(port: int = 7331):
    config = _load_config()
    RethinkHandler.config = config

    server = HTTPServer(('localhost', port), RethinkHandler)
    print(f"♣ Healing Agent rethink server running on http://localhost:{port}")
    print(f"♣ Press Ctrl+C to stop")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n♣ Server stopped")


if __name__ == '__main__':
    port = 7331
    if '--port' in sys.argv:
        idx = sys.argv.index('--port')
        port = int(sys.argv[idx + 1])
    run(port)
