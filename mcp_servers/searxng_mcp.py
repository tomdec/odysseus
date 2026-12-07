#!/usr/bin/env python3
"""Stdio MCP server exposing the local SearXNG instance as a web search tool.

Wired into the `claude` container via `claude --mcp-config` (see
Dockerfile.claude) so Claude Code searches through the same SearXNG
instance the odysseus app uses, instead of Anthropic's server-side
WebSearch (unavailable when running through an Ollama proxy).

Stdlib only — no MCP SDK, no HTTP library — so it runs in the minimal
claude image with just `python3` installed.
"""
import json
import os
import sys
import urllib.parse
import urllib.request

SEARXNG_URL = os.environ.get("SEARXNG_URL", "http://searxng:8080").rstrip("/")
TIMEOUT = 30

TOOLS = [{
    "name": "web_search",
    "description": (
        "Search the web via the local SearXNG metasearch instance "
        "(DuckDuckGo/Brave/Google aggregated). Use this for web search."
    ),
    "inputSchema": {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "Search query"},
            "max_results": {"type": "integer", "default": 8, "maximum": 20},
            "engines": {
                "type": "string",
                "description": "Optional comma-separated engine list, e.g. \"duckduckgo,brave\"",
            },
            "time_range": {
                "type": "string",
                "enum": ["day", "week", "month", "year"],
                "description": "Optional recency filter",
            },
        },
        "required": ["query"],
    },
}]


def do_search(args):
    query = (args.get("query") or "").strip()
    if not query:
        raise ValueError("query is required")

    params = {"q": query, "format": "json"}
    engines = (args.get("engines") or "duckduckgo").strip()
    params["engines"] = engines
    if args.get("time_range"):
        params["time_range"] = args["time_range"]

    url = f"{SEARXNG_URL}/search?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": "odysseus-claude-mcp/1.0"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        data = json.load(resp)

    results = data.get("results", [])[: max(1, min(int(args.get("max_results", 8)), 20))]
    if not results:
        return f"No results for: {query}"

    lines = [f"Results for: {query}", ""]
    for i, r in enumerate(results, 1):
        lines.append(f"{i}. {r.get('title') or '(untitled)'}")
        lines.append(f"   {r.get('url')}")
        content = (r.get("content") or "").strip()
        if content:
            lines.append(f"   {content}")
        engines = r.get("engines") or []
        if engines:
            lines.append(f"   engines: {', '.join(engines)}")
        lines.append("")
    return "\n".join(lines).rstrip()


def respond(payload):
    sys.stdout.write(json.dumps(payload) + "\n")
    sys.stdout.flush()


def error_result(mid, message):
    respond({"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": message}})


def handle(msg):
    if "id" not in msg:
        return  # notification (e.g. notifications/initialized)

    mid = msg["id"]
    method = msg.get("method")

    if method == "initialize":
        params = msg.get("params", {})
        respond({
            "jsonrpc": "2.0",
            "id": mid,
            "result": {
                "protocolVersion": params.get("protocolVersion", "2025-06-18"),
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "searxng-search", "version": "1.0.0"},
            },
        })
    elif method == "ping":
        respond({"jsonrpc": "2.0", "id": mid, "result": {}})
    elif method == "tools/list":
        respond({"jsonrpc": "2.0", "id": mid, "result": {"tools": TOOLS}})
    elif method == "tools/call":
        params = msg.get("params", {}) or {}
        if params.get("name") != "web_search":
            error_result(mid, f"Unknown tool: {params.get('name')}")
            return
        try:
            text = do_search(params.get("arguments", {}) or {})
            respond({
                "jsonrpc": "2.0",
                "id": mid,
                "result": {"content": [{"type": "text", "text": text}], "isError": False},
            })
        except Exception as exc:  # surface failures as tool errors, not crashes
            respond({
                "jsonrpc": "2.0",
                "id": mid,
                "result": {
                    "content": [{"type": "text", "text": f"SearXNG search failed: {exc}"}],
                    "isError": True,
                },
            })
    else:
        error_result(mid, f"Method not found: {method}")


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            handle(json.loads(line))
        except json.JSONDecodeError:
            error_result(None, "Invalid JSON")


if __name__ == "__main__":
    main()
