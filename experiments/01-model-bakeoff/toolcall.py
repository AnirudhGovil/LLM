#!/usr/bin/env python3
"""Tool-calling test against a running llama-server (OpenAI-compatible API).

Six tools shaped like the real chat stack (a notes store and web search/fetch),
all mocked in-process so runs are deterministic and offline. Five tasks that
need 1 to 5 tool calls each; a task passes when the final notes and the trace
satisfy its check. Standard library only.

    python3 toolcall.py --label qwen3.5-9b --thinking off --runs 3
"""
import argparse
import json
import urllib.request

TOOLS = [
    {"name": "note_list", "description": "List the names of all saved notes.", "parameters": {"type": "object", "properties": {}}},
    {"name": "note_read", "description": "Read one note by name.",
     "parameters": {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]}},
    {"name": "note_write", "description": "Create or overwrite a note. To add to a note, read it first and write the full new content.",
     "parameters": {"type": "object", "properties": {"name": {"type": "string"}, "content": {"type": "string"}}, "required": ["name", "content"]}},
    {"name": "note_search", "description": "Search all notes for a word or phrase; returns matching note names.",
     "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}},
    {"name": "web_search", "description": "Search the web; returns titles and URLs.",
     "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}},
    {"name": "web_fetch", "description": "Fetch a web page by URL and return its text.",
     "parameters": {"type": "object", "properties": {"url": {"type": "string"}}, "required": ["url"]}},
]
TOOL_SPECS = [{"type": "function", "function": t} for t in TOOLS]

SEED_NOTES = {
    "characters/mirelle": "Mirelle Ashdown is the harbourmaster of Quillhaven. She carries a brass spyglass.",
    "characters/orrin": "Orrin Vale is a bellfounder from Brakkow. He owes a debt to the salt merchants.",
    "places/quillhaven": "Quillhaven is a port town with 3 lighthouses. Its council meets at the Tide Hall.",
    "timeline": "Year 410: the lower bridge flooded. Year 412: the treaty at the ford.",
}
WEB = {
    "https://example.org/bronze-bells": "Bell bronze is an alloy of roughly 78 percent copper and 22 percent tin. It is cast in loam moulds.",
    "https://example.org/lighthouse-lamps": "Before electric light, lighthouses commonly burned colza oil in Argand lamps behind Fresnel lenses.",
    "https://example.org/tides": "A spring tide happens at new and full moon, when the tidal range is largest.",
}
SEARCH_INDEX = {"bell": "https://example.org/bronze-bells", "bronze": "https://example.org/bronze-bells",
                "lighthouse": "https://example.org/lighthouse-lamps", "lamp": "https://example.org/lighthouse-lamps",
                "tide": "https://example.org/tides"}


def run_tool(name, args, notes):
    if name == "note_list":
        return json.dumps(sorted(notes))
    if name == "note_read":
        return notes.get(args["name"], f"error: no note named {args['name']!r}")
    if name == "note_write":
        notes[args["name"]] = args["content"]
        return "saved"
    if name == "note_search":
        q = args["query"].lower()
        return json.dumps(sorted(n for n, c in notes.items() if q in c.lower() or q in n.lower()))
    if name == "web_search":
        q = args["query"].lower()
        urls = sorted({u for k, u in SEARCH_INDEX.items() if k in q})
        return json.dumps([{"title": u.rsplit("/", 1)[1].replace("-", " "), "url": u} for u in urls]) if urls else "[]"
    if name == "web_fetch":
        return WEB.get(args["url"], "error: 404 not found")
    raise KeyError(name)


def has(text, *words):
    return all(w.lower() in (text or "").lower() for w in words)


def called(trace, *names):
    done = [t["name"] for t in trace if t["valid"]]
    return all(n in done for n in names)


TASKS = [
    {"id": "1-save", "steps": 1,
     "prompt": "Save a note called places/brakkow that says Brakkow is a hill town known for its 7 bell towers.",
     "check": lambda notes, trace, answer: has(notes.get("places/brakkow"), "7", "bell")},
    {"id": "2-recall", "steps": 2,
     "prompt": "Look in my notes and tell me what Mirelle carries. I don't remember which note it is in.",
     "check": lambda notes, trace, answer: has(answer, "spyglass") and called(trace, "note_read")},
    {"id": "3-web-to-note", "steps": 3,
     "prompt": "Search the web for what bell bronze is made of, read the page, and save the copper and tin percentages in a note called research/bell-bronze.",
     "check": lambda notes, trace, answer: has(notes.get("research/bell-bronze"), "78", "22") and called(trace, "web_search", "web_fetch")},
    {"id": "4-combine", "steps": 4,
     "prompt": "List my notes, read the two character notes, then write a note called scenes/meeting with one sentence where the two characters meet. It must mention both of their towns.",
     "check": lambda notes, trace, answer: has(notes.get("scenes/meeting"), "Quillhaven", "Brakkow") and called(trace, "note_list", "note_read")},
    {"id": "5-update", "steps": 5,
     "prompt": "Find the note about Quillhaven, then look up on the web what lighthouses burned before electric light, and add that fact to the Quillhaven note. Keep everything the note already says.",
     "check": lambda notes, trace, answer: has(notes.get("places/quillhaven"), "Tide Hall", "3 lighthouses", "colza") and called(trace, "web_fetch")},
]


def post(url, payload, timeout=900):
    req = urllib.request.Request(url, json.dumps(payload).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def run_task(base, task, thinking, seed, max_turns=12):
    notes = dict(SEED_NOTES)
    trace, answer, error = [], "", None
    messages = [
        {"role": "system", "content": "You are a writing assistant with a notes store and web access. Use the tools to do what is asked, then reply briefly."},
        {"role": "user", "content": task["prompt"]},
    ]
    for _ in range(max_turns):
        try:
            resp = post(base + "/v1/chat/completions", {
                "messages": messages, "tools": TOOL_SPECS, "temperature": 0.6, "seed": seed, "max_tokens": 3000,
                "chat_template_kwargs": {"enable_thinking": thinking == "on"}})
        except Exception as e:  # server-side template or parser failure
            error = f"{type(e).__name__}: {e}"
            if hasattr(e, "read"):
                error += " " + e.read().decode(errors="replace")[:300]
            break
        msg = resp["choices"][0]["message"]
        calls = msg.get("tool_calls") or []
        # The reasoning must go back with the turn: Qwen's template expects it between tool
        # calls, and without it the final answer lands in reasoning_content with empty content.
        turn = {"role": "assistant", "content": msg.get("content") or ""}
        if msg.get("reasoning_content"):
            turn["reasoning_content"] = msg["reasoning_content"]
        if calls:
            turn["tool_calls"] = calls
        messages.append(turn)
        if not calls:
            answer = msg.get("content") or ""
            break
        for call in calls:
            name = call["function"]["name"]
            entry = {"name": name, "valid": True}
            try:
                arguments = call["function"]["arguments"]
                arguments = json.loads(arguments) if isinstance(arguments, str) else arguments
                result = run_tool(name, arguments, notes)
            except Exception as e:
                entry["valid"] = False
                result = f"error: invalid tool call ({type(e).__name__}: {e})"
            trace.append(entry)
            messages.append({"role": "tool", "tool_call_id": call.get("id", ""), "content": result})
    passed = error is None and bool(task["check"](notes, trace, answer))
    return {"task": task["id"], "steps": task["steps"], "passed": passed, "calls": len(trace),
            "invalid_calls": sum(not t["valid"] for t in trace), "tools_used": [t["name"] for t in trace],
            "error": error, "answer": answer.strip()[:160]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8080")
    ap.add_argument("--label", required=True)
    ap.add_argument("--thinking", choices=["on", "off"], default="off")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    out_path = args.out or f"results/toolcall.{args.label}.jsonl"
    passed = total = invalid = 0
    with open(out_path, "a") as out:
        for task in TASKS:
            wins = 0
            for run in range(args.runs):
                row = run_task(args.base, task, args.thinking, seed=100 + run)
                row.update(label=args.label, thinking=args.thinking, run=run)
                out.write(json.dumps(row) + "\n")
                out.flush()
                wins += row["passed"]
                invalid += row["invalid_calls"]
                if row["error"]:
                    print(f"    error: {row['error'][:200]}")
            passed += wins
            total += args.runs
            print(f"  {task['id']:<14} {wins}/{args.runs} passed")
    print(f"{args.label} thinking={args.thinking}: {passed}/{total} tasks passed, {invalid} invalid tool calls")


if __name__ == "__main__":
    main()
