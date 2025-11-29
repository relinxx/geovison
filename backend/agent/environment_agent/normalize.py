"""
This module provides a utility function to normalize suitability scores
so that each row sums to 1, making them interpretable as probabilities
or relative suitability distributions.
"""
import logging
from typing import List, Union

import numpy as np

logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")


def normalize_suitability_scores(
    scores: Union[np.ndarray, List[List[float]]],
    axis: int = 1,
    epsilon: float = 1e-10,
) -> np.ndarray:
    """

    Parameters
    ----------
    scores : Union[np.ndarray, List[List[float]]]
        Suitability scores as numpy array or list of lists.
        Shape: (n_samples, n_targets) where n_targets = 4
        (residential, commercial, industrial, green)
    axis : int
        Axis along which to normalize (default: 1 for row-wise normalization)
    epsilon : float
        Small value to avoid division by zero (default: 1e-10)

    Returns
    -------
    np.ndarray
        Normalized scores where each row sums to 1.
        Shape: (n_samples, n_targets)

    Examples
    --------
    >>> scores = np.array([[0.5, 0.3, 0.2, 0.1], [0.8, 0.4, 0.2, 0.1]])
    >>> normalized = normalize_suitability_scores(scores)
    >>> # Result: [[0.45, 0.27, 0.18, 0.09], [0.53, 0.27, 0.13, 0.07]]
    >>> # Each row now sums to 1.0

    >>> scores_list = [[0.5, 0.3, 0.2], [0.8, 0.4, 0.2]]
    >>> normalized = normalize_suitability_scores(scores_list)
    >>> # Returns numpy array with normalized values
    """
    # Convert to numpy array if needed
    if isinstance(scores, list):
        scores = np.array(scores)

    if not isinstance(scores, np.ndarray):
        raise TypeError(
            f"scores must be numpy array or list of lists, got {type(scores)}"
        )

    if scores.ndim != 2:
        raise ValueError(
            f"scores must be 2D array (n_samples, n_targets), got shape {scores.shape}"
        )

    # Calculate row sums
    row_sums = scores.sum(axis=axis, keepdims=True)

    # Handle zero sums (avoid division by zero)
    # If a row sums to zero, set it to uniform distribution
    zero_mask = row_sums.flatten() == 0
    if zero_mask.any():
        logging.warning(
            f"Found {zero_mask.sum()} rows with zero sum. Setting to uniform distribution."
        )
        # Set zero-sum rows to uniform distribution (1/n_targets for each target)
        n_targets = scores.shape[1]
        scores[zero_mask] = 1.0 / n_targets
        row_sums = scores.sum(axis=axis, keepdims=True)

    # Normalize: divide each row by its sum
    # Add epsilon to avoid numerical issues
    row_sums = row_sums + epsilon
    normalized = scores / row_sums

    # Verify normalization (for debugging)
    if logging.getLogger().level <= logging.DEBUG:
        actual_sums = normalized.sum(axis=axis)
        if not np.allclose(actual_sums, 1.0, atol=1e-6):
            logging.warning(
                f"Normalization may have issues. Row sums: min={actual_sums.min():.6f}, "
                f"max={actual_sums.max():.6f}, mean={actual_sums.mean():.6f}"
            )

    return normalized


def normalize_scores_in_place(scores: np.ndarray, axis: int = 1) -> None:
    """
    Normalize scores in-place (modifies the input array).

    Parameters
    ----------
    scores : np.ndarray
        Suitability scores array to normalize in-place
    axis : int
        Axis along which to normalize (default: 1 for row-wise)
    """
    row_sums = scores.sum(axis=axis, keepdims=True)
    zero_mask = row_sums.flatten() == 0

    if zero_mask.any():
        n_targets = scores.shape[1]
        scores[zero_mask] = 1.0 / n_targets
        row_sums = scores.sum(axis=axis, keepdims=True)

    row_sums[row_sums == 0] = 1.0  # Avoid division by zero
    scores /= row_sums

