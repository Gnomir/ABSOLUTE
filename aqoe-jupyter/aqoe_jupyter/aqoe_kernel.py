#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
aqoe_kernel.py — Jupyter kernel wrapper for AQOE
Registers aqoe_jupyter as a named Jupyter kernel with AQOE magic pre-loaded.
Language: python (proxies to standard IPython + auto-loads AQOE extension)
"""
try:
    from ipykernel.ipkernel import IPythonKernel
    from ipykernel.kernelapp import IPKernelApp
    _IPYKERNEL_AVAILABLE = True
except ImportError:
    _IPYKERNEL_AVAILABLE = False
    IPythonKernel = object
    IPKernelApp   = object


class AqoeKernel(IPythonKernel):
    """IPython kernel with AQOE magic pre-loaded at startup."""

    implementation         = "AQOE"
    implementation_version = "1.0.0"
    language               = "python"
    language_version       = "3.8+"
    language_info = {
        "name":            "python",
        "mimetype":        "text/x-python",
        "file_extension":  ".py",
        "codemirror_mode": {"name": "ipython", "version": 3},
    }
    banner = (
        "AQOE Jupyter Kernel — O(1) Analytical Amplitude Engine\n"
        "Author: Mironov Mykhailo Viktorovych | RealityForge Ω-7 MAXIMA\n"
        "\n"
        "Run %aqoe_connect --base_url http://localhost:8000 to start.\n"
        "Available magics: %aqoe_connect  %aqoe_compute  %%aqoe_screen\n"
        "                  %aqoe_benchmark  %aqoe_certify  %aqoe_cite"
    )

    def start(self):
        super().start()
        try:
            self.shell.run_line_magic("load_ext", "aqoe_jupyter")
        except Exception:
            pass  # graceful: magic still loadable manually


# Kernel spec (install via: python -m ipykernel install --name aqoe_jupyter)
KERNEL_SPEC = {
    "argv":         ["python", "-m", "aqoe_jupyter.aqoe_kernel", "-f", "{connection_file}"],
    "display_name": "AQOE (Python 3)",
    "language":     "python",
    "metadata": {
        "debugger": False,
    },
}


def main():
    if not _IPYKERNEL_AVAILABLE:
        print("ERROR: ipykernel not installed. Run: pip install ipykernel", flush=True)
        raise SystemExit(1)
    IPKernelApp.launch_instance(kernel_class=AqoeKernel)


if __name__ == "__main__":
    main()
