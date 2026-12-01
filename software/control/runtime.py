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

    def command(self, cmd, arg=None):
        ok, msg = self.seq.command(Cmd(cmd), arg)
        if Cmd(cmd) == Cmd.RESET and ok:
            self.backend.clear_faults()
            self.backend.reset_safety()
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

    def state(self):
        return self.seq.state()
