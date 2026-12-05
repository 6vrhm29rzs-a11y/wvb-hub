#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""The official NCAA tournament bracket, as published (Cody, 2026-12-04:
"can we get the real live bracket on the site and the teams' seeds listed").

SOURCE. ncaa-api's /brackets/volleyball-women/d1/{SEASON} -- the same
bracket ncaa.com draws, SEASON-PINNED (unlike the rankings endpoints), so a
missed fetch is never lost: the next one returns the whole tree again. That
is why this file is simply overwritten rather than appended.

WHAT IS KEPT. All 63 slots: the slot id, the slot its winner advances to and
on which side, the round, the region (from the first-round slot range -- the
feed's own region titles are blank, so no region NAME is invented here; the
page labels a region by its line-1 seed), and each team the bracket shows with
its SEED LINE (1-8, exactly as printed; unseeded teams carry none), score and
winner flag. Later-round slots fill in as the feed fills them -- nothing is
projected into an empty slot (R5).

Not fatal: on any failure the previous file stays and the page keeps it.
Python 3.9 target. Writes data/raw/{season}/ncaa_bracket.json.
"""
import datetime
import json
import os
import sys
import urllib.request

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEASON = int(os.environ.get("WVB_SEASON", "2026"))
API = "https://ncaa-api.henrygd.me"
PATH = "brackets/volleyball-women/d1/%d" % SEASON
OUT = os.path.join(REPO, "data", "raw", str(SEASON), "ncaa_bracket.json")
UA = "wvb-hub/0.1 (personal research project)"

# slot ranges per round: 101-132, 201-216, 301-308, 401-404, 501-502, 601
ROUND_SIZE = {1: 32, 2: 16, 3: 8, 4: 4, 5: 2, 6: 1}


def region_of(slot):
    # type: (int) -> object
    """0-3 for rounds 1-4 (eight first-round slots per region); None after."""
    rnd, idx = slot // 100, slot % 100 - 1
    if rnd > 4 or rnd not in ROUND_SIZE:
        return None
    return idx // (ROUND_SIZE[rnd] // 4)


def compact(doc):
    champs = doc.get("championships") or []
    if not champs:
        raise ValueError("no championship in the response")
    c = champs[0]
    if int(c.get("season") or 0) != SEASON:
        raise ValueError("bracket is for season %r, not %d" % (c.get("season"), SEASON))
    rounds = dict((int(r["roundNumber"]), r.get("title") or "") for r in c.get("rounds") or [])
    games = []
    for g in c.get("games") or []:
        slot = int(g.get("bracketPositionId") or 0)
        teams = []
        for t in g.get("teams") or []:
            if not t.get("nameShort"):
                continue
            teams.append({
                "team": t.get("nameShort"),
                "seed": t.get("seed"),          # seed LINE as printed; None = unseeded
                "score": t.get("score"),
                "winner": bool(t.get("isWinner")),
                "top": bool(t.get("isTop")),
            })
        games.append({
            "slot": slot,
            "round": slot // 100,
            "region": region_of(slot),
            "next": g.get("victorBracketPositionId"),
            "next_side": g.get("victorGamePosition"),
            "gid": str(g.get("contestId") or ""),
            "state": g.get("gameState"),        # P / I / F
            "period": g.get("currentPeriod") or "",
            "start_epoch": g.get("startTimeEpoch"),
            "start_date": g.get("startDate") or "",
            "teams": teams,
        })
    games.sort(key=lambda x: x["slot"])
    if len(games) != 63:
        raise ValueError("expected 63 bracket slots, got %d" % len(games))
    return {
        "meta": {
            "season": SEASON,
            "title": c.get("title"),
            "championship_id": c.get("championshipId"),
            "source": API + "/" + PATH,
            "source_tier": "OFFICIAL",
            "fetched_utc": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
            "rounds": dict((str(k), v) for k, v in sorted(rounds.items())),
            "note": "seed = the seed LINE printed on the official bracket (1-8 in each "
                    "region); null = unseeded. Region names are blank in the source.",
        },
        "games": games,
    }


def main():
    try:
        req = urllib.request.Request(API + "/" + PATH, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=45) as r:
            doc = json.loads(r.read().decode("utf-8"))
        out = compact(doc)
    except Exception as e:                       # noqa: BLE001
        print("bracket unavailable (%s); keeping the previous file" % e)
        return 0
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    tmp = OUT + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(out, fh, indent=1)
    os.replace(tmp, OUT)
    filled = sum(1 for g in out["games"] if g["teams"])
    final = sum(1 for g in out["games"] if g["state"] == "F")
    print("bracket: 63 slots, %d with teams, %d final -> %s" % (filled, final, OUT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
