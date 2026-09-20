import numpy as np
import pytest

from tensor_ops import mac


def test_mac_unusual_shape_numerical():
    """Численный тест: проверяем вычисление на необычной 3D-форме."""
    shape = (1, 2, 5)

    a = np.arange(10, dtype=np.float64).reshape(shape)
    b = np.array(
        [
            [
                [2.0, -1.0, 0.5, 3.0, -2.0],
                [1.5, 2.0, -3.0, 0.25, 4.0],
            ]
        ],
        dtype=np.float64,
    )
    c = np.array(
        [
            [
                [1.0, 2.0, 3.0, 4.0, 5.0],
                [-1.0, -2.0, -3.0, -4.0, -5.0],
            ]
        ],
        dtype=np.float64,
    )

    # Ожидаемый ответ вычисляется независимо от C++ реализации.
    expected = a * b + c

    result = mac(a, b, c)

    assert result.shape == shape
    assert result.dtype == np.float64
    np.testing.assert_allclose(
        result,
        expected,
        rtol=1e-12,
        atol=1e-12,
    )


def test_mac_rejects_fortran_layout():
    """Негативный тест: Fortran-contiguous вход должен быть отклонён."""
    shape = (2, 3, 4)

    a = np.arange(24, dtype=np.float64).reshape(shape)
    b = np.asfortranarray(
        np.arange(24, dtype=np.float64).reshape(shape)
    )
    c = np.ones(shape, dtype=np.float64)

    # Убеждаемся, что тест действительно создал нужный layout.
    assert b.flags.f_contiguous
    assert not b.flags.c_contiguous

    with pytest.raises(ValueError):
        mac(a, b, c)


def test_mac_same_input_object_returns_independent_output():
    """
    Тест памяти: один и тот же ndarray разрешено передать
    как a, b и c, но результат должен быть новым массивом.
    """
    x = np.arange(24, dtype=np.float64).reshape(2, 3, 4)
    original = x.copy()

    # Здесь математически ожидаем x * x + x.
    expected = x * x + x

    result = mac(x, x, x)

    np.testing.assert_allclose(
        result,
        expected,
        rtol=1e-12,
        atol=1e-12,
    )

    # Функция не должна изменять вход.
    np.testing.assert_array_equal(x, original)

    # Результат не должен разделять память с входным массивом.
    assert not np.shares_memory(result, x)

    # Дополнительно изменяем result и убеждаемся,
    # что это никак не затронуло x.
    result[0, 0, 0] = 123456.0
    np.testing.assert_array_equal(x, original)