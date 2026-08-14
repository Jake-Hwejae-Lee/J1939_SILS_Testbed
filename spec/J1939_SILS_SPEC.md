# J1939 SILS 표준 명세

- Digital Annex: **J1939DA_202606**
- 표준 문서: J1939-21(MAY2022) / -71(AUG2022) / -73(AUG2022) / -81(MAR2017)
- 대상 PGN **92종**, ECU **9개**, 물리계층 **250 kbps**

## 1. ECU 구성

| SA | 약칭 | 명칭 (J1939-81 표준) | 담당 PGN 수 |
|---|---|---|---|
| 0 | EMS | Engine #1 | 38 |
| 3 | TCU | Transmission #1 | 7 |
| 5 | SHIFT | Shift Console - Primary | 1 |
| 11 | EBS | Brakes - System Controller | 5 |
| 23 | IC | Instrument Cluster #1 | 2 |
| 41 | RET | Retarder, Exhaust, Engine #1 | 1 |
| 49 | CAB | Cab Controller - Primary | 14 |
| 61 | AFT | Exhaust Emission Controller | 14 |
| 249 | TOOL | Off Board Diagnostic-Service Tool #1 | 0 |

## 2. 프로토콜 계층 규칙

### transport_protocol
*출처: SAE J1939-21 §5.10, Figure C1*

| 상수 | 값(ms) |
|---|---|
| Tr | 200 |
| Th | 500 |
| T1 | 750 |
| T2 | 1250 |
| T3 | 1250 |
| T4 | 1050 |

제어 바이트: `0x10`=RTS  (Request To Send), `0x11`=CTS  (Clear To Send), `0x13`=EndOfMsgACK, `0x20`=BAM  (Broadcast Announce Message), `0xFF`=Conn_Abort

- BAM 패킷 간격은 10~200 ms (shall)
- Total Message Size 9~1785 bytes (0~8, 1786 이상 불가)
- Total Number of Packets 2~255 (0 불가)
- Maximum Number of Packets 2~255 (0, 1 불가)
- Next Packet Number 1~255 (0 불가)
- TP.DT 시퀀스 번호 1~255, 연속·중복 금지
- 동일 (SA,DA) 쌍에 동시 세션 1개만 허용
- 전송 중단 처리는 32 패킷 이내 및 50 ms 이내

Connection Abort Reason (이상 징후 목록으로 활용):

- `1` Already in one or more connection managed sessions
- `2` System resources needed for another task
- `3` A timeout occurred
- `4` CTS messages received when data transfer is in progress
- `5` Maximum retransmit request limit reached
- `6` Unexpected data transfer packet
- `7` Bad sequence number
- `8` Duplicate sequence number
- `9` Total Message Size is greater than 1785 bytes

### request
*출처: SAE J1939-21 §5.4, J1939-73*

- 요청 대상 PGN을 3바이트 리틀엔디안으로 전달
- 응답은 Tr(200 ms) 이내 (shall)
- 요청 간격은 250 ms보다 빈번하지 않을 것 (J1939-73, should)

### acknowledgment
*출처: SAE J1939-21 §5.4.4*

제어 바이트: `0`=ACK, `1`=NACK, `2`=Access Denied, `3`=Cannot Respond

### address_claim
*출처: SAE J1939-81*

- 주소 클레임 후 250 ms 대기 후 정상 통신 개시 (0~127, 248~253은 생략 가능)
- 버스 에러 시 재전송 지연 = 의사난수(0~255) x 0.6 ms = 0~153 ms
- 다음 claim 스케줄 정확도 ±0.6 ms 이내
- 주소 충돌 강제 조정 시도는 5초에 1회로 제한

### engine_timing
*출처: SAE J1939-71 §5.1.7.2*

- 500 rpm 초과 시 샘플링→전송 지연 12 ms 초과 금지 (shall)
- 1000 rpm 초과 시 샘플링→전송 지연 5~30 ms (shall)
- 엔진 관련 PG의 시간기반 표준 갱신 주기 20 ms
- 데이터 취득→전송 지연은 규정 주기의 2배 이내 (should, §5.1.1)

### jitter
*출처: SAE J1939-71 §5.1.7.1*

- DA의 주기는 nominal rate이며 실제는 typical jitter를 ± 허용
- 평균 전송 주기는 nominal 값과 일치해야 함

실측 참조값: {"KW_T270_jitter_std_ratio": 0.0028, "Freightliner_jitter_std_ratio": 0.0081, "Simulator_jitter_std_ratio": 0.0115, "note": "실차 실측 지터 표준편차 / 주기. SILS 기본값은 KW_T270 기준 0.28%"}

### physical
*출처: 실측 역산(최소 프레임 간격) 및 J1939-81의 0.6 ms/frame 기술과 일치*

- Baudrate **250,000 bps**, 29-bit ID + 8byte = 131 bits


## 3. PGN 명세

| PGN | 약어 | 송신 | 우선 | 길이 | 전송모드 | 주기(ms) | 표준 규정 | SPN |
|---|---|---|---|---|---|---|---|---|
| 60160 | TP.DT | -1 | 6 | 8 | event | 55.3 | nan | 0/1 |
| 59904 | RQST | -1 | 6 | 8 | event | 1400 | nan | 0/1 |
| 60416 | TP.CM.xx | -1 | 6 | 8 | event | 1827.4 | nan | 0/6 |
| 59392 | ACKM | -1 | 6 | 8 | event | 5623.8 | nan | 0/21 |
| 60928 | AC | -1 | 6 | 8 | event | 11008.8 | nan | 0/1 |
| 61442 | ETC1 | 3 | 3 | 8 | periodic | 10 | 10 ms | 11/11 |
| 61443 | EEC2 | 0 | 3 | 8 | periodic_range | 50 | Fixed rate of 10 to 50 ms or engin | 14/14 |
| 61444 | EEC1 | 0 | 3 | 8 | periodic_range | 19.9 | Fixed rate of 10 to 50 ms or engin | 8/8 |
| 65247 | EEC3 | 0 | 6 | 8 | periodic_range | 149.9 | Fixed rate of 10 to 250 ms or engi | 9/9 |
| 61441 | EBC1 | 11 | 6 | 8 | periodic | 100 | 100 ms | 23/23 |
| 61450 | EGF1 | 0 | 3 | 8 | periodic | 50 | 50 ms | 4/4 |
| 65265 | CCVS1 | 49 | 6 | 8 | periodic | 100 | 100 ms | 20/20 |
| 65266 | LFE1 | 0 | 6 | 8 | periodic | 100 | 100 ms | 5/5 |
| 65264 | PTO1 | 49 | 6 | 8 | periodic | 100 | 100 ms | 14/14 |
| 61455 | AT1OG1 | 61 | 6 | 8 | periodic | 50 | 50 ms | 11/11 |
| 256 | TC1 | 5 | 3 | 8 | periodic | 50 | System dependent; either 50 ms as  | 25/25 |
| 61454 | AT1IG1 | 61 | 6 | 8 | periodic | 50 | 50 ms | 11/11 |
| 61491 | A1SCRAI2 | 61 | 4 | 8 | periodic | 50 | 50 ms | 7/7 |
| 65248 | VD | 49 | 6 | 8 | periodic | 100 | 100 ms | 2/2 |
| 61445 | ETC2 | 3 | 6 | 8 | periodic | 100 | 100 ms | 5/5 |
| 61440 | ERC1 | 41 | 6 | 8 | periodic | 100 | 100 ms | 13/13 |
| 65215 | EBC2 | 11 | 6 | 8 | periodic | 100 | 100 ms | 7/7 |
| 64916 | EEC7 | 0 | 6 | 8 | periodic | 100 | 100 ms | 4/4 |
| 64931 | EEC6 | 0 | 4 | 8 | periodic | 100 | 100 ms (preferred) or Engine Speed | 7/7 |
| 65170 | EI1 | 0 | 7 | 8 | periodic | 100 | 100 ms | 5/5 |
| 61452 | ETC8 | 3 | 3 | 8 | periodic_cond | 100 | 20 ms when torque converter unlock | 6/6 |
| 65098 | ETC7 | 3 | 6 | 8 | periodic | 100 | 100 ms | 28/28 |
| 64754 | EFTVI1 | 0 | 6 | 8 | periodic | 100 | 100 ms | 14/14 |
| 64732 | CCVS3 | 49 | 6 | 8 | on_change | 1000 | Every 1 s and on change but no fas | 11/11 |
| 64765 | EEC9 | 0 | 4 | 8 | periodic | 100 | 100 ms | 4/4 |
| 65226 | DM1 | 0 | 6 | 8 | event | 999.9 | nan | 0/12 |
| 64914 | EOI | 0 | 3 | 8 | periodic | 250 | 250 ms | 18/18 |
| 65270 | IC1 | 0 | 6 | 8 | periodic | 500 | 500 ms | 7/7 |
| 0 | TSC1 | 11 | 3 | 8 | periodic_cond | 10 | To engine or positive torque produ | 13/13 |
| 65263 | EFL/P1 | 0 | 6 | 8 | periodic | 500 | 500 ms | 7/7 |
| 65271 | VEP1 | 0 | 6 | 8 | periodic | 1000 | 1 s | 5/5 |
| 64946 | AT1IMG | 61 | 6 | 8 | periodic | 500 | 500 ms | 6/6 |
| 64948 | AT1IG2 | 61 | 6 | 8 | periodic | 500 | 500 ms | 5/5 |
| 64908 | AT1GP | 61 | 6 | 8 | periodic | 500 | 500 ms | 2/2 |
| 65243 | EFL/P2 | 0 | 6 | 8 | periodic | 500 | 500 ms | 4/4 |
| 65272 | TRF1 | 3 | 6 | 8 | periodic | 1000 | 1 s | 8/8 |
| 65276 | DD1 | 49 | 6 | 8 | periodic | 1000 | 1 s | 7/7 |
| 57344 | CM1 | 49 | 6 | 8 | periodic_cond | 1000 | Every 1 s and on change of state b | 18/18 |
| 65217 | VDHR | 49 | 6 | 8 | periodic | 1000 | 1 s | 2/2 |
| 64830 | A1SCREGT1 | 61 | 5 | 8 | periodic | 500 | 500 ms | 4/4 |
| 64947 | AT1OG2 | 61 | 6 | 8 | periodic | 500 | 500 ms | 5/5 |
| 64664 | VSL | 0 | 5 | 8 | periodic | 500 | 500 ms | 5/5 |
| 64966 | CSA | 0 | 6 | 8 | on_request | - | As required | 7/7 |
| 64709 | A1SCREGT2 | 61 | 6 | 8 | periodic | 500 | 500 ms | 2/2 |
| 64800 | A1DOC1 | 0 | 6 | 8 | periodic | 500 | 500 ms | 6/6 |
| 64832 | A1SCRDSR2 | 61 | 6 | 8 | periodic | 500 | 500 ms | 18/18 |
| 65134 | HRW | 11 | 2 | 8 | periodic | 20 | 20 ms | 4/4 |
| 65252 | SHUTDN | 0 | 6 | 8 | periodic | 1000 | 1 s | 23/23 |
| 65262 | ET1 | 0 | 6 | 8 | periodic | 1000 | 1 s | 6/6 |
| 61466 | TFAC | 1 | 4 | 8 | periodic | 50 | 50 ms (preferred) or Engine Speed  | 4/4 |
| 65269 | AMB | 49 | 6 | 8 | periodic | 1000 | 1 s | 5/5 |
| 65245 | TC | 0 | 6 | 8 | periodic | 1000 | 1 s | 4/4 |
| 65110 | AT1T1I1 | 61 | 6 | 8 | periodic | 1000 | 1 s | 9/9 |
| 65213 | FD1 | 0 | 6 | 8 | periodic | 1000 | 1 s | 7/7 |
| 64892 | DPFC1 | 61 | 6 | 8 | periodic_cond | 1000 | Every 1 s and on change of state b | 28/28 |
| 65177 | TCI3 | 0 | 6 | 8 | periodic | 1000 | 1 s | 4/4 |
| 65178 | TCI2 | 0 | 6 | 8 | periodic | 1000 | 1 s | 4/4 |
| 64775 | DLCC1 | 0 | 6 | 8 | periodic_cond | 1000 | Every 1 s and on change of state b | 27/27 |
| 65188 | ET2 | 0 | 6 | 8 | periodic | 1000 | 1 s | 4/4 |
| 65198 | AIR1 | 49 | 6 | 8 | periodic | 1000 | 1 s | 8/8 |
| 65274 | B1 | 49 | 6 | 8 | periodic | 1000 | 1 s | 7/7 |
| 61712 | B2 | 49 | 2 | 8 | periodic_cond | 1000 | Every 1 s and on change of any sig | 2/2 |
| 64917 | TRF2 | 3 | 6 | 8 | periodic | 1000 | 1 s | 10/10 |
| 64891 | AT1S1 | 61 | 6 | 8 | on_request | - | On request | 4/4 |
| 64899 | TCI | 49 | 6 | 8 | periodic_cond | 1000 | Every 1 s and on change of state b | 5/5 |
| 64976 | IC2 | 0 | 6 | 8 | periodic | 500 | 500 ms | 7/7 |
| 65135 | ACC1 | 0 | 4 | 8 | periodic_cond | 100 | 100 ms or upon state change but no | 10/10 |
| 64932 | PTODE1 | 49 | 6 | 8 | periodic | 100 | 100 ms | 28/28 |
| 65257 | LFC1 | 0 | 6 | 8 | on_request | - | On request | 2/2 |
| 65279 | OI | 49 | 6 | 8 | on_change | 10000 | 10 s and on change but no faster t | 16/16 |
| 64929 | AT1FC1 | 61 | 6 | 8 | periodic | 500 | 500 ms | 8/8 |
| 65253 | HOURS | 0 | 6 | 8 | periodic | 10000 | 10 s 
 
Note: Systems developed to | 2/2 |
| 64772 | DLCD2 | 23 | 6 | 8 | periodic | 1000 | 1 s | 15/15 |
| 64773 | DLCD1 | 23 | 6 | 8 | periodic | 1000 | 1 s | 27/27 |
| 65261 | CCSS | 0 | 6 | 8 | on_request | - | On request | 10/10 |
| 64870 | ET4 | 0 | 6 | 8 | periodic | 1000 | 1 s | 6/6 |
| 65129 | ET3 | 0 | 6 | 8 | periodic | 1000 | 1 s | 4/4 |
| 65175 | TCI5 | 1 | 6 | 8 | periodic | 1000 | 1 s | 4/4 |
| 65176 | TCI4 | 1 | 6 | 8 | periodic | 1000 | 1 s | 4/4 |
| 65254 | TD | 0 | 6 | 8 | on_request | - | On request | 8/8 |
| 65203 | LFI1 | 0 | 7 | 8 | on_request | - | On request | 3/3 |
| 65255 | VH | 0 | 6 | 8 | on_request | - | On request | 2/2 |
| 65244 | IO | 0 | 6 | 8 | on_request | - | On request | 2/2 |
| 65267 | VP1 | 74 | 6 | 8 | periodic_cond | 5121.4 | 1 s 
 
Note: Systems developed to  | 2/2 |
| 65242 | SOFT | 74 | 6 | 8 | on_request | - | On request | 2/2 |
| 65099 | TCFG2 | 3 | 6 | 8 | periodic | 5000 | On request or sender may transmit  | 5/5 |
| 61449 | VDC2 | 11 | 6 | 8 | periodic | 10 | 10 ms | 6/6 |

## 4. PGN별 SPN 상세

### 60160 · TP.DT — Transport Protocol - Data Transfer
송신 SA -1((dynamic: 모든 ECU 공유)) · 우선순위 6 · 8byte · 표준에 주기 규정 없음(이벤트 구동)
관측: 4개 데이터셋 / 33,698건 / 실측주기 55.32ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 2572 | Sequence Number (TP.DT) | nan | - | - | - | - | - |

### 59904 · RQST — Request
송신 SA -1((dynamic: 모든 ECU 공유)) · 우선순위 6 · 8byte · 표준에 주기 규정 없음(이벤트 구동)
관측: 4개 데이터셋 / 7,875건 / 실측주기 1399.98ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 2540 | Parameter Group Number (RQST) | nan | - | - | - | - | - |

### 60416 · TP.CM.xx — Transport Protocol - Connection Mgmt
송신 SA -1((dynamic: 모든 ECU 공유)) · 우선순위 6 · 8byte · 표준에 주기 규정 없음(이벤트 구동)
관측: 4개 데이터셋 / 7,806건 / 실측주기 1827.41ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 2556 | Control Byte (TP.CM) | nan | - | - | - | - | - |
| 2557 | Total Message Size (TP.CM_RTS) | nan | - | - | - | - | - |
| 2564 | Total Message Size (TP.CM_EndofMsgACK) | nan | - | - | - | - | - |
| 2567 | Total Message Size (TP.CM_BAM) | nan | - | - | - | - | - |
| 2570 | Connection Abort Reason | nan | - | - | - | - | - |
| 12856 | J1939-21 Role of Sender | nan | - | - | - | - | - |

### 59392 · ACKM — Acknowledgment Message
송신 SA -1((dynamic: 모든 ECU 공유)) · 우선순위 6 · 8byte · 표준에 주기 규정 없음(이벤트 구동)
관측: 1개 데이터셋 / 1,449건 / 실측주기 5623.85ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 2541 | Control Byte (ACKM) | nan | - | - | - | - | - |
| 2542 | Group Function Value (ACK) | nan | - | - | - | - | - |
| 2543 | Parameter Group Number (ACK) | nan | - | - | - | - | - |
| 2544 | Group Function Value (NACK) | nan | - | - | - | - | - |
| 2545 | Parameter Group Number (NACK) | nan | - | - | - | - | - |
| 2546 | Group Function Value (NACK_AD) | nan | - | - | - | - | - |
| 2547 | Parameter Group Number  (NACK_AD) | nan | - | - | - | - | - |
| 2548 | Group Function Value (NACK_Busy) | nan | - | - | - | - | - |
| 2549 | Parameter Group Number (NACK_Busy) | nan | - | - | - | - | - |
| 3094 | Source Address of Request2 PG | nan | - | - | - | - | - |
| 3095 | PGN of requested information | nan | - | - | - | - | - |
| 3290 | Address Acknowledged (ADD_ACK) | nan | - | - | - | - | - |
| 3291 | Address Negative Acknowledgement (ADD_NA | nan | - | - | - | - | - |
| 3292 | Address Access Denied (ADD-AD) | nan | - | - | - | - | - |
| 3293 | Address Busy (ADD_BUSY) | nan | - | - | - | - | - |
| 3766 | Group Function Index (NACK_OVERSIZE) | nan | - | - | - | - | - |
| 3767 | Parameter Group Number (NACK_OVERSIZE) | nan | - | - | - | - | - |
| 3768 | Address Oversize Request (ADD_OVERSIZE) | nan | - | - | - | - | - |
| 7334 | Extended Identifier Type (Least Signific | nan | - | - | - | - | - |
| 7335 | Extended Identifier Type | nan | - | - | - | - | - |
| 7336 | Extended Identifier Type (Most Significa | nan | - | - | - | - | - |

### 60928 · AC — Address Claimed
송신 SA -1((dynamic: 모든 ECU 공유)) · 우선순위 6 · 8byte · 표준에 주기 규정 없음(이벤트 구동)
관측: 1개 데이터셋 / 668건 / 실측주기 11008.77ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 2848 | NAME of Controller Application (for addr | nan | - | - | - | - | - |

### 61442 · ETC1 — Electronic Transmission Controller 1
송신 SA 3(Transmission #1) · 우선순위 3 · 8byte · 고정 10ms
관측: 2개 데이터셋 / 1,571,955건 / 실측주기 9.93ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 560 | Transmission Driveline Engaged | 1.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 573 | Transmission Torque Converter Lockup Eng | 1.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 574 | Transmission Shift In Process | 1.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 4816 | Transmission Torque Converter Lockup Tra | 1.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 191 | Transmission Output Shaft Speed | 2.1 | 16 | 0.125 | 0.0 | 8031.875 | rpm |
| 522 | Percent Clutch Slip | 4.1 | 8 | 0.4 | 0.0 | 100.0 | % |
| 606 | Engine Momentary Overspeed Enable | 5.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 607 | Progressive Shift Disable | 5.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5015 | Momentary Engine Maximum Power Enable | 5.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 161 | Transmission Input Shaft Speed | 6.1 | 16 | 0.125 | 0.0 | 8031.875 | rpm |
| 1482 | Source Address of Controlling Device for | 8.1 | 8 | 1.0 | 0.0 | 255.0 | source address |

### 61443 · EEC2 — Electronic Engine Controller 2
송신 SA 0(Engine #1) · 우선순위 3 · 8byte · 규정 10~50ms (엔진속도 의존 허용)
관측: 4개 데이터셋 / 950,604건 / 실측주기 49.98ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 558 | Accelerator Pedal 1 Low Idle Switch | 1.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 559 | Accelerator Pedal Kickdown Switch | 1.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 1437 | Road Speed Limit Status | 1.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 2970 | Accelerator Pedal 2 Low Idle Switch | 1.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 91 | Accelerator Pedal 1 Position | 2.1 | 8 | 0.4 | 0.0 | 100.0 | % |
| 92 | Engine Percent Load At Current Speed | 3.1 | 8 | 1.0 | 0.0 | 250.0 | % |
| 974 | Remote Accelerator Pedal Position | 4.1 | 8 | 0.4 | 0.0 | 100.0 | % |
| 29 | Accelerator Pedal 2 Position | 5.1 | 8 | 0.4 | 0.0 | 100.0 | % |
| 2979 | Vehicle Acceleration Rate Limit Status | 6.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5021 | Momentary Engine Maximum Power Enable Fe | 6.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5399 | DPF Thermal Management Active | 6.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5400 | SCR Thermal Management Active | 6.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3357 | Actual Maximum Available Engine - Percen | 7.1 | 8 | 0.4 | 0.0 | 100.0 | % |
| 5398 | Estimated Pumping - Percent Torque | 8.1 | 8 | 1.0 | -125.0 | 125.0 | % |

### 61444 · EEC1 — Electronic Engine Controller 1
송신 SA 0(Engine #1) · 우선순위 3 · 8byte · 규정 10~50ms (엔진속도 의존 허용)
관측: 4개 데이터셋 / 914,466건 / 실측주기 19.91ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 899 | Engine Torque Mode | 1.1 | 4 | 1.0 | 0.0 | 15.0 | - |
| 4154 | Actual Engine - Percent Torque (Fraction | 1.5 | 4 | 0.125 | 0.0 | 1.625 | % |
| 512 | Driver's Demand Engine - Percent Torque | 2.1 | 8 | 1.0 | -125.0 | 125.0 | % |
| 513 | Actual Engine - Percent Torque | 3.1 | 8 | 1.0 | -125.0 | 125.0 | % |
| 190 | Engine Speed | 4.1 | 16 | 0.125 | 0.0 | 8031.875 | rpm |
| 1483 | Source Address of Controlling Device for | 6.1 | 8 | 1.0 | 0.0 | 255.0 | source address |
| 1675 | Engine Starter Mode | 7.1 | 4 | 1.0 | 0.0 | 15.0 | - |
| 2432 | Engine Demand – Percent Torque | 8.1 | 8 | 1.0 | -125.0 | 125.0 | % |

### 65247 · EEC3 — Electronic Engine Controller 3
송신 SA 0(Engine #1) · 우선순위 6 · 8byte · 규정 10~250ms (엔진속도 의존 허용)
관측: 4개 데이터셋 / 635,630건 / 실측주기 149.93ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 514 | Nominal Friction - Percent Torque | 1.1 | 8 | 1.0 | -125.0 | 125.0 | % |
| 515 | Engine's Desired Operating Speed | 2.1 | 16 | 0.125 | 0.0 | 8031.875 | rpm |
| 519 | Engine's Desired Operating Speed Asymmet | 4.1 | 8 | 1.0 | 0.0 | 250.0 | - |
| 2978 | Estimated Engine Parasitic Losses - Perc | 5.1 | 8 | 1.0 | -125.0 | 125.0 | % |
| 3236 | Aftertreatment 1 Exhaust Gas Mass Flow R | 6.1 | 16 | 0.2 | 0.0 | 12851.0 | kg/h |
| 3237 | Engine Exhaust 1 Dew Point | 8.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3238 | Aftertreatment 1 Exhaust Dew Point | 8.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3239 | Engine Exhaust 2 Dew Point | 8.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3240 | Aftertreatment 2 Exhaust Dew Point | 8.7 | 2 | 1.0 | 0.0 | 3.0 | - |

### 61441 · EBC1 — Electronic Brake Controller 1
송신 SA 11(Brakes - System Controller) · 우선순위 6 · 8byte · 고정 100ms
관측: 4개 데이터셋 / 430,260건 / 실측주기 100.0ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 561 | ASR Engine Control Active | 1.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 562 | ASR Brake Control Active | 1.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 563 | Anti-Lock Braking (ABS) Active | 1.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 1121 | EBS Brake Switch | 1.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 521 | Brake Pedal Position | 2.1 | 8 | 0.4 | 0.0 | 100.0 | % |
| 575 | ABS Off-road Switch | 3.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 576 | ASR Off-road Switch | 3.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 577 | ASR "Hill Holder" Switch | 3.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 1238 | Traction Control Override Switch | 3.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 972 | Accelerator Interlock Switch | 4.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 971 | Engine Derate Switch | 4.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 970 | Engine Auxiliary Shutdown Switch | 4.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 969 | Remote Accelerator Enable Switch | 4.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 973 | Engine Retarder Selection | 5.1 | 8 | 0.4 | 0.0 | 100.0 | % |
| 1243 | ABS Fully Operational | 6.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 1439 | EBS Red Warning Signal | 6.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 1438 | ABS/EBS Amber Warning Signal (Powered Ve | 6.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 1793 | ATC/ASR Information Signal | 6.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 1481 | Source Address of Controlling Device for | 7.1 | 8 | 1.0 | 0.0 | 255.0 | source address |
| 7941 | Railroad Mode Switch | 8.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 2911 | Halt brake switch | 8.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 1836 | Trailer ABS Status | 8.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 1792 | Tractor-Mounted Trailer ABS Warning Sign | 8.7 | 2 | 1.0 | 0.0 | 3.0 | - |

### 61450 · EGF1 — Engine Gas Flow Rate 1
송신 SA 0(Engine #1) · 우선순위 3 · 8byte · 고정 50ms
관측: 3개 데이터셋 / 330,539건 / 실측주기 50.0ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 2659 | Engine Exhaust Gas Recirculation 1 Mass  | 1.1 | 16 | 0.05 | 0.0 | 3212.75 | kg/h |
| 132 | Engine Intake Air Mass Flow Rate | 3.1 | 16 | 0.05 | 0.0 | 3212.75 | kg/h |
| 5257 | Engine Exhaust Gas Recirculation 2 Mass  | 5.1 | 16 | 0.05 | 0.0 | 3212.75 | kg/h |
| 12758 | Target Fresh Air Mass Flow | 7.1 | 16 | 0.05 | 0.0 | 3212.75 | kg/h |

### 65265 · CCVS1 — Cruise Control/Vehicle Speed 1
송신 SA 49(Cab Controller - Primary) · 우선순위 6 · 8byte · 고정 100ms
관측: 4개 데이터셋 / 318,593건 / 실측주기 100.0ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 69 | Two Speed Axle Switch | 1.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 70 | Parking Brake Switch | 1.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 1633 | Cruise Control Pause Switch | 1.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3807 | Park Brake Release Inhibit Request | 1.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 84 | Wheel-Based Vehicle Speed | 2.1 | 16 | 0.00390625 | 0.0 | 250.99609375 | km/h |
| 595 | Cruise Control Active | 4.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 596 | Cruise Control Enable Switch | 4.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 597 | Brake Switch | 4.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 598 | Clutch Switch | 4.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 599 | Cruise Control Set Switch | 5.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 600 | Cruise Control Coast (Decelerate) Switch | 5.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 601 | Cruise Control Resume Switch | 5.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 602 | Cruise Control Accelerate Switch | 5.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 86 | Cruise Control Set Speed | 6.1 | 8 | 1.0 | 0.0 | 250.0 | km/h |
| 976 | PTO Governor State | 7.1 | 5 | 1.0 | 0.0 | 31.0 | - |
| 527 | Cruise Control States | 7.6 | 3 | 1.0 | 0.0 | 7.0 | - |
| 968 | Engine Idle Increment Switch | 8.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 967 | Engine Idle Decrement Switch | 8.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 966 | Engine Diagnostic Test Mode Switch | 8.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 1237 | Engine Shutdown Override Switch | 8.7 | 2 | 1.0 | 0.0 | 3.0 | - |

### 65266 · LFE1 — Fuel Economy (Liquid)
송신 SA 0(Engine #1) · 우선순위 6 · 8byte · 고정 100ms
관측: 4개 데이터셋 / 294,217건 / 실측주기 100.0ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 183 | Engine Fuel Rate | 1.1 | 16 | 0.05 | 0.0 | 3212.75 | l/h |
| 184 | Engine Instantaneous Fuel Economy | 3.1 | 16 | 0.001953125 | 0.0 | 125.498046875 | km/L |
| 185 | Engine Average Fuel Economy | 5.1 | 16 | 0.001953125 | 0.0 | 125.498046875 | km/L |
| 51 | Engine Throttle Valve 1 Position 1 | 7.1 | 8 | 0.4 | 0.0 | 100.0 | % |
| 3673 | Engine Throttle Valve 2 Position | 8.1 | 8 | 0.4 | 0.0 | 100.0 | % |

### 65264 · PTO1 — Power Takeoff Information 1
송신 SA 49(Cab Controller - Primary) · 우선순위 6 · 8byte · 고정 100ms
관측: 3개 데이터셋 / 261,247건 / 실측주기 100.0ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 90 | Power Takeoff Oil Temperature | 1.1 | 8 | 1.0 | -40.0 | 210.0 | °C |
| 186 | Power Takeoff Speed | 2.1 | 16 | 0.125 | 0.0 | 8031.875 | rpm |
| 187 | Power Takeoff Set Speed | 4.1 | 16 | 0.125 | 0.0 | 8031.875 | rpm |
| 980 | Engine PTO Governor Enable Switch | 6.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 979 | Engine Remote PTO Governor Preprogrammed | 6.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 978 | Engine Remote PTO Governor Variable Spee | 6.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 984 | Engine PTO Governor Set Switch | 7.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 983 | Engine PTO Governor Coast/Decelerate Swi | 7.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 982 | Engine PTO Governor Resume Switch | 7.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 981 | Engine PTO Governor Accelerate Switch | 7.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 2897 | Operator Engine PTO Governor Memory Sele | 8.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3447 | Remote PTO Governor Preprogrammed Speed  | 8.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3448 | Auxiliary Input Ignore Switch | 8.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 8639 | Engine PTO Governor Disable Switch | 8.7 | 2 | 1.0 | 0.0 | 3.0 | - |

### 61455 · AT1OG1 — Aftertreatment 1 Outlet Gas 1
송신 SA 61(Exhaust Emission Controller) · 우선순위 6 · 8byte · 고정 50ms
관측: 2개 데이터셋 / 257,192건 / 실측주기 49.95ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 3226 | Aftertreatment 1 Outlet NOx 1 | 1.1 | 16 | 0.05 | -200.0 | 3012.75 | ppm |
| 3227 | Aftertreatment 1 Outlet Percent Oxygen 1 | 3.1 | 16 | 0.000514 | -12.0 | 21.02707 | % |
| 3228 | Aftertreatment 1 Outlet Gas Sensor 1 Pow | 5.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3229 | Aftertreatment 1 Outlet Gas Sensor 1 at  | 5.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3230 | Aftertreatment 1 Outlet NOx 1 Reading St | 5.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3231 | Aftertreatment 1 Outlet Wide-Range Perce | 5.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3232 | Aftertreatment 1 Outlet Gas Sensor 1 Hea | 6.1 | 5 | 1.0 | 0.0 | 31.0 | - |
| 3233 | Aftertreatment 1 Outlet Gas Sensor 1 Hea | 6.6 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3234 | Aftertreatment 1 Outlet NOx Sensor 1 Pre | 7.1 | 5 | 1.0 | 0.0 | 31.0 | - |
| 5713 | Aftertreatment 1 Outlet NOx Sensor 1 Sel | 7.6 | 3 | 1.0 | 0.0 | 7.0 | - |
| 3235 | Aftertreatment 1 Outlet Oxygen Sensor 1  | 8.1 | 5 | 1.0 | 0.0 | 31.0 | - |

### 256 · TC1 — Transmission Control 1
송신 SA 5(Shift Console - Primary) · 우선순위 3 · 8byte · 고정 50ms
관측: 2개 데이터셋 / 241,562건 / 실측주기 50.18ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 681 | Transmission Gear Shift Inhibit Request | 1.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 682 | Transmission Torque Converter Lockup Req | 1.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 683 | Disengage Driveline Request | 1.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 4242 | Transmission Reverse Gear Shift Inhibit  | 1.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 684 | Requested Percent Clutch Slip | 2.1 | 8 | 0.4 | 0.0 | 100.0 | % |
| 525 | Transmission Requested Gear | 3.1 | 8 | 1.0 | -125.0 | 125.0 | gear value |
| 685 | Disengage Differential Lock Request - Fr | 4.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 686 | Disengage Differential Lock Request - Fr | 4.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 687 | Disengage Differential Lock Request - Re | 4.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 688 | Disengage Differential Lock Request - Re | 4.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 689 | Disengage Differential Lock Request - Ce | 5.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 690 | Disengage Differential Lock Request - Ce | 5.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 691 | Disengage Differential Lock Request - Ce | 5.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5762 | Transmission Load Reduction Inhibit Requ | 5.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 1852 | Transmission Mode 1 | 6.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 1853 | Transmission Mode 2 | 6.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 1854 | Transmission Mode 3 | 6.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 1855 | Transmission Mode 4 | 6.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 7695 | Transmission Auto-Neutral (Manual Return | 7.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 4255 | Transmission Requested Launch Gear | 7.3 | 4 | 1.0 | 0.0 | 15.0 | - |
| 2985 | Transmission Shift Selector Display Mode | 7.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 4246 | Transmission Mode 5 | 8.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 4247 | Transmission Mode 6 | 8.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 4248 | Transmission Mode 7 | 8.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 4249 | Transmission Mode 8 | 8.7 | 2 | 1.0 | 0.0 | 3.0 | - |

### 61454 · AT1IG1 — Aftertreatment 1 Intake Gas 1
송신 SA 61(Exhaust Emission Controller) · 우선순위 6 · 8byte · 고정 50ms
관측: 1개 데이터셋 / 241,447건 / 실측주기 49.97ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 3216 | Engine Exhaust 1 NOx 1 | 1.1 | 16 | 0.05 | -200.0 | 3012.75 | ppm |
| 3217 | Engine Exhaust 1 Percent Oxygen 1 | 3.1 | 16 | 0.000514 | -12.0 | 21.02707 | % |
| 3218 | Engine Exhaust 1 Gas Sensor 1 Power In R | 5.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3219 | Engine Exhaust 1 Gas Sensor 1 at Tempera | 5.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3220 | Engine Exhaust 1 NOx 1 Reading Stable | 5.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3221 | Engine Exhaust 1 Wide-Range Percent Oxyg | 5.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3222 | Engine Exhaust 1 Gas Sensor 1 Heater Pre | 6.1 | 5 | 1.0 | 0.0 | 31.0 | - |
| 3223 | Engine Exhaust 1 Gas Sensor 1 Heater Con | 6.6 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3224 | Engine Exhaust 1 NOx Sensor 1 Preliminar | 7.1 | 5 | 1.0 | 0.0 | 31.0 | - |
| 5714 | Engine Exhaust 1 NOx Sensor 1 Self-diagn | 7.6 | 3 | 1.0 | 0.0 | 7.0 | - |
| 3225 | Engine Exhaust 1 Oxygen  Sensor 1 Prelim | 8.1 | 5 | 1.0 | 0.0 | 31.0 | - |

### 61491 · A1SCRAI2 — Aftertreatment 1 SCR Ammonia Information 2
송신 SA 61(Exhaust Emission Controller) · 우선순위 4 · 8byte · 고정 50ms
관측: 1개 데이터셋 / 241,447건 / 실측주기 50.0ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 5848 | Aftertreatment 1 SCR Intermediate NH3 | 1.1 | 16 | 0.1 | -200.0 | 6225.5 | ppm |
| 5849 | Aftertreatment 1 SCR Intermediate NH3 Se | 3.1 | 5 | 1.0 | 0.0 | 31.0 | - |
| 5850 | Aftertreatment 1 SCR Intermediate NH3 Re | 4.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5851 | Aftertreatment 1 SCR Intermediate NH3 Se | 4.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5852 | Aftertreatment 1 SCR Intermediate NH3 Se | 4.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5853 | Aftertreatment 1 SCR Intermediate NH3 Se | 5.1 | 5 | 1.0 | 0.0 | 31.0 | - |
| 5854 | Aftertreatment 1 SCR Intermediate NH3 Se | 6.1 | 2 | 1.0 | 0.0 | 3.0 | - |

### 65248 · VD — Vehicle Distance
송신 SA 49(Cab Controller - Primary) · 우선순위 6 · 8byte · 고정 100ms
관측: 4개 데이터셋 / 169,364건 / 실측주기 99.99ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 244 | Trip Distance | 1.1 | 32 | 0.125 | 0.0 | 526385151.875 | km |
| 245 | Total Vehicle Distance | 5.1 | 32 | 0.125 | 0.0 | 526385151.875 | km |

### 61445 · ETC2 — Electronic Transmission Controller 2
송신 SA 3(Transmission #1) · 우선순위 6 · 8byte · 고정 100ms
관측: 2개 데이터셋 / 157,416건 / 실측주기 99.97ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 524 | Transmission Selected Gear | 1.1 | 8 | 1.0 | -125.0 | 125.0 | gear value |
| 526 | Transmission Actual Gear Ratio | 2.1 | 16 | 0.001 | 0.0 | 64.255 | - |
| 523 | Transmission Current Gear | 4.1 | 8 | 1.0 | -125.0 | 125.0 | gear value |
| 162 | Transmission Requested Range | 5.1 | 16 | 1.0 | 0.0 | 255.0 | - |
| 163 | Transmission Current Range | 7.1 | 16 | 1.0 | 0.0 | 255.0 | - |

### 61440 · ERC1 — Electronic Retarder Controller 1
송신 SA 41(Retarder, Exhaust, Engine #1) · 우선순위 6 · 8byte · 고정 100ms
관측: 3개 데이터셋 / 140,507건 / 실측주기 100.0ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 900 | Retarder Torque Mode | 1.1 | 4 | 1.0 | 0.0 | 15.0 | - |
| 571 | Retarder Enable - Brake Assist Switch | 1.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 572 | Retarder Enable - Shift Assist Switch | 1.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 520 | Actual Retarder - Percent Torque | 2.1 | 8 | 1.0 | -125.0 | 125.0 | % |
| 1085 | Intended Retarder Percent Torque | 3.1 | 8 | 1.0 | -125.0 | 125.0 | % |
| 1082 | Engine Coolant Load Increase | 4.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 1667 | Retarder Requesting Brake Light | 4.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 4233 | Retarder Road Speed Limit Switch | 4.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 4234 | Retarder Road Speed Exceeded Status | 4.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 1480 | Source Address of Controlling Device for | 5.1 | 8 | 1.0 | 0.0 | 255.0 | source address |
| 1715 | Drivers Demand Retarder -  Percent Torqu | 6.1 | 8 | 1.0 | -125.0 | 125.0 | % |
| 1716 | Retarder Selection, non-engine | 7.1 | 8 | 0.4 | 0.0 | 100.0 | % |
| 1717 | Actual Maximum Available Retarder - Perc | 8.1 | 8 | 1.0 | -125.0 | 125.0 | % |

### 65215 · EBC2 — Wheel Speed Information
송신 SA 11(Brakes - System Controller) · 우선순위 6 · 8byte · 고정 100ms
관측: 3개 데이터셋 / 136,428건 / 실측주기 100.21ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 904 | Front Axle Speed | 1.1 | 16 | 0.00390625 | 0.0 | 250.99609375 | km/h |
| 905 | Relative Speed; Front Axle, Left Wheel | 3.1 | 8 | 0.0625 | -7.8125 | 7.8125 | km/h |
| 906 | Relative Speed; Front Axle, Right Wheel | 4.1 | 8 | 0.0625 | -7.8125 | 7.8125 | km/h |
| 907 | Relative Speed; Rear Axle #1, Left Wheel | 5.1 | 8 | 0.0625 | -7.8125 | 7.8125 | km/h |
| 908 | Relative Speed; Rear Axle #1, Right Whee | 6.1 | 8 | 0.0625 | -7.8125 | 7.8125 | km/h |
| 909 | Relative Speed; Rear Axle #2, Left Wheel | 7.1 | 8 | 0.0625 | -7.8125 | 7.8125 | km/h |
| 910 | Relative Speed; Rear Axle #2, Right Whee | 8.1 | 8 | 0.0625 | -7.8125 | 7.8125 | km/h |

### 64916 · EEC7 — Electronic Engine Controller 7
송신 SA 0(Engine #1) · 우선순위 6 · 8byte · 고정 100ms
관측: 2개 데이터셋 / 128,594건 / 실측주기 100.0ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 27 | Engine Exhaust Gas Recirculation 1 Valve | 1.1 | 16 | 0.0025 | 0.0 | 160.6375 | % |
| 3822 | Engine Exhaust Gas Recirculation 1 Valve | 3.1 | 16 | 0.0025 | 0.0 | 160.6375 | % |
| 5444 | Engine Crankcase Breather Oil Separator  | 5.1 | 16 | 1.0 | 0.0 | 64255.0 | rpm |
| 5312 | Engine Intake Manifold Commanded Pressur | 7.1 | 16 | 0.125 | 0.0 | 8031.875 | kPa |

### 64931 · EEC6 — Electronic Engine Controller 6
송신 SA 0(Engine #1) · 우선순위 4 · 8byte · 고정 100ms
관측: 2개 데이터셋 / 128,594건 / 실측주기 100.0ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 3470 | Engine Turbocharger Compressor Bypass Ac | 1.1 | 16 | 0.0025 | 0.0 | 160.6375 | % |
| 641 | Engine Variable Geometry Turbocharger Ac | 3.1 | 8 | 0.4 | 0.0 | 100.0 | % |
| 3675 | Engine Turbocharger Compressor Bypass Ac | 4.1 | 8 | 0.4 | 0.0 | 100.0 | % |
| 5369 | Engine Turbocharger Compressor Bypass Ac | 5.1 | 16 | 0.0025 | 0.0 | 160.6375 | % |
| 5366 | Engine Turbocharger Compressor Bypass Ac | 7.1 | 8 | 0.4 | 0.0 | 100.0 | % |
| 5367 | Engine Turbocharger Compressor Bypass Ac | 8.1 | 5 | 1.0 | 0.0 | 31.0 | - |
| 5368 | Engine Turbocharger Compressor Bypass Ac | 8.6 | 3 | 1.0 | 0.0 | 7.0 | - |

### 65170 · EI1 — Engine Information 1
송신 SA 0(Engine #1) · 우선순위 7 · 8byte · 고정 100ms
관측: 2개 데이터셋 / 128,594건 / 실측주기 99.99ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 1208 | Engine Oil Filter Intake Pressure | 1.1 | 8 | 4.0 | 0.0 | 1000.0 | kPa |
| 1209 | Engine Exhaust Bank 1 Pressure 1 | 2.1 | 16 | 0.0078125 | -250.0 | 251.9921875 | kPa |
| 1210 | Engine Fuel Rack Position | 4.1 | 8 | 0.4 | 0.0 | 100.0 | % |
| 1241 | Engine Fuel System 1 Gas Mass Flow Rate | 5.1 | 16 | 0.05 | 0.0 | 3212.75 | kg/h |
| 1242 | Instantaneous Estimated Brake Power | 7.1 | 16 | 0.5 | 0.0 | 32127.5 | kW |

### 61452 · ETC8 — Electronic Transmission Controller #8
송신 SA 3(Transmission #1) · 우선순위 3 · 8byte · 조건부 20/100ms
관측: 1개 데이터셋 / 126,920건 / 실측주기 99.99ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 3030 | Transmission Torque Converter Ratio | 1.1 | 16 | 0.001 | 0.0 | 64.255 | - |
| 5052 | Transmission Clutch/Converter Input Spee | 3.1 | 16 | 0.125 | 0.0 | 8031.875 | rpm |
| 10152 | Transmission Shift Inhibit Reason | 5.1 | 8 | 1.0 | 0.0 | 255.0 | - |
| 10151 | Transmission Torque Converter Lockup Inh | 6.1 | 8 | 1.0 | 0.0 | 255.0 | - |
| 10150 | Transmission Torque Converter Lockup Inh | 7.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 23297 | Transmission Explicit Manual Mode Indica | 7.3 | 2 | 1.0 | 0.0 | 3.0 | - |

### 65098 · ETC7 — Electronic Transmission Controller 7
송신 SA 3(Transmission #1) · 우선순위 6 · 8byte · 고정 100ms
관측: 1개 데이터셋 / 120,742건 / 실측주기 100.0ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 4176 | Transmission Current Range Display Blank | 1.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 4178 | Transmission Service Indicator | 1.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 1850 | Transmission Requested Range Display Bla | 1.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 1849 | Transmission Requested Range Display Fla | 1.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3086 | Transmission Ready for Brake Release | 2.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 2945 | Active Shift Console Indicator | 2.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 2900 | Transmission Engine Crank Enable | 2.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 1851 | Transmission Shift Inhibit Indicator | 2.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 2539 | Transmission Mode 4 Indicator | 3.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 2538 | Transmission Mode 3 Indicator | 3.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 2537 | Transmission Mode 2 Indicator | 3.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 2536 | Transmission Mode 1 Indicator | 3.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3289 | Transmission Requested Gear Feedback | 4.1 | 8 | 1.0 | -125.0 | 125.0 | gear value |
| 4250 | Transmission Mode 5 Indicator | 5.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 4251 | Transmission Mode 6 Indicator | 5.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 4252 | Transmission Mode 7 Indicator | 5.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 4253 | Transmission Mode 8 Indicator | 5.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 4261 | Transmission Reverse Gear Shift Inhibit  | 6.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5344 | Transmission Warning Indicator | 6.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 6567 | Transmission Mode 9 Indicator | 6.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 6568 | Transmission Mode 10 Indicator | 6.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 6566 | Transmission Air Supply Pressure Indicat | 7.1 | 3 | 1.0 | 0.0 | 7.0 | - |
| 7696 | Transmission Auto-Neutral (Manual Return | 7.4 | 3 | 1.0 | 0.0 | 7.0 | - |
| 8291 | Transmission Manual Mode Indicator | 7.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 11747 | Transmission Load Reduction Indicator | 8.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 11748 | Transmission Pre-Defined Range Limit Ind | 8.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 11749 | Transmission Coast Mode Indicator | 8.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 23053 | Transmission Output Shaft Brake Indicato | 8.7 | 2 | 1.0 | 0.0 | 3.0 | - |

### 64754 · EFTVI1 — Engine Fuel/Throttle Valve Information 1
송신 SA 0(Engine #1) · 우선순위 6 · 8byte · 고정 100ms
관측: 1개 데이터셋 / 120,724건 / 실측주기 100.01ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 5374 | Engine Desired Throttle Valve 1 Position | 1.1 | 8 | 0.4 | 0.0 | 100.0 | % |
| 5375 | Engine Throttle Valve 1 Preliminary FMI | 2.1 | 5 | 1.0 | 0.0 | 31.0 | - |
| 5376 | Engine Throttle Valve 1 Temperature Stat | 2.6 | 3 | 1.0 | 0.0 | 7.0 | - |
| 5377 | Engine Desired Throttle Valve 2 Position | 3.1 | 8 | 0.4 | 0.0 | 100.0 | % |
| 5378 | Engine Throttle Valve 2 Preliminary FMI | 4.1 | 5 | 1.0 | 0.0 | 31.0 | - |
| 5379 | Engine Throttle Valve 2 Temperature stat | 4.6 | 3 | 1.0 | 0.0 | 7.0 | - |
| 5380 | Engine Fuel Valve 1 Preliminary FMI | 5.1 | 5 | 1.0 | 0.0 | 31.0 | - |
| 5381 | Engine Fuel Valve 1 Temperature Status | 5.6 | 3 | 1.0 | 0.0 | 7.0 | - |
| 5382 | Engine Fuel Valve 2 Preliminary FMI | 6.1 | 5 | 1.0 | 0.0 | 31.0 | - |
| 5383 | Engine Fuel Valve 2 Temperature Status | 6.6 | 3 | 1.0 | 0.0 | 7.0 | - |
| 5445 | Engine Throttle Valve 1 Operation Status | 7.1 | 4 | 1.0 | 0.0 | 15.0 | - |
| 5446 | Engine Throttle Valve 2 Operation Status | 7.5 | 4 | 1.0 | 0.0 | 15.0 | - |
| 5447 | Engine Fuel Valve 1 Operation Status | 8.1 | 4 | 1.0 | 0.0 | 15.0 | - |
| 5448 | Engine Fuel Valve 2 Operation Status | 8.5 | 4 | 1.0 | 0.0 | 15.0 | - |

### 64732 · CCVS3 — Cruise Control / Vehicle Speed 3
송신 SA 49(Cab Controller - Primary) · 우선순위 6 · 8byte · 최대 1000ms 주기, 변화 시 즉시(단 100ms 이내 금지)
관측: 1개 데이터셋 / 120,723건 / 실측주기 100.0ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 5606 | Adaptive Cruise Control Readiness Status | 1.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5607 | Cruise Control System Command State | 1.3 | 3 | 1.0 | 0.0 | 7.0 | - |
| 7318 | Predictive Cruise Control Set Speed Offs | 1.6 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5608 | Source Address of Controlling Device for | 2.1 | 8 | 1.0 | 0.0 | 255.0 | source address |
| 5609 | Source Address of Controlling Device for | 3.1 | 8 | 1.0 | 0.0 | 255.0 | source address |
| 6208 | AEBS readiness state | 4.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 7836 | Cruise Control Driver Cancellation Statu | 4.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 24693 | Powertrain ASR/ABS Response Readiness St | 4.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 24694 | Powertrain ROP/YC Response Readiness Sta | 4.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 6809 | Cruise Control Set Speed (High Resolutio | 5.1 | 16 | 0.00390625 | 0.0 | 250.99609375 | km/h |
| 7319 | Cruise Control Speed | 7.1 | 16 | 0.00390625 | 0.0 | 250.99609375 | km/h |

### 64765 · EEC9 — Electronic Engine Controller 9
송신 SA 0(Engine #1) · 우선순위 4 · 8byte · 고정 100ms
관측: 1개 데이터셋 / 120,722건 / 실측주기 100.01ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 5262 | Engine Exhaust Gas Recirculation 2 Valve | 1.1 | 16 | 0.0025 | 0.0 | 160.6375 | % |
| 5263 | Engine Exhaust Gas Recirculation 2 Valve | 3.1 | 16 | 0.0025 | 0.0 | 160.6375 | % |
| 5313 | Commanded Engine Fuel Rail Pressure | 5.1 | 16 | 0.00390625 | 0.0 | 250.99609375 | MPa |
| 5314 | Commanded Engine Fuel Injection Control  | 7.1 | 16 | 0.00390625 | 0.0 | 250.99609375 | MPa |

### 65226 · DM1 — Active Diagnostic Trouble Codes
송신 SA 0(Engine #1) · 우선순위 6 · 8byte · 표준에 주기 규정 없음(이벤트 구동)
관측: 4개 데이터셋 / 50,870건 / 실측주기 999.88ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 623 | Red Stop Lamp | nan | - | - | - | - | - |
| 624 | Amber Warning Lamp | nan | - | - | - | - | - |
| 987 | Protect Lamp | nan | - | - | - | - | - |
| 1213 | Malfunction Indicator Lamp | nan | - | - | - | - | - |
| 1214 | Suspect Parameter Number | nan | - | - | - | - | - |
| 1215 | Failure Mode Identifier | nan | - | - | - | - | - |
| 1216 | Occurrence Count | nan | - | - | - | - | - |
| 1706 | SPN Conversion Method | nan | - | - | - | - | - |
| 3038 | Flash Malfunction Indicator Lamp | nan | - | - | - | - | - |
| 3039 | Flash Red Stop Lamp (RSL) | nan | - | - | - | - | - |
| 3040 | Flash Amber Warning Lamp (AWL) | nan | - | - | - | - | - |
| 3041 | Flash Protect Lamp | nan | - | - | - | - | - |

### 64914 · EOI — Engine Operating Information
송신 SA 0(Engine #1) · 우선순위 3 · 8byte · 고정 250ms
관측: 1개 데이터셋 / 48,289건 / 실측주기 250.0ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 3543 | Engine Operating State | 1.1 | 4 | 1.0 | 0.0 | 15.0 | - |
| 4082 | Fuel Pump Primer Control | 1.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 6385 | Engine Starter Motor Relay Control | 1.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3544 | Time Remaining in Engine Operating State | 2.1 | 16 | 1.0 | 0.0 | 64255.0 | s |
| 3608 | Engine Fuel Shutoff Vent Control | 4.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 632 | Engine Fuel Shutoff 1 Control | 4.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 2807 | Engine Fuel Shutoff 2 Control | 4.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3601 | Engine Fuel Shutoff Valve Leak Test Cont | 4.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3589 | Engine Oil Priming Pump Control | 5.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3602 | Engine Oil Pre-heater Control | 5.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3603 | Engine Electrical System Power Conservat | 5.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3604 | Engine Pre-Heater Control | 5.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3605 | Engine Coolant Pump Control | 6.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3606 | Engine Controlled Shutdown Request | 6.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3607 | Engine Emergency (Immediate) Shutdown In | 6.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 6884 | Engine Cold Ambient Elevated Idle Status | 6.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 6807 | Engine Desired Torque Request | 7.1 | 8 | 1.0 | -125.0 | 125.0 | % |
| 3644 | Engine Derate Request | 8.1 | 8 | 0.4 | 0.0 | 100.0 | % |

### 65270 · IC1 — Intake/Exhaust Conditions 1
송신 SA 0(Engine #1) · 우선순위 6 · 8byte · 고정 500ms
관측: 4개 데이터셋 / 34,655건 / 실측주기 499.99ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 81 | Aftertreatment 1 Diesel Particulate Filt | 1.1 | 8 | 0.5 | 0.0 | 125.0 | kPa |
| 102 | Engine Intake Manifold #1 Pressure | 2.1 | 8 | 2.0 | 0.0 | 500.0 | kPa |
| 105 | Engine Intake Manifold 1 Temperature | 3.1 | 8 | 1.0 | -40.0 | 210.0 | °C |
| 106 | Engine Intake Air Pressure | 4.1 | 8 | 2.0 | 0.0 | 500.0 | kPa |
| 107 | Engine Air Filter 1 Differential Pressur | 5.1 | 8 | 0.05 | 0.0 | 12.5 | kPa |
| 173 | Engine Exhaust Temperature | 6.1 | 16 | 0.03125 | -273.0 | 1734.96875 | °C |
| 112 | Engine Coolant Filter Differential Press | 8.1 | 8 | 0.5 | 0.0 | 125.0 | kPa |

### 0 · TSC1 — Torque/Speed Control 1
송신 SA 11(Brakes - System Controller) · 우선순위 3 · 8byte · 조건부 10/50ms
관측: 3개 데이터셋 / 34,272건 / 실측주기 10.0ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 695 | Engine Override Control Mode | 1.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 696 | Engine Requested Speed Control Condition | 1.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 897 | Override Control Mode Priority | 1.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 25335 | TSC1 Enhanced Integrity Data Support | 1.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 898 | Engine Requested Speed/Speed Limit | 2.1 | 16 | 0.125 | 0.0 | 8031.875 | rpm |
| 518 | Engine Requested Torque/Torque Limit | 4.1 | 8 | 1.0 | -125.0 | 125.0 | % |
| 3349 | TSC1 Transmission Rate | 5.1 | 3 | 1.0 | 0.0 | 7.0 | - |
| 3350 | TSC1 Control Purpose | 5.4 | 5 | 1.0 | 0.0 | 31.0 | - |
| 4191 | Engine Requested Torque (Fractional) | 6.1 | 4 | 0.125 | 0.0 | 1.625 | % |
| 25336 | TSC1 Message Counter | 6.5 | 4 | 1.0 | 0.0 | 15.0 | count |
| 25337 | TSC1 Message CRC | 7.1 | 8 | 1.0 | 0.0 | 255.0 | count |
| 4206 | Message Counter | 8.1 | 4 | 1.0 | 0.0 | 15.0 | count |
| 4207 | Message Checksum | 8.5 | 4 | 1.0 | 0.0 | 15.0 | count |

### 65263 · EFL/P1 — Engine Fluid Level/Pressure 1
송신 SA 0(Engine #1) · 우선순위 6 · 8byte · 고정 500ms
관측: 4개 데이터셋 / 33,872건 / 실측주기 499.98ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 94 | Engine Fuel Delivery Pressure | 1.1 | 8 | 4.0 | 0.0 | 1000.0 | kPa |
| 22 | Engine Extended Crankcase Blow-by Pressu | 2.1 | 8 | 0.05 | 0.0 | 12.5 | kPa |
| 98 | Engine Oil Level | 3.1 | 8 | 0.4 | 0.0 | 100.0 | % |
| 100 | Engine Oil Pressure 1 | 4.1 | 8 | 4.0 | 0.0 | 1000.0 | kPa |
| 101 | Engine Crankcase Pressure 1 | 5.1 | 16 | 0.0078125 | -250.0 | 251.9921875 | kPa |
| 109 | Engine Coolant Pressure 1 | 7.1 | 8 | 2.0 | 0.0 | 500.0 | kPa |
| 111 | Engine Coolant Level 1 | 8.1 | 8 | 0.4 | 0.0 | 100.0 | % |

### 65271 · VEP1 — Vehicle Electrical Power 1
송신 SA 0(Engine #1) · 우선순위 6 · 8byte · 고정 1000ms
관측: 4개 데이터셋 / 32,641건 / 실측주기 999.96ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 114 | SLI Battery 1 Net Current | 1.1 | 8 | 1.0 | -125.0 | 125.0 | A |
| 115 | Alternator Current | 2.1 | 8 | 1.0 | 0.0 | 250.0 | A |
| 167 | Charging System Potential (Voltage) | 3.1 | 16 | 0.05 | 0.0 | 3212.75 | V |
| 168 | Battery Potential / Power Input 1 | 5.1 | 16 | 0.05 | 0.0 | 3212.75 | V |
| 158 | Key Switch Battery Potential | 7.1 | 16 | 0.05 | 0.0 | 3212.75 | V |

### 64946 · AT1IMG — Aftertreatment 1 Intermediate Gas
송신 SA 61(Exhaust Emission Controller) · 우선순위 6 · 8byte · 고정 500ms
관측: 2개 데이터셋 / 32,017건 / 실측주기 300.01ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 3249 | Aftertreatment 1 Exhaust Temperature 2 | 1.1 | 16 | 0.03125 | -273.0 | 1734.96875 | °C |
| 3250 | Aftertreatment 1 Diesel Particulate Filt | 3.1 | 16 | 0.03125 | -273.0 | 1734.96875 | °C |
| 3251 | Aftertreatment 1 Diesel Particulate Filt | 5.1 | 16 | 0.1 | 0.0 | 6425.5 | kPa |
| 3252 | Aftertreatment 1 Exhaust Temperature 2 P | 7.1 | 5 | 1.0 | 0.0 | 31.0 | - |
| 3253 | Aftertreatment 1 Diesel Particulate Filt | 7.6 | 5 | 1.0 | 0.0 | 31.0 | - |
| 3254 | Aftertreatment 1 Diesel Particulate Filt | 8.3 | 5 | 1.0 | 0.0 | 31.0 | - |

### 64948 · AT1IG2 — Aftertreatment 1 Intake Gas 2
송신 SA 61(Exhaust Emission Controller) · 우선순위 6 · 8byte · 고정 500ms
관측: 2개 데이터셋 / 32,017건 / 실측주기 300.01ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 3241 | Aftertreatment 1 Exhaust Temperature 1 | 1.1 | 16 | 0.03125 | -273.0 | 1734.96875 | °C |
| 3242 | Aftertreatment 1 Diesel Particulate Filt | 3.1 | 16 | 0.03125 | -273.0 | 1734.96875 | °C |
| 3243 | Aftertreatment 1 Exhaust Temperature 1 P | 5.1 | 5 | 1.0 | 0.0 | 31.0 | - |
| 3244 | Aftertreatment 1 Diesel Particulate Filt | 6.1 | 5 | 1.0 | 0.0 | 31.0 | - |
| 24659 | Engine Exhaust 1 Dew Point Detected | 7.1 | 2 | 1.0 | 0.0 | 3.0 | - |

### 64908 · AT1GP — Aftertreatment 1 Gas Parameters
송신 SA 61(Exhaust Emission Controller) · 우선순위 6 · 8byte · 고정 500ms
관측: 2개 데이터셋 / 32,016건 / 실측주기 300.01ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 3609 | Aftertreatment 1 Diesel Particulate Filt | 1.1 | 16 | 0.1 | 0.0 | 6425.5 | kPa |
| 3610 | Aftertreatment 1 Diesel Particulate Filt | 3.1 | 16 | 0.1 | 0.0 | 6425.5 | kPa |

### 65243 · EFL/P2 — Engine Fluid Level/Pressure 2
송신 SA 0(Engine #1) · 우선순위 6 · 8byte · 고정 500ms
관측: 2개 데이터셋 / 32,015건 / 실측주기 300.01ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 164 | Engine Fuel Injection Control Pressure | 1.1 | 16 | 0.00390625 | 0.0 | 250.99609375 | MPa |
| 157 | Engine Fuel 1 Injector Metering Rail 1 P | 3.1 | 16 | 0.00390625 | 0.0 | 250.99609375 | MPa |
| 156 | Engine Fuel 1 Injector Timing Rail 1 Pre | 5.1 | 16 | 0.00390625 | 0.0 | 250.99609375 | MPa |
| 1349 | Engine Fuel 1 Injector Metering Rail 2 P | 7.1 | 16 | 0.00390625 | 0.0 | 250.99609375 | MPa |

### 65272 · TRF1 — Transmission Fluids 1
송신 SA 3(Transmission #1) · 우선순위 6 · 8byte · 고정 1000ms
관측: 4개 데이터셋 / 29,098건 / 실측주기 999.95ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 123 | Transmission Clutch 1 Pressure | 1.1 | 8 | 16.0 | 0.0 | 4000.0 | kPa |
| 124 | Transmission Oil Level 1 | 2.1 | 8 | 0.4 | 0.0 | 100.0 | % |
| 126 | Transmission Filter Differential Pressur | 3.1 | 8 | 2.0 | 0.0 | 500.0 | kPa |
| 127 | Transmission 1 Oil Pressure | 4.1 | 8 | 16.0 | 0.0 | 4000.0 | kPa |
| 177 | Transmission 1 Oil Temperature 1 | 5.1 | 16 | 0.03125 | -273.0 | 1734.96875 | °C |
| 3027 | Transmission Oil Level 1 High / Low | 7.1 | 8 | 0.5 | -62.5 | 62.5 | l |
| 3028 | Transmission Oil Level 1 Countdown Timer | 8.1 | 4 | 1.0 | 0.0 | 15.0 | - |
| 3026 | Transmission Oil Level 1 Measurement Sta | 8.5 | 4 | 1.0 | 0.0 | 15.0 | - |

### 65276 · DD1 — Dash Display 1
송신 SA 49(Cab Controller - Primary) · 우선순위 6 · 8byte · 고정 1000ms
관측: 4개 데이터셋 / 29,096건 / 실측주기 999.97ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 80 | Washer Fluid Level | 1.1 | 8 | 0.4 | 0.0 | 100.0 | % |
| 96 | Fuel Level 1 | 2.1 | 8 | 0.4 | 0.0 | 100.0 | % |
| 95 | Engine Fuel Filter Differential Pressure | 3.1 | 8 | 2.0 | 0.0 | 500.0 | kPa |
| 99 | Engine Oil Filter Differential Pressure | 4.1 | 8 | 0.5 | 0.0 | 125.0 | kPa |
| 169 | Cargo Ambient Temperature | 5.1 | 16 | 0.03125 | -273.0 | 1734.96875 | °C |
| 38 | Fuel Level 2 | 7.1 | 8 | 0.4 | 0.0 | 100.0 | % |
| 7471 | Engine Oil Filter Differential Pressure  | 8.1 | 8 | 5.0 | 0.0 | 1250.0 | kPa |

### 57344 · CM1 — Cab Message 1
송신 SA 49(Cab Controller - Primary) · 우선순위 6 · 8byte · 조건부 100/1000ms
관측: 3개 데이터셋 / 27,780건 / 실측주기 999.96ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 986 | Engine Fan 1 Requested Percent Speed | 1.1 | 8 | 0.4 | 0.0 | 100.0 | % |
| 1691 | Cab Interior Temperature Command | 2.1 | 16 | 0.03125 | -273.0 | 1734.96875 | °C |
| 1684 | Auxiliary Heater Coolant Pump Request | 4.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 1682 | Battery Main Switch Hold Request | 4.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 1714 | Operator Seat Direction Switch | 4.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 1856 | Seat Belt Switch | 4.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5630 | Park Brake Command | 5.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 1655 | Vehicle Limiting Speed Governor Decremen | 5.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 1654 | Vehicle Limiting Speed Governor Incremen | 5.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 1653 | Vehicle Limiting Speed Governor Enable S | 5.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3695 | Aftertreatment Regeneration Inhibit Swit | 6.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3696 | Aftertreatment Regeneration Force Switch | 6.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 1666 | Automatic Gear Shifting Enable Switch | 6.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 1656 | Engine Automatic Start Enable Switch | 6.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 1683 | Auxiliary Heater Mode Request | 7.1 | 4 | 1.0 | 0.0 | 15.0 | - |
| 1685 | Request Engine Zone Heating | 7.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 1686 | Request Cab Zone Heating | 7.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 2596 | Selected Maximum Vehicle Speed Limit | 8.1 | 8 | 1.0 | 0.0 | 250.0 | count |

### 65217 · VDHR — High Resolution Vehicle Distance
송신 SA 49(Cab Controller - Primary) · 우선순위 6 · 8byte · 고정 1000ms
관측: 3개 데이터셋 / 26,627건 / 실측주기 999.97ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 917 | Total Vehicle Distance (High Resolution) | 1.1 | 32 | 5.0 | 0.0 | 21055406075.0 | m |
| 918 | Trip Distance (High Resolution) | 5.1 | 32 | 5.0 | 0.0 | 21055406075.0 | m |

### 64830 · A1SCREGT1 — Aftertreatment 1 SCR Exhaust Gas Temperature 1
송신 SA 61(Exhaust Emission Controller) · 우선순위 5 · 8byte · 고정 500ms
관측: 2개 데이터셋 / 25,714건 / 실측주기 500.0ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 4360 | Aftertreatment 1 SCR Intake Temperature | 1.1 | 16 | 0.03125 | -273.0 | 1734.96875 | °C |
| 4361 | Aftertreatment 1 SCR Intake Temperature  | 3.1 | 5 | 1.0 | 0.0 | 31.0 | - |
| 4363 | Aftertreatment 1 SCR Outlet Temperature | 4.1 | 16 | 0.03125 | -273.0 | 1734.96875 | °C |
| 4362 | Aftertreatment 1 SCR Outlet Temperature  | 6.1 | 5 | 1.0 | 0.0 | 31.0 | - |

### 64947 · AT1OG2 — Aftertreatment 1 Outlet Gas 2
송신 SA 61(Exhaust Emission Controller) · 우선순위 6 · 8byte · 고정 500ms
관측: 2개 데이터셋 / 25,714건 / 실측주기 500.01ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 3245 | Aftertreatment 1 Exhaust Temperature 3 | 1.1 | 16 | 0.03125 | -273.0 | 1734.96875 | °C |
| 3246 | Aftertreatment 1 Diesel Particulate Filt | 3.1 | 16 | 0.03125 | -273.0 | 1734.96875 | °C |
| 3247 | Aftertreatment 1 Exhaust Temperature 3 P | 5.1 | 5 | 1.0 | 0.0 | 31.0 | - |
| 3248 | Aftertreatment 1 Diesel Particulate Filt | 6.1 | 5 | 1.0 | 0.0 | 31.0 | - |
| 24660 | Aftertreatment Exhaust 1 Dew Point Detec | 7.1 | 2 | 1.0 | 0.0 | 3.0 | - |

### 64664 · VSL — Vehicle Speed Limiter
송신 SA 0(Engine #1) · 우선순위 5 · 8byte · 고정 500ms
관측: 1개 데이터셋 / 24,145건 / 실측주기 500.04ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 6370 | Soft Top Speed Limit Active | 1.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 6371 | Soft Top Ratio Limit Exceeded | 1.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 6372 | Soft Top Speed Limit Remaining Distance | 2.1 | 16 | 1.0 | 0.0 | 64255.0 | km |
| 6373 | Soft Top Speed Limit Reset Distance | 4.1 | 16 | 1.0 | 0.0 | 64255.0 | km |
| 6914 | Soft Top Speed Limit Remaining Continuou | 6.1 | 16 | 1.0 | 0.0 | 64255.0 | km |

### 64966 · CSA — Cold Start Aids
송신 SA 0(Engine #1) · 우선순위 6 · 8byte · 요청 시에만 응답
관측: 1개 데이터셋 / 24,145건 / 실측주기 500.04ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 626 | Engine Start Enable Device 1 | 1.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 1804 | Engine Start Enable Device 2 | 1.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 2899 | Engine Start Enable Device 1 Configurati | 2.1 | 4 | 1.0 | 0.0 | 15.0 | - |
| 2898 | Engine Start Enable Device 2 Configurati | 2.5 | 4 | 1.0 | 0.0 | 15.0 | - |
| 5548 | Engine Cold Start Fuel Igniter Command | 3.1 | 8 | 0.4 | 0.0 | 100.0 | % |
| 5549 | Engine Cold Start Fuel Igniter Relay | 4.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5550 | Engine Cold Start Fuel Igniter Relay Fee | 4.3 | 2 | 1.0 | 0.0 | 3.0 | - |

### 64709 · A1SCREGT2 — Aftertreatment 1 SCR Exhaust Gas Temperature 2
송신 SA 61(Exhaust Emission Controller) · 우선순위 6 · 8byte · 고정 500ms
관측: 1개 데이터셋 / 24,144건 / 실측주기 500.04ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 5862 | Aftertreatment 1 SCR Intermediate Temper | 1.1 | 16 | 0.03125 | -273.0 | 1734.96875 | °C |
| 5863 | Aftertreatment 1 SCR Intermediate Temper | 3.1 | 5 | 1.0 | 0.0 | 31.0 | - |

### 64800 · A1DOC1 — Aftertreatment 1 Diesel Oxidation Catalyst 1
송신 SA 0(Engine #1) · 우선순위 6 · 8byte · 고정 500ms
관측: 1개 데이터셋 / 24,144건 / 실측주기 500.04ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 4765 | Aftertreatment 1 Diesel Oxidation Cataly | 1.1 | 16 | 0.03125 | -273.0 | 1734.96875 | °C |
| 4766 | Aftertreatment 1 Diesel Oxidation Cataly | 3.1 | 16 | 0.03125 | -273.0 | 1734.96875 | °C |
| 4767 | Aftertreatment 1 Diesel Oxidation Cataly | 5.1 | 16 | 0.1 | 0.0 | 6425.5 | kPa |
| 4768 | Aftertreatment 1 Diesel Oxidation Cataly | 7.1 | 5 | 1.0 | 0.0 | 31.0 | - |
| 4769 | Aftertreatment 1 Diesel Oxidation Cataly | 7.6 | 5 | 1.0 | 0.0 | 31.0 | - |
| 4770 | Aftertreatment 1 Diesel Oxidation Cataly | 8.3 | 5 | 1.0 | 0.0 | 31.0 | - |

### 64832 · A1SCRDSR2 — Aftertreatment 1 SCR Dosing System Requests 2
송신 SA 61(Exhaust Emission Controller) · 우선순위 6 · 8byte · 고정 500ms
관측: 1개 데이터셋 / 24,144건 / 실측주기 500.01ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 4352 | Aftertreatment 1 Diesel Exhaust Fluid Do | 1.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 4353 | Aftertreatment 1 Diesel Exhaust Fluid Do | 1.5 | 3 | 1.0 | 0.0 | 7.0 | - |
| 4354 | Aftertreatment 1 Diesel Exhaust Fluid Li | 2.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 4355 | Aftertreatment 1 Diesel Exhaust Fluid Li | 2.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 4356 | Aftertreatment 1 Diesel Exhaust Fluid Li | 2.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 4357 | Aftertreatment 1 Diesel Exhaust Fluid Li | 2.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5137 | Aftertreatment 1 Diesel Exhaust Fluid Ta | 3.1 | 8 | 0.4 | 0.0 | 100.0 | % |
| 5414 | Aftertreatment 1 Diesel Exhaust Fluid Qu | 4.1 | 8 | 0.4 | 0.0 | 100.0 | % |
| 5707 | Aftertreatment 1 Diesel Exhaust Fluid Pu | 5.1 | 8 | 0.4 | 0.0 | 100.0 | % |
| 5491 | Aftertreatment 1 Diesel Exhaust Fluid Li | 6.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 7069 | Aftertreatment 1 Diesel Exhaust Fluid Li | 6.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 7540 | Aftertreatment 1 Diesel Exhaust Fluid Li | 6.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 7561 | Aftertreatment 1 Diesel Exhaust Fluid Li | 6.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 7562 | Aftertreatment 1 Diesel Exhaust Fluid Li | 7.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 7563 | Aftertreatment 1 Diesel Exhaust Fluid Li | 7.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 7564 | Aftertreatment 1 Diesel Exhaust Fluid Li | 7.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 7565 | Aftertreatment 1 Diesel Exhaust Fluid Li | 7.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 7566 | Aftertreatment 1 Diesel Exhaust Fluid Li | 8.1 | 2 | 1.0 | 0.0 | 3.0 | - |

### 65134 · HRW — High Resolution Wheel Speed
송신 SA 11(Brakes - System Controller) · 우선순위 2 · 8byte · 고정 20ms
관측: 1개 데이터셋 / 20,436건 / 실측주기 20.13ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 1592 | Front Axle, Left Wheel Speed | 1.1 | 16 | 0.00390625 | 0.0 | 250.99609375 | km/h |
| 1593 | Front axle, right wheel speed | 3.1 | 16 | 0.00390625 | 0.0 | 250.99609375 | km/h |
| 1594 | Rear axle, left wheel speed | 5.1 | 16 | 0.00390625 | 0.0 | 250.99609375 | km/h |
| 1595 | Rear axle, right wheel speed | 7.1 | 16 | 0.00390625 | 0.0 | 250.99609375 | km/h |

### 65252 · SHUTDN — Shutdown
송신 SA 0(Engine #1) · 우선순위 6 · 8byte · 고정 1000ms
관측: 4개 데이터셋 / 16,937건 / 실측주기 999.96ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 593 | Engine Idle Shutdown has Shutdown Engine | 1.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 594 | Engine Idle Shutdown Driver Alert Mode | 1.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 592 | Engine Idle Shutdown Timer Override | 1.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 590 | Engine Idle Shutdown Timer State | 1.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 591 | Engine Idle Shutdown Timer Function | 2.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 985 | A/C High Pressure Fan Switch | 3.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 875 | Refrigerant Low Pressure Switch | 3.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 605 | Refrigerant High Pressure Switch | 3.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 1081 | Engine Wait to Start Lamp | 4.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 22133 | Machine Inactivity Shutdown has Shutdown | 4.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 1110 | Engine Protection System has Shutdown En | 5.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 1109 | Engine Protection System Approaching Shu | 5.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 1108 | Engine Protection System Timer Override | 5.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 1107 | Engine Protection System Timer State | 5.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 1111 | Engine Protection System Configuration | 6.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 2815 | Engine Alarm Acknowledge | 7.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 2814 | Engine Alarm Output Command Status | 7.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 2813 | Engine Air Shutoff Command Status | 7.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 2812 | Engine Overspeed Test | 7.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3667 | Engine Air Shutoff Status | 8.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5404 | PTO Shutdown has Shutdown Engine | 8.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5566 | Coolant Level Engine Protection Shutdown | 8.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 8159 | Engine Oil Pressure Switch | 8.7 | 2 | 1.0 | 0.0 | 3.0 | - |

### 65262 · ET1 — Engine Temperature 1
송신 SA 0(Engine #1) · 우선순위 6 · 8byte · 고정 1000ms
관측: 4개 데이터셋 / 16,937건 / 실측주기 999.96ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 110 | Engine Coolant Temperature | 1.1 | 8 | 1.0 | -40.0 | 210.0 | °C |
| 174 | Engine Fuel 1 Temperature 1 | 2.1 | 8 | 1.0 | -40.0 | 210.0 | °C |
| 175 | Engine Oil Temperature 1 | 3.1 | 16 | 0.03125 | -273.0 | 1734.96875 | °C |
| 176 | Engine Turbocharger 1 Oil Temperature | 5.1 | 16 | 0.03125 | -273.0 | 1734.96875 | °C |
| 52 | Engine Intercooler Temperature | 7.1 | 8 | 1.0 | -40.0 | 210.0 | °C |
| 1134 | Engine Charge Air Cooler Thermostat Open | 8.1 | 8 | 0.4 | 0.0 | 100.0 | % |

### 61466 · TFAC — Engine Throttle / Fuel Actuator Control Command
송신 SA 1(Engine #2) · 우선순위 4 · 8byte · 고정 50ms
관측: 1개 데이터셋 / 15,742건 / 실측주기 50.0ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 3464 | Engine Throttle Actuator 1 Control Comma | 1.1 | 16 | 0.0025 | 0.0 | 160.6375 | % |
| 3465 | Engine Throttle Actuator 2 Control Comma | 3.1 | 16 | 0.0025 | 0.0 | 160.6375 | % |
| 633 | Engine Fuel Actuator 1 Control Command | 5.1 | 16 | 0.0025 | 0.0 | 160.6375 | % |
| 1244 | Engine Fuel Actuator 2 Control Command | 7.1 | 16 | 0.0025 | 0.0 | 160.6375 | % |

### 65269 · AMB — Ambient Conditions
송신 SA 49(Cab Controller - Primary) · 우선순위 6 · 8byte · 고정 1000ms
관측: 3개 데이터셋 / 14,052건 / 실측주기 999.98ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 108 | Barometric Pressure | 1.1 | 8 | 0.5 | 0.0 | 125.0 | kPa |
| 170 | Cab Interior Temperature | 2.1 | 16 | 0.03125 | -273.0 | 1734.96875 | °C |
| 171 | Ambient Air Temperature | 4.1 | 16 | 0.03125 | -273.0 | 1734.96875 | °C |
| 172 | Engine Intake 1 Air Temperature | 6.1 | 8 | 1.0 | -40.0 | 210.0 | °C |
| 79 | Road Surface Temperature | 7.1 | 16 | 0.03125 | -273.0 | 1734.96875 | °C |

### 65245 · TC — Turbocharger
송신 SA 0(Engine #1) · 우선순위 6 · 8byte · 고정 1000ms
관측: 3개 데이터셋 / 13,272건 / 실측주기 999.97ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 104 | Engine Turbocharger Lube Oil Pressure 1 | 1.1 | 8 | 4.0 | 0.0 | 1000.0 | kPa |
| 103 | Engine Turbocharger 1 Speed | 2.1 | 16 | 4.0 | 0.0 | 257020.0 | rpm |
| 1665 | Engine Turbocharger Oil Level Switch | 4.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5980 | Engine Turbocharger Differential Speed | 5.1 | 16 | 4.0 | 0.0 | 257020.0 | rpm |

### 65110 · AT1T1I1 — Aftertreatment 1 Diesel Exhaust Fluid Tank 1 Information 1
송신 SA 61(Exhaust Emission Controller) · 우선순위 6 · 8byte · 고정 1000ms
관측: 3개 데이터셋 / 13,270건 / 실측주기 999.97ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 1761 | Aftertreatment 1 Diesel Exhaust Fluid Ta | 1.1 | 8 | 0.4 | 0.0 | 100.0 | % |
| 3031 | Aftertreatment 1 Diesel Exhaust Fluid Ta | 2.1 | 8 | 1.0 | -40.0 | 210.0 | °C |
| 3517 | Aftertreatment 1 Diesel Exhaust Fluid Ta | 3.1 | 16 | 0.1 | 0.0 | 6425.5 | mm |
| 3532 | Aftertreatment 1 Diesel Exhaust Fluid Ta | 5.1 | 5 | 1.0 | 0.0 | 31.0 | - |
| 5245 | Aftertreatment Diesel Exhaust Fluid Tank | 5.6 | 3 | 1.0 | 0.0 | 7.0 | - |
| 4365 | Aftertreatment 1 Diesel Exhaust Fluid Ta | 6.1 | 5 | 1.0 | 0.0 | 31.0 | - |
| 5246 | Aftertreatment SCR Operator Inducement S | 6.6 | 3 | 1.0 | 0.0 | 7.0 | - |
| 3363 | Aftertreatment 1 Diesel Exhaust Fluid Ta | 7.1 | 8 | 0.4 | 0.0 | 100.0 | % |
| 4366 | Aftertreatment 1 Diesel Exhaust Fluid Ta | 8.1 | 5 | 1.0 | 0.0 | 31.0 | - |

### 65213 · FD1 — Fan Drive #1
송신 SA 0(Engine #1) · 우선순위 6 · 8byte · 고정 1000ms
관측: 3개 데이터셋 / 13,270건 / 실측주기 999.97ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 975 | Engine Fan 1 Estimated Percent Speed | 1.1 | 8 | 0.4 | 0.0 | 100.0 | % |
| 977 | Fan Drive State | 2.1 | 4 | 1.0 | 0.0 | 15.0 | - |
| 22131 | Engine Fan Reverse Switch | 2.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 22132 | Engine Fan Bypass Switch | 2.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 1639 | Fan Speed | 3.1 | 16 | 0.125 | 0.0 | 8031.875 | rpm |
| 4211 | Hydraulic Fan Motor Pressure | 5.1 | 16 | 0.5 | 0.0 | 32127.5 | kPa |
| 4212 | Fan Drive Bypass Command Status | 7.1 | 8 | 0.4 | 0.0 | 100.0 | % |

### 64892 · DPFC1 — Diesel Particulate Filter Control 1
송신 SA 61(Exhaust Emission Controller) · 우선순위 6 · 8byte · 조건부 100/1000ms
관측: 3개 데이터셋 / 13,269건 / 실측주기 999.97ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 3697 | Diesel Particulate Filter Lamp Command | 1.1 | 3 | 1.0 | 0.0 | 7.0 | - |
| 8857 | Diesel Particulate Filter Active Regener | 1.4 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3699 | Aftertreatment Diesel Particulate Filter | 2.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3700 | Aftertreatment Diesel Particulate Filter | 2.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3701 | Aftertreatment Diesel Particulate Filter | 2.5 | 3 | 1.0 | 0.0 | 7.0 | - |
| 3702 | Diesel Particulate Filter Active Regener | 3.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3703 | Diesel Particulate Filter Active Regener | 3.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3704 | Diesel Particulate Filter Active Regener | 3.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3705 | Diesel Particulate Filter Active Regener | 3.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3706 | Diesel Particulate Filter Active Regener | 4.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3707 | Diesel Particulate Filter Active Regener | 4.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3708 | Diesel Particulate Filter Active Regener | 4.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3709 | Diesel Particulate Filter Active Regener | 4.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3710 | Diesel Particulate Filter Active Regener | 5.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3711 | Diesel Particulate Filter Active Regener | 5.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3712 | Diesel Particulate Filter Active Regener | 5.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3713 | Diesel Particulate Filter Active Regener | 5.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3714 | Diesel Particulate Filter Active Regener | 6.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3715 | Diesel Particulate Filter Active Regener | 6.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3716 | Diesel Particulate Filter Active Regener | 6.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3717 | Diesel Particulate Filter Active Regener | 6.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3718 | Diesel Particulate Filter Automatic Acti | 7.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3698 | Exhaust System High Temperature Lamp Com | 7.3 | 3 | 1.0 | 0.0 | 7.0 | - |
| 4175 | Diesel Particulate Filter Active Regener | 7.6 | 3 | 1.0 | 0.0 | 7.0 | - |
| 5504 | Hydrocarbon Doser Purging Enable | 8.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5629 | Diesel Particulate Filter Active Regener | 8.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3750 | Aftertreatment 1 Diesel Particulate Filt | 8.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 10153 | Diesel Particulate Filter Active Regener | 8.7 | 2 | 1.0 | 0.0 | 3.0 | - |

### 65177 · TCI3 — Turbocharger Information 3
송신 SA 0(Engine #1) · 우선순위 6 · 8byte · 고정 1000ms
관측: 2개 데이터셋 / 12,859건 / 실측주기 999.94ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 1176 | Engine Turbocharger 1 Compressor Intake  | 1.1 | 16 | 0.0078125 | -250.0 | 251.9921875 | kPa |
| 1177 | Engine Turbocharger 2 Compressor Intake  | 3.1 | 16 | 0.0078125 | -250.0 | 251.9921875 | kPa |
| 1178 | Engine Turbocharger 3 Compressor Intake  | 5.1 | 16 | 0.0078125 | -250.0 | 251.9921875 | kPa |
| 1179 | Engine Turbocharger 4 Compressor Intake  | 7.1 | 16 | 0.0078125 | -250.0 | 251.9921875 | kPa |

### 65178 · TCI2 — Turbocharger Information 2
송신 SA 0(Engine #1) · 우선순위 6 · 8byte · 고정 1000ms
관측: 2개 데이터셋 / 12,859건 / 실측주기 999.93ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 1172 | Engine Turbocharger 1 Compressor Intake  | 1.1 | 16 | 0.03125 | -273.0 | 1734.96875 | °C |
| 1173 | Engine Turbocharger 2 Compressor Intake  | 3.1 | 16 | 0.03125 | -273.0 | 1734.96875 | °C |
| 1174 | Engine Turbocharger 3 Compressor Intake  | 5.1 | 16 | 0.03125 | -273.0 | 1734.96875 | °C |
| 1175 | Engine Turbocharger 4 Compressor Intake  | 7.1 | 16 | 0.03125 | -273.0 | 1734.96875 | °C |

### 64775 · DLCC1 — Direct Lamp Control Command 1
송신 SA 0(Engine #1) · 우선순위 6 · 8byte · 조건부 100/1000ms
관측: 2개 데이터셋 / 12,858건 / 실측주기 999.99ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 5077 | Engine Protect Lamp Command | 1.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5078 | Engine Amber Warning Lamp Command | 1.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5079 | Engine Red Stop Lamp Command | 1.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5080 | OBD Malfunction Indicator Lamp Command | 1.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5081 | Engine Brake Active Lamp Command | 2.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3987 | Compression Brake Enable Switch Indicato | 2.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5082 | Engine Oil Pressure Low Lamp Command | 2.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5083 | Engine Coolant Temperature High Lamp Com | 2.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5084 | Engine Coolant Level Low Lamp Command | 3.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5085 | Engine Idle Management Active Lamp Comma | 3.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5086 | Engine Air Filter Restriction Lamp Comma | 3.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5469 | Engine Fuel Filter Restricted Lamp Comma | 3.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 6205 | Engine Control Module 1 Ready for Use La | 4.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 6206 | Engine Control Module 2 Ready for Use La | 4.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 6207 | Engine Control Module 3 Ready for Use La | 4.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 6709 | Engine Speed High Lamp Command | 4.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 6710 | Engine Speed Very High Lamp Command | 5.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 6899 | Vehicle Acceleration Rate Limit Lamp Com | 5.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 9372 | Engine Idle Management Pending Event Lam | 5.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 9683 | Engine Stop-Start Automatic Stop Active  | 5.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 9684 | Engine Stop-Start Automatic Start Failed | 6.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 9685 | Engine Stop-Start Enabled Lamp Command | 6.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 13105 | Engine Oil Temperature High Lamp Command | 6.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 13106 | Engine Fuel Temperature High Lamp Comman | 6.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 13107 | Engine Intercooler Temperature High Lamp | 7.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 13379 | Engine Air Shutoff Lamp Command | 7.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 21788 | Engine Service Lamp Command | 7.5 | 2 | 1.0 | 0.0 | 3.0 | - |

### 65188 · ET2 — Engine Temperature 2
송신 SA 0(Engine #1) · 우선순위 6 · 8byte · 고정 1000ms
관측: 2개 데이터셋 / 12,858건 / 실측주기 999.99ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 1135 | Engine Oil Temperature 2 | 1.1 | 16 | 0.03125 | -273.0 | 1734.96875 | °C |
| 1136 | Engine ECU Temperature | 3.1 | 16 | 0.03125 | -273.0 | 1734.96875 | °C |
| 411 | Engine Exhaust Gas Recirculation 1 Diffe | 5.1 | 16 | 0.0078125 | -250.0 | 251.9921875 | kPa |
| 412 | Engine Exhaust Gas Recirculation 1 Tempe | 7.1 | 16 | 0.03125 | -273.0 | 1734.96875 | °C |

### 65198 · AIR1 — Air Supply Pressure
송신 SA 49(Cab Controller - Primary) · 우선순위 6 · 8byte · 고정 1000ms
관측: 2개 데이터셋 / 12,484건 / 실측주기 999.95ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 46 | Pneumatic Supply Pressure | 1.1 | 8 | 8.0 | 0.0 | 2000.0 | kPa |
| 1086 | Parking and/or Trailer Air Pressure | 2.1 | 8 | 8.0 | 0.0 | 2000.0 | kPa |
| 1087 | Service Brake Circuit 1 Air Pressure | 3.1 | 8 | 8.0 | 0.0 | 2000.0 | kPa |
| 1088 | Service Brake Circuit 2 Air Pressure | 4.1 | 8 | 8.0 | 0.0 | 2000.0 | kPa |
| 1089 | Auxiliary Equipment Supply Pressure | 5.1 | 8 | 8.0 | 0.0 | 2000.0 | kPa |
| 1090 | Air Suspension Supply Pressure 1 | 6.1 | 8 | 8.0 | 0.0 | 2000.0 | kPa |
| 1351 | Air Compressor Status | 7.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 6305 | Powertrain Circuit Air Supply Pressure | 8.1 | 8 | 8.0 | 0.0 | 2000.0 | kPa |

### 65274 · B1 — Brakes 1
송신 SA 49(Cab Controller - Primary) · 우선순위 6 · 8byte · 고정 1000ms
관측: 2개 데이터셋 / 12,484건 / 실측주기 999.95ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 116 | Brake Application Pressure | 1.1 | 8 | 4.0 | 0.0 | 1000.0 | kPa |
| 117 | Brake Primary Pressure | 2.1 | 8 | 4.0 | 0.0 | 1000.0 | kPa |
| 118 | Brake Secondary Pressure | 3.1 | 8 | 4.0 | 0.0 | 1000.0 | kPa |
| 619 | Parking Brake Actuator | 4.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3557 | Parking Brake Red Warning Signal | 4.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3808 | Park Brake Release Inhibit Status | 4.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 21140 | Total Brake Axle Torque | 5.1 | 16 | 2.0 | 0.0 | 128510.0 | Nm |

### 61712 · B2 — Brakes 2
송신 SA 49(Cab Controller - Primary) · 우선순위 2 · 8byte · 조건부 20/1000ms
관측: 1개 데이터셋 / 12,074건 / 실측주기 999.96ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 8484 | Demanded Brake Application Pressure | 1.1 | 16 | 0.1 | 0.0 | 6425.5 | kPa |
| 603 | Brake Pedal Switch 2 | 3.1 | 2 | 1.0 | 0.0 | 3.0 | - |

### 64917 · TRF2 — Transmission Fluids 2
송신 SA 3(Transmission #1) · 우선순위 6 · 8byte · 고정 1000ms
관측: 1개 데이터셋 / 12,074건 / 실측주기 999.95ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 3359 | Transmission Oil Filter Restriction Swit | 1.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3533 | Transmission Oil Level 1 Switch | 1.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5345 | Transmission Overheat Indicator | 1.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 21223 | Transmission 1 Main Oil Pressure Status | 1.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3823 | Transmission Torque Converter Oil Outlet | 2.1 | 16 | 0.03125 | -273.0 | 1734.96875 | °C |
| 4177 | Transmission Oil Life Remaining | 4.1 | 8 | 0.4 | 0.0 | 100.0 | % |
| 5913 | Transmission Oil Temperature 2 | 5.1 | 16 | 0.03125 | -273.0 | 1734.96875 | °C |
| 5914 | Transmission Oil Level 2 High / Low | 7.1 | 8 | 0.5 | -62.5 | 62.5 | l |
| 5915 | Transmission Oil Level 2 Countdown Timer | 8.1 | 4 | 1.0 | 0.0 | 15.0 | - |
| 5916 | Transmission Oil Level 2 Measurement Sta | 8.5 | 4 | 1.0 | 0.0 | 15.0 | - |

### 64891 · AT1S1 — Aftertreatment 1 Service 1
송신 SA 61(Exhaust Emission Controller) · 우선순위 6 · 8byte · 요청 시에만 응답
관측: 1개 데이터셋 / 12,073건 / 실측주기 1000.06ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 3719 | Aftertreatment 1 Diesel Particulate Filt | 1.1 | 8 | 1.0 | 0.0 | 250.0 | % |
| 3720 | Aftertreatment 1 Diesel Particulate Filt | 2.1 | 8 | 1.0 | 0.0 | 250.0 | % |
| 3721 | Aftertreatment 1 Diesel Particulate Filt | 3.1 | 32 | 1.0 | 0.0 | 4211081215.0 | s |
| 5466 | Aftertreatment 1 Diesel Particulate Filt | 7.1 | 16 | 0.0025 | 0.0 | 160.6375 | % |

### 64899 · TCI — Transfer Case Information
송신 SA 49(Cab Controller - Primary) · 우선순위 6 · 8byte · 조건부 100/1000ms
관측: 1개 데이터셋 / 12,073건 / 실측주기 999.97ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 3645 | Transfer case status | 1.1 | 3 | 1.0 | 0.0 | 7.0 | - |
| 8849 | Transfer Case Direction Status | 1.4 | 2 | 1.0 | 0.0 | 3.0 | - |
| 9170 | Transfer Case Actual Gear Ratio | 2.1 | 16 | 0.01 | 0.0 | 642.55 | - |
| 9171 | Transfer Case Message Counter | 8.1 | 4 | 1.0 | 0.0 | 15.0 | count |
| 9172 | Transfer Case Message Checksum | 8.5 | 4 | 1.0 | 0.0 | 15.0 | count |

### 64976 · IC2 — Intake/Exhaust Conditions 2
송신 SA 0(Engine #1) · 우선순위 6 · 8byte · 고정 500ms
관측: 1개 데이터셋 / 7,871건 / 실측주기 99.98ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 2809 | Engine Air Filter 2 Differential Pressur | 1.1 | 8 | 0.05 | 0.0 | 12.5 | kPa |
| 2810 | Engine Air Filter 3 Differential Pressur | 2.1 | 8 | 0.05 | 0.0 | 12.5 | kPa |
| 2811 | Engine Air Filter 4 Differential Pressur | 3.1 | 8 | 0.05 | 0.0 | 12.5 | kPa |
| 3562 | Engine Intake Manifold #2 Pressure | 4.1 | 8 | 2.0 | 0.0 | 500.0 | kPa |
| 3563 | Engine Intake Manifold #1 Absolute Press | 5.1 | 8 | 2.0 | 0.0 | 500.0 | kPa |
| 4817 | Engine Intake Manifold 1 Absolute Pressu | 6.1 | 16 | 0.1 | 0.0 | 6425.5 | kPa |
| 5422 | Engine Intake Manifold 2 Absolute Pressu | 8.1 | 8 | 2.0 | 0.0 | 500.0 | kPa |

### 65135 · ACC1 — Adaptive Cruise Control 1
송신 SA 0(Engine #1) · 우선순위 4 · 8byte · 조건부 20/100ms
관측: 1개 데이터셋 / 7,850건 / 실측주기 99.99ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 1586 | Speed of forward vehicle | 1.1 | 8 | 1.0 | 0.0 | 250.0 | km/h |
| 1587 | Distance to forward vehicle | 2.1 | 8 | 1.0 | 0.0 | 250.0 | m |
| 1588 | Adaptive Cruise Control Set Speed | 3.1 | 8 | 1.0 | 0.0 | 250.0 | km/h |
| 1590 | Adaptive Cruise Control Mode | 4.1 | 3 | 1.0 | 0.0 | 7.0 | - |
| 1589 | Adaptive cruise control set distance mod | 4.4 | 3 | 1.0 | 0.0 | 7.0 | - |
| 1591 | Road curvature | 5.1 | 16 | 0.0078125 | -250.0 | 251.9921875 | km⁻¹ |
| 1798 | ACC Target Detected | 7.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 1797 | ACC System Shutoff Warning | 7.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 1796 | ACC Distance Alert Signal | 7.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5022 | Forward Collision Warning | 7.7 | 2 | 1.0 | 0.0 | 3.0 | - |

### 64932 · PTODE1 — PTO Drive Engagement 1
송신 SA 49(Cab Controller - Primary) · 우선순위 6 · 8byte · 고정 100ms
관측: 1개 데이터셋 / 7,819건 / 실측주기 100.0ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 3455 | Enable Switch – Transfer case output sha | 1.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3454 | Enable Switch – Transmission output shaf | 1.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3453 | Enable Switch – Transmission input shaft | 1.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3452 | Enable Switch – Transmission input shaft | 1.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3939 | Enable Switch - PTO Engine Flywheel | 2.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3942 | Enable Switch - PTO Engine Accessory Dri | 2.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3945 | Enable Switch - PTO Engine Accessory Dri | 2.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3459 | Engagement Consent – Transfer case outpu | 3.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3458 | Engagement Consent – Transmission output | 3.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3457 | Engagement Consent – Transmission input  | 3.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3456 | Engagement Consent – Transmission input  | 3.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3940 | Engagement Consent - PTO Engine Flywheel | 4.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3943 | Engagement Consent - PTO Engine Accessor | 4.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3946 | Engagement Consent - PTO Engine Accessor | 4.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3463 | Engagement Status – Transfer case output | 5.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3462 | Engagement Status – Transmission output  | 5.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3461 | Engagement Status – Transmission input s | 5.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3460 | Engagement Status – Transmission input s | 5.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3941 | Engagement Status - PTO Engine Flywheel | 6.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3944 | Engagement Status - PTO Engine Accessory | 6.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3947 | Engagement Status - PTO Engine Accessory | 6.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 20791 | Operation Consent - Transfer Case Output | 6.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3948 | At least one PTO engaged | 7.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 20788 | Operation Consent - Transmission Input S | 7.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 20789 | Operation Consent - Transmission Input S | 7.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 20790 | Operation Consent - Transmission Output  | 7.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 15243 | PTO Message Counter | 8.1 | 4 | 1.0 | 0.0 | 15.0 | count |
| 15244 | PTO Message Checksum | 8.5 | 4 | 1.0 | 0.0 | 15.0 | count |

### 65257 · LFC1 — Fuel Consumption (Liquid) 1
송신 SA 0(Engine #1) · 우선순위 6 · 8byte · 요청 시에만 응답
관측: 3개 데이터셋 / 2,552건 / 실측주기 5119.87ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 182 | Engine Trip Fuel | 1.1 | 32 | 0.5 | 0.0 | 2105540607.5 | l |
| 250 | Engine Total Fuel Used | 5.1 | 32 | 0.5 | 0.0 | 2105540607.5 | l |

### 65279 · OI — Operator indicators
송신 SA 49(Cab Controller - Primary) · 우선순위 6 · 8byte · 최대 10000ms 주기, 변화 시 즉시(단 1000ms 이내 금지)
관측: 4개 데이터셋 / 2,479건 / 실측주기 9999.75ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 97 | Water In Fuel Indicator 1 | 1.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5675 | Operator Shift Prompt | 1.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 6301 | Water in Fuel Indicator 2 | 1.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 8612 | Engine Overloaded Indicator | 1.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5825 | Driver Warning System Indicator Status | 2.1 | 3 | 1.0 | 0.0 | 7.0 | - |
| 5826 | Emission Control System Operator Inducem | 2.4 | 3 | 1.0 | 0.0 | 7.0 | - |
| 8611 | Water In Charge Air Duct After Charge Ai | 2.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 8428 | Fuel Supply Estimated Remaining Distance | 3.1 | 16 | 1.0 | 0.0 | 64255.0 | km |
| 9373 | Automatic Start Request Inhibit Indicato | 5.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 12959 | Recommended Number of Gears to Shift | 5.3 | 4 | 1.0 | 0.0 | 13.0 | count |
| 20905 | Operator Start Request Inhibit Indicator | 5.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 355 | Engine Oil Life Remaining | 6.1 | 8 | 0.4 | 0.0 | 100.0 | % |
| 20920 | Emission Control System Operator Torque  | 7.1 | 3 | 1.0 | 0.0 | 7.0 | - |
| 20921 | Emission Control System Operator Speed I | 7.4 | 3 | 1.0 | 0.0 | 7.0 | - |
| 22138 | Engine Service Indicator | 8.1 | 3 | 1.0 | 0.0 | 7.0 | - |
| 5738 | Engine Fuel System Water Drain Actuator | 8.4 | 2 | 1.0 | 0.0 | 3.0 | - |

### 64929 · AT1FC1 — Aftertreatment 1 Fuel Control 1
송신 SA 61(Exhaust Emission Controller) · 우선순위 6 · 8byte · 고정 500ms
관측: 2개 데이터셋 / 2,393건 / 실측주기 499.97ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 3480 | Aftertreatment 1 Fuel Pressure 1 | 1.1 | 16 | 0.1 | 0.0 | 6425.5 | kPa |
| 3481 | Aftertreatment 1 Fuel Rate | 3.1 | 16 | 0.05 | 0.0 | 3212.75 | l/h |
| 3479 | Aftertreatment 1 Fuel Pressure 1 Control | 5.1 | 16 | 0.0025 | 0.0 | 160.6375 | % |
| 4097 | Aftertreatment 1 Fuel Drain Actuator | 7.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3484 | Aftertreatment 1 Ignition | 7.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3483 | Aftertreatment 1 Regeneration Status | 7.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 3482 | Aftertreatment 1 Fuel Enable Actuator | 7.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 4301 | Aftertreatment 1 Fuel Injector 1 Heater  | 8.1 | 8 | 0.4 | 0.0 | 100.0 | % |

### 65253 · HOURS — Engine Hours, Revolutions
송신 SA 0(Engine #1) · 우선순위 6 · 8byte · 고정 10000ms
관측: 4개 데이터셋 / 1,247건 / 실측주기 15078.19ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 247 | Engine Total Hours of Operation | 1.1 | 32 | 0.05 | 0.0 | 210554060.75 | h |
| 249 | Engine Total Revolutions | 5.1 | 32 | 1000.0 | 0.0 | 4211081215000.0 | r |

### 64772 · DLCD2 — Direct Lamp Control Data 2
송신 SA 23(Instrument Cluster #1) · 우선순위 6 · 8byte · 고정 1000ms
관측: 1개 데이터셋 / 874건 / 실측주기 1000.21ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 5104 | Vehicle Battery Voltage Low Lamp Data | 1.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5105 | Vehicle Fuel Level Low Lamp Data | 1.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5106 | Vehicle Air Pressure Low Lamp Data | 1.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5107 | Vehicle HVAC Recirculation Lamp Data | 1.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5108 | Vehicle Battery Charging Lamp Data | 2.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 1848 | Hill Holder Lamp Data | 2.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 10296 | Vehicle Limited Performance Mode Lamp Da | 2.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 13121 | Primary Air Pressure Low Lamp Data | 2.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 13122 | Secondary Air Pressure Low Lamp Data | 3.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 13123 | Optional Lamp 1 Data | 3.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 13124 | Optional Lamp 2 Data | 3.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 13125 | Optional Lamp 3 Data | 3.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 13126 | Optional Lamp 4 Data | 4.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 13127 | Optional Lamp 5 Data | 4.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 13128 | Optional Lamp 6 Data | 4.5 | 2 | 1.0 | 0.0 | 3.0 | - |

### 64773 · DLCD1 — Direct Lamp Control Data 1
송신 SA 23(Instrument Cluster #1) · 우선순위 6 · 8byte · 고정 1000ms
관측: 1개 데이터셋 / 873건 / 실측주기 1000.25ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 5093 | Engine Protect Lamp Data | 1.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5094 | Engine Amber Warning Lamp Data | 1.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5095 | Engine Red Stop Lamp Data | 1.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5096 | OBD Malfunction Indicator Lamp Data | 1.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5097 | Engine Brake Active Lamp Data | 2.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5098 | Compression Brake Enable Switch Indicato | 2.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5099 | Engine Oil Pressure Low Lamp Data | 2.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5100 | Engine Coolant Temperature High Lamp Dat | 2.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5101 | Engine Coolant Level Low Lamp Data | 3.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5102 | Engine Idle Management Active Lamp Data | 3.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5103 | Engine Air Filter Restriction Lamp Data | 3.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5470 | Engine Fuel Filter Restricted Lamp Data | 3.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 6202 | Engine Control Module 1 Ready for Use La | 4.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 6203 | Engine Control Module 2 Ready for Use La | 4.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 6204 | Engine Control Module 3 Ready for Use La | 4.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 6711 | Engine Speed High Lamp Data | 4.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 6712 | Engine Speed Very High Lamp Data | 5.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 6900 | Vehicle Acceleration Rate Limit Lamp Dat | 5.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 9680 | Engine Stop-Start Automatic Stop Active  | 5.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 9681 | Engine Stop-Start Automatic Start Failed | 6.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 9682 | Engine Stop-Start Enabled Lamp Data | 6.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 13118 | Engine Oil Temperature High Lamp Data | 6.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 13119 | Engine Fuel Temperature High Lamp Data | 6.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 13120 | Engine Intercooler Temperature High Lamp | 7.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 13380 | Engine Air Shutoff Lamp Data | 7.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 21789 | Engine Service Lamp Data | 7.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 5416 | Engine Wait To Start Lamp Data | 8.7 | 2 | 1.0 | 0.0 | 3.0 | - |

### 65261 · CCSS — Cruise Control/Vehicle Speed Setup
송신 SA 0(Engine #1) · 우선순위 6 · 8byte · 요청 시에만 응답
관측: 2개 데이터셋 / 831건 / 실측주기 15080.14ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 74 | Maximum Vehicle Speed Limit | 1.1 | 8 | 1.0 | 0.0 | 250.0 | km/h |
| 87 | Cruise Control High Set Limit Speed | 2.1 | 8 | 1.0 | 0.0 | 250.0 | km/h |
| 88 | Cruise Control Operator Low Set Limit Sp | 3.1 | 8 | 1.0 | 0.0 | 250.0 | km/h |
| 6808 | Maximum Vehicle Speed Limit (High Resolu | 4.1 | 16 | 0.00390625 | 0.0 | 250.99609375 | km/h |
| 10289 | Cruise Control System Low Set Limit Spee | 6.1 | 8 | 1.0 | 0.0 | 250.0 | km/h |
| 10290 | Cruise Control Disable Command Support | 7.1 | 2 | 1.0 | 0.0 | 3.0 | - |
| 10291 | Cruise Control Resume Command Support | 7.3 | 2 | 1.0 | 0.0 | 3.0 | - |
| 10292 | Cruise Control Pause Command Support | 7.5 | 2 | 1.0 | 0.0 | 3.0 | - |
| 10293 | Cruise Control Set Command Support | 7.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 10294 | Powertrain Adaptive Cruise Control Type | 8.1 | 4 | 1.0 | 0.0 | 15.0 | - |

### 64870 · ET4 — Engine Temperature 4
송신 SA 0(Engine #1) · 우선순위 6 · 8byte · 고정 1000ms
관측: 1개 데이터셋 / 787건 / 실측주기 999.55ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 4076 | Engine Coolant Temperature 2 | 1.1 | 8 | 1.0 | -40.0 | 210.0 | °C |
| 4193 | Engine Coolant Pump Outlet Temperature | 2.1 | 8 | 1.0 | -40.0 | 210.0 | °C |
| 4194 | Engine Coolant Thermostat Opening | 3.1 | 8 | 0.4 | 0.0 | 100.0 | % |
| 4288 | Engine Exhaust Valve Actuation System Oi | 4.1 | 16 | 0.03125 | -273.0 | 1734.96875 | °C |
| 5020 | Engine Exhaust Gas Recirculation 1 Mixer | 6.1 | 16 | 0.03125 | -273.0 | 1734.96875 | °C |
| 6209 | Engine Coolant Temperature 3 | 8.1 | 8 | 1.0 | -40.0 | 210.0 | °C |

### 65129 · ET3 — Engine Temperature 3
송신 SA 0(Engine #1) · 우선순위 6 · 8byte · 고정 1000ms
관측: 1개 데이터셋 / 787건 / 실측주기 999.3ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 1636 | Engine Intake Manifold 1 Temperature (Hi | 1.1 | 16 | 0.03125 | -273.0 | 1734.96875 | °C |
| 1637 | Engine Coolant Temperature (High Resolut | 3.1 | 16 | 0.03125 | -273.0 | 1734.96875 | °C |
| 2986 | Engine Intake Valve Actuation System Oil | 5.1 | 16 | 0.03125 | -273.0 | 1734.96875 | °C |
| 2630 | Engine Charge Air Cooler 1 Outlet Temper | 7.1 | 16 | 0.03125 | -273.0 | 1734.96875 | °C |

### 65175 · TCI5 — Turbocharger Information 5
송신 SA 1(Engine #2) · 우선순위 6 · 8byte · 고정 1000ms
관측: 1개 데이터셋 / 787건 / 실측주기 999.83ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 1184 | Engine Turbocharger 1 Turbine Outlet Tem | 1.1 | 16 | 0.03125 | -273.0 | 1734.96875 | °C |
| 1185 | Engine Turbocharger 2 Turbine Outlet Tem | 3.1 | 16 | 0.03125 | -273.0 | 1734.96875 | °C |
| 1186 | Engine Turbocharger 3 Turbine Outlet Tem | 5.1 | 16 | 0.03125 | -273.0 | 1734.96875 | °C |
| 1187 | Engine Turbocharger 4 Turbine Outlet Tem | 7.1 | 16 | 0.03125 | -273.0 | 1734.96875 | °C |

### 65176 · TCI4 — Turbocharger Information 4
송신 SA 1(Engine #2) · 우선순위 6 · 8byte · 고정 1000ms
관측: 1개 데이터셋 / 787건 / 실측주기 999.81ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 1180 | Engine Turbocharger 1 Turbine Intake Tem | 1.1 | 16 | 0.03125 | -273.0 | 1734.96875 | °C |
| 1181 | Engine Turbocharger 2 Turbine Intake Tem | 3.1 | 16 | 0.03125 | -273.0 | 1734.96875 | °C |
| 1182 | Engine Turbocharger 3 Turbine Intake Tem | 5.1 | 16 | 0.03125 | -273.0 | 1734.96875 | °C |
| 1183 | Engine Turbocharger 4 Turbine Intake Tem | 7.1 | 16 | 0.03125 | -273.0 | 1734.96875 | °C |

### 65254 · TD — Time/Date
송신 SA 0(Engine #1) · 우선순위 6 · 8byte · 요청 시에만 응답
관측: 2개 데이터셋 / 532건 / 실측주기 15758.34ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 959 | Seconds | 1.1 | 8 | 0.25 | 0.0 | 62.5 | s |
| 960 | Minutes | 2.1 | 8 | 1.0 | 0.0 | 250.0 | min |
| 961 | Hours | 3.1 | 8 | 1.0 | 0.0 | 250.0 | h |
| 963 | Month | 4.1 | 8 | 1.0 | 0.0 | 250.0 | month |
| 962 | Day | 5.1 | 8 | 0.25 | 0.0 | 62.5 | days |
| 964 | Year | 6.1 | 8 | 1.0 | 1985.0 | 2235.0 | year |
| 1601 | Local minute offset | 7.1 | 8 | 1.0 | -125.0 | 125.0 | min |
| 1602 | Local hour offset | 8.1 | 8 | 1.0 | -125.0 | 125.0 | h |

### 65203 · LFI1 — Fuel Information 1 (Liquid)
송신 SA 0(Engine #1) · 우선순위 7 · 8byte · 요청 시에만 응답
관측: 2개 데이터셋 / 416건 / 실측주기 30058.59ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 1028 | Total Engine PTO Governor Fuel Used | 1.1 | 32 | 0.5 | 0.0 | 2105540607.5 | l |
| 1029 | Trip Average Fuel Rate | 5.1 | 16 | 0.05 | 0.0 | 3212.75 | l/h |
| 5458 | Flexible Fuel Percentage | 7.1 | 16 | 0.0025 | 0.0 | 160.6375 | % |

### 65255 · VH — Vehicle Hours
송신 SA 0(Engine #1) · 우선순위 6 · 8byte · 요청 시에만 응답
관측: 2개 데이터셋 / 416건 / 실측주기 30058.64ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 246 | Total Vehicle Hours | 1.1 | 32 | 0.05 | 0.0 | 210554060.75 | h |
| 248 | Total Power Takeoff Hours | 5.1 | 32 | 0.05 | 0.0 | 210554060.75 | h |

### 65244 · IO — Idle Operation
송신 SA 0(Engine #1) · 우선순위 6 · 8byte · 요청 시에만 응답
관측: 2개 데이터셋 / 278건 / 실측주기 35140.38ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 236 | Engine Total Idle Fuel Used | 1.1 | 32 | 0.5 | 0.0 | 2105540607.5 | l |
| 235 | Engine Total Idle Hours | 5.1 | 32 | 0.05 | 0.0 | 210554060.75 | h |

### 65267 · VP1 — Vehicle Position 1
송신 SA 74(Communications Unit, Cellular) · 우선순위 6 · 8byte · 조건부 1000/5000ms
관측: 1개 데이터셋 / 153건 / 실측주기 5121.42ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 584 | Latitude | 1.1 | 32 | 1e-07 | -210.0 | 211.1081215 | deg |
| 585 | Longitude | 5.1 | 32 | 1e-07 | -210.0 | 211.1081215 | deg |

### 65242 · SOFT — Software Identification
송신 SA 74(Communications Unit, Cellular) · 우선순위 6 · 8byte · 요청 시에만 응답
관측: 1개 데이터셋 / 74건 / 실측주기 11039.17ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 965 | Number of Software Identification Fields | 1.1 | 8 | 1.0 | 0.0 | 250.0 | step |
| 234 | Software Identification | 2.1 | 1600 | 1.0 | 0.0 | 255.0 | - |

### 65099 · TCFG2 — Transmission Configuration 2
송신 SA 3(Transmission #1) · 우선순위 6 · 8byte · 고정 5000ms
관측: 1개 데이터셋 / 12건 / 실측주기 4999.91ms

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 1845 | Transmission Torque Limit | 1.1 | 16 | 1.0 | 0.0 | 64255.0 | Nm |
| 7778 | Transmission Reference Torque | 3.1 | 16 | 1.0 | 0.0 | 64255.0 | Nm |
| 7827 | Transmission Communications Failure Idle | 5.1 | 8 | 1.0 | -125.0 | 125.0 | % |
| 21199 | Transmission Shift Selector Type | 6.1 | 3 | 1.0 | 0.0 | 7.0 | - |
| 23774 | Transmission Speed Limit | 7.1 | 16 | 0.125 | 0.0 | 8031.875 | rpm |

### 61449 · VDC2 — Vehicle Dynamic Stability Control 2
송신 SA 11(Brakes - System Controller) · 우선순위 6 · 8byte · 고정 10ms
관측: 0개 데이터셋 / 0건 / 실측주기 Nonems

| SPN | 신호 | 시작비트 | 길이 | 스케일 | 오프셋 | 최대 | 단위 |
|---|---|---|---|---|---|---|---|
| 1807 | Steering Wheel Angle | 1.1 | 16 | 0.0009765625 | -31.374 | 31.3750234375 | rad |
| 1811 | Steering Wheel Turn Counter | 3.1 | 6 | 1.0 | -32.0 | 29.0 | turn |
| 1812 | Steering Wheel Angle Sensor Type | 3.7 | 2 | 1.0 | 0.0 | 3.0 | - |
| 1808 | Yaw Rate | 4.1 | 16 | 0.0001220703125 | -3.92 | 3.9236279296875 | rad/s |
| 1809 | Lateral Acceleration | 6.1 | 16 | 0.00048828125 | -15.687 | 15.68751171875 | m/s² |
| 1810 | Longitudinal Acceleration | 8.1 | 8 | 0.1 | -12.5 | 12.5 | m/s² |
