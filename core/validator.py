"""
core/validator.py
Validasi nilai sebelum ditulis ke PI.
"""

from core.logger import get_logger

logger = get_logger("validator")


class DataValidator:
    def __init__(self):
        self._prev_values = {}

    def validate(self, tag_config: dict, value: float) -> tuple[bool, str]:
        """
        Validasi nilai. Return (is_valid, reason).
        """
        pi_tag = tag_config["pi_tag"]

        # 1. Range check
        lo = tag_config.get("range_lo")
        hi = tag_config.get("range_hi")

        if lo is not None and value < lo:
            return False, f"Below range_lo ({value} < {lo})"
        if hi is not None and value > hi:
            return False, f"Above range_hi ({value} > {hi})"

        # 2. Rate of change / spike detection
        max_roc = tag_config.get("max_rate_of_change")
        prev = self._prev_values.get(pi_tag)
        if max_roc is not None and prev is not None:
            roc = abs(value - prev)
            if roc > max_roc:
                logger.warning(f"[Validator] Spike {pi_tag}: ROC={roc:.2f} > {max_roc}")
                return False, f"Spike detected (ROC={roc:.2f})"

        # Update prev
        self._prev_values[pi_tag] = value
        return True, "ok"
