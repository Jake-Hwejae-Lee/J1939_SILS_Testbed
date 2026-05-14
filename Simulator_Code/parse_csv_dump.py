"""
J1939 SILS CSV Dump Parser
- python-can CSVWriter가 생성한 raw CSV를 읽어서 J1939 프로토콜 수준으로 파싱
- J1939DA JAN23.xlsx 표준 DBC 기반 SPN 물리값 디코딩
- 세션/관리 PGN (59904, 59392, 60160, 60416 서브타입)은 커스텀 SPN 25000번대로 파싱
"""

import os
import sys
import re
import base64
import argparse
import pandas as pd
import numpy as np

# ============================================================
# 1. 커스텀 SPN 정의 (세션/관리 PGN용, 이전 연구 로직 그대로)
# ============================================================
CUSTOM_SPN_DEFS = {
    # PGN 59904 - Request
    59904: {
        "SP Start Bit": [1.1],
        "SPN": [25000.0],
        "SP Label": ["Requested PGN"],
        "SP Length": ["3 bytes"],
        "Offset": [0], "Scaling": [1],
    },
    # PGN 59392 - Acknowledgment
    59392: {
        "SP Start Bit": [1.1, 2.1, 5.1, 6.1],
        "SPN": [25001.0, 25002.0, 25003.0, 25004.0],
        "SP Label": ["Control Byte", "Group Function Value", "Address Acknowledged", "PGN of Requested Info"],
        "SP Length": ["1 byte", "1 byte", "1 byte", "2 bytes"],
        "Offset": [0, 0, 0, 0], "Scaling": [1, 1, 1, 1],
    },
    # PGN 60160 - TP.DT
    60160: {
        "SP Start Bit": [1.1, 2.1, 3.1, 4.1, 5.1, 6.1, 7.1, 8.1],
        "SPN": [25005.0, 25006.0, 25007.0, 25008.0, 25009.0, 25010.0, 25011.0, 25012.0],
        "SP Label": ["Sequence Number", "Data Byte 2", "Data Byte 3", "Data Byte 4",
                      "Data Byte 5", "Data Byte 6", "Data Byte 7", "Data Byte 8"],
        "SP Length": ["1 byte"]*8,
        "Offset": [0]*8, "Scaling": [1]*8,
    },
    # PGN 60416 서브타입: 604161=RTS, 604162=CTS, 604163=EndOfMsgACK, 604164=Conn_Abort, 604165=BAM
    604161: {  # RTS (Control Byte = 0x10)
        "SP Start Bit": [1.1, 2.1, 4.1, 5.1, 6.1],
        "SPN": [25013.0, 25014.0, 25015.0, 25016.0, 25017.0],
        "SP Label": ["Control Byte (RTS)", "Total Message Size", "Total Packets", "Max Packets per CTS", "PGN of Packaged Msg"],
        "SP Length": ["1 byte", "2 bytes", "1 byte", "1 byte", "2 bytes"],
        "Offset": [0]*5, "Scaling": [1]*5,
    },
    604162: {  # CTS (Control Byte = 0x11)
        "SP Start Bit": [1.1, 2.1, 3.1, 6.1],
        "SPN": [25018.0, 25019.0, 25020.0, 25021.0],
        "SP Label": ["Control Byte (CTS)", "Num Packets to Send", "Next Packet Number", "PGN of Packaged Msg"],
        "SP Length": ["1 byte", "1 byte", "1 byte", "2 bytes"],
        "Offset": [0]*4, "Scaling": [1]*4,
    },
    604163: {  # EndOfMsgACK (Control Byte = 0x13)
        "SP Start Bit": [1.1, 2.1, 4.1, 6.1],
        "SPN": [25022.0, 25023.0, 25024.0, 25025.0],
        "SP Label": ["Control Byte (EoMA)", "Total Message Size", "Total Packets", "PGN of Packaged Msg"],
        "SP Length": ["1 byte", "2 bytes", "1 byte", "2 bytes"],
        "Offset": [0]*4, "Scaling": [1]*4,
    },
    604164: {  # Connection Abort (Control Byte = 0xFF)
        "SP Start Bit": [1.1, 2.1, 3.1, 6.1],
        "SPN": [25026.0, 25027.0, 25028.0, 25029.0],
        "SP Label": ["Control Byte (Abort)", "Abort Reason", "Reserved", "PGN of Packaged Msg"],
        "SP Length": ["1 byte", "1 byte", "2 bits", "2 bytes"],
        "Offset": [0]*4, "Scaling": [1]*4,
    },
    604165: {  # BAM (Control Byte = 0x20)
        "SP Start Bit": [1.1, 2.1, 4.1, 6.1],
        "SPN": [25030.0, 25031.0, 25032.0, 25033.0],
        "SP Label": ["Control Byte (BAM)", "Total Message Size", "Total Packets", "PGN of Packaged Msg"],
        "SP Length": ["1 byte", "2 bytes", "1 byte", "2 bytes"],
        "Offset": [0]*4, "Scaling": [1]*4,
    },
    # PGN 60928 - Address Claimed
    60928: {
        "SP Start Bit": [1.1],
        "SPN": [25034.0],
        "SP Label": ["NAME (8-byte Identity)"],
        "SP Length": ["8 bytes"],
        "Offset": [0], "Scaling": [1],
    },
}

# TP.CM 서브타입 판별용
TPCM_SUBTYPE_MAP = {0x10: 604161, 0x11: 604162, 0x13: 604163, 0xFF: 604164, 0x20: 604165}

# ============================================================
# 2. 유틸리티 함수
# ============================================================

def parse_can_id(arb_id_int):
    """29비트 CAN ID → Priority, DP, PF, PS, SA, PGN 추출"""
    priority = (arb_id_int >> 26) & 0x7
    dp = (arb_id_int >> 24) & 0x1
    pf = (arb_id_int >> 16) & 0xFF
    ps = (arb_id_int >> 8) & 0xFF
    sa = arb_id_int & 0xFF
    pgn = (pf << 8) if pf <= 239 else (pf << 8) | ps
    return priority, dp, pf, ps, sa, pgn


def bytes_to_bitstring(data_bytes):
    """바이트 배열 → 비트 문자열 변환"""
    return ''.join(format(b, '08b') for b in data_bytes)


def bit_string_to_little_endian_decimal(bit_data):
    """비트 문자열을 리틀엔디안으로 해석하여 10진수 반환"""
    length = len(bit_data)
    padded_length = ((length + 7) // 8) * 8
    padded = bit_data.zfill(padded_length)
    if length > 8:
        byte_chunks = [padded[i:i+8] for i in range(0, padded_length, 8)]
        byte_chunks.reverse()
        le_bits = ''.join(byte_chunks)
    else:
        le_bits = padded
    return int(le_bits, 2)


def parse_sp_length(sp_length_str):
    """SP Length 문자열 → 비트 수 반환 (예: '2 bytes' → 16, '4 bits' → 4)"""
    parts = str(sp_length_str).strip().split(' ')
    if len(parts) < 2:
        return 8
    val, unit = int(parts[0]), parts[1].lower()
    return val * 8 if 'byte' in unit else val


def extract_scale(scaling_str):
    """Scaling 문자열에서 숫자 추출"""
    if pd.isna(scaling_str):
        return None
    s = str(scaling_str).strip()
    if 'state' in s.lower() or 'ascii' in s.lower() or 'bit-mapped' in s.lower():
        return 1.0
    nums = re.findall(r'-?[\d.]+', s.replace(' ', ''))
    return float(nums[0]) if nums else 1.0


def extract_offset(offset_str):
    """Offset 문자열에서 숫자 추출"""
    if pd.isna(offset_str):
        return 0.0
    nums = re.findall(r'-?[\d.]+', str(offset_str).replace(' ', ''))
    return float(nums[0]) if nums else 0.0


def extract_spn_value(bin_data, start_bit_xy, sp_length_str, scaling, offset):
    """비트열에서 SPN 물리값을 추출"""
    front = int(start_bit_xy)
    tail = int(str(start_bit_xy).split('.')[1])
    
    if front > 8:
        temp = front // 8
        front -= temp * 8
        front += 1

    length_bits = parse_sp_length(sp_length_str)
    start_pos = (front - 1) * 8 + (tail - 1)
    end_pos = start_pos + length_bits
    
    if end_pos > len(bin_data):
        return None
    
    raw_bits = bin_data[start_pos:end_pos]
    dec_value = bit_string_to_little_endian_decimal(raw_bits)
    
    scale = extract_scale(scaling)
    off = extract_offset(offset)
    if scale is None:
        return dec_value
    return dec_value * scale + off


# ============================================================
# 3. J1939DA 표준 DBC 로더
# ============================================================

def load_j1939da(xlsx_path):
    """J1939DA JAN23.xlsx → PGN별 SPN 정의 딕셔너리 생성"""
    print(f"[INFO] Loading J1939DA from: {xlsx_path}")
    dbc = pd.read_excel(xlsx_path, sheet_name='SPs & PGs', skiprows=[0, 1, 2])
    
    standard_dict = {}
    for pgn_val, group in dbc.groupby('PGN'):
        if pd.isna(pgn_val):
            continue
        pgn_int = int(pgn_val)
        valid = group[group['SPN'].notna() & group['SP Start Bit'].notna()]
        if len(valid) > 0:
            standard_dict[pgn_int] = valid[['SP Start Bit', 'SPN', 'SP Label',
                                            'SP Length', 'Scaling', 'Offset']].reset_index(drop=True)
    
    # 커스텀 SPN 추가 (세션/관리 PGN)
    for pgn_key, spn_def in CUSTOM_SPN_DEFS.items():
        standard_dict[pgn_key] = pd.DataFrame(spn_def)
    
    print(f"[INFO] Loaded {len(standard_dict)} PGN definitions (including {len(CUSTOM_SPN_DEFS)} custom session PGNs)")
    return standard_dict


# ============================================================
# 4. 메인 파서
# ============================================================

def parse_csv_dump(csv_path, standard_dict):
    """python-can CSVWriter가 생성한 raw CSV를 J1939 수준으로 파싱
    
    SPN 값은 carry-forward 방식으로 업데이트됩니다:
    - 모든 메시지에 등장하는 SPN 컬럼을 먼저 전부 생성 (초기값 NaN)
    - 각 행에서 해당 PGN에 속한 SPN만 새 값으로 갱신
    - 나머지 SPN은 직전 행의 값을 그대로 유지
    """
    print(f"[INFO] Parsing CSV: {csv_path}")
    df = pd.read_csv(csv_path)
    
    # ── Pass 1: 전체 데이터에서 등장하는 모든 SPN 컬럼 수집 ──
    all_spn_cols = set()
    pre_parsed = []  # (arb_id_int, data_bytes, bin_data, data_hex, priority, dp, pf, ps, sa, pgn, lookup_pgn, tp_subtype, pgn_label, row)
    
    for idx, row in df.iterrows():
        arb_id_str = str(row['arbitration_id']).strip()
        arb_id_int = int(arb_id_str, 16) if arb_id_str.startswith('0x') else int(arb_id_str)
        
        data_b64 = str(row['data']).strip()
        try:
            data_bytes = list(base64.b64decode(data_b64))
        except Exception:
            data_bytes = []
        
        data_hex = ' '.join(f'{b:02X}' for b in data_bytes)
        bin_data = bytes_to_bitstring(data_bytes)
        priority, dp, pf, ps, sa, pgn = parse_can_id(arb_id_int)
        
        # TP.CM 서브타입 판별
        lookup_pgn = pgn
        tp_subtype = ''
        if pgn == 60416 and len(data_bytes) > 0:
            ctrl_byte = data_bytes[0]
            if ctrl_byte in TPCM_SUBTYPE_MAP:
                lookup_pgn = TPCM_SUBTYPE_MAP[ctrl_byte]
                subtype_names = {0x10: 'RTS', 0x11: 'CTS', 0x13: 'EndOfMsgACK', 0xFF: 'Conn_Abort', 0x20: 'BAM'}
                tp_subtype = subtype_names.get(ctrl_byte, '')
        
        pgn_label_map = {
            59904: 'Request', 59392: 'Acknowledgment', 60160: 'TP.DT',
            60416: 'TP.CM', 60928: 'Address Claimed',
        }
        pgn_label = pgn_label_map.get(pgn, '')
        if tp_subtype:
            pgn_label = f'TP.CM ({tp_subtype})'
        
        # 해당 행에서 사용할 SPN 컬럼 목록 수집
        if lookup_pgn in standard_dict:
            spn_df = standard_dict[lookup_pgn]
            for _, spn_row in spn_df.iterrows():
                if pd.notna(spn_row['SPN']) and pd.notna(spn_row['SP Start Bit']):
                    all_spn_cols.add(f'SPN_{int(spn_row["SPN"])}')
        
        pre_parsed.append((arb_id_str, data_bytes, bin_data, data_hex,
                           priority, dp, pf, ps, sa, pgn, lookup_pgn,
                           tp_subtype, pgn_label, row))
    
    all_spn_cols = sorted(all_spn_cols, key=lambda x: int(x.split('_')[1]))
    print(f"[INFO] Total unique SPN columns: {len(all_spn_cols)}")
    
    # ── Pass 2: carry-forward 방식으로 SPN 값 업데이트 ──
    # 이전 행의 SPN 상태를 유지하는 딕셔너리 (초기값 NaN)
    prev_spn_state = {col: np.nan for col in all_spn_cols}
    results = []
    
    for (arb_id_str, data_bytes, bin_data, data_hex,
         priority, dp, pf, ps, sa, pgn, lookup_pgn,
         tp_subtype, pgn_label, row) in pre_parsed:
        
        # 기본 행 정보
        parsed_row = {
            'timestamp': row['timestamp'],
            'arbitration_id': arb_id_str,
            'priority': priority,
            'dp': dp,
            'pf': pf,
            'ps': ps,
            'sa': sa,
            'pgn': pgn,
            'pgn_label': pgn_label,
            'tp_subtype': tp_subtype,
            'dlc': row['dlc'],
            'data_hex': data_hex,
        }
        
        # 이전 행의 SPN 상태를 복사 (carry-forward)
        current_spn = dict(prev_spn_state)
        
        # 현재 PGN에 속한 SPN만 새 값으로 갱신
        if lookup_pgn in standard_dict:
            spn_df = standard_dict[lookup_pgn]
            for _, spn_row in spn_df.iterrows():
                start_bit = spn_row['SP Start Bit']
                spn_num = spn_row['SPN']
                sp_length = spn_row['SP Length']
                scaling = spn_row['Scaling']
                offset = spn_row['Offset']
                
                if pd.isna(start_bit) or pd.isna(spn_num):
                    continue
                
                val = extract_spn_value(bin_data, start_bit, sp_length, scaling, offset)
                if val is not None:
                    col_name = f'SPN_{int(spn_num)}'
                    current_spn[col_name] = val
        
        # 상태 업데이트 (다음 행에서 carry-forward 될 값)
        prev_spn_state = current_spn
        
        parsed_row.update(current_spn)
        results.append(parsed_row)
    
    result_df = pd.DataFrame(results)
    return result_df


# ============================================================
# 5. CLI 엔트리포인트
# ============================================================

def main():
    parser = argparse.ArgumentParser(description='J1939 SILS CSV Dump Parser')
    parser.add_argument('csv_file', help='Path to the raw CSV dump file from python-can CSVWriter')
    parser.add_argument('--dbc', default=None,
                        help='Path to J1939DA JAN23.xlsx (default: auto-detect in project root)')
    parser.add_argument('--output', '-o', default=None,
                        help='Output parsed CSV path (default: <input>_parsed.csv)')
    args = parser.parse_args()
    
    # DBC 경로 자동 탐색
    if args.dbc is None:
        project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '../../'))
        candidates = [
            os.path.join(project_root, 'J1939DA JAN23.xlsx'),
            os.path.join(os.path.dirname(__file__), 'J1939DA JAN23.xlsx'),
        ]
        for c in candidates:
            if os.path.exists(c):
                args.dbc = c
                break
        if args.dbc is None:
            print("[ERROR] J1939DA JAN23.xlsx not found. Use --dbc to specify the path.")
            sys.exit(1)
    
    # DBC 로딩
    standard_dict = load_j1939da(args.dbc)
    
    # 파싱 실행
    parsed_df = parse_csv_dump(args.csv_file, standard_dict)
    
    # 출력 경로 결정
    if args.output is None:
        base, ext = os.path.splitext(args.csv_file)
        args.output = f'{base}_parsed{ext}'
    
    parsed_df.to_csv(args.output, index=False)
    print(f"\n[DONE] Parsed {len(parsed_df)} frames -> {args.output}")
    print(f"[INFO] Columns: {list(parsed_df.columns)}")
    print(f"\n--- Preview (first 10 rows) ---")
    print(parsed_df.head(10).to_string())


if __name__ == '__main__':
    main()
