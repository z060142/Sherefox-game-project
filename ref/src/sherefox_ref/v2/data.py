"""Chapter data for the v2 debate model, selected by a data-set name (never by path):

* ``"d01"`` (default): d01_debate.json + d01_extra.json, the unstaged debate;
* ``"d01s"``: d01s_debate.json (a byte-identical copy of the design repo's v2/demo/debate_data_acts.json) +
  d01s_extra.json, the staged debate (00_core_rules.md §16). The staged rules are active exactly when the
  loaded data has ``acts`` (``Chapter.acts`` is not None).

All files live in ``ref/data/`` and are located relative to this package. ``loc`` fields are presentation
only and ignored here.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parents[3] / "data"

PGA = tuple[float, float, float]

DATASETS = {
    "d01": ("d01_debate.json", "d01_extra.json"),
    "d01s": ("d01s_debate.json", "d01s_extra.json"),
}

# the acts data writes the two special play-order slots in words; d01_extra.json's names for them
ORDER_SLOTS = {"pickups except the one kept as last card": "@pickups", "re-raised cards": "@reraised"}


def _pga(d) -> PGA:
    if d is None:
        return (0.0, 0.0, 0.0)
    if isinstance(d, (list, tuple)):
        return (float(d[0]), float(d[1]), float(d[2]))
    return (float(d.get("P", 0)), float(d.get("G", 0)), float(d.get("A", 0)))


@dataclass(frozen=True)
class Evidence:
    id: str
    name: str
    appraisal: str | None
    opponent_use: str | None
    key: bool
    psych_card: bool
    carriable: bool = True
    on_table: bool = False  # §16.3 場上的物證: the host lays it out; never carried


@dataclass(frozen=True)
class Claim:
    id: str
    evidence: str
    issue: str
    unlock: tuple[str, ...]
    conflicts: tuple[str, ...]
    true: bool
    exclusive: tuple[str, ...]  # both directions merged
    breaks: tuple[str, ...]  # merged with cards[].breakable_by
    opp_refute: tuple[tuple[str, str], ...]  # (via, line_id)
    psych: PGA | None
    psych_kind: str | None  # heart_knot / weakness / private
    psych_once: bool
    private: bool
    psych_card: bool


@dataclass(frozen=True)
class Card:
    id: str
    kind: str  # lie / fav / unfav / pickup / last
    issue: str | None
    keystone: bool
    frames: bool
    as_: str | None  # pickup: lie / fav
    source: str | None
    retract_of: str | None = None  # §16.6 改口牌: the thesis it replaces (acts data `retract`)

    @property
    def is_lie(self) -> bool:
        return self.kind == "lie" or (self.kind == "pickup" and self.as_ == "lie") or self.kind == "last"

    @property
    def is_fact(self) -> bool:
        return self.kind in ("fav", "unfav") or (self.kind == "pickup" and self.as_ == "fav")


@dataclass(frozen=True)
class Entry:
    """§16.10 進入事態 (acts.entry): the host's reasons in order, each answered with an observation card."""

    reasons: tuple  # ((reason id, answer card), ...) in order
    cards: tuple  # observation card ids, data order
    fail_at: int  # cumulative wrong picks that lose the entry
    first_limit_on_fail: int  # on_fail: the first stage's round limit


@dataclass(frozen=True)
class Acts:
    """§16 論戰的階段: stages 1..n, then the final stage n + 1 (stage numbers are 1-based everywhere)."""

    order: tuple  # issue id of each stage, final last
    names: dict  # issue id -> display name
    theses: tuple  # thesis card of each stage (act_claims), final last
    limits: tuple  # round limit of each stage; None for the final
    round_limit: int  # §16.2 whole-debate limit (3N + 10)
    win_links: int  # §16.6 standing links that win a stage
    break_need: dict  # stages won -> links standing from the final stage needed (None = no break)
    key_min_won: int  # §16.7 抓漏洞 (b)
    dropped: dict  # stage -> cards removed from his hand when the player wins it
    ev_stage: dict  # evidence -> stage it belongs to (acts.table.by_act)
    claim_stage: dict  # claim without evidence -> stage (acts.table.claims_without_evidence)
    host: dict  # stage -> host exhibits (always on the table in that stage)
    final_orders: tuple  # (stage whose result picks the order, order if won, order if lost)
    retract: dict  # thesis / lie card -> its retraction card
    entry: Entry | None

    @property
    def n(self) -> int:
        return len(self.order) - 1

    @property
    def final(self) -> int:
        return len(self.order)

    def thesis(self, stage: int) -> str | None:
        return self.theses[stage - 1] if 1 <= stage <= len(self.theses) else None

    def stage_of_issue(self, issue: str) -> int:
        return self.order.index(issue) + 1


@dataclass(frozen=True)
class Chapter:
    id: str
    issues: tuple[str, ...]
    evidence: dict
    claims: dict  # id -> Claim, in file order
    cards: dict  # id -> Card, in file order
    breakers: dict  # card id -> frozenset of claim ids
    appraisals: dict  # appraisal id -> target evidence
    optional_known: dict  # note id -> tuple of hotspots
    carry_limit: int
    appraisal_limit: int
    max_pickup: int
    pickup_priority: tuple[str, ...]
    opp_max_hp: float
    opp_base_damage: float
    ronpa_len: int
    # personality (§10)
    psych_start: PGA
    psych_threshold: PGA
    psych_decay: PGA
    psych_events: dict  # event -> PGA (§10 actual increments)
    weights: dict  # action name -> weight
    # extra (d01_extra.json)
    player_max_hp: float
    reputation_start: int
    inspector_favour_start: int
    ronpa_issues: int
    max_rounds: int
    tell_clarity: tuple[int, int]
    continuations: frozenset  # (from, to) pairs, directions expanded
    refute_lines: dict  # line id -> reveals
    follow_pct: int
    tendencies: tuple  # ((rule, when, action), ...) in priority order
    rule3_hp_ratio: float
    rage_split: tuple[int, int]
    play_order: tuple[str, ...]
    unfav_order: tuple[str, ...]
    last_card_order: tuple[str, ...]
    private_favour: dict
    warmup: dict
    flags: dict
    # staged debate (§16); empty / None for the unstaged data
    always_known: tuple = ()
    not_after: dict = None  # card -> claims (acts data `not_after_claims`)
    acts: Acts | None = None

    @property
    def staged(self) -> bool:
        return self.acts is not None

    def __deepcopy__(self, memo):  # immutable; shared by every state
        return self

    def card(self, cid: str) -> Card:
        return self.cards[cid]

    def claim(self, cid: str) -> Claim:
        return self.claims[cid]


def _load_json(name: str) -> dict:
    return json.loads((DATA_DIR / name).read_text(encoding="utf-8"))


def _order(slots) -> tuple:
    return tuple(ORDER_SLOTS.get(x, x) for x in slots)


def _load_acts(d: dict, cards: dict) -> Acts:
    a = d["acts"]
    order = tuple(a["order"])
    st = {k: i + 1 for i, k in enumerate(order)}
    tb = a.get("table") or {}
    ev_stage = {}
    for k, evs in (tb.get("by_act") or {}).items():
        for e in evs:
            if e in ev_stage:
                raise ValueError(f"evidence {e} belongs to two stages")
            ev_stage[e] = st[k]
    claim_stage = {c: st[k] for k, cs in (tb.get("claims_without_evidence") or {}).items() for c in cs}
    by_act = d["opponent"]["behavior"].get("play_order_by_act") or {}
    fin = by_act.get(order[-1])
    if isinstance(fin, dict):
        # "act_<issue>_won" / "act_<issue>_lost": the final order depends on that stage's result
        keys = sorted(fin)
        issue = keys[0][len("act_"):-len("_lost")]
        final_orders = (st[issue], _order(fin[f"act_{issue}_won"]), _order(fin[f"act_{issue}_lost"]))
    elif fin:
        final_orders = (0, _order(fin), _order(fin))
    else:
        final_orders = (0, (), ())
    br = a["break_rule"]["new_links_needed_by_acts_won"]
    ent = a.get("entry")
    entry = None
    if ent:
        entry = Entry(tuple((int(r["id"]), r["answer"]) for r in ent["reasons"]), tuple(ent["cards"]),
                      int(ent["fail_at_wrong"]), int(ent["on_fail"]["act_round_limit_first"]))
    return Acts(
        order=order,
        names=dict(a.get("names") or {}),
        theses=tuple(a["act_claims"][k] for k in order),
        limits=tuple(a["act_round_limit"]),
        round_limit=int(a["round_limit"]),
        win_links=int(a["win_by_standing_links"]),
        break_need={int(k): (None if v is None else int(v)) for k, v in br.items()},
        key_min_won=int(a["keystone_break"]["min_acts_won"]),
        dropped={st[k]: tuple(v) for k, v in (a.get("dropped_if_act_won") or {}).items()},
        ev_stage=ev_stage,
        claim_stage=claim_stage,
        host={st[k]: tuple(v) for k, v in (tb.get("host_exhibits") or {}).items()},
        final_orders=final_orders,
        retract={c["id"]: c["retract"]["id"] for c in d["opponent"]["cards"] if c.get("retract")},
        entry=entry,
    )


@lru_cache(maxsize=None)
def load_chapter(name: str = "d01") -> Chapter:
    if name not in DATASETS:
        raise ValueError(f"unknown data set {name!r} (known: {', '.join(DATASETS)})")
    debate, extra = DATASETS[name]
    d = _load_json(debate)
    x = _load_json(extra)
    opp = d["opponent"]
    per = opp["personality"]

    evidence = {
        e["id"]: Evidence(e["id"], e["name"], e.get("appraisal"), e.get("opponent_use"),
                          bool(e.get("key")), bool(e.get("psych_card")), bool(e.get("carriable", True)),
                          bool(e.get("on_table")))
        for e in d["evidence"]
    }

    # exclusives are written on one side or both; merge to both directions
    excl: dict[str, set] = {c["id"]: set(c["exclusive"]) for c in d["claims"]}
    for c in d["claims"]:
        for o in c["exclusive"]:
            excl.setdefault(o, set()).add(c["id"])

    # breaks (claim side) merged with breakable_by (card side)
    brk: dict[str, set] = {cd["id"]: set(cd.get("breakable_by", [])) for cd in opp["cards"]}
    for cd in opp["cards"]:  # §16.6 改口牌: "它有自己的破解清單"
        if cd.get("retract"):
            brk[cd["retract"]["id"]] = set(cd["retract"]["breakable_by"])
    for c in d["claims"]:
        for cid in c["breaks"]:
            brk.setdefault(cid, set()).add(c["id"])

    cpsy = x["claim_psych"]
    claims = {}
    for c in d["claims"]:
        refute = c.get("opp_refute") or []
        if isinstance(refute, dict):
            refute = [refute]
        meta = cpsy.get(c["id"], {})
        claims[c["id"]] = Claim(
            id=c["id"],
            evidence=c["evidence"],
            issue=c["issue"],
            unlock=tuple(c["unlock"]),
            conflicts=tuple(c["conflicts"]),
            true=bool(c["true"]),
            exclusive=tuple(sorted(excl[c["id"]])),
            breaks=tuple(sorted(k for k, v in brk.items() if c["id"] in v)),
            opp_refute=tuple((r["via"], r["line_id"]) for r in refute),
            psych=_pga(c["psych"]) if c.get("psych") else None,
            psych_kind=meta.get("kind"),
            psych_once=bool(meta.get("once", False)),
            private=bool(c.get("private")),
            psych_card=bool(c.get("psych_card")),
        )

    cards = {
        cd["id"]: Card(cd["id"], cd["kind"], cd.get("issue"), bool(cd.get("keystone")),
                       bool(cd.get("frames")), cd.get("as"), cd.get("source"))
        for cd in opp["cards"]
    }
    for cd in opp["cards"]:
        if cd.get("retract"):
            p = cards[cd["id"]]
            # SPEC-QUESTION (rules silent): a retraction card is a lie on the parent's issue; it is never the
            # keystone (acts.keystone_break names L2 only) and frames whom the parent frames (L2′ still blames
            # the locksmith).
            rid = cd["retract"]["id"]
            cards[rid] = Card(rid, "lie", p.issue, False, p.frames, None, None, retract_of=p.id)

    events = {k: _pga(v) for k, v in x["psych_events"].items() if k != "ref"}
    for c in claims.values():
        if c.psych is not None and c.psych_kind is None and not c.psych_card:
            raise ValueError(f"claim {c.id} has psych but no claim_psych entry")

    cont = set()
    for a, b, both in x["continuations"]["pairs"]:
        cont.add((a, b))
        if both:
            cont.add((b, a))

    beh = x["behavior"]
    nums = x["numbers"]
    stage_len = {"early": 3, "mid": 4, "late": 4}
    return Chapter(
        id=d["id"],
        issues=tuple(i["id"] for i in d["issues"]),
        evidence=evidence,
        claims=claims,
        cards=cards,
        breakers={k: frozenset(v) for k, v in brk.items()},
        appraisals={a["id"]: a["target"] for a in d.get("appraisals", [])},
        optional_known={n["id"]: tuple(n["hotspots"]) for n in d.get("optional_known", [])},
        carry_limit=int(d["carry_limit"]),
        appraisal_limit=int(d["appraisal_limit"]),
        max_pickup=int(d.get("max_pickup", 2)),
        pickup_priority=tuple(opp.get("pickup_priority", [])),
        opp_max_hp=float(opp["hp"]),
        opp_base_damage=float(opp["base_damage"]),
        ronpa_len=int(d.get("ronpa_len", stage_len[d["stage"]])),
        psych_start=_pga(per["start"]),
        psych_threshold=_pga(per["threshold"]),
        psych_decay=_pga(per["decay"]),
        psych_events=events,
        weights=dict(opp["behavior"]["weights"]),
        player_max_hp=float(nums["player_max_hp"]),
        reputation_start=int(nums["reputation_start"]),
        inspector_favour_start=int(nums["inspector_favour_start"]),
        ronpa_issues=int(nums["ronpa_issues"]),
        max_rounds=int(nums["max_rounds"]) if "max_rounds" in nums else int(d["acts"]["round_limit"]),
        tell_clarity=(int(nums["tell_clarity"]["clear"]), int(nums["tell_clarity"]["vague"])),
        continuations=frozenset(cont),
        refute_lines={k: v["reveals"] for k, v in x["refute_lines"].items() if k != "ref"},
        follow_pct=round(float(opp["behavior"]["tendency"]) * 100),  # ch §11, JSON behavior.tendency
        tendencies=tuple((t["rule"], t["when"], t["action"]) for t in beh["tendencies"]),
        rule3_hp_ratio=float(beh["rule3_hp_ratio"]),
        rage_split=(int(beh["rage_split"]["force"]), int(beh["rage_split"]["rebut"])),
        play_order=tuple(beh["play_order"]),
        unfav_order=tuple(beh["unfav_order"]),
        last_card_order=tuple(x["last_card_order"]["order"]),
        private_favour={k: (v["who"], int(v["delta"])) for k, v in x["private_favour"].items() if k != "ref"},
        warmup={k: dict(v) for k, v in x["warmup"].items() if k != "ref"},
        flags={k: v for k, v in x.get("flags", {}).items() if k != "ref"},
        always_known=tuple(d.get("always_known") or ()),
        not_after={cd["id"]: tuple(cd["not_after_claims"]) for cd in opp["cards"] if cd.get("not_after_claims")},
        acts=_load_acts(d, cards) if d.get("acts") else None,
    )
