# AQPU FPGA Build System — Lattice iCE40 (Yosys + nextpnr + IceStorm)
# Author: Mironov Mykhailo Viktorovych | RealityForge Ω-7 MAXIMA
#
# Tools required (open-source, all free):
#   yosys     — https://github.com/YosysHQ/yosys
#   nextpnr   — https://github.com/YosysHQ/nextpnr
#   icestorm  — https://github.com/YosysHQ/icestorm (icepack, iceprog)
#   iverilog  — http://iverilog.icarus.com (for simulation)
#   gtkwave   — http://gtkwave.sourceforge.net (for waveform viewing)
#
# Install on Ubuntu/Debian:
#   apt install yosys nextpnr-ice40 icestorm iverilog gtkwave
# Install on Windows:
#   OSS CAD Suite: https://github.com/YosysHQ/oss-cad-suite-build/releases

BOARD    ?= hx8k     # hx8k or up5k
PACKAGE  ?= ct256    # ct256 for HX8K, sg48 for UP5K
FREQ     ?= 48       # MHz

TOP      = ice40_wrapper
RTL_DIR  = rtl
SIM_DIR  = sim
SYN_DIR  = syn

RTL_SRC  = $(RTL_DIR)/aqpu_decoder.v \
           $(RTL_DIR)/aqpu_cordic.v \
           $(RTL_DIR)/aqpu_fma.v \
           $(RTL_DIR)/aqpu_logred.v \
           $(RTL_DIR)/aqpu_top.v \
           $(RTL_DIR)/ice40_wrapper.v

.PHONY: all sim synth pnr pack prog clean help

all: pack

# ─── Generate ROM data ────────────────────────────────────────────────────────
collapse_rom.hex exp_lut.hex: gen_collapse_rom.py
	python gen_collapse_rom.py

# ─── Simulation ───────────────────────────────────────────────────────────────
sim: collapse_rom.hex exp_lut.hex
	iverilog -g2012 -DSIMULATION \
	  -I$(RTL_DIR) \
	  -o $(SIM_DIR)/aqpu_tb.out \
	  $(SIM_DIR)/aqpu_tb.v
	cd $(SIM_DIR) && vvp aqpu_tb.out
	@echo "Open waveform: gtkwave $(SIM_DIR)/aqpu_tb.vcd"

waves: sim
	gtkwave $(SIM_DIR)/aqpu_tb.vcd &

# ─── Synthesis ────────────────────────────────────────────────────────────────
synth: collapse_rom.hex exp_lut.hex $(SYN_DIR)/synth.ys $(RTL_SRC)
	cd $(SYN_DIR) && yosys synth.ys 2>&1 | tee synth.log
	@echo "Synthesis complete. Check syn/synth.log for resource usage."

# ─── Place and Route ──────────────────────────────────────────────────────────
pnr: synth
	nextpnr-ice40 \
	  --$(BOARD) \
	  --package $(PACKAGE) \
	  --freq $(FREQ) \
	  --json $(SYN_DIR)/aqpu_ice40_synth.json \
	  --pcf $(SYN_DIR)/ice40hx8k.pcf \
	  --asc $(SYN_DIR)/aqpu_ice40.asc \
	  --log $(SYN_DIR)/pnr.log \
	  2>&1 | tee $(SYN_DIR)/pnr_stdout.log
	@echo "PnR complete. Check syn/pnr.log for timing report."

# ─── Pack bitstream ───────────────────────────────────────────────────────────
pack: pnr
	icepack $(SYN_DIR)/aqpu_ice40.asc $(SYN_DIR)/aqpu_ice40.bin
	@ls -lh $(SYN_DIR)/aqpu_ice40.bin
	@echo "Bitstream ready: syn/aqpu_ice40.bin"

# ─── Program FPGA (via USB) ───────────────────────────────────────────────────
prog: pack
	iceprog -S $(SYN_DIR)/aqpu_ice40.bin
	@echo "FPGA programmed. Check LEDs — LED[5] should be ON (PLL locked)."

# ─── Python functional tests ──────────────────────────────────────────────────
test:
	python -m pytest ../../tests/test_aqpu_fpga.py -v --tb=short
	@echo "FPGA functional tests complete."

# ─── Clean ────────────────────────────────────────────────────────────────────
clean:
	rm -f $(SIM_DIR)/aqpu_tb.out $(SIM_DIR)/aqpu_tb.vcd
	rm -f $(SYN_DIR)/aqpu_ice40.json $(SYN_DIR)/aqpu_ice40.blif
	rm -f $(SYN_DIR)/aqpu_ice40_synth.json $(SYN_DIR)/aqpu_ice40_synth.v
	rm -f $(SYN_DIR)/aqpu_ice40.asc $(SYN_DIR)/aqpu_ice40.bin
	rm -f $(SYN_DIR)/*.log
	rm -f collapse_rom.hex exp_lut.hex

help:
	@echo "AQPU iCE40 FPGA Build"
	@echo "  make sim     — Simulate with iverilog + vvp"
	@echo "  make waves   — Open GTKWave waveform viewer"
	@echo "  make synth   — Synthesize with Yosys"
	@echo "  make pnr     — Place and route with nextpnr"
	@echo "  make pack    — Pack bitstream with icepack"
	@echo "  make prog    — Program FPGA via USB (iceprog)"
	@echo "  make test    — Run Python FPGA functional tests"
	@echo "  make clean   — Remove build artifacts"
	@echo ""
	@echo "  BOARD=$(BOARD) PACKAGE=$(PACKAGE) FREQ=$(FREQ)"
