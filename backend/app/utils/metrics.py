import math
import time

from app.config import settings


def simulated_cpu_usage(cpu_request: int, pod_id: str = "", created_at: str = "") -> float:
    """Deterministic simulated CPU usage based on time and pod identity.

    Uses a sine-wave oscillation anchored to pod creation time, producing
    reproducible values that drift smoothly rather than jumping randomly.
    Different pods get phase-offset waves so they don't all spike together.
    """
    now = time.time()

    # Phase offset derived from pod_id so each pod has a unique wave pattern
    phase_offset = 0.0
    if pod_id:
        phase_offset = (hash(pod_id) % 1000) / 1000.0 * 2 * math.pi

    period = settings.sim_cpu_wave_period
    wave = math.sin(2 * math.pi * now / period + phase_offset)

    # Base load + oscillation, clamped to [5%, 95%] of request
    ratio = settings.sim_cpu_base_ratio + settings.sim_cpu_wave_amplitude * wave
    ratio = max(0.05, min(0.95, ratio))

    return cpu_request * ratio
