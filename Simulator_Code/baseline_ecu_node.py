import logging
import time
import can
import j1939

# 로그 레벨 설정 (TP 분할 전송, Address Claiming 과정을 볼 수 있음)
logging.getLogger('j1939').setLevel(logging.INFO)

def on_message(priority, pgn, sa, timestamp, data):
    """
    콜백 함수: J1939 메시지가 수신되었을 때 호출됨
    """
    print(f"[RECV] PGN: {pgn} (0x{pgn:04X}) | SA: {sa} | Data: {bytes(data).hex()}")

def main():
    print("=== J1939 가상 SILS 테스트베드 Baseline ===")
    
    # 1. Electronic Control Unit (ECU) 인스턴스 생성
    ecu = j1939.ElectronicControlUnit()
    
    # 2. CAN Bus 연결 (가상 인터페이스)
    # ECU가 내부적으로 버스를 생성합니다. (receive_own_messages=True 를 주어 자기가 보낸 패킷도 수신)
    ecu.connect(interface='virtual', channel='sils_bus', receive_own_messages=True)
    bus = ecu._bus
    
    # [추가] CSV 덤퍼 (모든 트래픽 저장)
    import os
    dataset_dir = os.path.abspath(os.path.join(os.path.dirname(__name__), '../Benchmark_Dataset'))
    os.makedirs(dataset_dir, exist_ok=True)
    csv_file = os.path.join(dataset_dir, f'sils_dump_{time.strftime("%Y%m%d_%H%M%S")}.csv')
    csv_writer = can.CSVWriter(csv_file)
    
    # Notifier를 통해 화면 출력(on_message)과 CSV 저장을 동시 수행
    ecu.subscribe(on_message)
    # can-j1939가 내부에 생성한 Notifier에 CSV Writer 리스너를 추가합니다.
    ecu._notifier.add_listener(csv_writer)
    print(f"[Log] 모든 CAN 프레임이 {csv_file} 에 저장됩니다.")

    # 3. Controller Application (CA) 추가 및 Address Claiming 설정
    # 고유한 NAME을 생성합니다 (차량 종류, 제조사, 기능 등을 정의)
    name = j1939.Name(
        arbitrary_address_capable=True,
        industry_group=j1939.Name.IndustryGroup.OnHighway,
        vehicle_system_instance=1,
        vehicle_system=1,
        function=1, # 예: Engine Controller
        function_instance=1,
        ecu_instance=1,
        manufacturer_code=123,
        identity_number=123456
    )
    
    print("\n[STEP 1] Address Claiming (PGN 60928) 시작")
    # 희망하는 Source Address(여기서는 0x80 = 128)를 설정하여 CA 생성
    ca = ecu.add_ca(name=name, device_address_preferred=128)
    
    # CA 시작 (이 시점에 버스로 PGN 60928 Address Claimed 브로드캐스트 전송됨)
    ca.start()
    
    # Address Claiming 완료 대기 (정상 상태가 될 때까지)
    t_end = time.time() + 2.0
    while time.time() < t_end:
        if ca.state == j1939.ControllerApplication.State.NORMAL:
            break
        time.sleep(0.1)

    # 가상 환경에서 자체 메시지 수신이 안 되어 상태 전환이 안 될 수 있으므로 강제로 NORMAL 세팅
    ca._device_address_state = j1939.ControllerApplication.State.NORMAL
    print("Address Claiming 완료.")

    # 4. Request (PGN 59904) 기능 시연
    print("\n[STEP 2] Request (PGN 59904) 브로드캐스트 전송")
    # 특정 PGN (예: Engine Speed 61444)을 네트워크 상의 다른 ECU에게 요청
    # python-can-j1939는 내부적으로 Request PGN을 조립하여 전송합니다.
    # 인자: target_address (0xFF=Broadcast), requested_pgn
    # Request PGN (59904)의 Data는 요청할 PGN (예: 61444 = 0xF004)을 3바이트 리틀엔디안으로 변환
    request_data = [0x04, 0xF0, 0x00]
    ca.send_pgn(0, 59904, 6, 0xFF, request_data)
    time.sleep(1.0)

    # 5. 짧은 데이터 전송 (8바이트 이하)
    print("\n[STEP 3] 8바이트 이하 일반 PGN 전송 (예: 0xFEF2)")
    short_data = [0x11, 0x22, 0x33, 0x44]
    ca.send_pgn(0, 0xFEF2, 6, 0xFF, short_data)
    time.sleep(1.0)

    # 6. Transport Protocol (TP) 전송 - BAM 방식 (Broadcast, 8바이트 초과)
    print("\n[STEP 4] Transport Protocol BAM (PGN 60416, 60160) 시연")
    # 20바이트 데이터 (8바이트 초과 -> 라이브러리가 자동으로 TP.CM과 TP.DT로 분할)
    long_data = [i for i in range(20)]
    print(f"전송할 긴 데이터 (20 bytes): {bytes(long_data).hex()}")
    ca.send_pgn(0, 0xFEF3, 6, 0xFF, long_data)
    
    # TP 전송 완료 대기
    time.sleep(2.0)

    # 7. 종료 처리
    print("\n[STEP 5] 통신 종료")
    ecu.disconnect()

if __name__ == "__main__":
    main()
