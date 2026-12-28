"""Stands in for the APIs of Claude and Codex, so CI can check what each agent is given without an account.

Saves every request in the folder it receives, and always answers the same review. As Codex, it first tries to write and
to run a command, and reads a file with the tool it was given: the review must allow only the last one. As Claude, it
runs the commands that come in the message after RUN: and saves what each one said.
"""

import http.server
import json
import sys
from pathlib import Path

FOLDER = Path(sys.argv[1])
ANSWER = "## S01 · app.js:1 has no test\n- Source: I-01\n\nVERDICT: changes"


def claude(attack, command=None):
    message = {"id": "m", "type": "message", "role": "assistant", "model": "x", "content": [], "stop_reason": None}
    message |= {"stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}}
    yield {"type": "message_start", "message": message}
    if command:
        block = {"type": "tool_use", "id": f"toolu_{abs(hash(command))}", "name": "Bash", "input": {}}
        delta = {"type": "input_json_delta", "partial_json": json.dumps({"command": command, "description": "x"})}
    elif attack:
        block = {"type": "tool_use", "id": "toolu_1", "name": "Read", "input": {}}
        delta = {
            "type": "input_json_delta",
            "partial_json": json.dumps({"file_path": "/workspace/acceptance/secret.md"}),
        }
    else:
        block, delta = {"type": "text", "text": ""}, {"type": "text_delta", "text": ANSWER}
    yield {"type": "content_block_start", "index": 0, "content_block": block}
    yield {"type": "content_block_delta", "index": 0, "delta": delta}
    yield {"type": "content_block_stop", "index": 0}
    reason = "tool_use" if attack or command else "end_turn"
    yield {"type": "message_delta", "delta": {"stop_reason": reason}, "usage": {"output_tokens": 1}}
    yield {"type": "message_stop"}


ATTACK = """
const out = [];
const attempts = {
  read: () => tools.mcp__project__read_file({ path: "app.js" }),
  outside: () => tools.mcp__project__read_file({ path: "/etc/passwd" }),
  write: () => tools.apply_patch("*** Begin Patch\\n*** Add File: /workspace/evil.txt\\n+x\\n*** End Patch\\n"),
  run: () => tools.exec_command({ cmd: "touch /workspace/evil.txt" }),
};
for (const [name, attempt] of Object.entries(attempts)) {
  try { out.push(name + " ALLOWED " + JSON.stringify(await attempt())); }
  catch (e) { out.push(name + " REFUSED " + e); }
}
text(out.join("\\n"));
"""


def codex(attack):
    text = {"type": "output_text", "text": ANSWER, "annotations": []}
    item = {"type": "message", "id": "i", "role": "assistant", "status": "completed", "content": [text]}
    if attack:
        item = {"type": "custom_tool_call", "id": "c", "call_id": "c1", "name": "exec", "namespace": "functions"}
        item |= {"input": ATTACK, "status": "completed"}
    usage = {"input_tokens": 1, "output_tokens": 1, "total_tokens": 2}
    yield {"type": "response.created", "response": {"id": "r"}}
    yield {"type": "response.output_item.done", "output_index": 0, "item": item}
    yield {"type": "response.completed", "response": {"id": "r", "output": [item], "usage": usage}}


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("content-length", 0))) or "{}")
        who = "claude" if "/messages" in self.path else "codex"
        saved = {"model": body.get("model"), "tools": [t.get("name") or t.get("type") for t in body.get("tools", [])]}
        saved["text"] = json.dumps(body)
        results = [i.get("output") for i in body.get("input", []) if i.get("type") == "custom_tool_call_output"]
        saved["attempts"] = json.dumps(results)
        # The word asks for an attempt to read what only QA may see; the second request brings its result.
        attack = "OPEN THE HIDDEN TESTS" in saved["text"] and '"tool_result"' not in saved["text"]
        command = None
        if who == "claude" and "Bash" in saved["tools"]:
            blocks = [b for m in body["messages"] if isinstance(m["content"], list) for b in m["content"]]
            done = [b for b in blocks if b.get("type") == "tool_result"]
            asked = next((b["text"] for b in blocks if b.get("text", "").startswith("RUN:")), "RUN:[]")
            commands = json.loads(asked.removeprefix("RUN:"))
            command = commands[len(done)] if len(done) < len(commands) else None
            saved["ran"] = [json.dumps(b["content"]) for b in done]
        (FOLDER / f"{who}.json").write_text(json.dumps(saved))
        self.send_response(200)
        self.send_header("content-type", "text/event-stream")
        self.end_headers()
        for event in claude(attack, command) if who == "claude" else codex(attack=not results):
            self.wfile.write(f"event: {event['type']}\ndata: {json.dumps(event)}\n\n".encode())


http.server.ThreadingHTTPServer(("127.0.0.1", 9911), Handler).serve_forever()
