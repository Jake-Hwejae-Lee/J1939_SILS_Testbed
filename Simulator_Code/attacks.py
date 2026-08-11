# -*- coding: utf-8 -*-
"""escar 2024 공격 시나리오 11종 주입기.

논문: Lee et al., "Expanding the Attack Scenarios of SAE J1939" (escar USA 2024)
J1939DB-IDS(IEEE TNSM) 평가에 쓰인 공개 공격 데이터셋의 주입 방식을 그대로 재현한다.

각 공격의 (공격자 SA, 대상 DA, payload, 주입 횟수/간격)은 원본 공개 데이터셋
(02. original_dataset/01. simulator/02. new_csv/modified/attack*.csv)에서 추출한 ground truth.

두 가지 모드
  mode="faithful" : 원본과 동일 (payload·SA·DA·간격 그대로). J1939DB-IDS 직접 비교용.
  mode="physical" : 물리 버스 제약(250kbps)을 준수하도록 rate 완화.
                     일반 DoS(T4/T9/T10) → 20~50% 원칙의 중간값(40%)
                     Request Overload(T1) → 실측상 60~70%까지 상승 관측, 중간값(65%)
"""
from __future__ import annotations
import random
from j1939_core import Frame, PGN_TPCM, PGN_TPDT, PGN_RQST, frame_time

WINDOW = (150.0, 450.0)     # 공격 주입 구간 (초)

# physical 모드 목표 버스부하 (%).
# escar 논문 명시: 정상 ~20%, 공격 일반 20-50% ("injections... utilized only 20-50%").
# 단, Request Overload(T1)만 실측상 60~70%까지 상승했던 것으로 관측됨 (논문에 수치 없음,
# 사용자 실측). 그래서 T1은 별도의 높은 목표치를 가진다.
PHYSICAL_TARGET_LOAD = 40.0        # 일반 DoS 공격(T4/T9/T10) 목표 — 20-50% 중간값
PHYSICAL_TARGET_LOAD_T1 = 65.0     # Request Overload 전용 목표 — 60-70% 중간값


def _hx(s):
    return bytes(int(x, 16) for x in s.split())


# ------------------------------------------------------------------
# 원본 공개 데이터셋에서 추출한 정확한 사양 (ground truth)
#   sa, da     : 공격 프레임의 Source/Destination Address
#   pgn        : 프레임 PGN (60416=TP.CM, 60160=TP.DT, 59904=Request)
#   payload    : 정확한 8바이트(또는 3바이트) payload
#   n_faithful : 원본 주입 횟수
#   gap_ms     : 원본 주입 간격(중앙값). 소량 공격은 반복 간격(초)
# ------------------------------------------------------------------
SPEC = {
    "T1":  dict(name="Request Overload",      pgn=PGN_RQST, sa=249, da=255,
                payload="EF FE 00", n_faithful=1_000_000, gap_ms=0.4,
                repeat=None, target_pgn=65263,
                note="Request 홍수로 대상 ECU(65263 EFL/P1) 자원 고갈 (DoS)"),
    "T2":  dict(name="Malicious TP.CM RTS",   pgn=PGN_TPCM, sa=0,   da=249,
                payload="10 0A 00 02 FF EC FE 00", n_faithful=5, gap_ms=None,
                repeat=61.0, target_pgn=65260,
                note="조작된 RTS(size=10,2pk 자기일관)로 데이터 흐름 왜곡 (single)"),
    "T3":  dict(name="Connection Exhaustion", pgn=PGN_TPCM, sa=249, da=0,
                payload="11 03 01 FF FF EC FE 00", n_faithful=6000, gap_ms=50.4,
                repeat=None, target_pgn=65260,
                note="주기적 CTS로 세션 종료 방해 (세션 유일성 악용)"),
    "T4":  dict(name="TP.CM BAM Block",        pgn=PGN_TPCM, sa=0,   da=249,
                payload="10 12 00 03 FF FF FE 00", n_faithful=84193, gap_ms=1.2,
                repeat=None, target_pgn=65534,
                note="RTS 반복 주입으로 대상의 BAM 전송 봉쇄"),
    "T5":  dict(name="Memory Leak CTS 1",      pgn=PGN_TPCM, sa=249, da=0,
                payload="11 03 05 FF FF EC FE 00", n_faithful=5, gap_ms=None,
                repeat=61.0, target_pgn=65260,
                note="위조 CTS(next=5)로 과도한 시작 패킷 요구 → 데이터 유출 (single)"),
    "T6":  dict(name="Memory Leak CTS 2",      pgn=PGN_TPCM, sa=249, da=0,
                payload="11 0A 01 FF FF EC FE 00", n_faithful=5, gap_ms=None,
                repeat=61.0, target_pgn=65260,
                note="위조 CTS(nreq=10)로 필요 이상 패킷 전송 유도 (single)"),
    "T7":  dict(name="EndOfMsgACK Interrupt",  pgn=PGN_TPCM, sa=249, da=0,
                payload="13 12 00 03 FF EC FE 00", n_faithful=5, gap_ms=None,
                repeat=61.0, target_pgn=65260,
                note="진행 중 세션에 EndOfMsgACK 조기 주입 → 전송 중단 (single)"),
    "T8":  dict(name="Conn_Abort Interrupt",   pgn=PGN_TPCM, sa=249, da=0,
                payload="FF 03 FF FF FF EC FE 00", n_faithful=5, gap_ms=None,
                repeat=61.0, target_pgn=65260,
                note="Conn_Abort 강제 주입 → 세션 무효화 (single)"),
    "T9":  dict(name="Out of Memory BAM",      pgn=PGN_TPCM, sa=0,   da=255,
                payload="20 F9 06 FF FF EC FE 00", n_faithful=500_000, gap_ms=0.6,
                repeat=None, target_pgn=65260,
                note="다수 BAM(1785B/255pk) 반복 → 수신 자원 고갈"),
    "T10": dict(name="Out of Memory RTS",      pgn=PGN_TPCM, sa=0,   da=249,
                payload="10 F9 06 FF FF EC FE 00", n_faithful=500_000, gap_ms=0.6,
                repeat=None, target_pgn=65260,
                note="과도한 RTS(1785B/255pk)로 대량 패킷 수신 준비 → 자원 고갈"),
    "T11": dict(name="Overwrite Memory TP.DT", pgn=PGN_TPDT, sa=0,   da=249,
                payload=None, n_faithful=10, gap_ms=13.8,
                repeat=None, target_pgn=None,
                note="정상 세션 중 TP.DT(seq 02/03) 위조 → 데이터 덮어쓰기 (Masquerade)"),
}
ATTACK_NAMES = {k: v["name"] for k, v in SPEC.items()}

# physical 모드: 버스부하 20~50% 준수를 위한 flooding 간격 하한(ms)
PHYSICAL_GAP_MS = 4.5


def _emit_frame(t, sp, payload):
    return Frame(t=t, prio=6 if sp["pgn"] == PGN_RQST else 7,
                 pgn=sp["pgn"], sa=sp["sa"], da=sp["da"],
                 data=payload, label=1)


def _physical_gap(frames, payload_len, target_load):
    """정상 baseline 부하 위에 공격을 얹어 target_load(%)를 만드는 주입 간격(s)."""
    win = [f for f in frames if WINDOW[0] <= f.t <= WINDOW[1]]
    span = WINDOW[1] - WINDOW[0]
    base_busy = sum(frame_time(len(f.data)) for f in win)
    base_load = base_busy / span * 100
    headroom = max(0.0, target_load - base_load)          # 공격이 채울 부하(%)
    ft = frame_time(payload_len)
    n_per_s = (headroom / 100.0) / ft if ft > 0 else 0     # 초당 공격 프레임
    return (1.0 / n_per_s) if n_per_s > 0 else 999.0, base_load


def build_attack(frames, aid, rng, mode="faithful", target_load=None):
    """attack 프레임 리스트 생성. frames는 정상(반응 반영용, 필요 시 수정).
    target_load=None이면 공격별 기본값(T1=65%, 그 외 DoS=40%) 사용."""
    sp = SPEC[aid]
    atk = []
    pl = _hx(sp["payload"]) if sp["payload"] else None
    if target_load is None:
        target_load = PHYSICAL_TARGET_LOAD_T1 if aid == "T1" else PHYSICAL_TARGET_LOAD

    if aid == "T11":
        # Masquerade: 정상 TP.DT 흐름에 seq 02/03 위조 삽입 (프로토콜 완전 준수)
        dts = [f for f in frames if f.pgn == PGN_TPDT and WINDOW[0] <= f.t <= WINDOW[1]]
        base_t = dts[len(dts) // 2].t if dts else (WINDOW[0] + WINDOW[1]) / 2
        for i in range(sp["n_faithful"]):
            seq = 2 + (i % 2)
            atk.append(Frame(t=base_t + 0.0138 * i, prio=7, pgn=PGN_TPDT,
                             sa=sp["sa"], da=sp["da"],
                             data=bytes([seq]) + b"\xFF" * 6 + bytes([0x00]), label=1))
        # 반응: 대상이 위조 데이터를 정상으로 수신 (payload 오염) — 별도 정상 프레임 없음
        return atk

    if sp["repeat"] is not None:
        # 소량 공격: repeat 초 간격으로 n_faithful 회
        for i in range(sp["n_faithful"]):
            t = WINDOW[0] + 2.0 + i * sp["repeat"] + rng.uniform(-0.5, 0.5)
            if t < WINDOW[1]:
                atk.append(_emit_frame(t, sp, pl))
    else:
        # 대량 공격. faithful=원본 gap 그대로.
        # physical: 고빈도 DoS(gap<5ms: T1,T4,T9,T10)만 목표 부하까지 채우고,
        #           의도적 저빈도 공격(T3의 50ms 주기 CTS)은 원래 주기 유지.
        gap = sp["gap_ms"] / 1000.0
        if mode == "physical" and sp["gap_ms"] < 5.0:
            gap, base = _physical_gap(frames, len(pl), target_load)
        t = WINDOW[0]
        while t < WINDOW[1]:
            atk.append(_emit_frame(t, sp, pl))
            t += rng.uniform(gap * 0.85, gap * 1.15)

    # ---- 반응 모델 ----
    if aid == "T1":
        # 대상 PGN(65263) 주기 교란 + 0값 보고 (escar 5.1: 0.27~0.72s로 변화)
        tp = sp["target_pgn"]
        for f in frames:
            if f.pgn == tp and WINDOW[0] <= f.t <= WINDOW[1]:
                if rng.random() < 0.35:
                    f.data = bytes([0xFF] * len(f.data))     # 서비스 실패(0값)
                f.t += rng.uniform(0, 0.22)                  # 주기 지연

    return atk


def inject(frames, aid, seed=0, mode="faithful", target_load=None):
    """정상 frames에 aid 공격 주입한 새 리스트 반환.
    target_load=None이면 공격별 기본값(T1=65%, 그 외 DoS=40%) 사용."""
    rng = random.Random(seed)
    fr = [Frame(**{**f.__dict__}) for f in frames]
    atk = build_attack(fr, aid, rng, mode, target_load)
    for f in atk:
        f.label = 1
        f.tag = aid
    out = fr + atk
    out.sort(key=lambda x: x.t)
    return out


ATTACKS = list(SPEC.keys())
