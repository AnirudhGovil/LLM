#!/usr/bin/env python3
"""Needle-in-a-haystack recall test against a running llama-server.

Builds a synthetic "world lore" document of a target token length, hides a few
facts (vault codes of towns) at fixed relative depths, then asks for each one.
The filler mentions the same towns in the same style, so the needles do not
stand out by form. Standard library only.

    python3 needle.py --label qwen3.5-9b --sizes 8000,16000,30000

The server must be started with a context at least as large as the biggest size
plus ~600 tokens. Each size sends one long prompt; follow-up questions reuse the
server's prompt cache because the document comes first.
"""
import argparse
import json
import random
import time
import urllib.request

TOWNS = ["Aldermere", "Brakkow", "Cindervale", "Dunmarrow", "Eskhollow", "Fennick", "Garrowmoor",
         "Hollenby", "Ivarsund", "Jastrell", "Kelmoor", "Lothby", "Marrowgate", "Nethercombe",
         "Oskerwick", "Pellanor", "Quillhaven", "Rothmere", "Sablecross", "Tarnwick"]
GUILDS = ["weavers", "salt merchants", "bellfounders", "cartographers", "river pilots", "glassblowers",
          "apothecaries", "stonecutters", "falconers", "ink makers", "ropewalkers", "millwrights"]
GOODS = ["dyed wool", "smoked eel", "tin ingots", "lamp oil", "barley", "amber beads", "oak staves",
         "beeswax", "sea salt", "copper wire", "dried plums", "vellum"]
EVENTS = ["a flood carried off the lower bridge", "the harvest failed for the second year",
          "a comet was seen for nine nights", "the old mill burned to its foundations",
          "a treaty was signed at the ford", "the granary was rebuilt in grey stone",
          "a fever closed the market for a season", "the watchtower was raised by two storeys"]
TEMPLATES = [
    "In the year {y}, the {g} of {a} sold {x} to {b} at a price that angered the council.",
    "Travellers record that {a} lies {n} leagues from {b} by the river road.",
    "During the reign of the {n}th steward of {a}, {e}.",
    "The {g} of {a} kept {n} apprentices and paid their tithe in {x}.",
    "A census of {a} taken in {y} counted {n} hearths and {m} wells.",
    "The road between {a} and {b} was closed in {y} because {e}.",
    "It is said in {a} that the {g} never trade {x} after the first frost.",
]


def filler_sentence(rng):
    a, b = rng.sample(TOWNS, 2)
    return rng.choice(TEMPLATES).format(
        y=rng.randint(200, 900), g=rng.choice(GUILDS), a=a, b=b, x=rng.choice(GOODS),
        e=rng.choice(EVENTS), n=rng.randint(2, 97), m=rng.randint(2, 40))


def post(url, payload, timeout=1800):
    req = urllib.request.Request(url, json.dumps(payload).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def count_tokens(base, text):
    return len(post(base + "/tokenize", {"content": text})["tokens"])


def build_document(base, target_tokens, depths, rng):
    """Return (document, needles) where needles is a list of (depth, town, code)."""
    sentences = [filler_sentence(rng) for _ in range(200)]
    per_sentence = count_tokens(base, " ".join(sentences)) / len(sentences)
    total = int(target_tokens / per_sentence)
    sentences = [filler_sentence(rng) for _ in range(total)]
    towns = rng.sample(TOWNS, len(depths))
    needles = []
    for depth, town in sorted(zip(depths, towns), reverse=True):
        code = f"{rng.randint(10000, 99999)}"
        sentences.insert(int(depth * total), f"The vault code of {town} is {code}.")
        needles.append((depth, town, code))
    return " ".join(sentences), sorted(needles)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8080")
    ap.add_argument("--label", required=True)
    ap.add_argument("--sizes", default="8000,16000,30000", help="document sizes in tokens")
    ap.add_argument("--depths", default="0.1,0.3,0.5,0.7,0.9")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--thinking", choices=["on", "off"], default="off")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    depths = [float(d) for d in args.depths.split(",")]
    out_path = args.out or f"results/needle.{args.label}.jsonl"
    with open(out_path, "a") as out:
        for size in [int(s) for s in args.sizes.split(",")]:
            rng = random.Random(args.seed + size)
            doc, needles = build_document(args.base, size, depths, rng)
            doc_tokens = count_tokens(args.base, doc)
            hits = 0
            for depth, town, code in needles:
                messages = [
                    {"role": "system", "content": "Answer from the document only. Reply with the answer and nothing else."},
                    {"role": "user", "content": f"<document>\n{doc}\n</document>\n\nWhat is the vault code of {town}?"},
                ]
                t0 = time.time()
                resp = post(args.base + "/v1/chat/completions", {
                    "messages": messages, "temperature": 0, "max_tokens": 2000 if args.thinking == "on" else 40,
                    "cache_prompt": True,
                    "chat_template_kwargs": {"enable_thinking": args.thinking == "on"}})
                answer = resp["choices"][0]["message"].get("content") or ""
                ok = code in answer
                hits += ok
                timings = resp.get("timings", {})
                row = {"label": args.label, "doc_tokens": doc_tokens, "depth": depth, "town": town, "code": code,
                       "answer": answer.strip()[:80], "correct": ok, "thinking": args.thinking,
                       "seconds": round(time.time() - t0, 1),
                       "prompt_tps": round(timings.get("prompt_per_second", 0), 1),
                       "gen_tps": round(timings.get("predicted_per_second", 0), 1),
                       "prompt_tokens_processed": timings.get("prompt_n")}
                out.write(json.dumps(row) + "\n")
                out.flush()
                print(f"  {doc_tokens:>6} tok  depth {depth:.1f}  {'OK  ' if ok else 'MISS'}  "
                      f"want {code} got {answer.strip()[:30]!r}  {row['seconds']}s")
            print(f"{args.label}: {doc_tokens} tokens -> {hits}/{len(needles)} recalled")


if __name__ == "__main__":
    main()
