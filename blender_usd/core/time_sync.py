"""
TimeSync - Utilities for synchronizing Blender frames with USD time codes.
"""

from pxr import Usd


def frame_to_time_code(frame: float) -> Usd.TimeCode:
    """Convert a Blender frame number to a USD TimeCode."""
    return Usd.TimeCode(frame)


def time_code_to_frame(time_code: Usd.TimeCode) -> float:
    """Convert a USD TimeCode to a Blender frame number."""
    return time_code.GetValue()
