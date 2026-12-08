"""Build the zero-DON defense reference: every 0-cost Event, what each of its effects does
for a defender who has no active DON!!, and which Leaders can use it.

Input : tools/cards.json (built by build_data.py from the official English card list)
Output: data/zero-cost-events.json and docs/zero-cost-events.md

Each card's effects are reviewed by hand in REVIEWED below. The script checks that the
card text still matches what was reviewed and stops if a 0-cost Event is new or changed,
so a nightly card refresh can't silently put unreviewed cards into the reference.

Run: python3 tools/build_counter_events.py
"""
import json, os, re, sys, hashlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARDS = os.path.join(ROOT, "tools", "cards.json")
OUT_JSON = os.path.join(ROOT, "data", "zero-cost-events.json")
OUT_MD = os.path.join(ROOT, "docs", "zero-cost-events.md")

ANY = "any"
NONE = "none"

def trash_counter(power=3000):
    """The common '[Counter] You may trash 1 card from your hand: +3000' effect."""
    return dict(timing="Counter", role="defense", kind="power", amount=power, duration="battle",
                cost={"trashFromHand": 1}, needsDon=False, zeroDon=True,
                target={"leader": ANY, "characters": ANY}, lock=None,
                handCards=2, netHandCards=2,
                note="Costs 2 cards from hand: the Event and the card you trash. The trashed card can be any card, so a card with no Counter value (a big Character, an extra Event) turns into +1500 per card.")

def plus2000(target, lock, note):
    return dict(timing="Counter", role="defense", kind="power", amount=2000, duration="battle",
                cost={}, needsDon=False, zeroDon=True, target=target, lock=lock,
                handCards=1, netHandCards=1, note=note)

def main_eff(summary, needsDon, lock=None, role="offense"):
    return dict(timing="Main", role=role, summary=summary, needsDon=needsDon, zeroDon=not needsDon,
                lock=lock, note="Main-phase only: can't be used while defending.")

def trig(summary, role, lock=None):
    return dict(timing="Trigger", role=role, summary=summary, needsDon=False, zeroDon=True, lock=lock,
                note="Only when revealed from Life as damage is dealt; free, never costs a card from hand.")

RAY = {"leader": {"name": "Silvers Rayleigh"}, "characters": ANY}
RAY_LOCK = {"what": "Protecting the Leader", "needs": {"name": "Silvers Rayleigh"},
            "text": "Only a [Silvers Rayleigh] Leader can get the +2000; with any other Leader it can only save a Character."}
ENEL = {"leader": {"name": "Enel"}, "characters": {"name": "Enel"}}
ENEL_LOCK = {"what": "Whole Counter effect", "needs": {"name": "Enel"},
             "text": "Only [Enel] cards: an [Enel] Leader, or an [Enel] Character on your field."}
ROCKS = {"leader": {"typeInc": "Rocks Pirates"}, "characters": {"typeInc": "Rocks Pirates"}}
ROCKS_LOCK = {"what": "Whole Counter effect", "needs": {"typeInc": "Rocks Pirates"},
              "text": 'Only cards whose type includes "Rocks Pirates" (this also matches "Former Rocks Pirates").'}

REVIEWED = {
 "OP02-068": [trash_counter(), trig("Return up to 1 Character with cost 2 or less to the owner's hand.", "removal")],
 "OP03-072": [trash_counter(), trig("Add up to 1 DON!! from your DON!! deck, set active.", "ramp")],
 "OP03-097": [trash_counter(), trig("Draw 1 card, then K.O. up to 1 opposing Character with cost 1 or less.", "removal+draw")],
 "OP04-016": [trash_counter(), trig("Give up to 1 opposing Leader or Character −3000 power this turn.", "defense")],
 "OP05-037": [trash_counter(), trig("Rest up to 1 opposing Character with cost 4 or less.", "defense")],
 "OP06-115": [trash_counter(), trig("At 0 Life: add up to 1 card from the top of your deck to Life, then trash 1 card from hand.", "defense")],
 "OP12-016": [main_eff("Give 2 active DON!! to your [Silvers Rayleigh]: opponent can't use [Blocker] when it attacks.", True, {"what": "Main effect", "needs": {"name": "Silvers Rayleigh"}, "text": "Needs a [Silvers Rayleigh] (Leader or Character) to give DON!! to."}),
              plus2000(RAY, RAY_LOCK, "+2000 to any of your Characters, or to a [Silvers Rayleigh] Leader.")],
 "OP12-017": [main_eff("Give 1 active DON!! to your [Silvers Rayleigh]: look at 4, add a red Event or a cost 3+ Character.", True, {"what": "Main effect", "needs": {"name": "Silvers Rayleigh"}, "text": "Needs a [Silvers Rayleigh] to give DON!! to."}, role="search")],
 "OP12-018": [dict(plus2000(RAY, RAY_LOCK, "+2000 to any of your Characters, or to a [Silvers Rayleigh] Leader. The follow-up (rest 1 DON!!: opponent's Leader and Characters −1000) needs an active DON!!, so it is off with no DON."),
                   extra={"summary": "Then you may rest 1 DON!!: opponent's Leader and all Characters −1000 this turn.", "needsDon": True, "zeroDon": False})],
 "OP12-019": [main_eff("Give 1 active DON!! to your [Silvers Rayleigh]: up to 1 Leader or Character +1000 this turn.", True, {"what": "Main effect", "needs": {"name": "Silvers Rayleigh"}, "text": "Needs a [Silvers Rayleigh] to give DON!! to."}),
              plus2000(RAY, RAY_LOCK, "+2000 to any of your Characters, or to a [Silvers Rayleigh] Leader.")],
 "OP13-076": [main_eff("Rest 5 DON!!: if you have DON!! given, an opposing Character −8000 this turn.", True), trash_counter()],
 "OP15-074": [main_eff("DON!! −1: if your Leader is [Enel], draw 1; then a Character of yours +2 cost.", True, {"what": "Main effect", "needs": {"leaderName": "Enel"}, "text": "Leader must be [Enel]."}, role="draw"),
              plus2000(ENEL, ENEL_LOCK, "+2000 to an [Enel] Leader or [Enel] Character only.")],
 "OP15-075": [main_eff("DON!! −1: if your Leader is [Enel], +1000 to a Leader/Character, then K.O. an opposing Character with 3000 power or less.", True, {"what": "Main effect", "needs": {"leaderName": "Enel"}, "text": "Leader must be [Enel]."}),
              plus2000(ENEL, ENEL_LOCK, "+2000 to an [Enel] Leader or [Enel] Character only.")],
 "OP15-076": [main_eff("DON!! −1: if your Leader is [Enel], draw 1, then an opposing Character −1000.", True, {"what": "Main effect", "needs": {"leaderName": "Enel"}, "text": "Leader must be [Enel]."}, role="draw"),
              plus2000(ENEL, ENEL_LOCK, "+2000 to an [Enel] Leader or [Enel] Character only.")],
 "OP15-077": [main_eff("DON!! −1: draw 1, then an opposing rested Character with 6000 power or less won't untap.", True, role="draw")],
 "OP15-078": [main_eff("DON!! −2: draw 1, then rest an opposing Character with 5000 power or less.", True, role="draw"),
              dict(timing="Counter", role="defense", kind="power", amount=1000, duration="battle", cost={}, needsDon=False, zeroDon=True,
                   target={"leader": ANY, "characters": ANY}, lock=None, handCards=1, netHandCards=0,
                   drawIf={"text": "if you have 6 or less DON!! cards on your field", "maxDonOnField": 6},
                   note="+1000 for 1 card, then draws 1 if you have 6 or less DON!! on your field (rested and given DON!! count). When it draws it costs 0 cards net. An [Enel] OP15-058 Leader's DON!! deck is only 6, so it always draws there.")],
 "OP15-096": [main_eff("Rest 1 DON!!: if your Leader has {Straw Hat Crew} type, trash 5 from the top of your deck.", True, {"what": "Main effect", "needs": {"leaderType": "Straw Hat Crew"}, "text": "Leader must have the {Straw Hat Crew} type."}, role="mill"), trash_counter()],
 "OP16-020": [main_eff("Rest 1 DON!! and reveal an 8000-power Character from hand: draw 1.", True, role="draw"), trash_counter()],
 "OP17-038": [main_eff("Rest 4 of your cards: rest up to 1 opposing Character.", False, role="offense"), trash_counter()],
 "OP17-055": [main_eff("Rest 1 DON!!: your [Rocks.D.Xebec] gains [Unblockable] this turn.", True, {"what": "Main effect", "needs": {"name": "Rocks.D.Xebec"}, "text": "Needs a [Rocks.D.Xebec] on your field."}),
              plus2000(ROCKS, ROCKS_LOCK, '+2000 to a Leader or Character whose type includes "Rocks Pirates" only.')],
 "OP17-056": [main_eff("Rest 5 DON!!: return a Character with cost 6 or less to the owner's hand.", True, role="removal"),
              plus2000(ROCKS, ROCKS_LOCK, '+2000 to a Leader or Character whose type includes "Rocks Pirates" only.')],
 "OP17-076": [trash_counter(), trig("DON!! −1: draw 2 cards.", "draw")],
 "OP18-059": [main_eff('Rest 1 DON!! and trash a "Baroque Works" card from hand: draw 2.', True, role="draw"), trash_counter()],
 "OP18-116": [trash_counter(), trig('If your Leader\'s type includes "CP", rest up to 1 opposing Character.', "defense", {"what": "Trigger", "needs": {"leaderTypeInc": "CP"}, "text": 'Leader\'s type must include "CP".'})],
 "EB04-009": [main_eff("Give 1 active DON!! to your [Silvers Rayleigh]: an opposing Character −2000 this turn.", True, {"what": "Main effect", "needs": {"name": "Silvers Rayleigh"}, "text": "Needs a [Silvers Rayleigh] to give DON!! to."}),
              plus2000(RAY, RAY_LOCK, "+2000 to any of your Characters, or to a [Silvers Rayleigh] Leader.")],
 "EB05-040": [main_eff("Return 1 active DON!! to your DON!! deck: if your Leader has {Donquixote Pirates} type, draw 3 and trash 1.", True, {"what": "Main effect", "needs": {"leaderType": "Donquixote Pirates"}, "text": "Leader must have the {Donquixote Pirates} type."}, role="draw"),
              dict(plus2000({"leader": ANY, "characters": NONE}, None, "+2000 to your Leader only (any Leader). Can't save a Character."))],
}

def text_hash(c):
    return hashlib.sha1((c["e"] + "|" + c["tr"]).encode()).hexdigest()[:10]

# Text hashes of the cards as reviewed on Dec 8, 2026; filled in by --accept.
HASHES_FILE = os.path.join(ROOT, "data", "zero-cost-events.reviewed.json")

def main():
    D = json.load(open(CARDS))
    meta, cards = D["meta"], D["cards"]
    permit, b4 = set(meta["stdPermitted"]), set(meta["stdBlock4"])
    min_block = meta.get("stdMinBlock", 2)
    def standard(c): return c["i"] in permit or c["i"] in b4 or c["b"] is None or c["b"] >= min_block
    zero = [c for c in cards if c["c"] == "E" and not c["k"]]
    hashes = json.load(open(HASHES_FILE)) if os.path.exists(HASHES_FILE) else {}
    if "--accept" in sys.argv:
        hashes = {c["i"]: text_hash(c) for c in zero if c["i"] in REVIEWED}
        json.dump(hashes, open(HASHES_FILE, "w"), indent=1, sort_keys=True)
    problems = []
    for c in zero:
        if c["i"] not in REVIEWED: problems.append(c["i"] + " is a new 0-cost Event: review it and add it to REVIEWED")
        elif hashes.get(c["i"]) != text_hash(c): problems.append(c["i"] + " text changed since review")
    for i in REVIEWED:
        if i not in {c["i"] for c in zero}: problems.append(i + " is no longer a 0-cost Event")
    if problems:
        print("\n".join(problems))
        # The nightly job keeps going so a ban or rotation still reaches the file; unreviewed cards are
        # written with needsReview and no effects until someone reviews them.
        if "--nightly" not in sys.argv: sys.exit(1)

    leaders = [c for c in cards if c["c"] == "L" and not c.get("ban")]
    def deck_ok(L, ev):
        rules = " ".join(L.get("ru", []))
        m = re.search(r"you can only include \{([^}]+)\} type cards", rules)
        if m and m.group(1) not in ev["t"]: return False
        if re.search(r"cannot include Events with a cost of (\d+) or more", rules):
            n = int(re.search(r"cannot include Events with a cost of (\d+) or more", rules).group(1))
            if 0 >= n: return False
        return bool(set(L["co"]) & set(ev["co"]))
    def matches(L, cond):
        if cond == ANY: return True
        if cond == NONE: return False
        if "name" in cond: return L["n"] == cond["name"]
        if "typeInc" in cond: return any(cond["typeInc"] in t for t in L["t"])
        return False
    def lref(L): return {"id": L["i"], "name": L["n"], "colors": L["co"], "block": L["b"]}
    def char_pool(cond, colors):
        """Legal Characters the target condition allows, in the given colors."""
        if cond in (ANY, NONE): return cond
        out = []
        for c in cards:
            if c["c"] != "C" or c.get("ban") or not standard(c) or not (set(c["co"]) & set(colors)): continue
            if ("name" in cond and c["n"] == cond["name"]) or ("typeInc" in cond and any(cond["typeInc"] in t for t in c["t"])):
                out.append(c["i"])
        return out

    out = []
    for c in zero:
        if c["i"] not in REVIEWED or hashes.get(c["i"]) != text_hash(c):
            out.append({"id": c["i"], "name": c["n"], "colors": c["co"], "block": c["b"], "standard": standard(c),
                        "banned": bool(c.get("ban")), "text": {"effect": c["e"], "trigger": c["tr"]},
                        "needsReview": True, "hasCounter": False, "effects": [], "users": {}})
            continue
        effs = REVIEWED[c["i"]]
        ok_std = [L for L in leaders if standard(L) and deck_ok(L, c)]
        ok_extra = [L for L in leaders if not standard(L) and deck_ok(L, c)]
        counter = next((e for e in effs if e["timing"] == "Counter"), None)
        users = {"standard": [lref(L) for L in ok_std], "extraOnly": [lref(L) for L in ok_extra]}
        if counter:
            t = counter["target"]
            prot = [L for L in ok_std if matches(L, t["leader"])]
            users["counterProtectsLeader"] = [L["i"] for L in prot]
            cl = []
            for L in ok_std:
                if L in prot: continue
                pool = char_pool(t["characters"], L["co"])
                if pool == ANY or (isinstance(pool, list) and pool):
                    cl.append({"id": L["i"], "characters": pool if isinstance(pool, list) else "any"})
            users["counterCharactersOnly"] = cl
            users["counterDead"] = [L["i"] for L in ok_std if L not in prot and L["i"] not in {x["id"] for x in cl}]
        out.append({
            "id": c["i"], "name": c["n"], "colors": c["co"], "types": c["t"], "set": c["s"], "block": c["b"],
            "standard": standard(c), "banned": bool(c.get("ban")),
            "text": {"effect": c["e"], "trigger": c["tr"]},
            "hasCounter": bool(counter),
            "zeroDonDefense": bool(counter and counter["zeroDon"]),
            "effects": effs, "users": users,
        })
    doc = {
        "about": "Every 0-cost Event in the official English card list, reviewed for what it does for a defender with no active DON!!. "
                 "Counter values are power added during one battle. handCards = cards that leave the hand to use it; netHandCards after any draw. "
                 "users.standard = non-banned Standard-legal Leaders whose colors (and deck rules) allow the card; extraOnly = rotated Leaders. "
                 "counterProtectsLeader = Leaders the Counter can pump; counterCharactersOnly = Leaders who can play it but can only pump Characters; counterDead = can play it, but nothing it can pump.",
        "cardsThrough": meta.get("through"), "reviewed": "2026-12-08",
        "cards": out,
        "leaderNotes": LEADER_NOTES,
    }
    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    json.dump(doc, open(OUT_JSON, "w"), indent=1, ensure_ascii=False)
    write_md(doc, {L["i"]: L for L in leaders})
    print(len(out), "cards written")

def write_md(doc, LB):
    C = doc["cards"]
    lines = ["# 0-cost Events with no DON!!: defense reference", "",
             f"Legality (ban list, block rotation and Bandai's exceptions) comes from `tools/cards.json`, built by `tools/build_data.py`. The nightly job rebuilds this file right after, so a ban or rotation shows up here the next morning; the Swing planner in the app checks legality live from the same card data.\n\nGenerated by `tools/build_counter_events.py` from `tools/cards.json` (cards through {doc['cardsThrough']}, reviewed {doc['reviewed']}). Data: `data/zero-cost-events.json`.", "",
             "With no active DON!!, the only Events a defender can play are 0-cost ones. Every one of them is listed here. Character cards in hand still give their printed Counter (+1000 / +2000) as usual; that needs no DON!! either.", "",
             "## The four kinds of 0-DON Counter Event", "",
             "| Kind | Power | Cards from hand | Power per card | Who can use the Counter |", "|---|---|---|---|---|",
             "| Trash 1 card: +3000 | +3000 | 2 (Event + any card) | 1500 | Any Leader of that color, protects Leader or Character |",
             "| Flat +2000, locked | +2000 | 1 | 2000 | Rayleigh / Enel / Rocks Pirates only (see each card) |",
             "| Flat +2000, Leader only | +2000 | 1 | 2000 | EB05-040: any purple Leader, Leader only |",
             "| +1000 then draw | +1000 | 1, or 0 net if it draws | 1000 (free when it draws) | OP15-078: any purple Leader |", "",
             "Not a Counter: OP12-017 and OP15-077 are 0-cost but have no [Counter] effect, so they do nothing on defense.", ""]
    by = {}
    for c in C:
        for col in c["colors"]: by.setdefault(col, []).append(c)
    lines += ["## By color", ""]
    for col in ["Red", "Green", "Blue", "Purple", "Black", "Yellow"]:
        cs = by.get(col, [])
        lines.append(f"### {col} ({len(cs)})")
        lines.append("")
        lines.append(COLOR_NOTES.get(col, ""))
        lines.append("")
        for c in cs:
            if c.get("needsReview"):
                lines.append(f"- **{c['id']} {c['name']}**: new or changed card, not reviewed yet."); lines.append(""); continue
            ce = next((e for e in c["effects"] if e["timing"] == "Counter"), None)
            if ce:
                lk = ce["lock"]["text"] if ce.get("lock") else "Not leader-locked."
                cost = "trash 1 card from hand" if ce["cost"].get("trashFromHand") else "no cost"
                head = f"**{c['id']} {c['name']}**: Counter +{ce['amount']} ({cost}; {ce['handCards']} card{'s' if ce['handCards']>1 else ''} from hand). {lk}"
            else:
                head = f"**{c['id']} {c['name']}**: no Counter effect, no use on defense."
            lines.append("- " + head)
            for e in c["effects"]:
                if e["timing"] == "Counter": continue
                lk = (" Locked: " + e["lock"]["text"]) if e.get("lock") else ""
                don = " Needs DON!!." if e.get("needsDon") else ""
                lines.append(f"  - {e['timing']}: {e['summary']}{don}{lk}")
            u = c["users"]
            if ce:
                prot = u["counterProtectsLeader"]; co = u["counterCharactersOnly"]
                if len(prot) == len(u["standard"]):
                    lines.append(f"  - Usable by all {len(prot)} Standard Leaders with {'/'.join(c['colors'])} in their colors, and it can protect the Leader.")
                else:
                    lines.append("  - Protects the Leader for: " + (", ".join(f"{i} {LB[i]['n']}" for i in prot) or "nobody") + ".")
                    if co:
                        lines.append(f"  - Playable but can only pump a Character for {len(co)} other Leaders" +
                                     (" (only the matching Characters in their colors; the list is in the JSON)." if all(isinstance(x['characters'], list) for x in co) else " (any Character).") )
                    if u["counterDead"]:
                        lines.append(f"  - Playable but useless on defense for {len(u['counterDead'])} Leaders (no matching card to pump).")
            lines.append("")
    lines += ["## Leaders that change the math", ""]
    for n in doc["leaderNotes"]:
        lines.append(f"- **{n['id']} {n['name']}**{'' if n['standard'] else ' (Extra only)'}: {n['note']}")
    lines += ["", "## Who can use what (Standard Leaders)", "",
              "Each Leader with the 0-DON Counter Events that can protect its Leader. Characters-only uses are in the JSON.", "",
              "| Leader | Colors | Protects Leader with |", "|---|---|---|"]
    rows = {}
    for c in C:
        for i in c["users"].get("counterProtectsLeader", []):
            rows.setdefault(i, []).append(c["id"])
    for i in sorted(LB, key=lambda x: x):
        if i in rows:
            lines.append(f"| {i} {LB[i]['n']} | {'/'.join(LB[i]['co'])} | {', '.join(rows[i])} |")
    lines.append("")
    open(OUT_MD, "w").write("\n".join(lines))

LEADER_NOTES = [
 {"id": "OP15-002", "name": "Lucy", "standard": True, "zeroDon": True,
  "note": "On your opponent's attack, trash any number of Events or Stages from hand: Leader +1000 per card. A 0-DON defense source outside Counter Events: every Event/Stage in hand is worth +1000 (Leader only)."},
 {"id": "OP10-003", "name": "Sugar", "standard": True, "zeroDon": False,
  "note": "Once per opponent's turn, activating an Event adds 1 active DON!!. Playing one 0-cost Counter Event unlocks 1 DON!! for a 1-cost Counter Event in the same turn, so Sugar is never truly at 0 DON once she has a 0-cost Event."},
 {"id": "OP15-058", "name": "Enel", "standard": True, "zeroDon": True,
  "note": "DON!! deck is 6, so OP15-078 Mamaragan always draws (6 or less DON!! on field) and costs 0 cards net."},
 {"id": "OP12-001", "name": "Silvers Rayleigh", "standard": True, "zeroDon": True,
  "note": "Only Leader that gets the four red +2000 Rayleigh Counters on itself."},
 {"id": "OP17-039", "name": "Rocks.D.Xebec", "standard": True, "zeroDon": True,
  "note": "Only Leader whose type includes \"Rocks Pirates\", so the only one that gets OP17-055/056 on itself."},
 {"id": "P-117", "name": "Nami", "standard": True, "zeroDon": True,
  "note": "Can only include {East Blue} cards; none of the 0-cost Events are {East Blue}, so she has none."},
 {"id": "OP03-001", "name": "Portgas.D.Ace", "standard": False, "zeroDon": True,
  "note": "Rotated out of Standard (Extra only). Same as Lucy: trash Events/Stages when attacked for +1000 each."},
]

COLOR_NOTES = {
 "Red": "Most 0-cost Events, but mostly the Rayleigh package: four flat +2000 Counters (OP12-016, 018, 019, EB04-009) that any red deck can use on a Character, and only a [Silvers Rayleigh] Leader can use on the Leader. Every red Leader gets two trash-1 +3000s (OP04-016, OP16-020).",
 "Green": "Two trash-1 +3000s (OP05-037, OP17-038). Nothing locked.",
 "Blue": "One trash-1 +3000 (OP02-068, Block-4 exception) and one (OP18-059). Two flat +2000s (OP17-055, 056) only for cards whose type includes \"Rocks Pirates\": the Rocks.D.Xebec Leader protects itself, other blue Leaders only Rocks Characters.",
 "Purple": "The most varied. Trash-1 +3000s (OP03-072, OP13-076, OP17-076). EB05-040 +2000 to any Leader (not Characters). OP15-078 +1000 that usually replaces itself. Three [Enel]-only +2000s (OP15-074/075/076): full use only with the purple Enel Leader OP15-058.",
 "Black": "Two trash-1 +3000s (OP03-097, Block-4 exception; OP15-096). Nothing locked.",
 "Yellow": "Two trash-1 +3000s (OP06-115, OP18-116); both have Triggers that help on defense. OP18-116's Trigger needs a \"CP\" Leader; its Counter does not.",
}

if __name__ == "__main__":
    main()
