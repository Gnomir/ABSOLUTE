// AQPU iCE40 Board Wrapper — iCE40-HX8K-B-EVN / iCE40UP5K-B-EVN
// Provides: SPI Ring interface + UART debug + PUF entropy capture
// Author: Mironov Mykhailo Viktorovych | RealityForge Ω-7 MAXIMA
// Target: Lattice iCE40HX8K or iCE40UP5K @ 48 MHz (PLL from 12 MHz crystal)

`timescale 1ns/1ps

module ice40_wrapper (
    // Board clocks
    input  wire CLK,          // 12 MHz crystal (iCE40-HX8K-B-EVN J3)

    // SPI Ring interface (CPOL=0 CPHA=0, 12 MHz)
    input  wire SPI_SCK,      // SPI clock from ring master
    input  wire SPI_MOSI,     // Data in (from previous ring node)
    output wire SPI_MISO,     // Data out (to next ring node)
    input  wire SPI_CS_N,     // Active-low chip select

    // UART debug (115200 8N1)
    input  wire UART_RX,      // UART receive
    output wire UART_TX,      // UART transmit

    // DAC output (16-bit PWM Δ-Σ)
    output wire DAC_PWM,      // Σ-Δ modulated output → RC filter → analog

    // Status LEDs (iCE40-HX8K-B-EVN D1-D8)
    output wire [7:0] LED,

    // PUF entropy (connect to floating SRAM pins or ring oscillator)
    input  wire PUF_ENTROPY,  // Analog noise input (1-bit digital sample)

    // Reset button
    input  wire BTN_N         // Active-low reset button
);

// ─── PLL: 12 MHz → 48 MHz ────────────────────────────────────────────────────
wire clk_48;
wire pll_locked;

// iCE40 SB_PLL40_CORE primitive
SB_PLL40_CORE #(
    .FEEDBACK_PATH("SIMPLE"),
    .DIVR(4'b0000),    // DIVR = 0 → reference = 12 MHz
    .DIVF(7'b0111111), // DIVF = 63 → VCO = 12 × (63+1) = 768 MHz
    .DIVQ(3'b100),     // DIVQ = 4 → output = 768/16 = 48 MHz
    .FILTER_RANGE(3'b001)
) pll_inst (
    .REFERENCECLK(CLK),
    .PLLOUTCORE  (clk_48),
    .LOCK        (pll_locked),
    .RESETB      (1'b1),
    .BYPASS      (1'b0)
);

wire rst_n = pll_locked && BTN_N;

// ─── PUF Seed Capture (SRAM startup entropy) ──────────────────────────────────
// Shift in 32 bits of PUF_ENTROPY on first 32 clock edges after reset
reg [31:0] puf_seed;
reg [5:0]  puf_bit_cnt;
reg        puf_ready;

always @(posedge clk_48 or negedge rst_n) begin
    if (!rst_n) begin
        puf_seed    <= 32'hDEAD_BEEF; // default before capture
        puf_bit_cnt <= 0;
        puf_ready   <= 0;
    end else if (!puf_ready) begin
        puf_seed    <= {puf_seed[30:0], PUF_ENTROPY};
        puf_bit_cnt <= puf_bit_cnt + 1;
        if (puf_bit_cnt == 31) puf_ready <= 1;
    end
end

// ─── SPI Ring Receiver ────────────────────────────────────────────────────────
// Frame format (256-bit = 32 bytes):
//   [31:0]   Magic "AQPU" = 0x41515055
//   [39:32]  Frame Type: 0x01=TASK 0x02=RESULT 0x03=HEARTBEAT
//   [47:40]  Node ID [0-254]
//   [63:48]  Payload length [0-248]
//   [295:64] Payload (up to 29 bytes shown, actual up to 248)
//   [327:296] CRC32-FNV1a (placeholder)

reg [255:0] spi_rx_buf;
reg [7:0]   spi_bit_cnt;
reg         spi_frame_ready;
reg [255:0] spi_frame;

always @(posedge SPI_SCK or negedge rst_n) begin
    if (!rst_n) begin
        spi_rx_buf   <= 0;
        spi_bit_cnt  <= 0;
        spi_frame_ready <= 0;
    end else if (!SPI_CS_N) begin
        spi_rx_buf  <= {spi_rx_buf[254:0], SPI_MOSI};
        spi_bit_cnt <= spi_bit_cnt + 1;
        if (spi_bit_cnt == 255) begin
            spi_frame       <= {spi_rx_buf[254:0], SPI_MOSI};
            spi_frame_ready <= 1;
        end else begin
            spi_frame_ready <= 0;
        end
    end
end

// ─── SPI Ring Transmitter (loopback + forward) ────────────────────────────────
reg [255:0] spi_tx_buf;
reg         spi_tx_active;

assign SPI_MISO = spi_tx_active ? spi_tx_buf[255] : 1'b1;

// ─── AQPU Coprocessor Instantiation ──────────────────────────────────────────
reg  [31:0] aqpu_instr;
reg  [31:0] aqpu_rs1, aqpu_rs2;
reg         aqpu_valid_in;
wire [31:0] aqpu_rd, aqpu_rd1;
wire        aqpu_valid_out;
wire [15:0] aqpu_dac;
wire [31:0] aqpu_cycles;

aqpu_top u_aqpu (
    .clk         (clk_48),
    .rst_n       (rst_n),
    .instr       (aqpu_instr),
    .rs1_data    (aqpu_rs1),
    .rs2_data    (aqpu_rs2),
    .valid_in    (aqpu_valid_in),
    .rd_data     (aqpu_rd),
    .rd1_data    (aqpu_rd1),
    .valid_out   (aqpu_valid_out),
    .dac_out     (aqpu_dac),
    .cycle_count (aqpu_cycles)
);

// ─── Σ-Δ DAC Modulator (16-bit → 1-bit PWM stream) ───────────────────────────
reg [16:0] delta_acc; // 17-bit accumulator (1 overflow bit + 16 data bits)

always @(posedge clk_48 or negedge rst_n) begin
    if (!rst_n)
        delta_acc <= 0;
    else
        delta_acc <= delta_acc[15:0] + aqpu_dac; // Δ accumulate
end

assign DAC_PWM = delta_acc[16]; // MSB = Σ-Δ output

// ─── Frame Dispatcher: SPI → AQPU command ────────────────────────────────────
// When a valid SPI frame arrives with Frame Type = TASK (0x01):
//   Payload[31:0]  = AQPU instruction word
//   Payload[63:32] = rs1 operand
//   Payload[95:64] = rs2 operand
localparam [31:0] AQPU_MAGIC = 32'h41515055; // "AQPU"
localparam [7:0]  FRAME_TASK = 8'h01;
localparam [7:0]  FRAME_RESULT = 8'h02;

always @(posedge clk_48 or negedge rst_n) begin
    if (!rst_n) begin
        aqpu_instr    <= 0;
        aqpu_rs1      <= 0;
        aqpu_rs2      <= 0;
        aqpu_valid_in <= 0;
    end else begin
        aqpu_valid_in <= 0;
        if (spi_frame_ready &&
            spi_frame[255:224] == AQPU_MAGIC &&
            spi_frame[215:208] == FRAME_TASK) begin
            aqpu_instr    <= spi_frame[191:160]; // payload[31:0]
            aqpu_rs1      <= spi_frame[159:128]; // payload[63:32]
            aqpu_rs2      <= spi_frame[127:96];  // payload[95:64]
            aqpu_valid_in <= 1;
        end
    end
end

// ─── Result → SPI TX (forward to next ring node) ─────────────────────────────
always @(posedge clk_48 or negedge rst_n) begin
    if (!rst_n) begin
        spi_tx_buf    <= 0;
        spi_tx_active <= 0;
    end else if (aqpu_valid_out) begin
        // Build RESULT frame: Magic + 0x02 + rd + rd1 + cycles
        spi_tx_buf <= {AQPU_MAGIC, 32'h00000200, aqpu_rd, aqpu_rd1, aqpu_cycles, 128'h0};
        spi_tx_active <= 1;
    end
end

// ─── LED Status ───────────────────────────────────────────────────────────────
assign LED[0] = puf_ready;         // PUF initialized
assign LED[1] = aqpu_valid_in;     // AQPU command active
assign LED[2] = aqpu_valid_out;    // AQPU result ready
assign LED[3] = spi_frame_ready;   // SPI frame received
assign LED[4] = DAC_PWM;           // DAC activity
assign LED[5] = pll_locked;        // PLL locked
assign LED[6] = aqpu_cycles[0];    // Cycle counter LSB (blink)
assign LED[7] = ~rst_n;            // Reset indicator

// ─── UART TX (debug: send AQPU result as hex) ─────────────────────────────────
// Minimal UART — sends ASCII hex of rd_data at 115200 baud
// Baud divisor for 48 MHz: 48000000/115200 = 416.67 → 417
localparam BAUD_DIV = 417;
reg [9:0]  uart_div_cnt;
reg [9:0]  uart_tx_shift;
reg [3:0]  uart_bit_cnt;
reg        uart_tx_busy;

assign UART_TX = uart_tx_busy ? uart_tx_shift[0] : 1'b1;

always @(posedge clk_48 or negedge rst_n) begin
    if (!rst_n) begin
        uart_div_cnt  <= 0;
        uart_tx_shift <= 10'h3FF; // idle = all 1s
        uart_bit_cnt  <= 0;
        uart_tx_busy  <= 0;
    end else if (!uart_tx_busy && aqpu_valid_out) begin
        // Start bit + 8 data bits + stop bit = 10 bits
        uart_tx_shift <= {1'b1, aqpu_rd[7:0], 1'b0}; // start:data:stop
        uart_tx_busy  <= 1;
        uart_bit_cnt  <= 0;
        uart_div_cnt  <= 0;
    end else if (uart_tx_busy) begin
        uart_div_cnt <= uart_div_cnt + 1;
        if (uart_div_cnt == BAUD_DIV) begin
            uart_div_cnt  <= 0;
            uart_tx_shift <= {1'b1, uart_tx_shift[9:1]};
            uart_bit_cnt  <= uart_bit_cnt + 1;
            if (uart_bit_cnt == 9) uart_tx_busy <= 0;
        end
    end
end

endmodule
