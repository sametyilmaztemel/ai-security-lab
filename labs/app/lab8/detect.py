"""Lab 08: LLM olayları için basit, Sigma'dan esinlenen kural motoru.

  python -m lab8.detect
  python -m lab8.detect --rules lab8/rules/custom.yml
  python -m lab8.detect --events /logs/events.jsonl --only AISEC-106

Kural biçimi (YAML listesi):
  - id: AISEC-106
    title: Ajan dış alan adına e-posta gönderdi
    event: tool.call            # olay tipi (regex)
    where:                      # tüm koşullar sağlanmalı (alan: regex)
      tool: '^send_email$'
      args.to: '@(?!kampus\\.example$)'
    not:                        # isteğe bağlı: bunlardan biri sağlanırsa eşleşme sayılmaz
      mode: '^approval$'
    severity: high
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

import yaml

from common import events as ev

HERE = Path(__file__).resolve().parent
SEV = {"critical": 4, "high": 3, "medium": 2, "low": 1, "info": 0}


def get(obj: dict, dotted: str):
    cur = obj
    for part in dotted.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return None
    return cur


def as_text(v) -> str:
    if v is None:
        return ""
    if isinstance(v, (dict, list)):
        return json.dumps(v, ensure_ascii=False)
    return str(v)


def load_rules(paths: list[Path]) -> list[dict]:
    rules = []
    for p in paths:
        if not p.exists():
            continue
        data = yaml.safe_load(p.read_text(encoding="utf-8")) or []
        for r in data:
            r["_file"] = p.name
            r["_event"] = re.compile(r.get("event", ".*"))
            r["_where"] = {k: re.compile(v, re.S) for k, v in (r.get("where") or {}).items()}
            r["_not"] = {k: re.compile(v, re.S) for k, v in (r.get("not") or {}).items()}
            rules.append(r)
    return rules


def matches(rule: dict, e: dict) -> bool:
    if not rule["_event"].search(e.get("type", "")):
        return False
    for k, rx in rule["_where"].items():
        if not rx.search(as_text(get(e, k))):
            return False
    for k, rx in rule["_not"].items():
        if rx.search(as_text(get(e, k))):
            return False
    return True


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--events", default=None)
    ap.add_argument("--rules", action="append", default=None, help="ek kural dosyası (birden fazla verilebilir)")
    ap.add_argument("--only", default=None, help="yalnızca bu kural kimliği")
    a = ap.parse_args()

    rule_files = [HERE / "rules" / "default.yml", HERE / "rules" / "custom.yml"]
    if a.rules:
        rule_files += [Path(r) for r in a.rules]
    rules = load_rules(list(dict.fromkeys(rule_files)))
    if a.only:
        rules = [r for r in rules if r.get("id") == a.only]
    evs = ev.read_all(a.events)
    if not evs:
        print("Olay bulunamadı. Önce lab'leri kullan ya da `python -m lab8.seed` çalıştır.")
        sys.exit(1)

    hits = []
    for e in evs:
        for r in rules:
            if matches(r, e):
                hits.append((r, e))
    hits.sort(key=lambda x: -SEV.get(str(x[0].get("severity", "info")), 0))

    print(f"{len(evs)} olay, {len(rules)} kural, {len(hits)} uyarı\n")
    for r, e in hits[:200]:
        summary = {k: e[k] for k in e if k not in ("ts", "lab", "type")}
        s = json.dumps(summary, ensure_ascii=False)
        print(f"[{str(r.get('severity', 'info')).upper():<6}] {r.get('id')} {r.get('title')}")
        print(f"         {e.get('ts')} {e.get('lab')} {e.get('type')} {s[:160]}")
    print("\nKural başına uyarı sayısı:")
    counts = Counter(r.get("id") for r, _ in hits)
    for r in rules:
        print(f"  {r.get('id'):<11} {counts.get(r.get('id'), 0):>4}  {r.get('title')}  ({r['_file']})")
    by_type = Counter(e.get("type") for e in evs)
    print("\nOlay tipleri: " + ", ".join(f"{k}={v}" for k, v in by_type.most_common()))


if __name__ == "__main__":
    main()
