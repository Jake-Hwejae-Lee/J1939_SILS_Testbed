# -*- coding: utf-8 -*-
"""ECU 노드와 PGN function, 이벤트 스케줄러.

각 PGN은 하나의 function 을 가진다:  fn(state, rng) -> {spn: 물리값}
명세(j1939_sils_spec.json)의 SPN 정의로 payload 를 인코딩한다.
"""
from __future__ import annotations
import heapq
import random
from dataclasses import dataclass, field

from j1939_core import (SPEC, PROTO, Frame, Bus, Jitter, Calibration, build_payload,
                        PGN_TPCM, PGN_TPDT, PGN_RQST, PGN_ACKM, PGN_AC,
                        TPSession, tp_cm_rts, tp_cm_bam, tp_cm_cts, tp_cm_eom,
                        tp_dt, request_payload, ack_payload, Tr, T1)
from vehicle import VehicleState, SPN_MAP, StaticGen

PGNS = SPEC["pgns"]
ECUS = {int(k): v for k, v in SPEC["ecus"].items()}


# ============================================================ PGN function
class PGNFunction:
    """PGN 1개의 송신 로직. 명세에서 주기·우선순위·SPN 정의를 읽는다."""

    def __init__(self, pgn: int, static: StaticGen, calib=None):
        self.spec = PGNS[str(pgn)]
        self.pgn = pgn
        self.static = static
        # Class II: 범위 규정의 실장 선택, 그리고 준정적 신호의 갱신률.
        # 둘 다 보정 프로파일에서 온다 (없으면 표준 유도 기본값).
        self.rate_mode = "fixed"
        self.change_rate = None
        self.calib_period = None
        if calib is not None:
            self.rate_mode = calib.value("range_rate_mode", str(pgn),
                                         default="fixed")
            self.change_rate = calib.value("payload_change_rate", str(pgn),
                                           default=None)
            ms = calib.value("range_rate_mode", str(pgn), key="observed_ms")
            self.calib_period = (ms / 1000.0) if ms else None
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
        self._n_qs = None          # 준정적 SPN 개수 (최초 사용 시 계산)

    def values(self, s: VehicleState, rng: random.Random) -> dict:
        """상태 -> {spn: 값}. SPN_MAP 우선, 없으면 준정적 생성기."""
        out = {}
        for sp in self.sps:
            spn = sp["spn"]
            if not sp["encodable"]:
                continue
            f = SPN_MAP.get(spn)
            out[spn] = f(s, rng) if f else self.static.value(sp, s.t, self._p_spn)
        return out

    @property
    def _p_spn(self):
        """준정적 SPN 1개당 갱신 확률.

        보정된 그룹 변화율 c(프레임당 페이로드가 바뀔 확률)를 n 개의 준정적 SPN 에
        나눠 갖는다.  1-(1-p)^n = c  =>  p = 1-(1-c)^(1/n)
        """
        if self.change_rate is None:
            return None
        if self._n_qs is None:
            self._n_qs = sum(1 for sp in self.sps
                             if sp["encodable"] and sp["spn"] not in SPN_MAP)
        if self._n_qs <= 0:
            return None
        c = min(max(float(self.change_rate), 0.0), 0.999)
        return 1.0 - (1.0 - c) ** (1.0 / self._n_qs)

    def payload(self, s: VehicleState, rng: random.Random) -> bytes:
        return build_payload(self.spec, self.values(s, rng))

    def next_period(self, s: VehicleState) -> float:
        """전송 주기.

        범위 규정("Fixed rate of 10 to 50 ms **or** engine speed dependent")은
        표준이 두 가지 실장을 모두 허용한다. 어느 쪽을 쓸지는 차량 구성이므로
        Class II 이고, 따라서 코드가 아니라 보정 프로파일이 정한다.

          rate_mode="fixed"  (기본) : 레퍼런스 차량의 관측 주기를 쓴다.
                                      실차 대부분이 이쪽이다 (KW T270 EEC1 = 20.0 ms 고정).
          rate_mode="rpm"           : 엔진속도 의존 (J1939-71 §5.1.7.2).
        """
        if self.mode in ("periodic_range", "on_change") and self.lo and self.hi:
            if self.rate_mode == "rpm" and s.rpm > 500:
                p = self.hi - (self.hi - self.lo) * min(1.0, (s.rpm - 500) / 1500.0)
                return max(self.lo, p)
            # 보정 프로파일의 관측 주기 우선, 없으면 명세 기본값, 없으면 구간 하한
            p = self.calib_period or self.period or self.lo
            return min(max(p, self.lo), self.hi)
        return self.period or 1.0


# ============================================================ ECU 노드
class ECUNode:
    def __init__(self, sa: int, bus: Bus, jitter: Jitter, rng: random.Random,
                 static: StaticGen, calib=None):
        self.sa = sa
        self.calib = calib
        self.info = ECUS.get(sa, {"name": f"SA{sa}", "short": f"SA{sa}"})
        self.bus = bus
        self.jitter = jitter
        self.rng = rng
        self.funcs: list[PGNFunction] = []
        self.static = static
        self.tp_sessions: dict[tuple, TPSession] = {}

    def add(self, pgn: int):
        self.funcs.append(PGNFunction(pgn, self.static, self.calib))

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

    # 세션 통신 주기의 최종 fallback. 보정 프로파일에 값이 없을 때만 쓰인다.
    DEFAULT_SESSION = dict(request_interval=6.1, bam_interval=4.1, rts_interval=61.0)

    # J1939-21 §5.10: 다중 패킷 메시지 크기 9~1785 B (2~255 패킷). Class I 제약.
    TP_SIZE_MIN, TP_SIZE_MAX = 9, 1785

    def __init__(self, seed: int = 42, jitter_ratio: float = None,
                 session: dict = None, profile: str = None,
                 background: bool = True, tp_size: tuple = None):
        self.rng = random.Random(seed)
        self.static = StaticGen(seed)
        self.bus = Bus()
        # Class II 보정 프로파일 (표준이 값을 확정하지 않은 파라미터의 출처)
        self.calib = Calibration(profile)
        self.jitter = Jitter(ratio=jitter_ratio, rng=self.rng, calib=self.calib)
        self.nodes: dict[int, ECUNode] = {}
        self.state = VehicleState()
        self.queue: list = []          # (t, seq, kind, payload)
        self._seq = 0
        self.background = background   # Class III 배경 트래픽 생성 여부

        # 다중 패킷 메시지 크기.
        #   tp_size=None            -> 레퍼런스 차량의 관측 분포 (기본)
        #   tp_size=(lo, hi)        -> 그 구간 균등. 표준 전 범위 생성 실증용
        # 어느 쪽이든 표준 제약 [9, 1785] 안으로 클램프된다.
        self.tp_size = tp_size
        self._sa_busy: dict[int, float] = {}   # SA -> 진행 중 세션 종료 시각
        self.size_min = max(self.TP_SIZE_MIN, tp_size[0]) if tp_size else self.TP_SIZE_MIN
        self.size_max = min(self.TP_SIZE_MAX, tp_size[1]) if tp_size else self.TP_SIZE_MAX

        # 세션 발생 간격: 보정 프로파일 우선, 없으면 fallback
        self.session = dict(self.DEFAULT_SESSION)
        for key, path in (("request_interval", ("request", "request_interval_s")),
                          ("bam_interval", ("sessions", "bam_session_interval_s")),
                          ("rts_interval", ("sessions", "rts_session_interval_s"))):
            v = self.calib.value(*path, key="mean")
            if v and v > 0:
                self.session[key] = float(v)
        if session:
            self.session.update(session)
        self._build()

    # ---------- Class II 추출 헬퍼 ----------
    def _cs(self, *path, lo=None, hi=None, default=None):
        """보정 프로파일에서 값 하나를 뽑는다."""
        return self.calib.sample(self.rng, *path, lo=lo, hi=hi, default=default)

    def _build(self):
        # 어떤 파라미터 그룹을 실장할지는 표준이 정하지 않는다 (차량 구성 = Class II).
        # 명세는 세 실차의 합집합을 담은 '라이브러리'이고, 실제로 켜지는 집합은
        # 보정 프로파일이 고른다. 그래야 버스 부하가 레퍼런스 차량과 맞는다.
        act = self.calib.find("active_pgns", "pgns")
        self.active = set(int(p) for p in act) if act else None

        for sa in ECUS:
            self.nodes[sa] = ECUNode(sa, self.bus, self.jitter, self.rng, self.static, self.calib)
        for k, v in PGNS.items():
            p = int(k)
            sa = v["source_sa"]
            if sa < 0:            # 프로토콜 계층: 별도 처리
                continue
            if self.active is not None and p not in self.active:
                continue
            if sa not in self.nodes:
                self.nodes[sa] = ECUNode(sa, self.bus, self.jitter, self.rng, self.static, self.calib)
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
        req_pgns = [int(k) for k, v in PGNS.items() if v["tx_mode"] == "on_request"
                    and (self.active is None or int(k) in self.active)]
        if not req_pgns:
            req_pgns = [65260]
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

        # 6) Class III 배경 트래픽 — 제조사 정의 그룹.
        #    DA 에 정의가 없어 신호 의미를 해석할 수 없으므로 페이로드는 생성하지
        #    않는다. 그러나 이 그룹들은 버스 부하와 아비트레이션 경합에 실제로
        #    기여하므로, 무시하면 타이밍 평가가 왜곡된다.
        #    관측된 식별자·주기·우선순위·DLC 만 재현한다.
        if self.background:
            for g in (self.calib.find("background_traffic", "groups") or []):
                # 관측 레이트(프레임수/시간)를 그대로 쓴다. 중앙값 주기를 쓰면
                # 버스트성 그룹에서 총량이 과대 생성된다 -- Class III 에 대해
                # 우리가 주장하는 것은 '부하 기여의 동등성'뿐이므로 레이트가 옳은 불변량이다.
                rate = g.get("rate_hz") or 0
                per = (1.0 / rate) if rate > 0 else (g.get("period_ms") or 0) / 1000.0
                if per <= 0:
                    continue
                t = AC_DELAY + self.rng.uniform(0, per)
                while t < duration:
                    self._push(t, "bg", g)
                    t += self.jitter(per)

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

            elif kind == "bg":
                self._do_background(t, data)

            elif kind == "attack":
                data(self, t)

        self.bus.finalize()
        return self.bus

    # ---------- 프로토콜 동작 ----------
    def _do_request(self, t: float, pgn: int):
        """진단도구(249) → 대상 ECU 로 Request (J1939-21 §5.4).

        표준이 정하는 것: 응답은 Tr(200 ms) 이내여야 한다 (Class I).
        표준이 정하지 않는 것: 실제 응답 지연, 그리고 '응답할지 여부' (Class II).

        실차는 모든 요청에 응답하지 않는다. 미지원 PGN 에는 ACKM(NACK)을 보내거나
        아예 응답하지 않는다. 무응답 비율은 차량마다 1.4~30.3 % 로 관측된다.
        이를 재현하지 않으면 정상 트래픽의 특성이 실차와 달라진다.
        """
        target = PGNS[str(pgn)]["source_sa"] if str(pgn) in PGNS else 0
        if target < 0:
            target = 0
        self.bus.send(Frame(t=t, prio=6, pgn=PGN_RQST, sa=249, da=target,
                            data=request_payload(pgn)))

        # 응답 정책 추첨 (보정 프로파일)
        pol = self.calib.find("request", "response_policy") or {"pg": 1.0}
        u = self.rng.random()
        acc, mode = 0.0, "pg"
        for k in ("pg", "ackm", "none"):
            acc += float(pol.get(k, 0.0))
            if u <= acc:
                mode = k
                break

        if mode == "none":
            return

        node = self.nodes.get(target)
        fn = next((x for x in node.funcs if x.pgn == pgn), None) if node else None
        if mode == "pg" and fn:
            d = self._cs("request", "pg_delay_ms", lo=0.05, hi=Tr * 1000, default=3.0)
            self.bus.send(Frame(t=t + d / 1000.0, prio=fn.prio, pgn=pgn, sa=target,
                                da=255, data=fn.payload(self.state, self.rng)))
        else:
            d = self._cs("request", "ackm_delay_ms", lo=0.05, hi=Tr * 1000, default=9.0)
            # 제어바이트 1 = NACK (J1939-21 Table 4)
            self.bus.send(Frame(t=t + d / 1000.0, prio=6, pgn=PGN_ACKM, sa=target,
                                da=249, data=ack_payload(1, pgn)))

    def _do_background(self, t: float, g: dict):
        """Class III — 제조사 정의 그룹의 배경 트래픽.

        페이로드의 '의미'는 여전히 알 수 없다. DA 에 정의가 없어 해석이 불가능하며,
        이는 실차 로그를 쓰는 연구자도 동일하게 겪는 제약이다.
        그러나 '어떤 바이트열이 얼마나 자주 나타났는가'는 관측 가능하므로,
        관측된 유일값을 그 빈도대로 재생한다. 균등 랜덤으로 채우면 비트 변화율이
        실차(0.00~0.27)와 정반대인 0.50 이 되어, 부하는 맞아도 페이로드 통계가 어긋난다.
        주장 범위는 그대로 버스 부하·경합 기여의 동등성뿐이다.
        """
        n = int(g.get("dlc") or 8)
        pool = g.get("payloads")
        if pool:
            r = self.rng.random() * sum(p[1] for p in pool)
            acc, hexs = 0, pool[-1][0]
            for s, w in pool:
                acc += w
                if r <= acc:
                    hexs = s
                    break
            data = bytes(int(x, 16) for x in hexs.split())[:n]
            if len(data) < n:
                data = data + bytes(n - len(data))
        else:
            data = bytes(self.rng.getrandbits(8) for _ in range(n))
        self.bus.send(Frame(t=t, prio=int(g.get("priority", 6)), pgn=int(g["pgn"]),
                            sa=int(g.get("sa", 0)), da=255, data=data,
                            tag="class3"))

    def _do_tp(self, t: float, force_bam: bool = None):
        """BAM 또는 RTS-CTS 세션 1건을 표준 절차대로 수행.
        force_bam=True → BAM, False → RTS-CTS, None → 랜덤."""
        use_bam = self.rng.random() < 0.5 if force_bam is None else force_bam

        # J1939-21 §5.10: 동일 (SA, DA) 쌍에 동시 세션은 1개만 허용된다 (Class I).
        # 메시지가 크면 세션이 길어져 다음 세션 시작 시각과 겹칠 수 있으므로,
        # 진행 중인 세션이 없는 송신자만 고른다. 전부 사용 중이면 이번 기회는 거른다.
        cands = [x for x in (0, 3, 49) if self._sa_busy.get(x, -1.0) <= t]
        if not cands:
            return
        sa = self.rng.choice(cands)
        # BAM은 주로 상태브로드캐스트(VIN 등), RTS는 대용량 진단
        pgn = self.rng.choice([65260, 65259, 65242])      # VIN, Component ID, Software ID

        # 메시지 크기: 표준은 9~1785 B 를 허용한다 (Class I 제약).
        # 그 안에서 실제로 쓰이는 크기는 차량마다 다르다 (Class II).
        if self.tp_size:
            size = self.rng.randint(self.size_min, self.size_max)
        else:
            size = int(round(self._cs("sessions", "bam_size_bytes",
                                      lo=self.size_min, hi=self.size_max, default=26)))
        npk = TPSession.n_pk(size)
        payload = bytes(self.rng.randrange(0x20, 0x7F) for _ in range(size))

        if use_bam:
            self.bus.send(Frame(t=t, prio=7, pgn=PGN_TPCM, sa=sa, da=255,
                                data=tp_cm_bam(size, npk, pgn)))
            tt = t
            for i in range(npk):
                # 표준 제약 10~200 ms (Class I). 그 안의 실제 간격은 Class II.
                tt += self._cs("sessions", "bam_packet_gap_ms",
                               lo=10.0, hi=200.0, default=55.0) / 1000.0
                self.bus.send(Frame(t=tt, prio=7, pgn=PGN_TPDT, sa=sa, da=255,
                                    data=tp_dt(i + 1, payload[i * 7:(i + 1) * 7])))
            self._sa_busy[sa] = tt
        else:
            da = self.rng.choice([x for x in (0, 3, 49, 249) if x != sa])
            self.bus.send(Frame(t=t, prio=7, pgn=PGN_TPCM, sa=sa, da=da,
                                data=tp_cm_rts(size, npk, pgn)))
            # CTS: 표준은 Tr(200 ms) 을 '상한'으로 준다. 실차 수신 ECU 는
            # RTS 를 받자마자 응답하므로 실측 중앙값은 ms 단위다.
            tc = t + self._cs("sessions", "cts_turnaround_ms",
                              lo=0.05, hi=Tr * 1000, default=4.4) / 1000.0
            self.bus.send(Frame(t=tc, prio=7, pgn=PGN_TPCM, sa=da, da=sa,
                                data=tp_cm_cts(npk, 1, pgn)))
            tt = tc
            for i in range(npk):
                tt += self._cs("sessions", "rts_dt_gap_ms",
                               lo=0.5, hi=200.0, default=10.0) / 1000.0
                self.bus.send(Frame(t=tt, prio=7, pgn=PGN_TPDT, sa=sa, da=da,
                                    data=tp_dt(i + 1, payload[i * 7:(i + 1) * 7])))
            self.bus.send(Frame(t=tt + 0.02, prio=7, pgn=PGN_TPCM, sa=da, da=sa,
                                data=tp_cm_eom(size, npk, pgn)))
            self._sa_busy[sa] = tt + 0.02

    def _do_dm1(self, t: float):
        """DM1: 결함 없으면 0 DTC 를 1초마다 (J1939-73)."""
        if self.state.dtc_active:
            data = bytes([0xFF, 0xFF, 0x0A, 0x00, 0x01, 0x01, 0xFF, 0xFF])
        else:
            data = bytes([0x00, 0xFF, 0x00, 0x00, 0x00, 0x00, 0xFF, 0xFF])
        self.bus.send(Frame(t=t, prio=6, pgn=65226, sa=0, da=255, data=data))
