"""Potential-field derivatives for magnetics and gravity.

The horizontal gradient is a per-cell stencil, so it runs in Rust. The
vertical derivative is a Fourier-domain filter; NumPy's FFT (pocketfft, in C)
is already as fast as anything we would write, so it stays in Python.
"""

from __future__ import annotations

import numpy as np

from zamex import kernels


def _fill_nan(arr: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    nan = ~np.isfinite(arr)
    if nan.all():
        raise ValueError("grid has no finite values")
    filled = arr.copy()
    filled[nan] = np.nanmean(arr)
    return filled, nan


def vertical_derivative(arr: np.ndarray, cell_size: float) -> np.ndarray:
    """First vertical derivative via the |k| filter, with mirror padding to
    limit edge ringing. Gaps are mean-filled for the FFT and NaN again after."""
    filled, nan = _fill_nan(np.asarray(arr, dtype=np.float64))
    h, w = filled.shape
    ph, pw = max(h // 4, 1), max(w // 4, 1)
    padded = np.pad(filled - filled.mean(), ((ph, ph), (pw, pw)), mode="reflect")
    ky = 2 * np.pi * np.fft.fftfreq(padded.shape[0], d=cell_size)
    kx = 2 * np.pi * np.fft.fftfreq(padded.shape[1], d=cell_size)
    k = np.sqrt(kx[None, :] ** 2 + ky[:, None] ** 2)
    vdr = np.real(np.fft.ifft2(np.fft.fft2(padded) * k))[ph:ph + h, pw:pw + w]
    vdr[nan] = np.nan
    return vdr


def tilt_derivative(arr: np.ndarray, cell_size: float) -> np.ndarray:
    """Tilt angle (radians, -pi/2..pi/2): arctan(VDR / HGM). Balances strong and
    weak magnetic sources; the zero contour tracks source edges."""
    arr = np.asarray(arr, dtype=np.float64)
    vdr = vertical_derivative(arr, cell_size)
    hgm = kernels.horizontal_gradient(_fill_nan(arr)[0], cell_size)
    tilt = np.arctan2(vdr, hgm)
    tilt[~np.isfinite(arr)] = np.nan
    return tilt
