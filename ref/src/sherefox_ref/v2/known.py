"""Known set and claim display (§3.2, §3.4, §6.5).

* 正論 / 詭辯 is decided by what the player knows: a claim whose conflict list holds any
  known item shows as 詭辯. Psych-card claims always show as 詭辯 (§3.2).
* Known = carried evidence + appraisals done + notes found (Loadout), plus two kinds of
  opponent speech (§3.2, R-06): a line he used to 駁倒 the player (``said:`` items of
  ch §6.6) and an unfavourable fact the player caught with 抓住他的話.
  Playing the picked-up handkerchief P07 does not make "said:鎖匠昨晚回來過" known
  (design ruling, rules 0.6; ch §5.2 corrected in ea48cc1).
* Red crack: the claim is exclusive with a claim on the player's public record (§3.4).
* §16 (staged data only): a claim without evidence (W1A) is always in the picker; a host exhibit (evidence
  ``on_table``, E01) is never carried but always the player's. ``source_of`` classifies a command by the
  §16.3 table.
"""

from __future__ import annotations

from dataclasses import dataclass

from .model import (
    CATCH, PA, SRC_BLOCKED_NOTED, SRC_BLOCKED_PAST, SRC_NO_CLAIM, SRC_NOTED, SRC_TABLE, PlayerAction, State,
)


@dataclass(frozen=True)
class ClaimView:
    id: str
    issue: str
    available: bool  # shown in the list (evidence carried, unlocked, not void)
    soph: bool  # displayed as 詭辯
    red_crack: bool
    standing: bool  # already on the chain (cannot be attached again; can still refute)
    true: bool
    psych_card: bool = False


def is_catch(claim_id: str | None) -> bool:
    return claim_id is not None and claim_id.startswith(CATCH)


def has_evidence(s: State, evidence: str | None) -> bool:
    """The player has the evidence: carried, or a host exhibit (§16.3), or the claim needs none (W1A). With the
    unstaged data this is exactly `evidence in carried`."""
    if evidence is None:
        return True
    return evidence in s.loadout.carried or s.ch.evidence[evidence].on_table


def claim_stage(ch, claim_id: str) -> int:
    """§16.3: the stage a claim belongs to: its evidence's (acts.table.by_act) or, without evidence, its own
    (acts.table.claims_without_evidence)."""
    a = ch.acts
    c = ch.claims[claim_id]
    if c.evidence is None:
        st = a.claim_stage.get(claim_id)
    else:
        st = a.ev_stage.get(c.evidence)
    if st is None:
        # SPEC-QUESTION (§16.3 says every evidence and every evidence-less claim belongs to one stage): an item the
        # data does not place would belong to the final stage. The D01 acts data places every item.
        return a.final
    return st


def source_of(s: State, pa: PlayerAction) -> str:
    """§16.3 說法的來源 of the command `pa` in state `s`: table / noted / blocked_noted / blocked_past / no_claim.

    * no_claim: 打迷糊仗 and every command without a claim. In the unstaged debate every claim command is table.
    * SPEC-QUESTION (§16.3 names 議論、截斷、拆台、接話 only): endgame and §7.5 rounds are not restricted (§16.2:
      殘局 照 7.4、7.5, 不變): table.
    * The final stage: everything is on the table (§16.3).
    * 抓住他的話 (CATCH): SPEC-QUESTION (§16.3 lists 接話 under the table but a caught line has no evidence): table.
      His cards are limited to the stage (§16.5), so a caught unfavourable fact is always of the current
      stage, except a catch carried over into the next stage's first round, which is the final (all open).
    * Otherwise by the claim's stage: this stage -> table; a later one -> noted, or blocked_noted while a claim is
      pending in the notebook (one in the whole debate, 0.7.1); an earlier one -> blocked_past.
    """
    if pa.claim is None or pa.kind == PA.STALL:
        return SRC_NO_CLAIM
    if not s.staged or s.endgame is not None or s.player_locked or s.in_final() or is_catch(pa.claim):
        return SRC_TABLE
    st = claim_stage(s.ch, pa.claim)
    if st == s.stage:
        return SRC_TABLE
    if st < s.stage:
        return SRC_BLOCKED_PAST
    # SPEC-QUESTION (data vs rules): acts.table.noted_claim.per_act = 1 and drama.recall ("earliest kept, rest
    # dropped") describe one note per stage; rules 0.7.1 §16.3/§16.4 allow one pending note in the whole debate.
    # The rules are followed, so drama.recall's "rest dropped" never happens.
    return SRC_BLOCKED_NOTED if s.note is not None else SRC_NOTED


def displayed_soph(s: State, claim_id: str) -> bool:
    if is_catch(claim_id):
        return False  # §6.5: counts as 正論
    c = s.ch.claims[claim_id]
    if c.psych_card:
        return True
    return any(k in s.known for k in c.conflicts)


def red_crack(s: State, claim_id: str) -> bool:
    if is_catch(claim_id):
        return False
    excl = set(s.ch.claims[claim_id].exclusive)
    return any(r.claim in excl for r in s.record)


def view(s: State, claim_id: str) -> ClaimView:
    if is_catch(claim_id):
        card = s.catch_card
        ok = card is not None and claim_id in (CATCH, f"{CATCH}:{card}")
        issue = s.ch.cards[card].issue if card else ""
        return ClaimView(claim_id, issue, ok, False, False, False, True)
    c = s.ch.claims[claim_id]
    available = (
        has_evidence(s, c.evidence)
        and all(u in s.known for u in c.unlock)
        and claim_id not in s.voided
    )
    return ClaimView(
        claim_id,
        c.issue,
        available,
        displayed_soph(s, claim_id),
        red_crack(s, claim_id),
        claim_id in s.chain_claims(),
        c.true,
        c.psych_card,
    )


def claim_list(s: State) -> list[ClaimView]:
    """The 說法選擇器 contents for this round, in data order (catch first, ch §13)."""
    out = []
    if s.catch_card is not None:
        out.append(view(s, f"{CATCH}:{s.catch_card}"))
    out += [v for v in (view(s, cid) for cid in s.ch.claims) if v.available]
    return out


# --------------------------------------------------------------------------- E8 picker tags


def restate(s: State, claim_id: str) -> bool:
    """UI_V2_CLAIM_RESTATE (E8): the claim was knocked off her chain and may be raised again at x0.5 (§3.4): in the
    picker, not standing, not void. 抓住他的話 never is."""
    if is_catch(claim_id):
        return False
    v = view(s, claim_id)
    return v.available and not v.standing and claim_id in s.knocked_claims


def void_rows(s: State) -> list[str]:
    """UI_V2_CLAIM_VOID (E8): claims refuted this debate (void, §3.4 / R-21) whose evidence is carried and unlocked: the
    picker lists them greyed with the tag, after the available ones of their evidence (data order). Never selectable."""
    out = []
    for cid in s.voided:
        c = s.ch.claims[cid]
        if has_evidence(s, c.evidence) and all(u in s.known for u in c.unlock):
            out.append(cid)
    order = list(s.ch.claims)
    return sorted(out, key=order.index)
