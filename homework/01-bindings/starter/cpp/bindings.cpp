#include "kernel.h"
#include <pybind11/numpy.h>
#include <pybind11/pybind11.h>
#include <stdexcept>

namespace py = pybind11;

py::array mac(const py::array& a, const py::array& b, const py::array& c) {

    // Проверка на корректный dtype
    const py::dtype double_dtype = py::dtype::of<double>();

    if (!a.dtype().is(double_dtype) || !b.dtype().is(double_dtype) || !c.dtype().is(double_dtype)) {
        throw py::type_error("Arrays must have native-endian float64 dtype");
    }

    // Проверка на размерность
    if (a.ndim() != 3 || b.ndim() != 3 || b.ndim() != 3) {
        throw py::value_error("Arrays must be 3-dimensional");
    }

    // Проверка идентичность shape
    for (py::ssize_t axis = 0; axis < 3; ++axis) {
        if (a.shape(axis) != b.shape(axis) ||
            a.shape(axis) != c.shape(axis)) {
            throw py::value_error(
                "Arrays must have the same shape"
            );
        }
    }

    // Проверка на C_CONTIGUOUS
    if (!(a.flags() & py::array::c_style) || 
        !(b.flags() & py::array::c_style) || 
        !(c.flags() & py::array::c_style)) {
        throw py::value_error("Arrays must be C_CONTIGUOUS");
    }

    // Проверка на aligned выходы
    if (!a.attr("flags").attr("aligned").cast<bool>() || 
        !b.attr("flags").attr("aligned").cast<bool>() || 
        !c.attr("flags").attr("aligned").cast<bool>()) {
        throw py::value_error(
            "Arrays must be aligned"
        );
    }

    const py::buffer_info a_info = a.request();
    const py::buffer_info b_info = b.request();
    const py::buffer_info c_info = c.request();

    // Новый выходной массив аналогичного shape
    py::array_t<double> out(a_info.shape);

    py::buffer_info out_info = out.request();

    const auto* a_ptr = static_cast<const double*>(a_info.ptr);
    const auto* b_ptr = static_cast<const double*>(b_info.ptr);
    const auto* c_ptr = static_cast<const double*>(c_info.ptr);

    auto* out_ptr = static_cast<double*>(out_info.ptr);

    mac_kernel(a_ptr, b_ptr, c_ptr, out_ptr, static_cast<std::size_t>(a_info.size));

    return out;
}

PYBIND11_MODULE(_core, module) {
    module.doc() = "Elementwise operation on three 3D float64 arrays";

    module.def(
        "mac", 
        &mac,
        py::arg("a").noconvert(),
        py::arg("b").noconvert(),
        py::arg("c").noconvert()
    );
}
