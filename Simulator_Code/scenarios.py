# -*- coding: utf-8 -*-
"""주행 시나리오 — 차량 상태를 시간에 따라 구동한다.

설계 근거
  - 임의 주행이 아니라 구간(segment) 정의로 재현 가능하게 구성
  - 실차 레퍼런스: 2015 KW T660(시가지 stop-and-go, 0~54.7km/h, 제동 15.7%),
                   2014 KW T270(고속 크루즈 104.6km/h, 표준편차 0.1)
"""
from __future__ import annotations
import math
import random
from dataclasses import dataclass

from vehicle import VehicleState

IDLE_RPM = 600.0
MAX_RPM = 2200.0
GEARS = [(0, 0), (1, 12), (2, 22), (3, 34), (4, 48), (5, 64), (6, 82), (7, 104)]


def gear_for(speed: float) -> int:
    g = 0
    for gi, vmax in GEARS:
        if speed >= vmax * 0.72:
            g = gi
    return max(0, g)


def rpm_for(speed: float, gear: int) -> float:
    if speed < 1.0 or gear == 0:
        return IDLE_RPM
    vmax = dict(GEARS).get(gear, 104)
    ratio = speed / max(1.0, vmax)
    return min(MAX_RPM, IDLE_RPM + (MAX_RPM - IDLE_RPM) * min(1.2, ratio) * 0.78)


@dataclass
class Segment:
    dur: float
    target: float        # 목표 속도 km/h
    kind: str = "cruise"  # cruise | accel | decel | brake | idle


class DrivingScenario:
    """구간 리스트를 따라 speed/rpm/torque/brake 및 횡방향 동특성을 갱신.

    steer_scale : 시나리오별 조향 강도 (0=직진 고정, 1=시가지 수준)
    turn_rate   : 분당 평균 선회 횟수
    """

    def __init__(self, name: str, segments: list[Segment], seed: int = 0,
                 cruise: bool = False, steer_scale: float = 0.35,
                 turn_rate: float = 2.0):
        self.name = name
        self.segments = segments
        self.rng = random.Random(seed)
        self.cruise = cruise
        self.steer_scale = steer_scale
        self.turn_rate = turn_rate
        self._turn_until = -1.0
        self._turn_amp = 0.0
        self._turn_t0 = 0.0
        self._turn_dur = 1.0
        self._bounds = []
        t = 0.0
        for s in segments:
            self._bounds.append((t, t + s.dur, s))
            t += s.dur
        self.total = t

    def _seg(self, t: float):
        tt = t % self.total if self.total > 0 else 0.0
        for a, b, s in self._bounds:
            if a <= tt < b:
                return s, (tt - a) / max(1e-6, s.dur)
        return self._bounds[-1][2], 1.0

    def update(self, st: VehicleState, t: float):
        seg, prog = self._seg(t)
        prev = st.speed

        # 실제 경과시간 dt 기반 물리 적분 (tick 빈도와 무관하게 일관)
        last = getattr(self, "_last_t", None)
        dt = 0.0 if last is None else max(0.0, min(0.5, t - last))
        self._last_t = t

        tgt = 0.0 if seg.kind in ("idle", "pto", "overrun") else seg.target

        # 시간상수 τ (s) 기반 1차 지연. 목표 접근율 = 1 - exp(-dt/τ)
        tau = {"accel": 4.0, "decel": 5.0, "brake": 1.6,
               "cruise": 8.0, "idle": 2.0,
               # coast: 스로틀 닫힘 타행 -> 속도가 천천히 감쇠
               # pto/overrun: 정차 기동 (아래 별도 처리)
               "coast": 25.0, "pto": 2.0, "overrun": 2.0}[seg.kind]
        alpha = 1.0 - math.exp(-dt / tau) if dt > 0 else 0.0
        st.speed += (tgt - st.speed) * alpha
        # 차체 종가속도(SPN 1810)는 '노면 미세변동 노이즈를 더하기 전' 결정론적 동역학에서만 산출한다.
        # 노이즈는 √dt로 스케일되므로 이를 포함해 미분(/dt)하면 1/√dt로 발산해(dt=0.01s에서
        # 노이즈만으로 ±2.5 m/s²) 물리적으로 불가능한 가속도가 만들어진다 (브라운 운동 미분 문제).
        speed_dyn = st.speed
        # 노면 미세 변동: 시간 기반 OU 노이즈 (dt 스케일 → tick 수와 무관)
        if st.speed > 1.0 and dt > 0:
            st.speed += self.rng.gauss(0, 0.9) * math.sqrt(dt)
        # 정지 스냅은 목표가 0(정차/감속)일 때만 — 가속 초기 저속 구간을 죽이지 않도록
        if st.speed < 0.4 and tgt < 1.0:
            st.speed = 0.0
        elif st.speed < 0.0:
            st.speed = 0.0

        # 순간 가속도 (m/s²) — 토크/제동 판정 및 SPN 1810용. 노이즈 제외한 결정론적 성분.
        accel_ms2 = ((speed_dyn - prev) / 3.6) / dt if dt > 0 else 0.0
        st.gear = gear_for(st.speed)
        # rpm 은 목표값으로 1차 지연 이행 (τ≈0.35 s). 즉시 대입하면 변속 시
        # 20 ms 프레임 하나에 수백 rpm 이 점프한다 — 실차 클러치 단속은
        # 0.3~0.5 s 에 걸쳐 일어난다 (NOTES §22.2).
        rpm_t = rpm_for(st.speed, st.gear)
        a_r = 1.0 - math.exp(-dt / 0.35) if dt > 0 else 1.0
        st.rpm += (rpm_t - st.rpm) * a_r + self.rng.gauss(0, 6) * math.sqrt(max(dt, 1e-3) / 0.02)

        # 토크/제동: 가속도(m/s²) 기반. 실차 트럭 가감속 범위 ±3 m/s² 수준
        if seg.kind == "brake" or (accel_ms2 < -0.15 and seg.kind == "decel"):
            st.brake_sw = 1
            st.brake_pedal = min(100.0, 12.0 + abs(accel_ms2) * 22)
            st.torque_pct = max(-40.0, -6.0 - abs(accel_ms2) * 12)
            st.demand_pct = 0.0
            st.accel_pedal = 0.0
            st.retarder_pct = min(60.0, abs(accel_ms2) * 20)
        else:
            st.brake_sw = 0
            st.brake_pedal = 0.0
            st.retarder_pct = 0.0
            if seg.kind == "coast" and st.speed > 1.0:
                # 타행(관성 주행): 스로틀 닫힘, 보기류·마찰 수준의 저부하.
                # 기본 부하식(14+0.28v)으로는 주행 중 저부하(<25%)가 원리적으로
                # 나오지 않으므로 내리막/타행은 별도 기동으로 모델링한다.
                st.torque_pct = max(1.0, min(24.0, 10.0 + self.rng.gauss(0, 3)))
                st.demand_pct = st.torque_pct
                st.accel_pedal = 0.0
            else:
                load = 14.0 + max(0.0, accel_ms2) * 26 + st.speed * 0.28
                st.torque_pct = max(0.0, min(96.0, load + self.rng.gauss(0, 1.2)))
                st.demand_pct = min(100.0, st.torque_pct + self.rng.uniform(0, 5))
                st.accel_pedal = min(100.0, st.torque_pct * 0.92)

        if st.speed < 1.0:
            st.idle = True
            st.rpm = IDLE_RPM + self.rng.gauss(0, 4)
            st.torque_pct = max(0.0, 6.0 + self.rng.gauss(0, 1))
            st.clutch_sw = 1
        else:
            st.idle = False
            st.clutch_sw = 0

        # 정차 기동 (진단 세션): 공회전 오버라이드 뒤에 적용해야 한다.
        if st.speed < 1.0 and seg.kind == "pto":
            # PTO 부하 시험 — 보기류 구동으로 무주행 부하. seg.target = 토크 %
            st.rpm = 1150.0 + self.rng.gauss(0, 8)
            st.torque_pct = max(0.0, min(96.0, seg.target + self.rng.gauss(0, 1.5)))
            st.demand_pct = st.torque_pct
            st.accel_pedal = 0.0
        elif st.speed < 1.0 and seg.kind == "overrun":
            # 리브다운(연료 차단) — 무부하 0 % 토크, rpm 은 고속 공회전에서 감쇠
            a_o = 1.0 - math.exp(-dt / 1.2) if dt > 0 else 0.0
            st.rpm += (IDLE_RPM + 80.0 - st.rpm) * a_o
            st.torque_pct = 0.0
            st.demand_pct = 0.0
            st.accel_pedal = 0.0

        st.cruise_on = 1 if (self.cruise and seg.kind == "cruise" and st.speed > 60) else 0
        st.cruise_set = seg.target if st.cruise_on else 0.0

        self._update_lateral(st, t, dt, accel_ms2)

        # 적산값 (실제 dt 기반)
        d_km = st.speed * dt / 3600.0
        d_l = st.fuel_rate * dt / 3600.0
        st.odo_km += d_km
        st.trip_km += d_km
        st.fuel_used_l += d_l
        st.trip_fuel_l += d_l
        st.engine_hours += dt / 3600.0
        st.engine_revs += st.rpm * dt / 60.0      # rpm[rev/min] x dt[s] / 60 = 회전수 (SPN 249)
        st.fuel_level = max(5.0, st.fuel_level - st.fuel_rate * dt / 3600.0 / 400.0 * 100)
        # DEF(요소수)는 연료의 약 3% 소모, 탱크 용량 60L 기준 (SPN 1761)
        st.def_level = max(5.0, st.def_level - st.fuel_rate * 0.03 * dt / 3600.0 / 60.0 * 100)

    # ------------------------------------------------------------------
    def _update_lateral(self, st, t, dt, accel_ms2):
        """조향각·Yaw rate·횡/종가속도 (VDC2, PGN 61449).

        물리 관계 (자전거 모델):
          δ_road = δ_wheel / i_s          (i_s = 조향 기어비, 대형트럭 약 20:1)
          yaw_rate = v / L * tan(δ_road)  (L = 축거, 대형트럭 약 6 m)
          a_lat    = v * yaw_rate
        """
        v = st.speed / 3.6                       # m/s
        st.lon_accel = max(-12.5, min(12.5, accel_ms2))

        if st.speed < 1.0:
            # 정차 중에는 조향을 유지 (제자리 조향은 드묾)
            st.steer_rad *= 0.98
            st.yaw_rate = 0.0
            st.lat_accel = 0.0
            return

        # 선회 이벤트 발생 (포아송)
        if t > self._turn_until and dt > 0:
            if self.rng.random() < self.turn_rate / 60.0 * dt:
                self._turn_dur = self.rng.uniform(2.5, 6.0)
                self._turn_t0 = t
                self._turn_until = t + self._turn_dur
                # 저속일수록 큰 조향각 (교차로 회전), 고속은 완만한 곡선
                base = 7.0 if st.speed < 35 else (2.2 if st.speed < 70 else 0.8)
                self._turn_amp = (base * self.steer_scale
                                  * self.rng.choice([-1, 1]) * self.rng.uniform(0.6, 1.4))

        if t <= self._turn_until:
            # 선회 구간: 반주기 사인으로 진입-유지-복귀
            ph = (t - self._turn_t0) / max(1e-6, self._turn_dur)
            target = self._turn_amp * math.sin(math.pi * min(1.0, max(0.0, ph)))
        else:
            target = 0.0

        # 차선 유지용 미세 조향 (고속일수록 작음)
        keep = 0.10 * self.steer_scale * math.sin(0.7 * t + self.rng.gauss(0, 0.02))
        target += keep / (1.0 + st.speed / 40.0)

        # 조향 응답 (1차 지연)
        st.steer_rad += (target - st.steer_rad) * (1.0 - math.exp(-dt / 0.35)) if dt > 0 else 0.0
        st.steer_rad = max(-31.3, min(31.3, st.steer_rad))
        st.steer_turns = int(st.steer_rad / (2 * math.pi))

        STEER_RATIO, WHEELBASE = 20.0, 6.0
        delta_road = st.steer_rad / STEER_RATIO
        st.yaw_rate = max(-3.9, min(3.9, v / WHEELBASE * math.tan(delta_road)))
        st.lat_accel = max(-15.6, min(15.6, v * st.yaw_rate))


# ---------------------------------------------------------------- 시나리오 정의
def urban_stop_and_go(seed=1):
    """시가지 정체 — T660 레퍼런스 (0~55 km/h, 잦은 정차/제동)."""
    segs = []
    rng = random.Random(seed)
    for _ in range(9):
        segs += [
            Segment(rng.uniform(3, 6), 0, "idle"),
            Segment(rng.uniform(6, 11), rng.uniform(28, 52), "accel"),
            Segment(rng.uniform(4, 9), rng.uniform(28, 52), "cruise"),
            Segment(rng.uniform(3, 6), rng.uniform(6, 16), "brake"),
        ]
    return DrivingScenario("urban_stop_and_go", segs, seed, steer_scale=1.0, turn_rate=6.0)


def highway_cruise(seed=2):
    """고속 크루즈 — T270 레퍼런스 (정속 100~105 km/h)."""
    segs = [Segment(30, 0, "idle"), Segment(45, 100, "accel")]
    rng = random.Random(seed)
    for _ in range(8):
        segs += [Segment(rng.uniform(50, 90), rng.uniform(99, 105), "cruise"),
                 # 내리막 타행: 크루즈 해제 후 저부하로 활강 (low x 80+)
                 Segment(rng.uniform(18, 28), rng.uniform(78, 88), "coast"),
                 Segment(rng.uniform(10, 20), rng.uniform(99, 104), "accel")]
    return DrivingScenario("highway_cruise", segs, seed, cruise=True, steer_scale=0.25, turn_rate=0.8)


def rural_mixed(seed=3):
    """국도 혼합 — 가감속·중속 순항에 추월 기동 포함.

    추월(55~70 -> 95~105 강가속)은 60–80 km/h 구간을 전부하로 통과한다.
    이 구간이 있어야 결합 상태공간(속도x부하)의 (full, 60–80) 셀이
    유의미한 체류로 커버된다 — 커버리지는 구성이다."""
    segs = []
    rng = random.Random(seed)
    for _ in range(7):
        segs += [
            Segment(rng.uniform(10, 18), rng.uniform(58, 78), "accel"),
            Segment(rng.uniform(15, 30), rng.uniform(58, 78), "cruise"),
            # 추월 1: 강가속(전부하로 60-80 통과) -> 짧은 유지 -> 복귀
            Segment(rng.uniform(9, 13), rng.uniform(98, 106), "accel"),
            Segment(rng.uniform(2, 4), rng.uniform(98, 106), "cruise"),
            Segment(rng.uniform(5, 8), rng.uniform(60, 72), "decel"),
            # 등판 가속: 고부하(중강도)로 60-80 대역을 천천히 통과 x2
            Segment(rng.uniform(10, 14), rng.uniform(82, 90), "accel"),
            Segment(rng.uniform(4, 7), rng.uniform(62, 74), "decel"),
            Segment(rng.uniform(10, 14), rng.uniform(83, 89), "accel"),
            Segment(rng.uniform(4, 7), rng.uniform(60, 72), "decel"),
            # 타행 2회: 저부하로 40-60, 60-80 대역 활강.
            # 타행 후 복귀는 강가속 — 40-60 대역을 전부하로 통과한다.
            Segment(rng.uniform(15, 25), rng.uniform(40, 48), "coast"),
            Segment(rng.uniform(9, 13), rng.uniform(84, 92), "accel"),
            Segment(rng.uniform(15, 25), rng.uniform(55, 65), "coast"),
            Segment(rng.uniform(8, 12), rng.uniform(62, 74), "accel"),
            # 추월 2, 3
            Segment(rng.uniform(9, 12), rng.uniform(96, 104), "accel"),
            Segment(rng.uniform(5, 8), rng.uniform(58, 70), "decel"),
            Segment(rng.uniform(9, 12), rng.uniform(100, 108), "accel"),
            Segment(rng.uniform(5, 8), rng.uniform(58, 70), "decel"),
            Segment(rng.uniform(5, 10), rng.uniform(28, 45), "decel"),
            Segment(rng.uniform(6, 12), rng.uniform(28, 45), "cruise"),
            Segment(rng.uniform(3, 6), rng.uniform(8, 20), "brake"),
            Segment(rng.uniform(2, 5), 0, "idle"),
        ]
    return DrivingScenario("rural_mixed", segs, seed, steer_scale=0.6, turn_rate=3.0)


def idle_diagnostic(seed=4):
    """정차 공회전 + 진단 세션 기동 (Freightliner 레퍼런스).

    공회전만으로는 정차 열의 저부하 셀 하나만 점유한다. 진단 세션에서
    실제로 수행되는 PTO 부하 시험(무주행 부하 스텝)과 리브다운(연료
    차단, 0 % 토크)을 넣어 정차 x {no-load, mid, high, full} 를 채운다
    — Simulator 실차 로그가 실제로 점유하는 영역이다."""
    segs = [Segment(120, 0, "idle")]
    rng = random.Random(seed)
    for _ in range(3):
        segs += [
            Segment(rng.uniform(24, 30), 38, "pto"),   # mid
            Segment(rng.uniform(24, 30), 62, "pto"),   # high
            Segment(rng.uniform(24, 30), 88, "pto"),   # full
            Segment(rng.uniform(12, 16), 0, "overrun"),
            Segment(rng.uniform(35, 50), 0, "idle"),
        ]
    return DrivingScenario("idle_diagnostic", segs, seed, steer_scale=0.0, turn_rate=0.0)


def hard_braking(seed=5):
    """급제동 반복 — ABS 개입 상황 (T660의 hard braking maneuver)."""
    segs = []
    rng = random.Random(seed)
    for k in range(12):
        # 짝수 사이클은 고속형(62~78)에서 급제동 — 발진 강가속이
        # 40-60 대역을 전부하로 통과하고, 고속 ABS 개입 상황도 포함한다.
        vt = rng.uniform(62, 78) if k % 2 == 0 else rng.uniform(45, 62)
        segs += [
            Segment(rng.uniform(8, 13), vt, "accel"),
            Segment(rng.uniform(3, 6), vt, "cruise"),
            Segment(rng.uniform(2.5, 4.0), rng.uniform(0, 8), "brake"),
            Segment(rng.uniform(2, 4), 0, "idle"),
        ]
    return DrivingScenario("hard_braking", segs, seed, steer_scale=0.5, turn_rate=2.0)


ALL_SCENARIOS = {
    "urban_stop_and_go": urban_stop_and_go,
    "highway_cruise": highway_cruise,
    "rural_mixed": rural_mixed,
    "idle_diagnostic": idle_diagnostic,
    "hard_braking": hard_braking,
}
