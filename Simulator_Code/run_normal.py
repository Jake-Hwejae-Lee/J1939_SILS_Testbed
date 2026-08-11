# -*- coding: utf-8 -*-
"""정상 주행 데이터셋 생성 — 5개 시나리오."""
import os
import sys
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nodes import Simulator
from scenarios import ALL_SCENARIOS

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "datasets")
os.makedirs(OUT, exist_ok=True)

DURATION = float(os.environ.get("SILS_DURATION", "600"))


def run_one(name: str, seed: int):
    sc = ALL_SCENARIOS[name](seed)
    sim = Simulator(seed=seed)
    bus = sim.run(DURATION, scenario=sc)
    st = bus.stats()
    df = pd.DataFrame([f.to_row() for f in bus.frames])
    path = f"{OUT}/normal_{name}.csv"
    df.to_csv(path, index=False)
    return st, df, path


if __name__ == "__main__":
    print(f"{'시나리오':<22} {'프레임':>9} {'시간(s)':>8} {'msg/s':>8} {'버스부하%':>9} {'PGN':>5} {'SA':>4}")
    print("-" * 74)
    rows = []
    for i, name in enumerate(ALL_SCENARIOS):
        st, df, path = run_one(name, seed=100 + i)
        print(f"{name:<22} {st['n']:>9,} {st['duration_s']:>8.1f} {st['msg_per_s']:>8.1f} "
              f"{st['bus_load_pct']:>9.2f} {df.PGN.nunique():>5} {df.SA.nunique():>4}")
        rows.append(dict(scenario=name, **st, n_pgn=df.PGN.nunique(), n_sa=df.SA.nunique()))
    pd.DataFrame(rows).to_csv(f"{OUT}/_normal_summary.csv", index=False)
    print(f"\n저장 위치: {OUT}")
