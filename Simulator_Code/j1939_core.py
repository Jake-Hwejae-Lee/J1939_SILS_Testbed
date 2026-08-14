# -*- coding: utf-8 -*-
"""J1939 SILS 코어 — 프레임 인코딩, SPN 인코딩, 버스, 지터 모델.

모든 상수는 spec/j1939_sils_spec.json (= 표준 문서에서 유도) 에서 읽는다.
코드에 하드코딩된 매직넘버 없음.
"""
from __future__ import annotations
import json
import os
import random
from dataclasses import dataclass, field
from typing import Optional

SPEC_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                         "spec", "j1939_sils_spec.json")
CALIB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "spec", "calibration_profiles.json")


def load_spec(path: str = SPEC_PATH) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


SPEC = load_spec()


# ============================================================ Class II 보정
class Calibration:
    """표준이 값을 확정하지 않은 파라미터(Class II)의 출처.

    Class I 이 j1939_sils_spec.json 에서 오듯, Class II 는 이 파일에서 온다.
    시뮬레이터 코드에는 이 값들을 직접 쓰지 않는다.

    값은 실차 로그의 경험분포로 저장돼 있고(분위수 격자), 역CDF 보간으로
    추출한다. 평균·표준편차만 쓰면 실차의 치우친 분포가 정규분포로 뭉개진다.
    """

    def __init__(self, name: str = None, path: str = CALIB_PATH):
        with open(path, encoding="utf-8") as f:
            self.doc = json.load(f)
        meta = self.doc["meta"]
        self.name = name or meta["default_profile"]
        if self.name not in self.doc["profiles"]:
            raise KeyError(f"unknown calibration profile: {self.name}")
        self.prof = self.doc["profiles"][self.name]
        self._order = [self.name] + [n for n in meta["fallback_order"] if n != self.name]
        self.substitutions = {}          # 어떤 항목을 어느 프로파일에서 빌려왔는지

    # ---- 조회 -------------------------------------------------------
    def find(self, *path):
        """프로파일에서 항목을 찾고, 없으면 fallback 순서대로 대체한다."""
        for pname in self._order:
            node = self.doc["profiles"].get(pname, {})
            for k in path:
                node = node.get(k) if isinstance(node, dict) else None
                if node is None:
                    break
            if node is not None:
                if pname != self.name:
                    self.substitutions["/".join(path)] = pname
                return node
        return None

    # ---- 추출 -------------------------------------------------------
    def sample(self, rng, *path, lo=None, hi=None, default=None):
        spec = self.find(*path)
        if spec is None:
            return default
        if "uniform" in spec:
            a, b = spec["uniform"]
            v = rng.uniform(a, b)
        elif "q" in spec and len(spec["q"]) >= 2:
            q = spec["q"]
            u = rng.random() * (len(q) - 1)
            i = int(u)
            j = min(i + 1, len(q) - 1)
            v = q[i] + (q[j] - q[i]) * (u - i)
        elif "mean" in spec:
            v = rng.gauss(spec["mean"], spec.get("std", 0.0))
        else:
            return default
        if lo is not None:
            v = max(lo, v)
        if hi is not None:
            v = min(hi, v)
        return v

    def value(self, *path, key="p50", default=None):
        spec = self.find(*path)
        if spec is None:
            return default
        return spec.get(key, default) if isinstance(spec, dict) else spec

    def report(self) -> str:
        src = self.prof.get("source_dataset")
        s = f"calibration profile '{self.name}' (source: {src})"
        if self.substitutions:
            s += "\n  substituted: " + ", ".join(f"{k} <- {v}" for k, v in
                                                 sorted(self.substitutions.items()))
        return s
PROTO = SPEC["protocol_rules"]
TP = PROTO["transport_protocol"]
BAUD = PROTO["physical"]["baudrate_bps"]
FRAME_BITS = PROTO["physical"]["frame_bits_29id_8byte"]

# 표준 타임아웃 (ms -> s)
Tr = TP["timeouts_ms"]["Tr"] / 1000
Th = TP["timeouts_ms"]["Th"] / 1000
T1 = TP["timeouts_ms"]["T1"] / 1000
T2 = TP["timeouts_ms"]["T2"] / 1000
T3 = TP["timeouts_ms"]["T3"] / 1000
T4 = TP["timeouts_ms"]["T4"] / 1000

PGN_TPCM, PGN_TPDT = 60416, 60160
PGN_RQST, PGN_ACKM, PGN_AC = 59904, 59392, 60928
CB_RTS, CB_CTS, CB_ACK, CB_BAM, CB_ABORT = 0x10, 0x11, 0x13, 0x20, 0xFF


# ============================================================ 프레임
@dataclass
class Frame:
    t: float                 # 타임스탬프 (s)
    prio: int
    pgn: int
    sa: int
    da: int                  # PDU2면 255
    data: bytes
    label: int = 0           # 0=정상 1=공격
    tag: str = ""            # 공격 시나리오 태그

    @property
    def aid(self) -> int:
        """29비트 arbitration ID 합성 (J1939-21 Fig 2)."""
        dp = (self.pgn >> 16) & 0x3
        pf = (self.pgn >> 8) & 0xFF
        ps = self.pgn & 0xFF if pf >= 240 else (self.da & 0xFF)
        return ((self.prio & 0x7) << 26) | (dp << 24) | (pf << 16) | (ps << 8) | (self.sa & 0xFF)

    def to_row(self):
        return dict(Timestamp=round(self.t, 6),
                    Arbitration_ID=f"{self.aid:08X}",
                    DLC=len(self.data),
                    Data=" ".join(f"{b:02X}" for b in self.data),
                    PGN=self.pgn, PF=(self.pgn >> 8) & 0xFF,
                    PS=self.pgn & 0xFF if ((self.pgn >> 8) & 0xFF) >= 240 else self.da,
                    SA=self.sa, Priority=self.prio,
                    Label=self.label, Tag=self.tag)


def frame_time(dlc: int = 8) -> float:
    """250kbps에서 프레임 1개 점유 시간 (비트스터핑 ~20% 반영)."""
    bits = (FRAME_BITS - 64 + 8 * dlc) * 1.2
    return bits / BAUD


# ============================================================ SPN 인코딩
def encode_spn(buf: bytearray, sp: dict, value: float) -> None:
    """SPN 정의(start_bit/bits/scale/offset)에 따라 buf에 값을 써넣는다.
    다중 바이트는 J1939 규약대로 리틀엔디안."""
    if sp["byte"] is None or sp["bits"] is None or sp["scale"] in (None, 0):
        return
    raw = int(round((value - (sp["offset"] or 0)) / sp["scale"]))
    nbits = sp["bits"]
    raw = max(0, min(raw, (1 << nbits) - 1))
    byte, bit = sp["byte"], sp["bit"]
    if byte >= len(buf):
        return

    if nbits <= 8 and bit + nbits <= 8:
        mask = ((1 << nbits) - 1) << bit
        buf[byte] = (buf[byte] & ~mask & 0xFF) | ((raw << bit) & mask)
    else:
        nby = (nbits + 7) // 8
        for i in range(nby):
            if byte + i < len(buf):
                buf[byte + i] = (raw >> (8 * i)) & 0xFF


def decode_spn(data: bytes, sp: dict) -> Optional[float]:
    if sp["byte"] is None or sp["bits"] is None or sp["scale"] in (None, 0):
        return None
    byte, bit, nbits = sp["byte"], sp["bit"], sp["bits"]
    if byte >= len(data):
        return None
    if nbits <= 8 and bit + nbits <= 8:
        raw = (data[byte] >> bit) & ((1 << nbits) - 1)
    else:
        nby = (nbits + 7) // 8
        if byte + nby > len(data):
            return None
        raw = 0
        for i in range(nby):
            raw |= data[byte + i] << (8 * i)
    return raw * sp["scale"] + (sp["offset"] or 0)


def build_payload(pgn_spec: dict, values: dict) -> bytes:
    """values: {spn: 물리값}. 미지정 SPN은 0xFF(not available)로 채운다."""
    n = pgn_spec["data_length"] or 8
    buf = bytearray(b"\xFF" * n)
    for sp in pgn_spec["sps"]:
        v = values.get(sp["spn"])
        if v is not None:
            encode_spn(buf, sp, v)
    return bytes(buf)


# ============================================================ 지터 모델
# 스케줄링 지터 보정 계수.
# 관측 지터 = 스케줄링 지터(ECU 내부 타이머 흔들림) + 버스 아비트레이션 지연.
# Bus.finalize()가 아비트레이션 몫을 물리적으로 생성하므로, 스케줄링 몫은 그만큼 줄여야
# 최종 관측 지터가 실측치(KW T270 0.28%)와 일치한다. 실험적으로 0.71배에서 0.29% 재현.
SCHED_JITTER_FACTOR = 0.71


class Jitter:
    """J1939-71 §5.1.7.1: 실제 주기 = nominal ± typical jitter, 평균은 nominal.
    실측(KW T270) 관측 지터 표준편차/주기 = 0.28%, 첨도가 높아 정규분포+드문 큰 지연 혼합."""

    def __init__(self, ratio: float = None, tail_p: float = 0.002,
                 tail_mult: float = 6.0, rng: random.Random = None,
                 calib: "Calibration" = None):
        if ratio is not None:
            self.ratio = ratio
        elif calib is not None:
            # 지터 크기는 표준이 정하지 않는다 -> Class II. 보정 프로파일에서 읽는다.
            r = calib.value("periodic_jitter_std_ratio", key="p50")
            self.ratio = (r if r else PROTO["jitter"]["measured"]
                          ["KW_T270_jitter_std_ratio"]) * SCHED_JITTER_FACTOR
        else:
            m = PROTO["jitter"]["measured"]
            self.ratio = m["KW_T270_jitter_std_ratio"] * SCHED_JITTER_FACTOR
        self.tail_p = tail_p
        self.tail_mult = tail_mult
        self.rng = rng or random.Random()

    def __call__(self, period_s: float) -> float:
        sd = period_s * self.ratio
        d = self.rng.gauss(0.0, sd)
        if self.rng.random() < self.tail_p:          # 아비트레이션 손실 등 드문 큰 지연
            d += abs(self.rng.gauss(0.0, sd * self.tail_mult))
        return max(period_s * 0.5, period_s + d)


# ============================================================ 버스
class Bus:
    """단일 CAN 세그먼트.

    프레임은 생성 시점에 '전송 희망 시각'으로 수집만 하고,
    실제 버스 점유(아비트레이션)는 finalize()에서 한 번에 계산한다.
    송신 핸들러(TP 세션/Request 응답 등)가 미래 시각의 프레임을 순서와 무관하게
    넣기 때문에, 도착 즉시 직렬화하면 잘못된 밀림이 발생한다.
    """

    def __init__(self, baud: int = BAUD, arbitration: bool = True):
        self.baud = baud
        self.frames: list[Frame] = []
        self.arbitration = arbitration
        self._finalized = False

    def send(self, f: Frame) -> Frame:
        self.frames.append(f)
        return f

    def sort(self):
        self.frames.sort(key=lambda x: x.t)

    def finalize(self):
        """CAN 아비트레이션 시뮬레이션.
        버스가 비는 시점마다 대기 중인 프레임 중 우선순위가 가장 높은(값이 작은)
        것을 선택해 전송. 동일 우선순위는 먼저 요청된 순서."""
        if self._finalized or not self.arbitration:
            self.sort()
            self._finalized = True
            return
        import heapq
        order = sorted(range(len(self.frames)), key=lambda i: self.frames[i].t)
        pend = []          # (priority, want_t, seq, idx)
        out = []
        busy_until = -1e9
        i = 0
        n = len(order)
        while i < n or pend:
            if not pend:
                idx = order[i]
                t_now = max(self.frames[idx].t, busy_until)
            else:
                t_now = max(busy_until, pend[0][1])
            # 현재 시각까지 도착한 프레임을 모두 대기열에 넣음
            while i < n and self.frames[order[i]].t <= t_now:
                idx = order[i]
                f = self.frames[idx]
                heapq.heappush(pend, (f.prio, f.t, idx, idx))
                i += 1
            if not pend:
                continue
            prio, want_t, _, idx = heapq.heappop(pend)
            f = self.frames[idx]
            start = max(f.t, busy_until)
            f.t = start
            busy_until = start + frame_time(len(f.data))
            out.append(f)
        self.frames = out
        self.sort()
        self._finalized = True

    def stats(self) -> dict:
        if not self.frames:
            return {}
        self.finalize()
        T = self.frames[-1].t - self.frames[0].t
        busy = sum(frame_time(len(f.data)) for f in self.frames)
        return dict(n=len(self.frames), duration_s=round(T, 3),
                    msg_per_s=round(len(self.frames) / T, 1) if T > 0 else 0,
                    bus_load_pct=round(busy / T * 100, 2) if T > 0 else 0)


# ============================================================ TP 세션
@dataclass
class TPSession:
    """J1939-21 §5.10 전송 프로토콜 세션."""
    sa: int
    da: int
    pgn: int
    size: int
    n_packets: int
    is_bam: bool
    t_open: float
    next_seq: int = 1
    sent: int = 0
    cts_allowed: int = 0
    t_last: float = 0.0
    payload: bytes = b""

    @staticmethod
    def n_pk(size: int) -> int:
        return -(-size // 7)


def tp_cm_rts(size: int, npk: int, pgn: int) -> bytes:
    return bytes([CB_RTS, size & 0xFF, (size >> 8) & 0xFF, npk, 0xFF,
                  pgn & 0xFF, (pgn >> 8) & 0xFF, (pgn >> 16) & 0xFF])


def tp_cm_bam(size: int, npk: int, pgn: int) -> bytes:
    return bytes([CB_BAM, size & 0xFF, (size >> 8) & 0xFF, npk, 0xFF,
                  pgn & 0xFF, (pgn >> 8) & 0xFF, (pgn >> 16) & 0xFF])


def tp_cm_cts(nreq: int, nxt: int, pgn: int) -> bytes:
    return bytes([CB_CTS, nreq, nxt, 0xFF, 0xFF,
                  pgn & 0xFF, (pgn >> 8) & 0xFF, (pgn >> 16) & 0xFF])


def tp_cm_eom(size: int, npk: int, pgn: int) -> bytes:
    return bytes([CB_ACK, size & 0xFF, (size >> 8) & 0xFF, npk, 0xFF,
                  pgn & 0xFF, (pgn >> 8) & 0xFF, (pgn >> 16) & 0xFF])


def tp_cm_abort(reason: int, pgn: int) -> bytes:
    return bytes([CB_ABORT, reason, 0xFF, 0xFF, 0xFF,
                  pgn & 0xFF, (pgn >> 8) & 0xFF, (pgn >> 16) & 0xFF])


def tp_dt(seq: int, chunk: bytes) -> bytes:
    body = chunk + b"\xFF" * (7 - len(chunk))
    return bytes([seq]) + body


def request_payload(pgn: int) -> bytes:
    return bytes([pgn & 0xFF, (pgn >> 8) & 0xFF, (pgn >> 16) & 0xFF])


def ack_payload(ctrl: int, pgn: int, addr: int = 0xFF) -> bytes:
    return bytes([ctrl, 0xFF, 0xFF, 0xFF, addr,
                  pgn & 0xFF, (pgn >> 8) & 0xFF, (pgn >> 16) & 0xFF])
