"""decoder-backlog: real-time QEC decoding backlog and reaction-time planner."""
from .sim import Params, simulate, required_decode_time
__all__ = ["Params", "simulate", "required_decode_time"]
__version__ = "0.1.0"
