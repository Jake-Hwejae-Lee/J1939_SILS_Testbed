# -*- coding: utf-8 -*-
"""ECU 노드와 PGN function, 이벤트 스케줄러.

각 PGN은 하나의 function 을 가진다:  fn(state, rng) -> {spn: 물리값}
명세(j1939_sils_spec.json)의 SPN 정의로 payload 를 인코딩한다.
"""
from __future__ import annotations
import heapq
import random
from dataclasses import dataclass, field

from j1939_core import (SPEC, PROTO, Frame, Bus, Jitter, build_payload,
                        PGN_TPCM, PGN_TPDT, PGN_RQST, PGN_ACKM, PGN_AC,
                        TPSession, tp_cm_rts, tp_cm_bam, tp_cm_cts, tp_cm_eom,
                        tp_dt, request_payload, ack_payload, Tr, T1)
from vehicle import VehicleState, SPN_MAP, StaticGen

PGNS = SPEC["pgns"]
ECUS = {int(k): v for k, v in SPEC["ecus"].items()}


# ============================================================ PGN function
class PGNFunction:
    """PGN 1개의 송신 로직. 명세에서 주기·우선순위·SPN 정의를 읽는다."""

    def __init__(self, pgn: int, static: StaticGen):
        self.spec = PGNS[str(pgn)]
        self.pgn = pgn
        self.static = static
        self.acr = self.spec["acronym"]
        self.prio = self.spec["priority"]
        self.dlc = self.spec["data_length"] or 8
        self.sa = self.spec["source_sa"]
        self.mode = self.spec["tx_mode"]
        self.period = (self.spec["period_ms"] / 1000.0) if self.spec["period_ms"] else None
        self.lo = (self.spec["period_lo_ms"] / 1000.0) if self.spec["period_lo_ms"] else None
        self.hi = (self.spec["period_hi_ms"] / 1000.0) if self.spec["period_hi_ms"] else None
        self.sps = self.spec["sps"]
        self._last_vals = None

    def values(self, s: VehicleState, rng: random.Random) -> dict:
        """상태 -> {spn: 값}. SPN_MAP 우선, 없으면 정적 생성기."""
        out = {}
        for sp in self.sps:
            spn = sp["spn"]
            if not sp["encodable"]:
                continue
            f = SPN_MAP.get(spn)
            out[spn] = f(s, rng) if f else self.static.value(sp, s.t)
        return out

    def payload(self, s: VehicleState, rng: random.Random) -> bytes:
        return build_payload(self.spec, self.values(s, rng))

    def next_period(self, s: VehicleState) -> float:
        """전송 주기. 엔진속도 의존 규정(J1939-71 §5.1.7.2)은 rpm에 따라 조정."""
        if self.mode == "periodic_range" and self.lo and self.hi:
            # 표준: "Fixed rate of 10 to 50 ms or engine speed dependent"
            # 회전수가 높을수록 짧은 주기 (Figure 2 의 hybrid 곡선 근사)
            if s.rpm > 500:
                p = self.hi - (self.hi - self.lo) * min(1.0, (s.rpm - 500) / 1500.0)
                return max(self.lo, p)
            return self.hi
        return self.period or 1.0


# ============================================================ ECU 노드
class ECUNode:
    def __init__(self, sa: int, bus: Bus, jitter: Jitter, rng: random.Random,
                 static: StaticGen):
        self.sa = sa
        self.info = ECUS.get(sa, {"name": f"SA{sa}", "short": f"SA{sa}"})
        self.bus = bus
        self.jitter = jitter
        self.rng = rng
        self.funcs: list[PGNFunction] = []
        self.static = static
        self.tp_sessions: dict[tuple, TPSession] = {}

    def add(self, pgn: int):
        self.funcs.append(PGNFunction(pgn, self.static))

    # --- 주기 전송 ---
    def emit(self, fn: PGNFunction, s: VehicleState, t: float) -> Frame:
        da = 255
        f = Frame(t=t, prio=fn.prio, pgn=fn.pgn, sa=self.sa, da=da,
                  data=fn.payload(s, self.rng))
        return self.bus.send(f)

    # --- Address Claim (J1939-81) ---
    def address_claim(self, t: float) -> Frame:
        name = bytes([self.sa, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x20])
        f = Frame(t=t, prio=6, pgn=PGN_AC, sa=self.sa, da=255, data=name)
        return self.bus.send(f)


# ============================================================ 시뮬레이터
class Simulator:
    """이벤트 큐 기반 J1939 네트워크 시뮬레이터."""

    # 세션 통신 기본 주기 — 공개 데이터셋(Au Simulator normal.csv) 실측값
    #   Request 6.1s, BAM 4.1s, RTS 61s (사용자 조절 가능)
    DEFAULT_SESSION = dict(request_interval=6.1, bam_interval=4.1, rts_interval=61.0)

    def __init__(self, seed: int = 42, jitter_ratio: float = None,
                 session: dict = None):
        self.rng = random.Random(seed)
        self.static = StaticGen(seed)
        self.bus = Bus()
        self.jitter = Jitter(ratio=jitter_ratio, rng=self.rng)
        self.nodes: dict[int, ECUNode] = {}
        self.state = VehicleState()
        self.queue: list = []          # (t, seq, kind, payload)
        self._seq = 0
        # 세션 주기 설정 (기본 = 공개 데이터셋과 동일)
        self.session = dict(self.DEFAULT_SESSION)
        if session:
            self.session.update(session)
        self._build()

    def _build(self):
        for sa in ECUS:
            self.nodes[sa] = ECUNode(sa, self.bus, self.jitter, self.rng, self.static)
        for k, v in PGNS.items():
            p = int(k)
            sa = v["source_sa"]
            if sa < 0:            # 프로토콜 계층: 별도 처리
                continue
            if sa not in self.nodes:
                self.nodes[sa] = ECUNode(sa, self.bus, self.jitter, self.rng, self.static)
            self.nodes[sa].add(p)

    def _push(self, t, kind, data=None):
        self._seq += 1
        heapq.heappush(self.queue, (t, self._seq, kind, data))

    # ---------- 스케줄 구성 ----------
    def schedule(self, duration: float):
        st = self.state
        # 1) Address Claim: 시작 시 각 노드가 클레임, 250 ms 후 정상 통신 (J1939-81)
        for i, (sa, node) in enumerate(sorted(self.nodes.items())):
            self._push(0.001 + i * 0.0012, "ac", sa)
        AC_DELAY = 0.250

        # 2) 주기 메시지
        for sa, node in self.nodes.items():
            for fn in node.funcs:
                if fn.mode in ("periodic", "periodic_range", "periodic_cond", "on_change"):
                    # 노드별 위상 분산 (실차의 비동기 시작 재현)
                    t0 = AC_DELAY + self.rng.uniform(0, fn.next_period(st))
                    self._push(t0, "tx", (sa, fn))

        # 3) on_request 메시지: 진단 도구가 Request → 대상이 Tr 이내 응답
        #    간격 = session["request_interval"] (기본 6.1s, 공개 데이터셋과 동일)
        req_pgns = [int(k) for k, v in PGNS.items() if v["tx_mode"] == "on_request"]
        ri = self.session["request_interval"]
        t = AC_DELAY + self.rng.uniform(0, ri)
        while t < duration:
            self._push(t, "request", self.rng.choice(req_pgns))
            t += self.rng.uniform(ri * 0.6, ri * 1.4)

        # 4a) BAM 세션 — 간격 session["bam_interval"] (기본 4.1s)
        bi = self.session["bam_interval"]
        t = AC_DELAY + self.rng.uniform(0, bi)
        while t < duration:
            self._push(t, "tp_bam", None)
            t += self.rng.uniform(bi * 0.6, bi * 1.4)

        # 4b) RTS-CTS 세션 — 간격 session["rts_interval"] (기본 61s)
        si = self.session["rts_interval"]
        t = AC_DELAY + self.rng.uniform(0, si)
        while t < duration:
            self._push(t, "tp_rts", None)
            t += self.rng.uniform(si * 0.6, si * 1.4)

        # 5) DM1 (진단) 1초 주기 — J1939-73
        t = AC_DELAY
        while t < duration:
            self._push(t, "dm1", None)
            t += 1.0

    # ---------- 실행 ----------
    def run(self, duration: float, scenario=None, attacks=None):
        self.schedule(duration)
        attacks = attacks or []
        for atk in attacks:
            atk.arm(self)

        while self.queue:
            t, _, kind, data = heapq.heappop(self.queue)
            if t > duration:
                break
            self.state.t = t
            if scenario:
                scenario.update(self.state, t)
            self.state.derived()

            if kind == "tx":
                sa, fn = data
                self.nodes[sa].emit(fn, self.state, t)
                nxt = t + self.jitter(fn.next_period(self.state))
                if nxt <= duration:
                    self._push(nxt, "tx", (sa, fn))

            elif kind == "ac":
                self.nodes[data].address_claim(t)

            elif kind == "request":
                self._do_request(t, data)

            elif kind == "tp_bam":
                self._do_tp(t, force_bam=True)

            elif kind == "tp_rts":
                self._do_tp(t, force_bam=False)

            elif kind == "dm1":
                self._do_dm1(t)

            elif kind == "attack":
                data(self, t)

        self.bus.finalize()
        return self.bus

    # ---------- 프로토콜 동작 ----------
    def _do_request(self, t: float, pgn: int):
        """진단도구(249) → 대상 ECU 로 Request, Tr(200ms) 이내 응답 (J1939-21)."""
        target = PGNS[str(pgn)]["source_sa"] if str(pgn) in PGNS else 0
        if target < 0:
            target = 0
        f = Frame(t=t, prio=6, pgn=PGN_RQST, sa=249, da=target,
                  data=request_payload(pgn))
        self.bus.send(f)
        # 응답: Tr 이내 (표준 상한의 40~90% 지점)
        rt = t + Tr * self.rng.uniform(0.4, 0.9)
        node = self.nodes.get(target)
        fn = next((x for x in node.funcs if x.pgn == pgn), None) if node else None
        if fn:
            self.bus.send(Frame(t=rt, prio=fn.prio, pgn=pgn, sa=target, da=255,
                                data=fn.payload(self.state, self.rng)))
        else:
            self.bus.send(Frame(t=rt, prio=6, pgn=PGN_ACKM, sa=target, da=249,
                                data=ack_payload(0, pgn)))

    def _do_tp(self, t: float, force_bam: bool = None):
        """BAM 또는 RTS-CTS 세션 1건을 표준 절차대로 수행.
        force_bam=True → BAM, False → RTS-CTS, None → 랜덤."""
        use_bam = self.rng.random() < 0.5 if force_bam is None else force_bam
        sa = self.rng.choice([0, 3, 49])
        # BAM은 주로 상태브로드캐스트(VIN 등), RTS는 대용량 진단
        pgn = self.rng.choice([65260, 65259, 65242])      # VIN, Component ID, Software ID
        size = self.rng.randint(12, 40)
        npk = TPSession.n_pk(size)
        payload = bytes(self.rng.randrange(0x20, 0x7F) for _ in range(size))

        if use_bam:
            self.bus.send(Frame(t=t, prio=7, pgn=PGN_TPCM, sa=sa, da=255,
                                data=tp_cm_bam(size, npk, pgn)))
            tt = t
            for i in range(npk):
                # BAM 패킷 간격 10~200 ms (J1939-21 shall)
                tt += self.rng.uniform(0.050, 0.100)
                self.bus.send(Frame(t=tt, prio=7, pgn=PGN_TPDT, sa=sa, da=255,
                                    data=tp_dt(i + 1, payload[i * 7:(i + 1) * 7])))
        else:
            da = self.rng.choice([x for x in (0, 3, 49, 249) if x != sa])
            self.bus.send(Frame(t=t, prio=7, pgn=PGN_TPCM, sa=sa, da=da,
                                data=tp_cm_rts(size, npk, pgn)))
            # CTS: Tr 이내 응답
            tc = t + Tr * self.rng.uniform(0.2, 0.6)
            self.bus.send(Frame(t=tc, prio=7, pgn=PGN_TPCM, sa=da, da=sa,
                                data=tp_cm_cts(npk, 1, pgn)))
            tt = tc
            for i in range(npk):
                tt += self.rng.uniform(0.010, 0.050)
                self.bus.send(Frame(t=tt, prio=7, pgn=PGN_TPDT, sa=sa, da=da,
                                    data=tp_dt(i + 1, payload[i * 7:(i + 1) * 7])))
            self.bus.send(Frame(t=tt + 0.02, prio=7, pgn=PGN_TPCM, sa=da, da=sa,
                                data=tp_cm_eom(size, npk, pgn)))

    def _do_dm1(self, t: float):
        """DM1: 결함 없으면 0 DTC 를 1초마다 (J1939-73)."""
        if self.state.dtc_active:
            data = bytes([0xFF, 0xFF, 0x0A, 0x00, 0x01, 0x01, 0xFF, 0xFF])
        else:
            data = bytes([0x00, 0xFF, 0x00, 0x00, 0x00, 0x00, 0xFF, 0xFF])
        self.bus.send(Frame(t=t, prio=6, pgn=65226, sa=0, da=255, data=data))
