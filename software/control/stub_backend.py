"""임시 대역 장비 (StubBackend) — SIL 펌웨어가 완성될 때까지 시퀀서·HMI 시험용.

고민수가 만드는 SIL 펌웨어(software/firmware_sil)가 완성되면 같은 MachineBackend 모양의
SilBackend 로 바꿔 끼운다. 여기 있는 '펌웨어' 부분은 최소 기능만 한다:
    모드별로 4번에서 만든 하중·온도 루프를 부르고, 플랜트를 1 ms 씩 진행.
고정 주기 스케줄링, 통신 지연, 주기 초과 감지, HW 인터록 처리 상세는 SIL 펌웨어 몫.
"""
import numpy as np

from simulation.digital_twin.plant import Plant
from software.firmware_sil.signals import (Actuators, FirmwareStatus, MachineBackend, Mode,
                                           Sensors, Setpoint)

from .controllers import PID, Limits
from .loops import ForceLoop, TemperatureLoop


class StubBackend(MachineBackend):
    POS_KP = 20.0            # POSITION 모드 위치 루프 이득 [1/s]
    V_MAX_MM_S = 20.0
    SAFE_RETRACT_MM = 0.5

    def __init__(self, plant: Plant = None, seed=0):
        self.plant = plant or Plant(seed=seed)
        self.force_loop = ForceLoop()
        self.temp_loop = TemperatureLoop()
        self.chuck_pid = PID(30.0, 0.5, 0.0, 0.01, Limits(0.0, 1.0 * 600))
        self._k = 0
        self._mode = Mode.IDLE
        self._temp_on = False
        self._chuck_on = False
        self._safe_z = None
        self._duty = 0.0
        self._chuck_duty = 0.0
        self.sensors: Sensors = self.plant.sensors

    def inject_fault(self, name):
        self.plant.inject_fault(name)

    def clear_faults(self):
        self.plant.clear_faults()

    def reset_safety(self):
        return self.plant.reset_safety()

    def step(self, dt_s: float, sp: Setpoint):
        s = self.sensors
        mode = sp.mode
        if mode != self._mode:                      # 모드 전환: 범프리스
            if mode == Mode.FORCE_CTRL:
                self.force_loop.reset(s.loadcell_n)
            if mode == Mode.SAFE:
                self._safe_z = max(0.0, s.z_enc_mm - self.SAFE_RETRACT_MM)
            self._mode = mode

        heater_wanted = sp.t_set_c is not None and mode != Mode.SAFE and mode != Mode.IDLE
        if heater_wanted and not self._temp_on:
            self.temp_loop.reset(s.tc_tool_c)
        self._temp_on = heater_wanted
        chuck_wanted = sp.t_chuck_set_c is not None and mode not in (Mode.SAFE, Mode.IDLE)
        if chuck_wanted and not self._chuck_on:
            self.chuck_pid.reset()
        self._chuck_on = chuck_wanted

        if self._k % 10 == 0:                       # 10 ms: 온도
            self._duty = self.temp_loop.update(sp.t_set_c, s.tc_tool_c) if self._temp_on else 0.0
            self._chuck_duty = (self.chuck_pid.update(sp.t_chuck_set_c, s.tc_chuck_c) / 600
                                if self._chuck_on else 0.0)

        if mode == Mode.FORCE_CTRL:                 # 1 ms: 하중
            v = self.force_loop.update(sp.force_set_n, s.loadcell_n) * 1000
        elif mode == Mode.POSITION:
            v = float(np.clip(self.POS_KP * (sp.z_set_mm - s.z_enc_mm), -self.V_MAX_MM_S, self.V_MAX_MM_S))
        elif mode == Mode.SAFE:
            v = float(np.clip(self.POS_KP * (self._safe_z - s.z_enc_mm), -5.0, 5.0))
        else:
            v = 0.0

        act = Actuators(
            heater_duty=self._duty, chuck_heater_duty=self._chuck_duty, z_vel_cmd_mm_s=v,
            gas_mode=sp.gas_mode, pump_on=sp.pump_on,
            coolant_n2_on=sp.coolant_n2_on or mode == Mode.SAFE,
            camera_in=sp.camera_in and mode != Mode.SAFE,
            sto_active=not self.plant.relay_ok)
        self.sensors = self.plant.step(dt_s, act)
        self._k += 1
        fw = FirmwareStatus(mode=mode, hw_heater_cut=not self.plant.relay_ok,
                            sto_active=act.sto_active, hw_trips=self.plant.hw_trips())
        return self.sensors, fw
