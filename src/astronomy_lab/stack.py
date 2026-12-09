"""Integer-pixel shift-and-stack for preprocessed, registered residual frames."""
import numpy as np


def shift_stack(frames, offsets):
    """Align (dy, dx) offsets relative to a reference; return mean and coverage.

    Nonfinite pixels are excluded. No wraparound or interpolation is used.
    """
    frames = np.asarray(frames, dtype=np.float64)
    offsets = np.asarray(offsets)
    if frames.ndim != 3 or not all(frames.shape):
        raise ValueError("Expected nonempty (time, y, x) cube")
    if offsets.shape != (len(frames), 2) or offsets.dtype.kind not in "iu":
        raise ValueError("Expected one integer (dy, dx) pair per frame")
    _, h, w = frames.shape
    total = np.zeros((h, w))
    count = np.zeros((h, w), dtype=np.int64)
    for frame, (dy, dx) in zip(frames, offsets):
        dy, dx = int(dy), int(dx)
        if abs(dy) >= h or abs(dx) >= w:
            continue
        y0, y1 = max(0, -dy), min(h, h-dy)
        x0, x1 = max(0, -dx), min(w, w-dx)
        source = frame[y0+dy:y1+dy, x0+dx:x1+dx]
        valid = np.isfinite(source)
        total[y0:y1, x0:x1] += np.where(valid, source, 0)
        count[y0:y1, x0:x1] += valid
    mean = np.full((h, w), np.nan)
    np.divide(total, count, out=mean, where=count > 0)
    return mean, count
