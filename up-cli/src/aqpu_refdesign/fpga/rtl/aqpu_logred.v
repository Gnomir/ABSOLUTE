// AQPU Log-Sum-Exp Reducer — 8-stage pipelined
// AQPU.LOGRED: rd = log(Σ exp(mem[rs1 + i])) for i in [0, N_entries)
// Numerically stable: max-subtraction trick
// For FPGA prototype: operates on 4 entries (expandable via rs2 parameter)
// Fixed-point: Q8.24 for log-domain values (range [-128, 128))
// Target: Lattice iCE40UP5K @ 48 MHz

`timescale 1ns/1ps

module aqpu_logred #(
    parameter N_ENTRIES = 4  // number of log-amplitude inputs
) (
    input  wire        clk,
    input  wire        rst_n,
    // Log-amplitude inputs (Q8.24 format)
    input  wire [31:0] log_amp_0,
    input  wire [31:0] log_amp_1,
    input  wire [31:0] log_amp_2,
    input  wire [31:0] log_amp_3,
    input  wire        valid_in,
    output reg  [31:0] result,     // Q8.24 log-sum-exp result
    output reg         valid_out
);

// Log-sum-exp via max-subtraction:
//   max_val = max(inputs)
//   result  = max_val + log(Σ exp(x_i - max_val))
//
// For FPGA: approximate exp() using a piecewise linear LUT
// LUT maps fractional part of x in [-8, 0] → exp(x) in [e^{-8}, 1] ≈ [0.000335, 1.0]
// Input: 8-bit index (fractional bits [26:19] of Q8.24 difference)
// Output: Q0.32 value in [0, 1]

// exp(-x) LUT: 256 entries, x in [0, 8), step 8/256 = 0.03125
// exp(0) = 1.0 → 32'hFFFFFFFF
// exp(-8) = 0.000335 → 32'h00057DA3
// Values precomputed for piecewise linear approximation
// (For synthesis, this maps to iCE40 4Kbit block RAM)
reg [31:0] exp_lut [0:255];
initial $readmemh("exp_lut.hex", exp_lut);

// ---------- Stage 1: Find max of 4 inputs ----------
reg signed [31:0] s1_max;
reg signed [31:0] s1_in [0:3];
reg               s1_valid;

always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
        s1_max <= 0; s1_valid <= 0;
        s1_in[0] <= 0; s1_in[1] <= 0; s1_in[2] <= 0; s1_in[3] <= 0;
    end else begin
        s1_valid  <= valid_in;
        s1_in[0]  <= $signed(log_amp_0);
        s1_in[1]  <= $signed(log_amp_1);
        s1_in[2]  <= $signed(log_amp_2);
        s1_in[3]  <= $signed(log_amp_3);
        // Parallel max tree
        s1_max <= ($signed(log_amp_0) > $signed(log_amp_1) ? $signed(log_amp_0) : $signed(log_amp_1)) >
                  ($signed(log_amp_2) > $signed(log_amp_3) ? $signed(log_amp_2) : $signed(log_amp_3)) ?
                  ($signed(log_amp_0) > $signed(log_amp_1) ? $signed(log_amp_0) : $signed(log_amp_1)) :
                  ($signed(log_amp_2) > $signed(log_amp_3) ? $signed(log_amp_2) : $signed(log_amp_3));
    end
end

// ---------- Stages 2-3: Subtract max, clamp to [-8, 0] ----------
reg signed [31:0] s2_max;
reg signed [31:0] s2_diff [0:3];
reg               s2_valid;

// Clamp: if diff < -8.0 (Q8.24: -8 × 2^24 = -134217728 = 0xF8000000 signed), use -8.0
localparam signed [31:0] LOG_CLAMP = 32'hF8000000; // -8.0 in Q8.24

always @(posedge clk or negedge rst_n) begin : stage2
    integer k;
    if (!rst_n) begin
        s2_max <= 0; s2_valid <= 0;
        for (k = 0; k < 4; k = k + 1) s2_diff[k] <= 0;
    end else begin
        s2_valid <= s1_valid;
        s2_max   <= s1_max;
        for (k = 0; k < 4; k = k + 1) begin
            s2_diff[k] <= ($signed(s1_in[k]) - s1_max < $signed(LOG_CLAMP)) ?
                           $signed(LOG_CLAMP) :
                           ($signed(s1_in[k]) - s1_max);
        end
    end
end

// ---------- Stages 4-5: LUT lookup for exp(diff) ----------
// LUT index: map diff from [-8, 0) Q8.24 to [0, 255]
// index = (diff - LOG_CLAMP) / (8.0/256) × 255
// Simplified: take bits [26:19] of (diff - LOG_CLAMP) as 8-bit LUT index
reg [31:0] s3_exp [0:3];
reg [31:0] s3_max;
reg        s3_valid;

always @(posedge clk or negedge rst_n) begin : stage3
    integer k;
    reg [7:0] lut_idx;
    if (!rst_n) begin
        s3_max <= 0; s3_valid <= 0;
        for (k = 0; k < 4; k = k + 1) s3_exp[k] <= 0;
    end else begin
        s3_valid <= s2_valid;
        s3_max   <= s2_max;
        for (k = 0; k < 4; k = k + 1) begin
            // diff is in [-8, 0], add 8 to shift to [0, 8), take top 8 bits
            lut_idx      = (s2_diff[k] - $signed(LOG_CLAMP)) >> 19;
            s3_exp[k]    = exp_lut[lut_idx];
        end
    end
end

// ---------- Stage 6: Sum the exp values ----------
reg [33:0] s4_sum;  // 2 extra bits for sum of 4 values
reg [31:0] s4_max;
reg        s4_valid;

always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
        s4_sum <= 0; s4_max <= 0; s4_valid <= 0;
    end else begin
        s4_valid <= s3_valid;
        s4_max   <= s3_max;
        s4_sum   <= {2'b0, s3_exp[0]} + {2'b0, s3_exp[1]} +
                    {2'b0, s3_exp[2]} + {2'b0, s3_exp[3]};
    end
end

// ---------- Stages 7-8: log(sum) approximation + add max ----------
// log(sum) approximation using leading-zero-count + linear interpolation
// For a 34-bit sum in Q0.34: log2(sum) = (33 - clz(sum)) + fraction
// Convert to natural log: ln(x) = log2(x) × ln(2) = log2(x) × 0.6931

reg [31:0] s5_log_sum;
reg [31:0] s5_max;
reg        s5_valid;

// Count leading zeros (CLZ) for log2 approximation
function [5:0] clz34;
    input [33:0] val;
    integer j;
    begin
        clz34 = 34;
        for (j = 33; j >= 0; j = j - 1)
            if (val[j]) clz34 = (33 - j);
    end
endfunction

// ln(2) × 2^24 = 0.6931 × 16777216 = 11629080 = 0x00B17218
localparam [31:0] LN2_Q8_24 = 32'h00B17218;

always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
        s5_log_sum <= 0; s5_max <= 0; s5_valid <= 0;
    end else begin
        s5_valid <= s4_valid;
        s5_max   <= s4_max;
        // log2(sum) ≈ (33 - clz) in integer part; fraction from top bits
        // Then multiply by ln(2) in Q8.24
        s5_log_sum <= (34 - clz34(s4_sum)) * LN2_Q8_24;
    end
end

// Stage 8: Add max back
always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
        result    <= 0;
        valid_out <= 0;
    end else begin
        valid_out <= s5_valid;
        result    <= $signed(s5_max) + $signed(s5_log_sum);
    end
end

endmodule
