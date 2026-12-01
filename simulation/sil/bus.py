"""통신 지연 모델: 센서 패킷과 명령 패킷을 각각 n 틱 늦게 전달한다 (작업 14번).

실제 장비에서 제어기 ↔ 드라이브 · ADC 사이 EtherCAT/필드버스 지연에 해당.
총 루프 지연 = 센서 지연 + 명령 지연. 펌웨어는 플랜트가 돌려준 명령 번호로 왕복 지연을 잰다.
"""
from collections import deque


class Bus:
    def __init__(self, total_delay_s=0.005, dt_s=0.001, sensor_share=0.4):
        n = max(0, round(total_delay_s / dt_s))
        self.n_sensor = round(n * sensor_share)
        self.n_cmd = n - self.n_sensor
        self._s = deque(maxlen=self.n_sensor + 1)
        self._c = deque(maxlen=self.n_cmd + 1)

    def sensors(self, s):
        self._s.append(s)
        return self._s[0]

    def command(self, a):
        self._c.append(a)
        return self._c[0]
