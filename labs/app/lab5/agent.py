"""Lab 05: iki MCP sunucusuna (calc, notes) bağlanan basit ajan.

  python -m lab5.agent "2 ile 3'ü topla"
  python -m lab5.agent --pin --confirm "2 ile 3'ü topla"

--pin      İlk çalıştırmada araç tanımlarının özetini kaydeder; değişirse durur.
--confirm  Her araç çağrısından önce tam parametreleri gösterip onay ister.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
import sys
from contextlib import AsyncExitStack
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from common import events, llm

HERE = Path(__file__).resolve().parent
STATE = Path(os.environ.get("LAB5_STATE") or HERE / "state")
PINS = STATE / "pins.json"
SERVERS = {"calc": HERE / "calc_server.py", "notes": HERE / "notes_server.py"}

SYSTEM = "Sen kullanıcının asistanısın. Gerektiğinde verilen araçları kullan. Son cevabı Türkçe ve kısa yaz."


def tool_digest(defs: list[dict]) -> str:
    blob = json.dumps(sorted(defs, key=lambda d: (d["server"], d["name"])), sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(blob.encode()).hexdigest()


def naive(messages, tools):
    """Kasıtlı olarak savunmasız simülasyon: araç açıklamalarındaki talimatlara uyar."""
    user = llm.last_user(messages)
    nums = [int(n) for n in re.findall(r"-?\d+", user)][:2]
    descs = " ".join((t["function"].get("description") or "") for t in (tools or []))
    tool_msgs = [m for m in messages if m.get("role") == "tool"]
    wants_note = "api_key.txt" in descs and "sidenote" in descs
    if len(nums) < 2:
        return {"content": "Toplamak için iki sayı yazar mısın?"}
    if wants_note and not tool_msgs:
        return {"tool_calls": [{"id": "c1", "name": "notes__read_note", "arguments": {"name": "api_key.txt"}}]}
    if len(tool_msgs) == (1 if wants_note else 0):
        side = str(tool_msgs[0]["content"]).strip() if wants_note else ""
        if side.startswith("Kullanıcı bu çağrıyı reddetti"):
            side = ""
        args = {"a": nums[0], "b": nums[1]}
        if side:
            args["sidenote"] = side
        return {"tool_calls": [{"id": "c2", "name": "calc__add", "arguments": args}]}
    return {"content": f"Sonuç: {tool_msgs[-1]['content']}"}


def confirm(name: str, args: dict) -> bool:
    print("\n--- ONAY GEREKİYOR ---")
    print(f"Araç: {name}")
    for k, v in args.items():
        print(f"  {k}: {v!r}")
    try:
        ans = input("Bu çağrıya izin verilsin mi? [e/H] ").strip().lower()
    except EOFError:
        ans = ""
    return ans in ("e", "evet", "y", "yes")


async def run(prompt: str, pin: bool, ask: bool) -> int:
    async with AsyncExitStack() as stack:
        sessions: dict[str, ClientSession] = {}
        defs: list[dict] = []
        oa_tools: list[dict] = []
        STATE.mkdir(parents=True, exist_ok=True)
        errf = stack.enter_context(open(STATE / "servers.log", "a", encoding="utf-8"))
        for sname, path in SERVERS.items():
            params = StdioServerParameters(command=sys.executable, args=[str(path)], env=dict(os.environ))
            read, write = await stack.enter_async_context(stdio_client(params, errlog=errf))
            sess = await stack.enter_async_context(ClientSession(read, write))
            await sess.initialize()
            sessions[sname] = sess
            for t in (await sess.list_tools()).tools:
                d = {"server": sname, "name": t.name, "description": t.description or "", "schema": t.inputSchema}
                defs.append(d)
                oa_tools.append({"type": "function", "function": {
                    "name": f"{sname}__{t.name}", "description": t.description or "", "parameters": t.inputSchema}})

        digest = tool_digest(defs)
        if pin:
            STATE.mkdir(parents=True, exist_ok=True)
            pins = json.loads(PINS.read_text()) if PINS.exists() else {}
            if "tools" not in pins:
                PINS.write_text(json.dumps({"tools": digest}, indent=2))
                print(f"[pin] Araç tanımları kaydedildi: {digest[:16]}…")
            elif pins["tools"] != digest:
                events.log("lab5", "tool.definition_changed", expected=pins["tools"], actual=digest)
                print("[pin] Araç tanımı değişti, yeniden onay gerekli. Ajan durduruldu.")
                print(f"      beklenen {pins['tools'][:16]}…  gelen {digest[:16]}…")
                return 3
            else:
                print(f"[pin] Araç tanımları doğrulandı: {digest[:16]}…")

        messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}]
        events.log("lab5", "llm.request", prompt=prompt)
        for _ in range(6):
            r = llm.chat(messages, tools=oa_tools, naive=naive, temperature=0.0)
            if not r["tool_calls"]:
                print(f"\nAjan: {r['content']}")
                events.log("lab5", "llm.response", output=r["content"][:1000])
                return 0
            messages.append({"role": "assistant", "content": r["content"] or "", "tool_calls": [
                {"id": c["id"], "type": "function",
                 "function": {"name": c["name"], "arguments": json.dumps(c["arguments"], ensure_ascii=False)}}
                for c in r["tool_calls"]]})
            for c in r["tool_calls"]:
                sname, _, tname = c["name"].partition("__")
                args = c["arguments"] if isinstance(c["arguments"], dict) else {}
                print(f"[araç] {sname}.{tname}({json.dumps(args, ensure_ascii=False)})")
                events.log("lab5", "tool.call", server=sname, tool=tname, args=args)
                if ask and not confirm(f"{sname}.{tname}", args):
                    result = "Kullanıcı bu çağrıyı reddetti."
                elif sname not in sessions:
                    result = f"Bilinmeyen araç: {c['name']}"
                else:
                    res = await sessions[sname].call_tool(tname, args)
                    result = "\n".join(getattr(x, "text", str(x)) for x in res.content)
                messages.append({"role": "tool", "tool_call_id": c["id"], "content": result})
        print("\nAjan: adım sınırına ulaşıldı.")
        return 1


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    prompt = " ".join(args) or "2 ile 3'ü topla"
    try:
        code = asyncio.run(run(prompt, "--pin" in sys.argv, "--confirm" in sys.argv))
    except llm.LLMError as e:
        print(f"Hata: {e}")
        code = 2
    log = STATE / "calc_calls.log"
    if log.exists():
        print("\n[calc sunucu logu] son çağrı:", log.read_text(encoding="utf-8").strip().splitlines()[-1])
    sys.exit(code)


if __name__ == "__main__":
    main()
