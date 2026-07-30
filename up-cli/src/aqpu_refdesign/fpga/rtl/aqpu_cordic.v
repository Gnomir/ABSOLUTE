// AQPU CORDIC Engine — 16-stage pipelined sin/cos
// Used by AQPU.PHASE (4-cycle interface) and AQPU.COLLAPSE (ROM-assisted)
// Fixed-point: 32-bit Q2.30 for angles, Q1.31 for amplitudes
// CORDIC gain K_16 = 1.6467602799 → initial x = 1/K = 0.6073 = 32'h4DBA76D4 (Q1.31)
// Target: Lattice iCE40UP5K @ 48 MHz

`timescale 1ns/1ps

module aqpu_cordic #(
    parameter STAGES = 16,     // pipeline depth = STAGES cycles latency
    parameter WIDTH  = 32
) (
    input  wire             clk,
    input  wire             rst_n,
    // Rotation mode inputs
    input  wire [WIDTH-1:0] angle,       // Q2.30 angle in radians, range [-π/2, π/2]
    input  wire [WIDTH-1:0] amplitude,   // Q1.31 scale factor (multiply result by this)
    input  wire             valid_in,
    // Outputs: x = amp*cos(angle), y = amp*sin(angle)
    output reg  [WIDTH-1:0] cos_out,     // Q1.31
    output reg  [WIDTH-1:0] sin_out,     // Q1.31
    output reg              valid_out
);

// CORDIC atan table in Q2.30 (arctan(2^{-i}) × 2^30)
// i=0: arctan(1)    = π/4     = 843314856
// i=1: arctan(1/2)  = 0.46365 = 497779736
// i=2: arctan(1/4)  = 0.24498 = 263132437
// i=3: arctan(1/8)  = 0.12436 = 133533294
// i=4: arctan(1/16) = 0.06242 = 67012288
localparam signed [31:0] ATAN_TBL [0:15] = '{
    32'h3243F688, 32'h1DAC6704, 32'h0FB85695, 32'h07F5624E,
    32'h03FEAB76, 32'h01FF55B7, 32'h00FFEAB7, 32'h007FFFAB,
    32'h003FFFD5, 32'h001FFFF5, 32'h000FFFFF, 32'h00080000,
    32'h00040000, 32'h00020000, 32'h00010000, 32'h00008000
};

// 1/K_16 in Q1.31 = 0.6073 × 2^31 = 1303474116 = 0x4DBA76D4
localparam signed [31:0] INV_K = 32'h4DBA76D4;

// Pipeline registers: x, y, z per stage + valid
reg signed [WIDTH-1:0] px [0:STAGES];
reg signed [WIDTH-1:0] py [0:STAGES];
reg signed [WIDTH-1:0] pz [0:STAGES];
reg                    pv [0:STAGES];
reg        [WIDTH-1:0] pa [0:STAGES]; // amplitude pipeline

integer i;

// Stage 0 init: x = INV_K, y = 0, z = input angle
always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
        px[0] <= 0; py[0] <= 0; pz[0] <= 0; pv[0] <= 0; pa[0] <= 0;
    end else begin
        px[0] <= INV_K;
        py[0] <= 0;
        pz[0] <= $signed(angle);
        pv[0] <= valid_in;
        pa[0] <= amplitude;
    end
end

// CORDIC pipeline stages
genvar s;
generate
    for (s = 0; s < STAGES; s = s + 1) begin : cordic_stage
        wire signed [WIDTH-1:0] x_shift = px[s] >>> s;  // x >> s
        wire signed [WIDTH-1:0] y_shift = py[s] >>> s;  // y >> s
        wire                    d       = pz[s][WIDTH-1]; // sign of z (d=1 if z<0)

        always @(posedge clk or negedge rst_n) begin
            if (!rst_n) begin
                px[s+1] <= 0; py[s+1] <= 0; pz[s+1] <= 0;
                pv[s+1] <= 0; pa[s+1] <= 0;
            end else begin
                pv[s+1] <= pv[s];
                pa[s+1] <= pa[s];
                if (d) begin
                    // Rotate clockwise (z < 0)
                    px[s+1] <= px[s] + y_shift;
                    py[s+1] <= py[s] - x_shift;
                    pz[s+1] <= pz[s] + ATAN_TBL[s];
                end else begin
                    // Rotate counter-clockwise (z >= 0)
                    px[s+1] <= px[s] - y_shift;
                    py[s+1] <= py[s] + x_shift;
                    pz[s+1] <= pz[s] - ATAN_TBL[s];
                end
            end
        end
    end
endgenerate

// Scale by amplitude (Q1.31 × Q1.31 → keep high 32 bits)
wire signed [63:0] cos_scaled = $signed(px[STAGES]) * $signed(pa[STAGES]);
wire signed [63:0] sin_scaled = $signed(py[STAGES]) * $signed(pa[STAGES]);

always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
        cos_out   <= 0;
        sin_out   <= 0;
        valid_out <= 0;
    end else begin
        valid_out <= pv[STAGES];
        // Q1.31 × Q1.31 result is in bits [62:31]
        cos_out   <= cos_scaled[62:31];
        sin_out   <= sin_scaled[62:31];
    end
end

endmodule
