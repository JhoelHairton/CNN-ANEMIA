"""Tests del modulo de reproducibilidad."""
import os
import random

import numpy as np

from src.utils import SEED, fix_seeds


def test_seed_default_returns_42():
    assert fix_seeds() == 42


def test_seed_custom():
    assert fix_seeds(123) == 123


def test_pythonhashseed_set():
    fix_seeds()
    assert os.environ["PYTHONHASHSEED"] == "42"


def test_random_module_reproducible():
    fix_seeds()
    a = [random.random() for _ in range(5)]
    fix_seeds()
    b = [random.random() for _ in range(5)]
    assert a == b


def test_numpy_reproducible():
    fix_seeds()
    a = np.random.rand(10)
    fix_seeds()
    b = np.random.rand(10)
    np.testing.assert_array_equal(a, b)


def test_seed_constant_value():
    assert SEED == 42, "La semilla global no debe cambiar; ver Protocolo Reproducibilidad PPI sec 11"
