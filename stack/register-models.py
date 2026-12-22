#!/usr/bin/env python3
"""Register the model presets in Open WebUI with web search on by default and a short tool list.

Open WebUI only applies per-model defaults to models it has a saved record for, so this
creates (or updates) a record for each llama-server preset name. It also sets the user
setting "web search: always", which is what the chat page actually reads. Run once after
`docker compose up -d`; safe to run again. Standard library only.
"""
import json
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:3000"
PRESETS = {
    "fast": "Qwen3.5-9B abliterated (default, fully on GPU)",
    "stock": "Qwen3.5-9B as released (for comparison)",
    "big": "Qwen3.6-35B-A3B (slower, experts in RAM)",
    "wild": "Gemma 4 E4B abliterated (low refusal)",
}
KEEP = {"notes", "web_search", "memory", "knowledge", "time"}
ALL_GROUPS = ["notes", "web_search", "memory", "knowledge", "time", "user_input", "visualizations", "artifacts",
              "automations", "calendar", "canvas", "channels", "chats", "code_interpreter", "files",
              "image_generation", "models", "notifications", "skills", "subagents", "tasks", "todos", "tools",
              "users", "video_generation"]
META = {
    "defaultFeatureIds": ["web_search"],
    "builtinTools": {g: g in KEEP for g in ALL_GROUPS},
    "capabilities": {"web_search": True, "builtin_tools": True, "citations": True, "status_updates": True,
                     "image_generation": False, "code_interpreter": False, "vision": False},
}


def call(path, payload=None, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(BASE + path, json.dumps(payload).encode() if payload is not None else None, headers)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:300]


_, auth = call("/api/v1/auths/signin", {"email": "", "password": ""})   # WEBUI_AUTH=False: local admin
token = auth["token"]
for model_id, name in PRESETS.items():
    record = {"id": model_id, "name": name, "base_model_id": None, "is_active": True,
              "meta": dict(META, description=name), "params": {"function_calling": "native"},
              "access_grants": [], "access_control": None}
    status, body = call("/api/v1/models/create", record, token)
    if status != 200:
        status, body = call(f"/api/v1/models/model/update?id={model_id}", record, token)
    print(model_id, "->", status, "" if status == 200 else body)

# The chat page only starts with web search enabled when this user setting is "always".
_, settings = call("/api/v1/users/user/settings", token=token)
settings = settings if isinstance(settings, dict) else {}
settings.setdefault("ui", {})["webSearch"] = "always"
status, body = call("/api/v1/users/user/settings/update", settings, token)
print("user setting webSearch=always ->", status, "" if status == 200 else body)
