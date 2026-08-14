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
# Class II 보정 프로파일. 미지정 시 calibration_profiles.json 의 default_profile.
PROFILE = os.environ.get("SILS_PROFILE") or None
# Class III 배경 트래픽 생성 여부 (0 이면 표준 계층만 생성)
BACKGROUND = os.environ.get("SILS_BACKGROUND", "1") != "0"
# 다중 패킷 메시지 크기 override. 예: SILS_TP_SIZE=9,1785
TP_SIZE = (tuple(int(x) for x in os.environ["SILS_TP_SIZE"].split(","))
           if os.environ.get("SILS_TP_SIZE") else None)
# 출력 파일 접미사 (설정별 데이터셋을 나란히 두기 위함)
SUFFIX = os.environ.get("SILS_SUFFIX", "")


def run_one(name: str, seed: int):
    sc = ALL_SCENARIOS[name](seed)
    sim = Simulator(seed=seed, profile=PROFILE, background=BACKGROUND,
                    tp_size=TP_SIZE)
    bus = sim.run(DURATION, scenario=sc)
    st = bus.stats()
    df = pd.DataFrame([f.to_row() for f in bus.frames])
    path = f"{OUT}/normal_{name}{SUFFIX}.csv"
    df.to_csv(path, index=False)
    return st, df, path


if __name__ == "__main__":
    print(f"{'시나리오':<22} {'프레임':>9} {'시간(s)':>8} {'msg/s':>8} {'버스부하%':>9} {'PGN':>5} {'SA':>4}")
    print("-" * 74)
    print(Simulator(seed=0, profile=PROFILE).calib.report())
    rows = []
    for i, name in enumerate(ALL_SCENARIOS):
        st, df, path = run_one(name, seed=100 + i)
        print(f"{name:<22} {st['n']:>9,} {st['duration_s']:>8.1f} {st['msg_per_s']:>8.1f} "
              f"{st['bus_load_pct']:>9.2f} {df.PGN.nunique():>5} {df.SA.nunique():>4}")
        rows.append(dict(scenario=name, **st, n_pgn=df.PGN.nunique(), n_sa=df.SA.nunique()))
    pd.DataFrame(rows).to_csv(f"{OUT}/_normal_summary{SUFFIX}.csv", index=False)
    print(f"\n저장 위치: {OUT}")
