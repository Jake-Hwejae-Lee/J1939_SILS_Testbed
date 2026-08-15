# -*- coding: utf-8 -*-
"""차량 상태 모델과 SPN 매핑.

VehicleState : 주행 시나리오가 시간에 따라 갱신하는 물리 상태
SPN_MAP      : SPN -> 상태 변수 유도 함수. 여기 없는 SPN은 정적값 생성기로 처리
"""
from __future__ import annotations
from dataclasses import dataclass, field
import math
import random

# 드라이브트레인 기하 — 변속기 출력축(SPN 191) 산출용.
# 참조 실차 KW T270 실측: 출력축 = 27.73 rpm/(km/h) (5~95% 27.66~27.79로 사실상 고정비),
# 정차 시 출력축 0 rpm(엔진은 776rpm 공회전). 아래 조합이 이 계수와 일치한다.
TIRE_RADIUS_M = 0.5      # 구동륜 유효 반경 (22.5" 계열)
FINAL_DRIVE = 5.23       # 종감속비 (중형트럭 통상 4.88~5.57)
TRACK_M = 2.0            # 윤거(좌우 바퀴 간격). 선회 시 좌우 휠 속도차 산출용


@dataclass
class VehicleState:
    t: float = 0.0
    speed: float = 0.0          # km/h  (SPN 84)
    rpm: float = 600.0          # rpm   (SPN 190)
    torque_pct: float = 0.0     # %     (SPN 513)  실제 엔진 토크
    demand_pct: float = 0.0     # %     (SPN 512)  운전자 요구 토크
    accel_pedal: float = 0.0    # %     (SPN 91)
    brake_pedal: float = 0.0    # %     (SPN 521)
    brake_sw: int = 0           # 0/1   (SPN 597)
    clutch_sw: int = 0          # 0/1   (SPN 598)
    cruise_on: int = 0          # 0/1   (SPN 595)
    cruise_set: float = 0.0     # km/h  (SPN 86)
    gear: int = 0               # -125 offset (SPN 523/524)
    fuel_rate: float = 0.0      # L/h   (SPN 183)
    engine_hours: float = 1000.0
    # 총 회전수(SPN 249)는 rpm을 적분해야 한다. 초기값은 1000h를 평균 1700rpm으로 돈 값.
    engine_revs: float = 1000.0 * 60.0 * 1700.0
    odo_km: float = 12000.0     # 총 주행거리 (SPN 245 km / 917 m)
    trip_km: float = 0.0        # 트립 주행거리 (SPN 244 km / 918 m)
    fuel_used_l: float = 5040.0  # 총 연료사용량 (SPN 250)
    trip_fuel_l: float = 0.0     # 트립 연료 (SPN 182)
    coolant_c: float = 85.0     # degC  (SPN 110)
    oil_temp_c: float = 95.0    # SPN 175
    oil_press_kpa: float = 350.0  # SPN 100
    boost_kpa: float = 120.0    # SPN 102
    intake_c: float = 40.0      # SPN 105
    exhaust_c: float = 300.0    # SPN 173
    battery_v: float = 14.2     # SPN 168 (12V 시스템, 참조차량 KW_T270 실측 11.4~14.2V)
    trans_oil_c: float = 90.0   # SPN 177
    out_shaft_rpm: float = 0.0  # rpm   (SPN 191) 변속기 출력축 — 차속에 종속(엔진 아님)
    gear_ratio: float = 0.0     # -     (SPN 526) 실제 기어비 = 입력축/출력축
    fuel_level: float = 68.0    # %     (SPN 96)
    def_level: float = 78.0     # %     (SPN 1761) DEF(요소수) 탱크 잔량
    ambient_c: float = 22.0     # SPN 171
    retarder_pct: float = 0.0   # SPN 520
    pto_on: int = 0             # SPN 976
    idle: bool = True
    dtc_active: bool = False
    # --- 횡방향 동특성 (VDC2, PGN 61449) ---
    steer_rad: float = 0.0      # rad   (SPN 1807) 조향휠 각도
    steer_turns: int = 0        # turn  (SPN 1811) 조향휠 회전 수
    yaw_rate: float = 0.0       # rad/s (SPN 1808)
    lat_accel: float = 0.0      # m/s²  (SPN 1809)
    lon_accel: float = 0.0      # m/s²  (SPN 1810)

    def derived(self):
        """의존 신호 갱신 (엔진 부하 → 온도/연료 등)."""
        load = max(0.0, self.torque_pct) / 100.0
        self.fuel_rate = 1.5 + 38.0 * load * (0.4 + 0.6 * self.rpm / 2200.0)
        self.boost_kpa = 100.0 + 180.0 * load
        self.exhaust_c = 250.0 + 320.0 * load
        self.oil_press_kpa = 250.0 + 180.0 * (self.rpm / 2200.0)
        # 냉각수 온도는 부하에 느리게 반응
        target = 82.0 + 14.0 * load
        self.coolant_c += (target - self.coolant_c) * 0.002
        self.oil_temp_c += (self.coolant_c + 8.0 - self.oil_temp_c) * 0.002
        # 변속기 유온: 냉각수온에 연동 + 토크컨버터 슬립열로 소폭 더 높음 (SPN_MAP 누락 버그 수정)
        self.trans_oil_c += (self.coolant_c + 10.0 + 8.0 * load - self.trans_oil_c) * 0.0015
        self.intake_c = self.ambient_c + 12.0 + 26.0 * load
        # 배터리 전압: 12V 시스템(알터네이터 레귤레이션 14.2V 근처, 고부하 시 소폭 강하)
        self.battery_v = 14.2 - 0.5 * load

        # 변속기 출력축 속도(SPN 191): 엔진이 아니라 '구동륜'에 강결합된 신호.
        #   출력축rpm = (v/3.6) / (2πr) * 60 * i_fd
        # 토크컨버터/클러치가 엔진을 분리하므로 정차 시 엔진은 공회전해도 출력축은 0이 된다.
        # 계수 검증: 참조 실차 KW T270 실측 27.73 rpm/(km/h) (5~95% 27.66~27.79, 정차 시 0)
        #           → r=0.5m, i_fd=5.23 조합이 27.73과 일치
        self.out_shaft_rpm = (self.speed / 3.6) / (2.0 * math.pi * TIRE_RADIUS_M) * 60.0 * FINAL_DRIVE
        # 실제 기어비(SPN 526) = 입력축(≈엔진) / 출력축.
        # 저속에서는 토크컨버터가 슬립(미락업)해 엔진속도가 입력축과 분리되므로 비가 발산한다.
        # 락업 판정(SPN 573)과 동일하게 5km/h 이상에서만 산출하고, 그 아래는 0(미가용)으로 둔다.
        self.gear_ratio = (self.rpm / self.out_shaft_rpm) if self.speed > 5.0 else 0.0


# ------------------------------------------------------------------
# SPN -> 값 유도. key=SPN, value=lambda(state, rng) -> 물리값
# 출처: J1939DA_202606 SP 정의 (스케일/오프셋은 명세에서 자동 적용됨)
# ------------------------------------------------------------------
SPN_MAP = {
    # --- 엔진 핵심 ---
    190: lambda s, r: s.rpm,                                  # Engine Speed
    513: lambda s, r: s.torque_pct,                           # Actual Engine % Torque
    512: lambda s, r: s.demand_pct,                           # Driver's Demand % Torque
    2432: lambda s, r: s.demand_pct,                          # Engine Demand % Torque
    91:  lambda s, r: s.accel_pedal,                          # Accelerator Pedal Position 1
    92:  lambda s, r: max(0.0, s.torque_pct),                 # Engine % Load At Current Speed
    899: lambda s, r: 3 if s.torque_pct > 1 else 1,           # Engine Torque Mode
    1675: lambda s, r: 0,                                     # Engine Starter Mode
    1483: lambda s, r: 0,                                     # SA of Controlling Device
    # --- 차속/제동 ---
    84:  lambda s, r: s.speed,                                # Wheel-Based Vehicle Speed
    517: lambda s, r: s.speed,                                # Cruise Control Set Speed 계열
    597: lambda s, r: s.brake_sw,                             # Brake Switch
    598: lambda s, r: s.clutch_sw,                            # Clutch Switch
    521: lambda s, r: s.brake_pedal,                          # Brake Pedal Position
    595: lambda s, r: s.cruise_on,                            # Cruise Control Active
    596: lambda s, r: s.cruise_on,                            # Cruise Control Enable
    86:  lambda s, r: s.cruise_set,                           # Cruise Control Set Speed
    69:  lambda s, r: 1,                                      # Two Speed Axle Switch
    70:  lambda s, r: 0,                                      # Parking Brake Switch
    1633: lambda s, r: 0,                                     # Cruise Control Pause Switch
    # --- 변속기 ---
    523: lambda s, r: s.gear,                                 # Transmission Current Gear
    524: lambda s, r: s.gear,                                 # Transmission Selected Gear
    # SPN 526은 '기어 번호'가 아니라 Transmission Actual Gear Ratio(스케일 0.001, 0~64.255)
    526: lambda s, r: s.gear_ratio,                           # Transmission Actual Gear Ratio
    191: lambda s, r: s.out_shaft_rpm,                        # Transmission Output Shaft Speed
    161: lambda s, r: s.rpm,                                  # Transmission Input Shaft Speed
    573: lambda s, r: 1 if s.speed > 5 else 0,                # Torque Converter Lockup
    560: lambda s, r: 0,                                      # Trans Driveline Engaged
    # --- 연료/온도/압력 ---
    183: lambda s, r: s.fuel_rate,                            # Fuel Rate
    184: lambda s, r: max(0.5, s.speed / max(1.0, s.fuel_rate)),  # Instantaneous Fuel Economy
    185: lambda s, r: max(0.5, s.speed / max(1.0, s.fuel_rate)),  # Average Fuel Economy
    96:  lambda s, r: s.fuel_level,                           # Fuel Level 1
    110: lambda s, r: s.coolant_c,                            # Engine Coolant Temperature
    175: lambda s, r: s.oil_temp_c,                           # Engine Oil Temperature 1
    177: lambda s, r: s.trans_oil_c,                          # Transmission Oil Temperature 1
    100: lambda s, r: s.oil_press_kpa,                        # Engine Oil Pressure
    102: lambda s, r: s.boost_kpa,                            # Boost Pressure
    105: lambda s, r: s.intake_c,                             # Intake Manifold 1 Temperature
    173: lambda s, r: s.exhaust_c,                            # Exhaust Gas Temperature
    171: lambda s, r: s.ambient_c,                            # Ambient Air Temperature
    172: lambda s, r: s.ambient_c + 8,                        # Air Inlet Temperature
    168: lambda s, r: s.battery_v,                            # Battery Potential
    167: lambda s, r: s.battery_v + 0.4,                      # Charging System Potential
    158: lambda s, r: s.battery_v,                            # Keyswitch Battery Potential
    106: lambda s, r: 101.0,                                  # Air Inlet Pressure
    108: lambda s, r: 101.3,                                  # Barometric Pressure
    109: lambda s, r: 250.0,                                  # Coolant Pressure
    111: lambda s, r: 80.0,                                   # Coolant Level
    94:  lambda s, r: 480.0,                                  # Fuel Delivery Pressure
    98:  lambda s, r: 85.0,                                   # Engine Oil Level
    # --- 주행거리/시간 ---
    245: lambda s, r: s.odo_km,                               # Total Vehicle Distance
    244: lambda s, r: s.trip_km,                              # Trip Distance (km)
    247: lambda s, r: s.engine_hours,                         # Engine Total Hours of Operation
    249: lambda s, r: s.engine_revs,                          # Engine Total Revolutions
    # 917/918은 단위가 m(고해상도)다. km로 그대로 넣으면 245(km)와 1000배 어긋난다.
    917: lambda s, r: s.odo_km * 1000.0,                      # High Resolution Total Distance (m)
    918: lambda s, r: s.trip_km * 1000.0,                     # High Resolution Trip Distance (m)
    250: lambda s, r: s.fuel_used_l,                          # Engine Total Fuel Used (L)
    182: lambda s, r: s.trip_fuel_l,                          # Trip Fuel (L)
    # --- 리타더/PTO ---
    520: lambda s, r: s.retarder_pct,                         # Actual Retarder % Torque
    1085: lambda s, r: s.retarder_pct,                        # Retarder Selection
    976: lambda s, r: s.pto_on,                               # PTO Governor State
    # --- 휠 속도 (EBC2 PGN 65215) ---
    # 904 은 전축 속도이므로 차속과 같아야 한다 (구동륜 슬립 미모델링).
    # 905~910 은 전축 대비 '상대' 속도로, 직진 중에는 0 이고 선회 중에는
    # 좌우 바퀴가 궤적 반경 차이만큼 벌어진다:  Δv = yaw_rate × (트레드/2)
    # 좌회전(yaw>0)에서 안쪽인 좌측이 느려지므로 좌측이 음수.
    904: lambda s, r: s.speed,                                # Front Axle Speed
    905: lambda s, r: -s.yaw_rate * TRACK_M / 2 * 3.6 + r.gauss(0, 0.02),   # FL
    906: lambda s, r: +s.yaw_rate * TRACK_M / 2 * 3.6 + r.gauss(0, 0.02),   # FR
    907: lambda s, r: -s.yaw_rate * TRACK_M / 2 * 3.6 + r.gauss(0, 0.02),   # RL1
    908: lambda s, r: +s.yaw_rate * TRACK_M / 2 * 3.6 + r.gauss(0, 0.02),   # RR1
    909: lambda s, r: -s.yaw_rate * TRACK_M / 2 * 3.6 + r.gauss(0, 0.02),   # RL2
    910: lambda s, r: +s.yaw_rate * TRACK_M / 2 * 3.6 + r.gauss(0, 0.02),   # RR2

    # --- 횡방향 동특성 (VDC2 PGN 61449) ---
    1807: lambda s, r: s.steer_rad,                           # Steering Wheel Angle
    1811: lambda s, r: s.steer_turns,                         # Steering Wheel Turn Counter
    1812: lambda s, r: 1,                                     # Sensor Type (relative)
    1808: lambda s, r: s.yaw_rate,                            # Yaw Rate
    1809: lambda s, r: s.lat_accel,                           # Lateral Acceleration
    1810: lambda s, r: s.lon_accel,                           # Longitudinal Acceleration
    # --- 후처리 ---
    3226: lambda s, r: 180.0 + 90.0 * max(0.0, s.torque_pct) / 100.0,   # AT1 Outlet NOx
    3216: lambda s, r: 200.0 + 110.0 * max(0.0, s.torque_pct) / 100.0,  # AT1 Intake NOx
    3251: lambda s, r: 2.0 + 6.0 * max(0.0, s.torque_pct) / 100.0,      # DPF Differential Pressure
    3242: lambda s, r: s.exhaust_c - 20,                      # DPF Intake Temp
    3246: lambda s, r: s.exhaust_c + 15,                      # DPF Outlet Temp
    # SPN 3031은 '탱크 레벨'이 아니라 DEF 탱크 온도(°C). 레벨은 SPN 1761(별도).
    3031: lambda s, r: s.ambient_c + 6.0,                     # AT1 DEF Tank Temperature
    1761: lambda s, r: s.def_level,                           # AT1 DEF Tank Volume (%)
}


class StaticGen:
    """SPN_MAP 에 물리 모델이 없는 신호용 — hold-and-jump 생성기.

    실차의 준정적 신호는 '느리게 흔들리는' 것이 아니라 '한동안 완전히 같은 값을
    유지하다가 이따금 바뀐다'. 연속 프레임 페이로드 변화율을 재보면 이 그룹들의
    중앙값은 0.06 수준이다 (물리 유도 그룹은 0.70).

    따라서 값을 상수로 유지하고, 프레임마다 확률 p 로만 새 값을 뽑는다.
    p 는 레퍼런스 차량에서 보정된 그룹 변화율에서 유도되므로 Class II 다
    (p_spn 은 PGNFunction 이 그룹 변화율과 준정적 SPN 개수로 계산해 넘긴다).
    p 가 주어지지 않으면 표준 범위 내 상수로 둔다 -- 임의의 흔들림을 만들지 않는다.
    """

    def __init__(self, seed: int = 0):
        self.rng = random.Random(seed)
        self._base: dict[int, float] = {}
        self._cur: dict[int, float] = {}

    def _draw(self, spn: int, sp: dict, rmax: float, bits: int) -> float:
        if bits <= 4:
            return self._base[spn]
        # ±1~2 LSB 가산 드리프트. 실차 준정적 신호는 최하위 눈금 단위로 움직여
        # 갱신 한 번에 1~2비트만 뒤집힌다. 이전 판의 ±2% '곱셈' 점프는 갱신 빈도는
        # 맞았지만 보폭이 커서 비트 플립률이 실차의 2~3.7배가 됐다 (NOTES §22C).
        step = (sp.get("scale") or 1.0) * self.rng.choice((1, 1, 2))
        sign = self.rng.choice((-1.0, 1.0))
        # 기준값에서 너무 멀어지면 복귀 방향으로 (범위 끝 고착 방지)
        if abs(self._cur[spn] - self._base[spn]) > 0.05 * rmax:
            sign = -1.0 if self._cur[spn] > self._base[spn] else 1.0
        return max(0.0, min(rmax, self._cur[spn] + sign * step))

    def value(self, sp: dict, t: float, p_change: float = None):
        spn = sp["spn"]
        rmax = sp.get("range_max")
        bits = sp.get("bits") or 8
        if rmax is None or rmax != rmax:
            rmax = (1 << min(bits, 16)) - 1
        if spn not in self._base:
            # 상태/열거형(1~4비트)은 고정 소값, 아날로그는 범위 중앙 부근
            if bits <= 4:
                self._base[spn] = float(self.rng.choice([0, 0, 0, 1]))
            else:
                self._base[spn] = rmax * self.rng.uniform(0.35, 0.6)
            self._cur[spn] = self._base[spn]
        if p_change and bits > 4 and self.rng.random() < p_change:
            self._cur[spn] = self._draw(spn, sp, rmax, bits)
        return self._cur[spn]
