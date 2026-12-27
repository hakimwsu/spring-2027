"""Run the whole passing analysis and write everything to results/. Written by Claude.

Question: how much do the top passers contribute to their team?

  1. shares             how much of the ball, and of the danger, goes through them
  2. absence            what changes in matches they do not start
  3. passing_winning    does passing more help a team win?
  4. new_season         do the answers hold in 2026-27, which nothing here was built on?
  5. check_grok         rechecks of the earlier Grok Bot analysis

Seasons 2016-17 to 2025-26 are the study. 2026-27 is only used in part 4.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
DATA, OUT = HERE / "data", HERE / "results"
GROK = HERE.parents[1] / "liga-portugal-passing"
SEED, SHUFFLES = 2027, 2000
MIN_STARTS = 12  # a "regular" starts at least 12 of the 34 matches
LAST, NEW = "2025-2026", "2026-2027"


def save(table, name):
    table.to_csv(OUT / f"{name}.csv", index=False, float_format="%.4f", lineterminator="\n")


def load():
    t = pd.read_csv(DATA / "team_matches.csv", parse_dates=["date"])
    t["club"] = t.season + "|" + t.team  # one club in one season
    t["rival"] = t.season + "|" + t.opponent
    other = t.set_index(["match", "team"])[["passes", "passes_half", "chance_value"]]
    other = other.reindex(pd.MultiIndex.from_frame(t[["match", "opponent"]]))
    t["pass_share"] = 100 * t.passes / (t.passes + other.passes.to_numpy())
    t["pass_share_half"] = 100 * t.passes_half / (t.passes_half + other.passes_half.to_numpy())
    second = t.passes - t.passes_half
    t["pass_share_second"] = 100 * second / (second + (other.passes - other.passes_half).to_numpy())
    t["goal_difference"] = t.goals - t.conceded
    t["lead_half"] = t.goals_half - t.conceded_half
    t["second_half_difference"] = t.goal_difference - t.lead_half
    t["chance_difference"] = t.chance_value - other.chance_value.to_numpy()
    t["points"] = np.select([t.goal_difference > 0, t.goal_difference == 0], [3, 1], 0)

    p = pd.read_csv(DATA / "player_matches.csv").merge(pd.read_csv(DATA / "players.csv")[["player", "name"]], on="player")
    p["club"] = p.season + "|" + p.team
    return t, p


# ---------------------------------------------------------------- 1


def season_totals(t, p):
    """Season totals per player, and his share of what the team did while he was on the pitch."""
    team = t.set_index(["match", "team"])[["passes", "threat"]].add_prefix("team_")
    team["team_key_passes"] = p.groupby(["match", "team"]).key_passes.sum()
    x = p.join(team, on=["match", "team"])
    for c in ("passes", "threat", "key_passes"):
        x[f"while_on_{c}"] = x[f"team_{c}"] * x.minutes / 90
    keep = ["minutes", "started", "passes", "completed", "key_passes", "threat"]
    s = x.groupby(["club", "season", "team", "player", "name"]).agg(
        **{c: (c, "sum") for c in keep + [f"while_on_{c}" for c in ("passes", "threat", "key_passes")]}).reset_index()
    line = p[p.line.ne("SUB")].groupby(["club", "player"]).line.agg(lambda v: v.value_counts().index[0])
    s = s.join(line, on=["club", "player"])
    s["passes_per_90"] = 90 * s.passes / s.minutes
    s["threat_per_90"] = 90 * s.threat / s.minutes
    for c in ("passes", "threat", "key_passes"):
        s[f"{c}_share"] = s[c] / s[f"while_on_{c}"]
    return s


def regulars(s, min_starts=MIN_STARTS):
    return s[s.started.ge(min_starts) & s.line.ne("GK")]


def top_of(r, measure, k=1):
    """Each club's leading k regulars on a measure."""
    return r[r.groupby("club")[measure].rank(ascending=False, method="first") <= k]


def measure_checks(t, p):
    """Is 'threat' worth using? It should track goals, and be a steady trait of a player rather than luck."""
    c = t.groupby("club")[["passes", "threat", "goals"]].mean()
    x = p[p.line.ne("GK")].assign(half=p.match % 2)
    h = x.groupby(["club", "player", "half"])[["minutes", "passes", "threat"]].sum().unstack()
    h = h[(h.minutes >= 450).all(axis=1)]
    steady = {m: (h[m][0] / h.minutes[0]).corr(h[m][1] / h.minutes[1]) for m in ("passes", "threat")}
    return {"club_threat_vs_goals": c.threat.corr(c.goals), "club_passes_vs_goals": c.passes.corr(c.goals),
            "players_compared": len(h), "passes_odd_vs_even_matches": steady["passes"], "threat_odd_vs_even_matches": steady["threat"]}


def shares(s):
    r = regulars(s[s.season <= LAST])
    top, danger = top_of(r, "passes_per_90"), top_of(r, "threat_per_90")
    same = top.set_index("club").player.eq(danger.set_index("club").player)

    def describe(x, d, mask):
        return {
            "clubs": len(x), "top_passer_share_of_passes": x.passes_share.mean(),
            "top_passer_share_of_threat": x.threat_share.mean(), "top_passer_share_of_key_passes": x.key_passes_share.mean(),
            "top_creator_share_of_passes": d.passes_share.mean(), "top_creator_share_of_threat": d.threat_share.mean(),
            "top_creator_share_of_key_passes": d.key_passes_share.mean(),
            "top_passer_is_a_defender": int(x.line.eq("DEF").sum()), "same_player_leads_both": int(mask.sum()),
        }

    now = r[r.season.eq(LAST)]
    marks = now.assign(top_passer=now.player.isin(top[top.season.eq(LAST)].player),
                       top_creator=now.player.isin(danger[danger.season.eq(LAST)].player))
    columns = ["team", "name", "line", "minutes", "passes", "passes_per_90", "passes_share", "threat_share", "key_passes_share", "top_passer", "top_creator"]
    save(marks[columns].sort_values("passes_per_90", ascending=False), "players_2025_26")
    return {
        "equal_share": 1 / 11,
        "season_2025_26": describe(top[top.season.eq(LAST)], danger[danger.season.eq(LAST)], same[same.index.str.startswith(LAST)]),
        "ten_seasons": describe(top, danger, same),
        "passes_vs_threat_correlation_2025_26": now.passes_per_90.corr(now.threat_per_90),
    }


# ---------------------------------------------------------------- 2


class Regression:
    """Least squares with a separate level for every club-season and every opponent-season.

    Standard errors are clustered two ways: by club-season, because a club's matches are
    related, and by match, because the two teams' rows are mirror images of each other.
    """

    def __init__(self, d, controls, team_level="club"):
        fixed = [pd.get_dummies(d[team_level]).to_numpy(float), pd.get_dummies(d.rival).to_numpy(float)[:, 1:]]
        self.d, self.names = d, controls
        self.Z = np.hstack([d[controls].to_numpy(float)] + fixed)
        self.inverse = np.linalg.pinv(self.Z.T @ self.Z)
        self.clubs, self.matches = pd.factorize(d.club)[0], pd.factorize(d.match)[0]

    def fit(self, outcome):
        y = self.d[outcome].to_numpy(float)
        b = self.inverse @ (self.Z.T @ y)
        k = len(self.names)
        rows = (self.Z * (y - self.Z @ b)[:, None]) @ self.inverse[:, :k]  # each row's pull on the answer

        def spread(groups):
            total = np.zeros((groups.max() + 1, k))
            np.add.at(total, groups, rows)
            return total.T @ total

        v = spread(self.clubs) + spread(self.matches) - rows.T @ rows
        return pd.Series(b[:k], self.names), pd.DataFrame(v, self.names, self.names)


def absence_table(p, r):
    """For each regular and match: did he not start, and was that between his first and last start?"""
    starts = p[p.started.eq(1)]
    span = starts.groupby(["club", "player"]).match.agg(["min", "max"])
    all_matches = p[["club", "match"]].drop_duplicates()
    x = all_matches.merge(r[["club", "player", "line"]], on="club").join(span, on=["club", "player"])
    x["started"] = pd.MultiIndex.from_frame(x[["match", "player"]]).isin(pd.MultiIndex.from_frame(starts[["match", "player"]]))
    inside = x.match.between(x["min"], x["max"])
    x["missing"] = (~x.started & inside).astype(int)
    x["not_there"] = (~x.started & ~inside).astype(int)  # before he arrived or after he left
    return x


def absence_effect(t, x, chosen, team_level="club", others=None):
    """Effect of one chosen player missing against one other regular missing, in the same club-season."""
    picked = pd.MultiIndex.from_frame(x[["club", "player"]]).isin(pd.MultiIndex.from_frame(chosen[["club", "player"]]))
    rest = ~picked if others is None else ~picked & others(x)
    d = t.set_index(["club", "match"])
    for name, rows in (("top", picked), ("other", rest)):
        counts = x[rows].groupby(["club", "match"])[["missing", "not_there"]].sum()
        d[f"{name}_missing"], d[f"{name}_not_there"] = counts.missing, counts.not_there
    names = ["top_missing", "other_missing", "top_not_there", "other_not_there"]
    d[names] = d[names].fillna(0)
    controls = names + ["home"]
    if others is not None:  # still control for everyone else who is missing
        away = x[~picked & ~rest].groupby(["club", "match"])[["missing", "not_there"]].sum().sum(axis=1)
        d["rest_missing"] = away
        d["rest_missing"] = d.rest_missing.fillna(0)
        controls.append("rest_missing")
    return Regression(d.reset_index(), controls, team_level), d


def compare(reg, outcome):
    b, v = reg.fit(outcome)
    gap = b.top_missing - b.other_missing
    se = np.sqrt(v.loc["top_missing", "top_missing"] + v.loc["other_missing", "other_missing"] - 2 * v.loc["top_missing", "other_missing"])
    return {"top": b.top_missing, "top_se": np.sqrt(v.loc["top_missing", "top_missing"]), "other": b.other_missing,
            "other_se": np.sqrt(v.loc["other_missing", "other_missing"]), "gap": gap, "gap_low": gap - 1.96 * se, "gap_high": gap + 1.96 * se}


def absence(t, p, s):
    t, p, s = (z[z.season <= LAST] for z in (t, p, s))
    r = regulars(s)
    x = absence_table(p, r)
    top = top_of(r, "passes_per_90")
    reg, d = absence_effect(t, x, top)
    outcomes = ["passes", "pass_share", "threat", "chance_value", "chance_difference", "goal_difference", "points"]
    main = pd.DataFrame([{"outcome": o, **compare(reg, o)} for o in outcomes])
    save(main, "absence_main")

    p_start = p[p.started.eq(1)].merge(top[["club", "player"]], on=["club", "player"])
    usual = p_start.groupby("club").passes.mean().mean()
    lost = -main.set_index("outcome").top.passes

    half = t.assign(club_half=t.club + t.date.dt.month.between(1, 7).astype(str))
    strict = regulars(s, 17)
    versions = {
        "Main version": (t, x, top, {}),
        "Regulars start at least 17 matches": (t, absence_table(p, strict), top_of(strict, "passes_per_90"), {}),
        "Top passer by season total": (t, x, top_of(r, "passes"), {}),
        "Top three passers, per player": (t, x, top_of(r, "passes_per_90", 3), {}),
        "Compared only with regulars in the same line": (t, x, top, {"others": lambda z: z.line.eq(z.club.map(top.set_index("club").line))}),
        "Separate team level before and after New Year": (half, x, top, {"team_level": "club_half"}),
        "Most dangerous passer instead of top passer": (t, x, top_of(r, "threat_per_90"), {}),
    }
    checks = []
    for name, (tt, xx, chosen, options) in versions.items():
        model, _ = absence_effect(tt, xx, chosen, **options)
        checks.append({"version": name, **compare(model, "points"),
                       **{f"chances_{k}": v for k, v in compare(model, "chance_difference").items() if k in ("gap", "gap_low", "gap_high")}})
    save(pd.DataFrame(checks), "absence_checks")

    return {
        "club_seasons": int(d.reset_index().club.nunique()), "team_matches": len(d),
        "matches_top_passer_missing": int((d.top_missing > 0).sum()), "other_regular_absences": int(d.other_missing.sum()),
        "his_passes_per_start": usual, "team_passes_lost": lost, "share_replaced": 1 - lost / usual,
        "effects": main.set_index("outcome").round(4).to_dict("index"),
        "shuffle_test": shuffle_test(t, x, main.set_index("outcome").gap.points),
        "checks": checks,
    }


def shuffle_test(t, x, observed):
    """Give the 'top passer' label to a random regular in every club and repeat, to see what luck looks like."""
    rng = np.random.default_rng(SEED)
    d = t.sort_values(["club", "match"]).reset_index(drop=True)
    row = pd.Series(np.arange(len(d)), pd.MultiIndex.from_frame(d[["club", "match"]]))
    x = x.assign(row=row.reindex(pd.MultiIndex.from_frame(x[["club", "match"]])).to_numpy()).sort_values("row")
    totals = x.groupby("row")[["missing", "not_there"]].sum()
    d["all_missing"], d["all_not_there"] = totals.missing, totals.not_there
    base = Regression(d, ["all_missing", "all_not_there", "home"])
    clean = lambda a: a - base.Z @ (base.inverse @ (base.Z.T @ a))
    y = clean(d.points.to_numpy(float))
    # For each club: its rows in d, and one column per regular saying when he was missing / not there.
    clubs = [(g.row.unique(), *(g.pivot(index="row", columns="player", values=c).to_numpy(float) for c in ("missing", "not_there")))
             for _, g in x.groupby("club")]
    draws = []
    for _ in range(SHUFFLES // 200):
        a, b = np.zeros((len(d), 200)), np.zeros((len(d), 200))
        for rows, missing, not_there in clubs:
            pick = rng.integers(missing.shape[1], size=200)
            a[rows], b[rows] = missing[:, pick], not_there[:, pick]
        a, b = clean(a), clean(b)
        aa, bb, ab = (a * a).sum(0), (b * b).sum(0), (a * b).sum(0)
        draws.append((bb * (y @ a) - ab * (y @ b)) / (aa * bb - ab**2))
    draws = np.concatenate(draws)
    save(pd.DataFrame({"points_gap": draws}), "absence_shuffles")
    return {"shuffles": len(draws), "observed_gap": observed, "luck_low": np.percentile(draws, 2.5), "luck_high": np.percentile(draws, 97.5),
            "share_of_shuffles_at_least_as_large": float((np.abs(draws - draws.mean()) >= abs(observed - draws.mean())).mean())}


# ---------------------------------------------------------------- 3


def effect(t, outcome, cause, extra=()):
    b, v = Regression(t, [cause, *extra, "home"]).fit(outcome)
    se = np.sqrt(v.loc[cause, cause])
    return {"effect": b[cause], "low": b[cause] - 1.96 * se, "high": b[cause] + 1.96 * se}


def between_clubs(t):
    c = t.groupby(["season", "club"]).agg(
        matches=("points", "size"), points=("points", "mean"), pass_share=("pass_share", "mean"), goal_difference=("goal_difference", "mean")).reset_index()
    x, y = c.pass_share - c.pass_share.mean(), c.goal_difference
    slope = (x * y).sum() / (x**2).sum()
    e = y - y.mean() - slope * x
    se = np.sqrt((e**2).sum() / (len(c) - 2) / (x**2).sum())
    return c, {"clubs": len(c), "correlation_with_points": c.pass_share.corr(c.points),
               "goals_per_match_per_point_of_share": slope, "low": slope - 1.96 * se, "high": slope + 1.96 * se}


def passing_winning(t):
    t = t[t.season <= LAST]
    clubs, between = between_clubs(t)
    save(clubs, "clubs_pass_share")
    # Within a club-season: how far was this match from what club, opponent and venue would suggest?
    reg = Regression(t, ["home"])
    clean = lambda c: t[c] - reg.Z @ (reg.inverse @ (reg.Z.T @ t[c].to_numpy(float)))
    w = pd.DataFrame({"share": clean("pass_share"), "gd": clean("goal_difference")})
    w = w.groupby(pd.cut(w.share, [-99, -9, -6, -3, 0, 3, 6, 9, 99])).agg(
        matches=("gd", "size"), share=("share", "mean"), goal_difference=("gd", "mean"), se=("gd", "sem")).reset_index(drop=True)
    save(w, "within_club_bins")
    without_top3 = clubs[clubs.groupby("season").points.rank(ascending=False) > 3]
    return {
        "between_clubs": between,
        "correlation_without_each_seasons_top_three": without_top3.pass_share.corr(without_top3.points),
        "within_club_goal_difference": effect(t, "goal_difference", "pass_share"),
        "within_club_points": effect(t, "points", "pass_share"),
        "within_club_chance_difference": effect(t, "chance_difference", "pass_share"),
        "goal_lead_on_later_pass_share": effect(t, "pass_share_second", "lead_half", ["pass_share_half"]),
        "first_half_share_on_second_half_goals": effect(t, "second_half_difference", "pass_share_half", ["lead_half"]),
        "first_half_share_on_second_half_goals_when_level": effect(t[t.lead_half.eq(0)], "second_half_difference", "pass_share_half"),
        "matches_level_at_half_time": int(t.lead_half.eq(0).sum() / 2),
    }


# ---------------------------------------------------------------- 4


def new_season(t, s):
    n = t[t.season.eq(NEW)]
    r = s[s.season.eq(NEW) & s.minutes.ge(600) & s.line.ne("GK")]  # half a season, so a lower bar
    top, danger = top_of(r, "passes_per_90"), top_of(r, "threat_per_90")
    return {
        "matches": len(n) // 2, "last_date": str(n.date.max().date()), "between_clubs": between_clubs(n)[1],
        "within_club_goal_difference": effect(n, "goal_difference", "pass_share"),
        "goal_lead_on_later_pass_share": effect(n, "pass_share_second", "lead_half", ["pass_share_half"]),
        "top_passer_share_of_passes": top.passes_share.mean(), "top_passer_share_of_threat": top.threat_share.mean(),
        "same_player_leads_both": int(top.set_index("club").player.eq(danger.set_index("club").player).sum()), "clubs": len(top),
    }


# ---------------------------------------------------------------- 5


def check_grok(t):
    if not GROK.exists():
        return None
    g = pd.read_csv(GROK / "data/player_season_passing.csv")
    team = pd.read_csv(GROK / "data/team_season_passing_and_table.csv")
    mine = t[t.season.eq(LAST)].groupby("team").agg(passes=("passes", "sum"), points=("points", "sum"))
    rest = team[team.position > 3]
    tests = pd.read_csv(GROK / "outputs/correlations.csv")
    return {
        "grok_total_passes": team.team_passes_attempted.sum(), "my_total_passes": mine.passes.sum(),
        "points_tables_match": sorted(team.points) == sorted(mine.points),
        "players_labelled_substitute": int(g.position.eq("Substitute").sum()), "players": len(g),
        "substitutes_with_900_minutes": int((g.position.eq("Substitute") & g.minutes.ge(900)).sum()),
        "correlations_tested": len(tests), "clubs_behind_each_correlation": int(tests.n.max()),
        "passes_vs_points_all_18": team.team_passes_attempted.corr(team.points),
        "passes_vs_points_without_top_three": rest.team_passes_attempted.corr(rest.points),
    }


# ----------------------------------------------------------------


def main():
    OUT.mkdir(exist_ok=True)
    t, p = load()
    s = season_totals(t, p)
    study = t[t.season <= LAST]
    summary = {
        "matches": len(study) // 2, "passes": int(study.passes.sum()), "seasons": study.season.nunique(),
        "measure_checks": measure_checks(study, p[p.season <= LAST]), "shares": shares(s), "absence": absence(t, p, s), "passing_winning": passing_winning(t),
        "new_season": new_season(t, s), "grok_check": check_grok(t),
    }
    text = json.dumps(summary, indent=2, default=lambda v: round(float(v), 4))
    (OUT / "summary.json").write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
