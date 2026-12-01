"""시퀀서 + 장비를 함께 돌리는 런타임.

    장비(MachineBackend) 1 ms 마다 step, 시퀀서 10 ms 마다 tick.
HMI 는 이 클래스의 command(), run_for(), state() 만 쓰면 된다.
"""
from typing import Callable

from software.firmware_sil.signals import FirmwareStatus, MachineBackend, Setpoint

from .recipe import Cmd
from .sequencer import ProcessSequencer, Step


class ProcessRuntime:
    def __init__(self, backend: MachineBackend, sequencer: ProcessSequencer, base_dt_s=0.001):
        self.backend = backend
        self.seq = sequencer
        self.base_dt_s = base_dt_s
        self.every = max(1, int(round(sequencer.cfg.period_s / base_dt_s)))
        self.t_s = 0.0
        self._k = 0
        self.sp = Setpoint()
        self.sensors = getattr(backend, "sensors", None)
        self.fw = FirmwareStatus()
        sequencer.inject_hook = backend.inject_fault
        sequencer.clear_hook = backend.clear_faults

    def command(self, cmd, arg=None):
        ok, msg = self.seq.command(Cmd(cmd), arg)
        if Cmd(cmd) == Cmd.RESET and ok:
            self.backend.reset_safety()            # 안전 릴레이 리셋 + 펌웨어 감시 래치 해제
        return ok, msg

    def step_once(self):
        if self._k % self.every == 0 and self.sensors is not None:
            self.sp = self.seq.tick(self.t_s, self.sensors, self.fw)
        self.sensors, self.fw = self.backend.step(self.base_dt_s, self.sp)
        self.t_s += self.base_dt_s
        self._k += 1

    def run_for(self, sim_s):
        for _ in range(int(round(sim_s / self.base_dt_s))):
            self.step_once()

    def run_until(self, pred: Callable[["ProcessRuntime"], bool], max_s, check_every_s=0.05):
        """pred(runtime) 가 참이 되거나 max_s 가 지날 때까지. 참이 되면 True."""
        n_check = max(1, int(round(check_every_s / self.base_dt_s)))
        for i in range(int(round(max_s / self.base_dt_s))):
            self.step_once()
            if i % n_check == 0 and pred(self):
                return True
        return pred(self)

    def until_step(self, *steps, max_s=600.0):
        names = {Step(s) for s in steps}
        return self.run_until(lambda rt: rt.seq.step in names, max_s)

    def skip_steady(self, max_s):
        """정상상태 유지 구간이면 최대 max_s 만큼 건너뛴다. 실제로 건너뛴 시간 [s] 을 돌려준다.

        유지 구간에서는 온도·하중·압력이 이미 일정하므로 1 ms 계산을 생략해도 결과가 같다.
        건너뛴 사실은 공정 로그에 이벤트로 남는다.
        """
        sec = min(max_s, self.seq.skippable_s())
        if sec < 1.0:
            return 0.0
        self.seq.skip(sec)
        self.t_s += sec
        plant = getattr(self.backend, "plant", None)
        if plant is not None:
            plant.t_s += sec
        return sec

    def state(self):
        return self.seq.state()
