"""GPT | Predict passing and results before kickoff. Freeze models after 2025/26."""
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

HERE = Path(__file__).resolve().parent
WINDOW = 5
FORM = ["points", "gd"]
PASS = ["attempts", "accuracy", "key", "third"]
SHARE = ["hhi", "top_share"]
SPECS = {"form": FORM, "passing": FORM+PASS, "concentration": FORM+PASS+SHARE}
TARGETS = ["attempts", "accuracy", "top_share"]
METHODS = ("own", "home_form", "ridge")
TEAM_X = ["home_flag", "own_attempts", "own_accuracy", "own_top_share", "own_hhi",
          "opp_attempts", "opp_accuracy", "opp_top_share", "opp_hhi",
          "opp_conceded", "own_gd", "opp_gd"]
ORDER = ["H", "D", "A"]


def load(path, season):
    fixtures = pd.read_csv(path / f"fixtures_{season}.csv")
    players = pd.read_csv(path / "player_match_passing.csv")
    played = fixtures[fixtures.match_status.eq("Played")].copy()
    if fixtures.match_id.duplicated().any() or players.duplicated(
            ["match_id", "team_id", "player_id"]).any():
        raise ValueError("Duplicate match or player record")
    if played[["home_score", "away_score"]].isna().any().any():
        raise ValueError("Completed game without full-time scores")
    fields = ["totalPass", "accuratePass", "totalAttAssist", "successfulFinalThirdPasses"]
    if (players[fields].isna().any().any() or (players[fields] < 0).any().any()
            or (players.accuratePass > players.totalPass).any()):
        raise ValueError("Missing or invalid passing figures")
    expected = {(r.match_id, team) for r in played.itertuples()
                for team in (r.home_team_id, r.away_team_id)}
    if set(zip(players.match_id, players.team_id)) != expected:
        raise ValueError("Played games and player data differ. Refresh both tables together.")
    names = players.groupby("team_id").team_name.first().to_dict()
    data = {}
    for key, group in players.groupby(["match_id", "team_id"]):
        counts = dict(zip(group.player_id, group.totalPass))
        total = sum(counts.values())
        if total <= 0:
            raise ValueError(f"No pass attempts in {key}")
        data[key] = dict(attempts=total, accuracy=group.accuratePass.sum()/total,
                         key=group.totalAttAssist.sum(), third=group.successfulFinalThirdPasses.sum(),
                         hhi=sum((k/total)**2 for k in counts.values()), top_share=max(counts.values())/total,
                         counts=counts, names=dict(zip(group.player_id, group.player_name)))
    fixtures["date"] = pd.to_datetime(fixtures.match_date.str[:10], errors="raise")
    fixtures["home"] = fixtures.home_team_id.map(names)
    fixtures["away"] = fixtures.away_team_id.map(names)
    return fixtures.sort_values(["date", "match_id"]), data


def summarize(history):
    recent = history[-WINDOW:]
    totals = Counter()
    names = {}
    for game in recent:
        totals.update(game["counts"])
        names.update(game["names"])
    leader = min(totals, key=lambda k: (-totals[k], k))
    avg = {col: np.mean([s[col] for s in recent]) for col in FORM+PASS+SHARE+["conceded"]}
    return avg, leader, names[leader], recent[-1]["date"]


def features(fixtures, stats):
    history = defaultdict(list)
    matches, teams = [], []
    for date, games in fixtures.groupby("date", sort=True):
        updates = []
        for r in games.itertuples():
            h, a = r.home_team_id, r.away_team_id
            ids = [h, a]
            obs = r.match_status == "Played"
            if obs:
                goals = r.home_score - r.away_score
                for i, team in enumerate(ids):
                    gd = goals if i == 0 else -goals
                    updates.append((team, dict(stats[r.match_id, team], date=date, gd=gd,
                                      points=3 if gd > 0 else int(gd == 0),
                                      conceded=stats[r.match_id, ids[1-i]]["attempts"])))
            if min(len(history[h]), len(history[a])) < WINDOW:
                continue
            pair = [summarize(history[j]) for j in ids]
            info = dict(match_id=r.match_id, date=date, home=r.home, away=r.away,
                        through=max(x[3] for x in pair), played=obs)
            delta = {k: pair[0][0][k] - pair[1][0][k] for k in FORM+PASS+SHARE}
            label = ("H" if goals > 0 else "A" if goals < 0 else "D") if obs else None
            matches.append(dict(info, **delta, actual=label))
            for i, team in enumerate(ids):
                own, leader, name, _ = pair[i]
                row = dict(info, team_id=team, home_flag=1-i, team=[r.home, r.away][i],
                           leader_id=leader, leader=name)
                for prefix, values in [("own_", own), ("opp_", pair[1-i][0])]:
                    row.update({prefix+k: v for k, v in values.items()})
                if obs:
                    actual = stats[r.match_id, team]
                    row.update({k: actual[k] for k in TARGETS})
                    row["hit"] = actual["counts"].get(leader, 0) == max(actual["counts"].values())
                    row["appeared"] = leader in actual["counts"]
                teams.append(row)
        # No match from this date can inform any other match on this date.
        for team, result in updates:
            history[team].append(result)
    return pd.DataFrame(matches), pd.DataFrame(teams)


def forecast(train, current):
    mt, tt = train
    m, t = (df.copy() for df in current)
    for label, cols in SPECS.items():
        pipe = make_pipeline(StandardScaler(), LogisticRegression(C=0.2, max_iter=1000))
        pipe.fit(mt[cols], mt.actual)
        probs = pipe.predict_proba(m[cols])
        for c in ORDER:
            m[label+"_"+c] = probs[:, list(pipe.classes_).index(c)]
    for c in ORDER:
        m["prior_"+c] = (mt.actual == c).mean()
    # Same regularization, with and without opponent information.
    home_form = [c for c in TEAM_X if not c.startswith("opp_")]
    for y in TARGETS:
        for variant, cols in [("home_form", home_form), ("ridge", TEAM_X)]:
            fit = make_pipeline(StandardScaler(), Ridge(alpha=50)).fit(tt[cols], tt[y])
            t[variant+"_"+y] = np.clip(fit.predict(t[cols]), 0, np.inf if y == "attempts" else 1)
    return m, t


def metrics(m, t):
    rows = []
    for key in ["prior", *SPECS]:
        probs = m[[key+"_"+c for c in ORDER]].to_numpy()
        truth = m.actual.to_numpy()[:, None] == np.array(ORDER)
        if len(probs) and (not np.allclose(probs.sum(axis=1), 1) or not truth.any(axis=1).all()):
            raise ValueError("Invalid results or probabilities")
        if len(m):
            rows.append(dict(target="home_draw_away", model=key, n=len(m),
                             log_loss=-np.log(probs[truth].clip(1e-15)).mean(),
                             brier=np.square(probs-truth).sum(axis=1).mean(),
                             accuracy=(probs.argmax(axis=1) == truth.argmax(axis=1)).mean()))
    for y in TARGETS:
        for model in METHODS:
            e = t[model+"_"+y] - t[y]
            rows.append(dict(target=y, model=model, n=len(e), mae=e.abs().mean(),
                             rmse=np.sqrt((e**2).mean())))
    rows.append(dict(target="top_passer", model="last5_total", n=len(t), accuracy=t.hit.mean(),
                     appeared=t.appeared.mean()))
    return pd.DataFrame(rows)


def run(root: Path, out: Path):
    source = root / "liga-portugal-passing/data"
    old = load(source, "2025_2026")
    now = load(source / "2026_2027", "2026_2027")
    train = features(*old)
    if len(old[1]) != 612 or len(now[1]) != 268 or not train[0].played.all():
        raise ValueError("Use the pinned 306 + 134 snapshot for this frozen study")
    m, t = forecast(train, features(*now))
    schedule = pd.read_csv(HERE / "kickoffs.csv")
    board = schedule.merge(m[~m.played], on=["home", "away"], validate="one_to_one")
    if (len(board) != len(schedule) or
        not (board.date.dt.strftime("%Y-%m-%d") == board.kickoff_utc.str[:10]).all() or
        not (board.through <= pd.Timestamp("2026-12-22")).all()):
        raise ValueError("Reconcile kickoff and snapshot dates")
    club = board[["official_id", "match_id", "kickoff_utc"]].merge(
        t, on="match_id", validate="one_to_many")
    keys = ["match_id", "through", "home", "away"]
    pred = [key+"_"+c for key in ["prior", *SPECS] for c in ORDER]
    clubcols = ["team_id", "team", "leader_id", "leader",
                *[model+"_"+y for y in TARGETS for model in METHODS]]
    check = metrics(m[m.played], t[t.played])
    check["training_matches"] = len(train[0])
    outputs = {
        "liga_scores": check,
        "liga_fixtures": board[list(schedule)+keys[:2]+pred],
        "liga_passing": club[["official_id", "kickoff_utc", "match_id", "through"]+clubcols],
        "liga_replay": m.loc[m.played, ["date"]+keys+["actual"]+pred],
        "liga_team_replay": t.loc[t.played, ["date", "match_id", "through"]+clubcols
                                   + TARGETS + ["hit", "appeared"]],
    }
    for key, df in outputs.items():
        df.to_csv(out / f"{key}.csv", index=False, float_format="%.8f")
