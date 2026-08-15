# -*- coding: utf-8 -*-
"""선정된 PGN의 표준 정의·규칙을 하나의 명세로 정리한다.

산출물
  spec/j1939_sils_spec.json  기계 판독용 (SILS 코드가 직접 로드)
  spec/J1939_SILS_SPEC.md    사람 판독용 문서
"""
import pandas as pd
import numpy as np
import json
import re
import os

BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SPEC = f"{BASE}/04. SILS/spec"

PG = pd.read_parquet(f"{SPEC}/da_pg.parquet").set_index("pgn")
SP = pd.read_parquet(f"{SPEC}/da_sp.parquet")
SA_LUT = pd.read_parquet(f"{SPEC}/da_sa.parquet").set_index("sa")["name"].to_dict()
SEL = pd.read_parquet(f"{SPEC}/selected_pgn.parquet")

# ============================================================
# 1. ECU 구성 — Kenworth T270 (표준 부합률 100%) 구성을 기준으로 확정
# ============================================================
ECUS = {
    0:  dict(name="Engine #1", short="EMS"),
    3:  dict(name="Transmission #1", short="TCU"),
    5:  dict(name="Shift Console - Primary", short="SHIFT"),
    11: dict(name="Brakes - System Controller", short="EBS"),
    23: dict(name="Instrument Cluster #1", short="IC"),
    41: dict(name="Retarder, Exhaust, Engine #1", short="RET"),
    49: dict(name="Cab Controller - Primary", short="CAB"),
    61: dict(name="Exhaust Emission Controller", short="AFT"),
    249: dict(name="Off Board Diagnostic-Service Tool #1", short="TOOL"),
}

# PGN -> 송신 ECU 확정
# 1순위: 약어의 기능 접두사로 소유 ECU 판정 (J1939-71 기능 정의 기준)
FUNC_OWNER = [
    (r"^ETC|^TRF|^TC\d", 3),                    # Transmission
    (r"^EBC|^ABS|^BRK", 11),                    # Brakes
    (r"^ERC|^RF", 41),                          # Retarder
    (r"^AT\d|^A\dSCR|^DPFC|^AFT", 61),          # Aftertreatment / Exhaust
    (r"^EEC|^EGF|^ET\d|^EFL|^EI\d|^EFS|^IC\d|^LFE|^LFC|^LFI|^FD\d|^VEP|^HOURS|^SHUTDN", 0),
    (r"^CCVS|^PTO|^AMB|^AIR|^B\d|^VDHR|^VD$|^CM1|^DD1|^OI$", 49),   # Cab / Body
    (r"^TC1$|^SHIFT", 5),                       # Shift console
    (r"^DM\d", 0),                              # 진단은 엔진이 대표 발신
]
PREF = [0, 3, 11, 49, 5, 41, 61, 23, 249]


def pick_sa(observed, acronym=""):
    for pat, sa in FUNC_OWNER:
        if re.search(pat, str(acronym), re.I):
            return sa
    for p in PREF:
        if p in observed:
            return p
    return observed[0] if len(observed) else 0


# 특정 PGN은 송신자를 명시적으로 지정 (표준 기능 정의에 따름)
FORCE_SA = {
    61442: 3,    # ETC1  - Transmission
    61445: 3,    # ETC2  - Transmission
    65272: 3,    # TRF1  - Transmission
    61441: 11,   # EBC1  - Brakes
    65215: 11,   # EBC2  - Brakes
    61449: 11,   # VDC2  - Brakes (차량 동적 안정성 제어: 조향각·요레이트·횡가속)
    256: 5,      # TC1   - Shift Console
    61440: 41,   # ERC1  - Retarder
    61455: 61,   # AT1OG1- Aftertreatment
    64946: 61,   # AT1IMG
    64908: 61,   # AT1GP
    65198: 49,   # AIR1  - Cab
    65274: 49,   # B1    - Cab
    0: 11,       # TSC1  - 정상 시 ABS/Retarder가 엔진에 요청
}

# ============================================================
# 2. 전송 주기 규정 파싱 -> SILS 실행 파라미터
# ============================================================
def parse_rate(txt, observed_ms):
    """표준 규정 문자열 -> (mode, period_ms, lo, hi, note)"""
    s = "" if not isinstance(txt, str) else txt.lower().replace("_x000d_", " ")
    # 'Note:' 이후는 비규범 각주다. VP1 처럼 각주의 구식 값(5 s)이 규정 구간에
    # 섞여 들어와 [1000–5000 ms] 같은 유령 구간을 만든 사례가 있었다.
    for cut in ("note:", "grandfathered"):
        i = s.find(cut)
        if i > 0:
            s = s[:i]
    vals = [float(m.group(1)) * (1000 if m.group(2) == "s" else 1)
            for m in re.finditer(r"(\d+(?:\.\d+)?)\s*(ms|s)\b", s)]

    if re.search(r"on request|as required", s) and not vals:
        return "on_request", None, None, None, "요청 시에만 응답"

    m = re.search(r"no faster than\s*(\d+(?:\.\d+)?)\s*(ms|s)\b", s)
    if m:
        lo = float(m.group(1)) * (1000 if m.group(2) == "s" else 1)
        hi = max(vals) if vals else lo
        return "on_change", hi, lo, hi, f"최대 {hi:.0f}ms 주기, 변화 시 즉시(단 {lo:.0f}ms 이내 금지)"

    m = re.search(r"(\d+(?:\.\d+)?)\s*to\s*(\d+(?:\.\d+)?)\s*(ms|s)\b", s)
    if m:
        u = 1000 if m.group(3) == "s" else 1
        lo, hi = float(m.group(1)) * u, float(m.group(2)) * u
        # 관측값이 범위 안이면 그것을, 아니면 하한 사용
        p = observed_ms if (observed_ms == observed_ms and lo <= observed_ms <= hi * 1.25) else lo
        return "periodic_range", round(p, 1), lo, hi, f"규정 {lo:.0f}~{hi:.0f}ms (엔진속도 의존 허용)"

    if vals:
        uniq = sorted(set(vals))
        if len(uniq) == 1:
            return "periodic", uniq[0], uniq[0], uniq[0], f"고정 {uniq[0]:.0f}ms"
        p = observed_ms if observed_ms == observed_ms else min(uniq)
        return "periodic_cond", round(p, 1), min(uniq), max(uniq), \
               f"조건부 {'/'.join(f'{v:.0f}' for v in uniq)}ms"

    # 규정 없음: 관측값 사용 (프로토콜/진단 메시지)
    return "event", (round(observed_ms, 1) if observed_ms == observed_ms else None), \
           None, None, "표준에 주기 규정 없음(이벤트 구동)"


# ============================================================
# 3. SPN 정의 정리
# ============================================================
def parse_startbit(sb):
    """'4.1' -> (byte0based, bit0based). 실패 시 None"""
    m = re.match(r"^(\d+)\.(\d+)$", str(sb).strip())
    if not m:
        return None
    byte1, bit1 = int(m.group(1)), int(m.group(2))
    return byte1 - 1, bit1 - 1


def sp_defs(pgn):
    out = []
    for _, r in SP[SP.pgn == pgn].iterrows():
        pos = parse_startbit(r.start_bit)
        nbits = r.len_max_bits
        out.append(dict(
            spn=int(r.spn),
            label=r.sp_label,
            start_bit=r.start_bit,
            byte=None if pos is None else pos[0],
            bit=None if pos is None else pos[1],
            bits=None if nbits != nbits else int(nbits),
            scale=None if r.scale != r.scale else float(r.scale),
            offset=None if r.offset != r.offset else float(r.offset),
            range_max=None if r.range_max != r.range_max else float(r.range_max),
            unit=None if str(r.unit) in ("nan", "") else str(r.unit),
            slot=None if str(r.slot_id) in ("nan", "") else str(r.slot_id),
            encodable=pos is not None and nbits == nbits and r.scale == r.scale,
        ))
    return sorted(out, key=lambda x: (x["byte"] if x["byte"] is not None else 99,
                                      x["bit"] if x["bit"] is not None else 99))


# ============================================================
# 4. 프로토콜 계층 규칙 (J1939-21/81, 수동 정의)
# ============================================================
PROTOCOL_RULES = {
    "transport_protocol": {
        "source": "SAE J1939-21 §5.10, Figure C1",
        "pgn": {"TP.CM": 60416, "TP.DT": 60160},
        "control_bytes": {
            "0x10": "RTS  (Request To Send)",
            "0x11": "CTS  (Clear To Send)",
            "0x13": "EndOfMsgACK",
            "0x20": "BAM  (Broadcast Announce Message)",
            "0xFF": "Conn_Abort",
        },
        "timeouts_ms": {"Tr": 200, "Th": 500, "T1": 750, "T2": 1250, "T3": 1250, "T4": 1050},
        "constraints": [
            "BAM 패킷 간격은 10~200 ms (shall)",
            "Total Message Size 9~1785 bytes (0~8, 1786 이상 불가)",
            "Total Number of Packets 2~255 (0 불가)",
            "Maximum Number of Packets 2~255 (0, 1 불가)",
            "Next Packet Number 1~255 (0 불가)",
            "TP.DT 시퀀스 번호 1~255, 연속·중복 금지",
            "동일 (SA,DA) 쌍에 동시 세션 1개만 허용",
            "전송 중단 처리는 32 패킷 이내 및 50 ms 이내",
        ],
        "abort_reasons": {
            1: "Already in one or more connection managed sessions",
            2: "System resources needed for another task",
            3: "A timeout occurred",
            4: "CTS messages received when data transfer is in progress",
            5: "Maximum retransmit request limit reached",
            6: "Unexpected data transfer packet",
            7: "Bad sequence number",
            8: "Duplicate sequence number",
            9: "Total Message Size is greater than 1785 bytes",
        },
    },
    "request": {
        "source": "SAE J1939-21 §5.4, J1939-73",
        "pgn": 59904, "data_length": 3,
        "constraints": [
            "요청 대상 PGN을 3바이트 리틀엔디안으로 전달",
            "응답은 Tr(200 ms) 이내 (shall)",
            "요청 간격은 250 ms보다 빈번하지 않을 것 (J1939-73, should)",
        ],
    },
    "acknowledgment": {
        "source": "SAE J1939-21 §5.4.4",
        "pgn": 59392, "data_length": 8,
        "control_bytes": {"0": "ACK", "1": "NACK", "2": "Access Denied", "3": "Cannot Respond"},
    },
    "address_claim": {
        "source": "SAE J1939-81",
        "pgn": 60928, "data_length": 8,
        "constraints": [
            "주소 클레임 후 250 ms 대기 후 정상 통신 개시 (0~127, 248~253은 생략 가능)",
            "버스 에러 시 재전송 지연 = 의사난수(0~255) x 0.6 ms = 0~153 ms",
            "다음 claim 스케줄 정확도 ±0.6 ms 이내",
            "주소 충돌 강제 조정 시도는 5초에 1회로 제한",
        ],
    },
    "engine_timing": {
        "source": "SAE J1939-71 §5.1.7.2",
        "constraints": [
            "500 rpm 초과 시 샘플링→전송 지연 12 ms 초과 금지 (shall)",
            "1000 rpm 초과 시 샘플링→전송 지연 5~30 ms (shall)",
            "엔진 관련 PG의 시간기반 표준 갱신 주기 20 ms",
            "데이터 취득→전송 지연은 규정 주기의 2배 이내 (should, §5.1.1)",
        ],
    },
    "jitter": {
        "source": "SAE J1939-71 §5.1.7.1",
        "constraints": [
            "DA의 주기는 nominal rate이며 실제는 typical jitter를 ± 허용",
            "평균 전송 주기는 nominal 값과 일치해야 함",
        ],
        "measured": {
            "KW_T270_jitter_std_ratio": 0.0028,
            "Freightliner_jitter_std_ratio": 0.0081,
            "Simulator_jitter_std_ratio": 0.0115,
            "note": "실차 실측 지터 표준편차 / 주기. SILS 기본값은 KW_T270 기준 0.28%",
        },
    },
    "physical": {
        "baudrate_bps": 250000,
        "source": "실측 역산(최소 프레임 간격) 및 J1939-81의 0.6 ms/frame 기술과 일치",
        "frame_bits_29id_8byte": 131,
    },
}

# ============================================================
# 5. 명세 조립
# ============================================================
pgns = {}
for _, r in SEL.iterrows():
    p = int(r.pgn)
    meta = PG.loc[p]
    obs_sa = [int(x) for x in r.sas]
    is_proto = str(r.kind) == "A_protocol"
    # 프로토콜 계층은 모든 ECU가 공유 -> 런타임에 동적 결정
    sa = -1 if is_proto else FORCE_SA.get(p, pick_sa(obs_sa, meta.acronym))
    mode, period, lo, hi, note = parse_rate(meta.tx_rate, r.obs_ms)
    defs = sp_defs(p)

    pgns[str(p)] = dict(
        pgn=p,
        acronym=str(meta.acronym),
        label=str(meta.label),
        pdu_type=str(meta.pdu_type),
        pf=int(meta.pf), ps=int(meta.ps), dp=int(meta.dp),
        is_pdu1=bool(meta.is_pdu1),
        priority=int(meta.priority) if meta.priority == meta.priority else 6,
        data_length=int(meta.min_len) if meta.min_len == meta.min_len else 8,
        tx_rate_std=str(meta.tx_rate),
        tx_mode=mode,
        period_ms=period,
        period_lo_ms=lo,
        period_hi_ms=hi,
        rate_note=note,
        source_sa=sa,
        source_name=("(dynamic: 모든 ECU 공유)" if sa == -1
                     else ECUS.get(sa, {}).get("name", SA_LUT.get(sa, "?"))),
        observed_sa=obs_sa,
        observed_ms=None if r.obs_ms != r.obs_ms else round(float(r.obs_ms), 2),
        observed_count=int(r.total),
        n_datasets=int(r.n_ds),
        kind=str(r.kind),
        n_sp=len(defs),
        n_encodable=sum(1 for d in defs if d["encodable"]),
        sps=defs,
    )

spec = dict(
    meta=dict(
        title="J1939 SILS 표준 명세",
        digital_annex="J1939DA_202606",
        generated_from=["J1939DA_202606.xlsx", "J1939-21 MAY2022", "J1939-71 AUG2022",
                        "J1939-73 AUG2022", "J1939-81 MAR2017"],
        n_pgn=len(pgns),
        n_ecu=len(ECUS),
    ),
    ecus={str(k): dict(sa=k, **v) for k, v in ECUS.items()},
    protocol_rules=PROTOCOL_RULES,
    pgns=pgns,
)

def _json_default(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (np.bool_,)):
        return bool(o)
    raise TypeError(f"not serializable: {type(o)}")


with open(f"{SPEC}/j1939_sils_spec.json", "w", encoding="utf-8") as f:
    json.dump(spec, f, ensure_ascii=False, indent=1, default=_json_default)
print(f"JSON 저장: {len(pgns)}개 PGN, {len(ECUS)}개 ECU")

# ============================================================
# 6. Markdown 문서
# ============================================================
L = []
A = L.append
A("# J1939 SILS 표준 명세\n")
A(f"- Digital Annex: **J1939DA_202606**")
A(f"- 표준 문서: J1939-21(MAY2022) / -71(AUG2022) / -73(AUG2022) / -81(MAR2017)")
A(f"- 대상 PGN **{len(pgns)}종**, ECU **{len(ECUS)}개**, 물리계층 **250 kbps**\n")

A("## 1. ECU 구성\n")
A("| SA | 약칭 | 명칭 (J1939-81 표준) | 담당 PGN 수 |")
A("|---|---|---|---|")
cnt = {}
for v in pgns.values():
    cnt[v["source_sa"]] = cnt.get(v["source_sa"], 0) + 1
for sa, e in sorted(ECUS.items()):
    A(f"| {sa} | {e['short']} | {e['name']} | {cnt.get(sa,0)} |")

A("\n## 2. 프로토콜 계층 규칙\n")
for key, blk in PROTOCOL_RULES.items():
    A(f"### {key}")
    A(f"*출처: {blk.get('source','-')}*\n")
    if "timeouts_ms" in blk:
        A("| 상수 | 값(ms) |")
        A("|---|---|")
        for k, v in blk["timeouts_ms"].items():
            A(f"| {k} | {v} |")
        A("")
    if "control_bytes" in blk:
        A("제어 바이트: " + ", ".join(f"`{k}`={v}" for k, v in blk["control_bytes"].items()) + "\n")
    if "constraints" in blk:
        for c in blk["constraints"]:
            A(f"- {c}")
        A("")
    if "abort_reasons" in blk:
        A("Connection Abort Reason (이상 징후 목록으로 활용):\n")
        for k, v in blk["abort_reasons"].items():
            A(f"- `{k}` {v}")
        A("")
    if "measured" in blk:
        A("실측 참조값: " + json.dumps(blk["measured"], ensure_ascii=False) + "\n")
    if "baudrate_bps" in blk:
        A(f"- Baudrate **{blk['baudrate_bps']:,} bps**, 29-bit ID + 8byte = {blk['frame_bits_29id_8byte']} bits\n")

A("\n## 3. PGN 명세\n")
order = sorted(pgns.values(), key=lambda x: (x["kind"], -x["observed_count"]))
A("| PGN | 약어 | 송신 | 우선 | 길이 | 전송모드 | 주기(ms) | 표준 규정 | SPN |")
A("|---|---|---|---|---|---|---|---|---|")
for v in order:
    per = "-" if v["period_ms"] is None else f"{v['period_ms']:g}"
    A(f"| {v['pgn']} | {v['acronym']} | {v['source_sa']} | {v['priority']} | {v['data_length']} "
      f"| {v['tx_mode']} | {per} | {v['tx_rate_std'][:34]} | {v['n_encodable']}/{v['n_sp']} |")

A("\n## 4. PGN별 SPN 상세\n")
for v in order:
    if v["n_sp"] == 0:
        continue
    A(f"### {v['pgn']} · {v['acronym']} — {v['label']}")
    A(f"송신 SA {v['source_sa']}({v['source_name']}) · 우선순위 {v['priority']} · "
      f"{v['data_length']}byte · {v['rate_note']}")
    A(f"관측: {v['n_datasets']}개 데이터셋 / {v['observed_count']:,}건 / 실측주기 {v['observed_ms']}ms\n")
    A("| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |")
    A("|---|---|---|---|---|---|---|---|")
    for s in v["sps"]:
        A(f"| {s['spn']} | {s['label'][:40]} | {s['start_bit']} | {s['bits'] or '-'} "
          f"| {s['scale'] if s['scale'] is not None else '-'} "
          f"| {s['offset'] if s['offset'] is not None else '-'} "
          f"| {s['range_max'] if s['range_max'] is not None else '-'} | {s['unit'] or '-'} |")
    A("")

with open(f"{SPEC}/J1939_SILS_SPEC.md", "w", encoding="utf-8") as f:
    f.write("\n".join(L))
print(f"Markdown 저장: {len(L)} lines")

# 요약
print("\n[ECU별 담당 PGN 수]")
for sa, e in sorted(ECUS.items()):
    print(f"  SA {sa:>3} {e['short']:<6} {e['name'][:34]:<36} {cnt.get(sa,0):>3}종")
print("\n[전송 모드별]")
md = {}
for v in pgns.values():
    md[v["tx_mode"]] = md.get(v["tx_mode"], 0) + 1
for k, n in sorted(md.items(), key=lambda x: -x[1]):
    print(f"  {k:<16} {n:>3}종")
