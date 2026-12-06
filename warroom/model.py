"""Draft win-probability model.

Features per game (blue perspective): logit-scale Elo difference (computed
chronologically, strictly from earlier games) and a signed champion
vector (+1 for each champion blue picked, -1 for red). A partial draft just has fewer
non-zero entries, so the same model scores a draft as it unfolds. Fit with L2 logistic
regression. The model always scores from blue's side, so the intercept IS the blue-side edge (a separate
constant "blue side" column would be collinear with it and could carry nothing). Elo is updated only AFTER
a game is featurised, so there is no leakage.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from math import exp, log

import numpy as np

from .stats import clean_name
from sklearn.linear_model import LogisticRegression

ELO0, ELO_K = 1500.0, 24.0


class Elo:
    def __init__(self, k: float = ELO_K):
        self.k, self.r = k, {}

    def get(self, team_id: str) -> float:
        return self.r.get(team_id, ELO0)

    def expected(self, a: str, b: str) -> float:
        return 1 / (1 + 10 ** ((self.get(b) - self.get(a)) / 400))

    def update(self, a: str, b: str, a_won: bool) -> None:
        e = self.expected(a, b)
        self.r[a] = self.get(a) + self.k * ((1.0 if a_won else 0.0) - e)
        self.r[b] = self.get(b) + self.k * ((0.0 if a_won else 1.0) - (1 - e))


def champion_index(records: list[dict]) -> dict[str, int]:
    names = sorted({d["champion"] for r in records for d in r["draft"] if d["action"] == "pick" and d["champion"]})
    return {c: i for i, c in enumerate(names)}


def featurize(elo_diff: float, blue_picks, red_picks, cidx: dict[str, int]) -> np.ndarray:
    x = np.zeros(1 + len(cidx))
    x[0] = elo_diff / 400.0
    for c in blue_picks:
        if c in cidx:
            x[1 + cidx[c]] += 1
    for c in red_picks:
        if c in cidx:
            x[1 + cidx[c]] -= 1
    return x


def build_matrix(records: list[dict], cidx: dict[str, int], elo: Elo | None = None):
    """Chronological pass. Returns X, y and the Elo object after all games."""
    elo = elo or Elo()
    X, y = [], []
    for r in records:
        b, rd = r["blue"]["team_id"], r["red"]["team_id"]
        bp = [d["champion"] for d in r["draft"] if d["action"] == "pick" and d["side"] == "blue"]
        rp = [d["champion"] for d in r["draft"] if d["action"] == "pick" and d["side"] == "red"]
        X.append(featurize(elo.get(b) - elo.get(rd), bp, rp, cidx))
        won = r["winner_side"] == "blue"
        y.append(1 if won else 0)
        elo.update(b, rd, won)
    return np.array(X), np.array(y), elo


def metrics(y: np.ndarray, p: np.ndarray) -> dict:
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return {
        "n": int(len(y)),
        "log_loss": float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))),
        "brier": float(np.mean((p - y) ** 2)),
        "accuracy": float(np.mean((p > 0.5) == (y == 1))),
    }


C_GRID = (0.01, 0.03, 0.1, 0.3, 1.0)


def select_C(X: np.ndarray, y: np.ndarray, val_frac: float = 0.25) -> float:
    """Pick L2 strength on the most recent slice of the training data (chronological, no peeking)."""
    cut = int(len(y) * (1 - val_frac))
    if len(set(y[:cut])) < 2:  # tiny/one-sided slice: cannot tune, use a moderate default
        return 0.1
    best, best_ll = C_GRID[0], 9e9
    for C in C_GRID:
        m = LogisticRegression(C=C, max_iter=2000).fit(X[:cut], y[:cut])
        ll = metrics(y[cut:], m.predict_proba(X[cut:])[:, 1])["log_loss"]
        if ll < best_ll:
            best, best_ll = C, ll
    return best


def _row_ll(y, p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def backtest(records: list[dict], test_frac: float = 0.3, C: float | None = None, n_boot: int = 500) -> dict:
    """Train on the earliest games, test on the latest. Compares three models."""
    records = sorted(records, key=lambda r: r["date"])
    cut = int(len(records) * (1 - test_frac))
    cidx = champion_index(records[:cut])
    X, y, _ = build_matrix(records, cidx)
    Xtr, ytr, Xte, yte = X[:cut], y[:cut], X[cut:], y[cut:]
    base_p = np.full(len(yte), ytr.mean())
    elo_cols = [0]
    C_elo = select_C(Xtr[:, elo_cols], ytr)  # baseline gets the same tuning budget as the draft model
    m_elo = LogisticRegression(C=C_elo, max_iter=1000).fit(Xtr[:, elo_cols], ytr)
    C = C or select_C(Xtr, ytr)
    m_full = LogisticRegression(C=C, max_iter=2000).fit(Xtr, ytr)
    res = {
        "train_games": int(cut), "test_games": int(len(yte)),
        "train_until": records[cut - 1]["date"][:10], "test_from": records[cut]["date"][:10],
        "baseline_blue_rate": metrics(yte, base_p),
        "elo_side": metrics(yte, m_elo.predict_proba(Xte[:, elo_cols])[:, 1]),
        "elo_side_draft": metrics(yte, m_full.predict_proba(Xte)[:, 1]),
    }
    # Draft-only value: does knowing the draft help when the teams are equal? (champion block only)
    m_draft = LogisticRegression(C=C, max_iter=2000).fit(Xtr[:, 1:], ytr)
    res["side_draft_no_elo"] = metrics(yte, m_draft.predict_proba(Xte[:, 1:])[:, 1])
    # Paired bootstrap of the log-loss gain of the draft model over Elo+side (positive = draft helps).
    d = _row_ll(yte, m_elo.predict_proba(Xte[:, elo_cols])[:, 1]) - _row_ll(yte, m_full.predict_proba(Xte)[:, 1])
    rng = np.random.default_rng(0)
    boots = [d[rng.integers(0, len(d), len(d))].mean() for _ in range(n_boot)]
    res["draft_gain_logloss"] = {"mean": float(d.mean()), "lo": float(np.percentile(boots, 2.5)),
                                 "hi": float(np.percentile(boots, 97.5))}
    res["C"], res["C_elo"] = C, C_elo
    res["by_picks_revealed"] = _by_step(records[cut:], Xte, yte, m_elo, m_full, cidx)
    return res


def _by_step(test_records, Xte, yte, m_elo, m_full, cidx) -> list[dict]:
    """The product shows a live probability, so score the draft model on PARTIAL drafts too:
    only the first k picks (in draft order) are visible. k=10 is the completed draft."""
    out = []
    for k in (0, 2, 4, 6, 8, 10):
        X = Xte.copy()
        X[:, 1:] = 0
        for i, r in enumerate(test_records):
            seen = [d for d in r["draft"] if d["action"] == "pick"][:k]
            X[i, 1:] = featurize(0, [d["champion"] for d in seen if d["side"] == "blue"],
                                 [d["champion"] for d in seen if d["side"] == "red"], cidx)[1:]
        pe = m_elo.predict_proba(Xte[:, [0]])[:, 1]
        pf = m_full.predict_proba(X)[:, 1]
        out.append({"picks": k, "elo_side_log_loss": metrics(yte, pe)["log_loss"],
                    "draft_log_loss": metrics(yte, pf)["log_loss"]})
    return out


@dataclass
class DraftModel:
    cidx: dict[str, int]
    clf: LogisticRegression
    elo: Elo
    names: dict[str, str] = field(default_factory=dict)
    inv: dict[int, str] = field(default_factory=dict)

    @classmethod
    def fit(cls, records: list[dict], C: float | None = None) -> "DraftModel":
        records = sorted(records, key=lambda r: r["date"])
        cidx = champion_index(records)
        X, y, elo = build_matrix(records, cidx)
        clf = LogisticRegression(C=C or select_C(X, y), max_iter=2000).fit(X, y)
        names = {}
        for r in records:
            for s in ("blue", "red"):
                names[r[s]["team_id"]] = clean_name(r[s]["name"])
        return cls(cidx, clf, elo, names, {i: c for c, i in cidx.items()})

    def predict(self, blue_team: str | None, red_team: str | None, blue_picks, red_picks) -> dict:
        ed = (self.elo.get(blue_team) - self.elo.get(red_team)) if blue_team and red_team else 0.0
        x = featurize(ed, blue_picks, red_picks, self.cidx)
        z = float(self.clf.decision_function([x])[0])
        p = 1 / (1 + exp(-z))
        coef = self.clf.coef_[0]
        parts = [("Team strength (Elo)", float(coef[0] * x[0])), ("Blue side edge", float(self.clf.intercept_[0]))]
        champ = {self.inv[i]: float(coef[1 + i] * x[1 + i]) for i in np.nonzero(x[1:])[0]}
        parts += sorted(champ.items(), key=lambda kv: -abs(kv[1]))
        return {"blue_win": p, "logit": z, "drivers": [{"name": n, "logit": v} for n, v in parts],
                "elo_blue": self.elo.get(blue_team) if blue_team else None,
                "elo_red": self.elo.get(red_team) if red_team else None}

    def champion_effect(self, champion: str) -> float:
        """Logit contribution of this champion being on the blue side (negative = bad for blue)."""
        i = self.cidx.get(champion)
        return float(self.clf.coef_[0][1 + i]) if i is not None else 0.0
