"""Spatial block cross-validation.

Neighbouring cells are nearly identical, so random train/test splits leak
information and overstate accuracy. Instead, the area is cut into square
blocks and whole blocks are held out together.
"""

from __future__ import annotations

import numpy as np

from zamex.grid import Grid


def block_ids(grid: Grid, block_size_m: float) -> np.ndarray:
    """Integer block id for every cell (rows, cols)."""
    nb = max(1, int(round(block_size_m / grid.res)))
    rows, cols = np.indices(grid.shape)
    n_bx = -(-grid.width // nb)
    return (rows // nb) * n_bx + (cols // nb)


def assign_folds(blocks: np.ndarray, y: np.ndarray, n_folds: int, rng: np.random.Generator) -> np.ndarray:
    """Fold number per cell; all cells of a block share a fold.

    Blocks holding positives are dealt out round-robin first, so every fold
    gets some positives to test on.
    """
    blocks = np.asarray(blocks)
    uniq = np.unique(blocks)
    pos_blocks = np.unique(blocks[np.asarray(y) == 1])
    other = np.setdiff1d(uniq, pos_blocks)
    fold_of: dict[int, int] = {}
    for group in (pos_blocks, other):
        for i, b in enumerate(rng.permutation(group)):
            fold_of[int(b)] = i % n_folds
    fold_by_uniq = np.array([fold_of[int(b)] for b in uniq])
    return fold_by_uniq[np.searchsorted(uniq, blocks)]
