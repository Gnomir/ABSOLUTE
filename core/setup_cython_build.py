"""
Setup script for compiling Cython bridge with C++ support
"""
from distutils.core import setup
from distutils.extension import Extension
from Cython.Build import cythonize
import numpy
import os

# MSVC is located by setuptools itself (vswhere); the former os.system(vcvars64.bat)
# call ran in a throwaway child shell and hardcoded a VS install path of the old machine.

# Define extension with C++ language
extensions = [
    Extension(
        "bridge_cython",
        sources=["bridge_cython.pyx"],
        include_dirs=[numpy.get_include()],
        language="c++",  # CRITICAL: Enable C++ mode
        extra_compile_args=["/std:c++17", "/O2"],
        extra_link_args=[],
    )
]

setup(
    name="bridge_cython",
    ext_modules=cythonize(
        extensions,
        language_level=3,
        annotate=True,  # Generate .html annotation file
    ),
    script_args=['build_ext', '--inplace'],
)

print("\n[PASS] Compilation complete!")
