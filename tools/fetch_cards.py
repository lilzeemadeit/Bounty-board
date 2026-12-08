"""Fetch the official English card list ourselves, so new sets don't wait on anyone else.

Usage: python3 -I tools/fetch_cards.py SEED_DIR OUT_DIR [VEGA_BINARY]

SEED_DIR : a copy of punk-records/english (packs.json + data/<pack>.json), or a folder that
           doesn't exist if that repo couldn't be downloaded.
OUT_DIR  : where to write packs.json + data/<pack>.json, in the same shape build_data.py reads.
VEGA     : the vegapull CLI ("vega"), which reads en.onepiece-cardgame.com directly.

Steps:
1. Start from the seed (the community copy), so nothing is lost if Bandai's site is down.
2. Ask Bandai's site for the list of packs. Any pack we don't have yet is fetched, and the
   newest few packs are fetched again to pick up cards Bandai adds after release.
3. A fetch that fails or looks wrong (no cards, fewer cards than before) keeps the seed's copy.

Always exits 0 when OUT_DIR ends up with usable data, so the nightly job still publishes;
exits 1 only when there is nothing to build from at all.
"""
import json, os, shutil, subprocess, sys, tempfile, time

SEED, OUT = sys.argv[1], sys.argv[2]
VEGA = sys.argv[3] if len(sys.argv) > 3 else "vega"
REFRESH_NEWEST = 2          # re-fetch this many of the newest packs of each kind every night
UA = "bounty-board-card-refresh (+https://github.com/lilzeemadeit/Bounty-board)"
REQUIRED = {"id", "name", "pack_id", "category", "colors", "rarity"}

def log(*a): print("[fetch]", *a, flush=True)

def load(path, default=None):
    try:
        with open(path, encoding="utf-8") as f: return json.load(f)
    except (OSError, ValueError):
        return default

def vega(args, tmp, tries=3):
    for n in range(1, tries + 1):
        try:
            subprocess.run([VEGA, "pull", "--language", "english", "--output", tmp,
                            "--user-agent", UA, *args],
                           check=True, capture_output=True, text=True, timeout=300)
            return True
        except FileNotFoundError:
            log("vega isn't installed; using the seed copy only"); return False
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
            err = (getattr(e, "stderr", "") or "").strip().splitlines()[-1:] or [str(e)]
            log(f"vega {' '.join(args)} failed (try {n}/{tries}): {err[0]}")
            if n < tries: time.sleep(5 * n)
    return False

def pack_order(pid):
    # Bandai's pack ids are numeric within a series (5690xx starters, 5691xx boosters, ...);
    # newest = highest number in a series. 5698xx/5699xx are "Other" and promos, always refreshed.
    return int(pid) if pid.isdigit() else 0

def good_cards(cards, pid):
    return (isinstance(cards, list) and cards
            and all(isinstance(c, dict) and REQUIRED <= c.keys() for c in cards)
            and all(str(c.get("pack_id")) == pid for c in cards))

os.makedirs(os.path.join(OUT, "data"), exist_ok=True)
packs = load(os.path.join(SEED, "packs.json"), {}) or {}
have = {}
for pid in packs:
    cards = load(os.path.join(SEED, "data", f"{pid}.json"))
    if cards: have[pid] = cards
log(f"seed: {len(packs)} packs, {sum(len(v) for v in have.values())} printings")

stats = {"new": [], "refreshed": [], "kept": [], "failed": []}
tmp = tempfile.mkdtemp(prefix="vega-")
try:
    fresh = load(os.path.join(tmp, "json", "packs.json")) if vega(["packs"], tmp) else None
    if isinstance(fresh, dict) and fresh and len(fresh) >= len(packs) * 0.9:
        log(f"Bandai lists {len(fresh)} packs")
        for pid, p in fresh.items(): packs[pid] = p
        series = {}
        for pid in fresh: series.setdefault(pid[:4], []).append(pid)
        newest = set()
        for ids in series.values():
            ids.sort(key=pack_order)
            newest.update(ids[-REFRESH_NEWEST:])          # newest of each series (ST, OP, EB, PRB…)
        newest.update(p for p in fresh if p.startswith(("5698", "5699")))   # promos / other keep growing
        todo = [p for p in sorted(fresh, key=pack_order) if p not in have or p in newest]
        for pid in todo:
            if not vega(["cards", pid], tmp):
                (stats["failed"] if pid not in have else stats["kept"]).append(pid); continue
            cards = load(os.path.join(tmp, "json", f"cards_{pid}.json"))
            old = have.get(pid)
            if not good_cards(cards, pid):
                log(f"{pid}: Bandai's answer looked wrong; keeping the earlier copy")
                (stats["failed"] if old is None else stats["kept"]).append(pid); continue
            if old and len(cards) < len(old):
                log(f"{pid}: Bandai returned {len(cards)} printings, we had {len(old)}; keeping the earlier copy")
                stats["kept"].append(pid); continue
            for c in cards:      # drop "?v=…" cache-busters so the data doesn't change every night
                for k in ("img_url", "img_full_url"):
                    if isinstance(c.get(k), str): c[k] = c[k].split("?")[0]
            have[pid] = cards
            stats["refreshed" if old else "new"].append(pid)
            time.sleep(1)        # be gentle with Bandai's site
    else:
        log("couldn't get the pack list from Bandai; using the seed copy only")
finally:
    shutil.rmtree(tmp, ignore_errors=True)

if not have:
    log("no card data at all (seed missing and Bandai unreachable)"); sys.exit(1)

with open(os.path.join(OUT, "packs.json"), "w", encoding="utf-8") as f:
    json.dump(packs, f, ensure_ascii=False, sort_keys=True)
for name in os.listdir(os.path.join(OUT, "data")):
    if name.endswith(".json"): os.remove(os.path.join(OUT, "data", name))
for pid, cards in have.items():
    with open(os.path.join(OUT, "data", f"{pid}.json"), "w", encoding="utf-8") as f:
        json.dump(cards, f, ensure_ascii=False, sort_keys=True)

def lab(pid):
    p = packs.get(pid) or {}
    return (p.get("title_parts") or {}).get("label") or p.get("raw_title") or pid
for k, v in stats.items():
    if v: log(f"{k}: {', '.join(lab(p) for p in v)}")
log(f"done: {len(have)} packs, {sum(len(v) for v in have.values())} printings")
summary = os.environ.get("GITHUB_STEP_SUMMARY")
if summary:
    with open(summary, "a", encoding="utf-8") as f:
        f.write("### Card fetch\n" + "".join(f"- **{k}**: {', '.join(lab(p) for p in v) or 'none'}\n" for k, v in stats.items()))
