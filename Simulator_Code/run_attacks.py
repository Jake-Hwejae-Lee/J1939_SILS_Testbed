# -*- coding: utf-8 -*-
"""escar 공격 11종을 정상 데이터에 주입 (faithful/physical) 후 반응 검증."""
import os
import sys
import pandas as pd
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nodes import Simulator
from scenarios import ALL_SCENARIOS
from attacks import SPEC, ATTACK_NAMES, ATTACKS, inject, WINDOW
from j1939_core import frame_time

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "datasets")
os.makedirs(OUT, exist_ok=True)
DURATION = float(os.environ.get("SILS_DURATION", "600"))
MODE = os.environ.get("SILS_ATTACK_MODE", "faithful")   # faithful | physical
# 미설정 시 공격별 기본값 사용 (T1=65%, 그 외 DoS=40%). 설정 시 전 공격에 동일 적용.
TARGET_LOAD = float(os.environ["SILS_TARGET_LOAD"]) if "SILS_TARGET_LOAD" in os.environ else None
BASE_SCENARIO = "urban_stop_and_go"


def base_frames():
    sc = ALL_SCENARIOS[BASE_SCENARIO](7)
    sim = Simulator(seed=7)
    return sim.run(DURATION, scenario=sc).frames


def bus_load(frames, lo, hi):
    win = [f for f in frames if lo <= f.t <= hi]
    return sum(frame_time(len(f.data)) for f in win) / (hi - lo) * 100


if __name__ == "__main__":
    print(f"모드: {MODE}  |  주입 구간: {WINDOW[0]:.0f}~{WINDOW[1]:.0f}s\n")
    print("베이스 생성 중...")
    base = base_frames()
    base_load = bus_load(base, *WINDOW)
    print(f"  {len(base):,} 프레임, 정상 버스부하 {base_load:.1f}%\n")

    print(f"{'Type':<5}{'명칭':<24}{'주입':>9}{'비율%':>8}{'부하%':>7}  설명")
    print("-" * 100)
    rows = []
    for aid in ATTACKS:
        frames = inject(base, aid, seed=7, mode=MODE, target_load=TARGET_LOAD)
        atk = [f for f in frames if f.label == 1]
        load = bus_load(frames, *WINDOW)
        df = pd.DataFrame([f.to_row() for f in frames])
        fn = f"{OUT}/attack_{aid}_{ATTACK_NAMES[aid].replace(' ','_')}.csv"
        df.to_csv(fn, index=False)
        rows.append(dict(attack=aid, name=ATTACK_NAMES[aid], n_inject=len(atk),
                         n_total=len(frames), atk_ratio=round(len(atk) / len(frames) * 100, 4),
                         bus_load=round(load, 1)))
        print(f"{aid:<5}{ATTACK_NAMES[aid]:<24}{len(atk):>9,}{len(atk)/len(frames)*100:>7.2f}%"
              f"{load:>7.1f}  {SPEC[aid]['note'][:44]}")

    summ = pd.DataFrame(rows)
    summ.to_csv(f"{OUT}/_attack_summary_{MODE}.csv", index=False)
    print(f"\n저장: {OUT}/attack_*.csv  (mode={MODE})")
