// AQPU Complex FMA — 4-stage pipelined
// AQPU.FMA: (rd, rd+1) = (rs1_r × rs2_r − rs1_i × rs2_i + acc_r,
//                          rs1_r × rs2_i + rs1_i × rs2_r + acc_i)
// Supports 2×2 complex matrix multiply when called 8× with accumulation
// Fixed-point: Q1.31 signed
// Target: Lattice iCE40UP5K (uses DSP blocks if available)

`timescale 1ns/1ps

module aqpu_fma (
    input  wire        clk,
    input  wire        rst_n,
    // Complex operands (real + imaginary packed as {imag[31:0], real[31:0]})
    input  wire [63:0] a,           // {a_i, a_r}  Q1.31
    input  wire [63:0] b,           // {b_i, b_r}  Q1.31
    input  wire [63:0] acc,         // {acc_i, acc_r} accumulator (0 = no accum)
    input  wire        use_acc,     // 1 = add accumulator to product
    input  wire        valid_in,
    output reg  [63:0] result,      // {result_i, result_r} Q1.31
    output reg         valid_out
);

// Stage 1: Register inputs
reg signed [31:0] s1_ar, s1_ai, s1_br, s1_bi;
reg signed [31:0] s1_accr, s1_acci;
reg               s1_use_acc, s1_valid;

always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
        s1_ar <= 0; s1_ai <= 0; s1_br <= 0; s1_bi <= 0;
        s1_accr <= 0; s1_acci <= 0; s1_use_acc <= 0; s1_valid <= 0;
    end else begin
        s1_ar      <= $signed(a[31:0]);
        s1_ai      <= $signed(a[63:32]);
        s1_br      <= $signed(b[31:0]);
        s1_bi      <= $signed(b[63:32]);
        s1_accr    <= $signed(acc[31:0]);
        s1_acci    <= $signed(acc[63:32]);
        s1_use_acc <= use_acc;
        s1_valid   <= valid_in;
    end
end

// Stage 2: 4 parallel multiplications (Q1.31 × Q1.31 → Q1.63, keep [62:31])
reg signed [31:0] s2_arr_br;   // ar × br
reg signed [31:0] s2_aii_bi;   // ai × bi
reg signed [31:0] s2_arr_bi;   // ar × bi
reg signed [31:0] s2_aii_br;   // ai × br
reg signed [31:0] s2_accr, s2_acci;
reg               s2_use_acc, s2_valid;

always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
        s2_arr_br <= 0; s2_aii_bi <= 0; s2_arr_bi <= 0; s2_aii_br <= 0;
        s2_accr <= 0; s2_acci <= 0; s2_use_acc <= 0; s2_valid <= 0;
    end else begin
        // Keep bits [62:31] of 64-bit product (Q1.31 result)
        s2_arr_br  <= ($signed(s1_ar) * $signed(s1_br)) >>> 31;
        s2_aii_bi  <= ($signed(s1_ai) * $signed(s1_bi)) >>> 31;
        s2_arr_bi  <= ($signed(s1_ar) * $signed(s1_bi)) >>> 31;
        s2_aii_br  <= ($signed(s1_ai) * $signed(s1_br)) >>> 31;
        s2_accr    <= s1_accr;
        s2_acci    <= s1_acci;
        s2_use_acc <= s1_use_acc;
        s2_valid   <= s1_valid;
    end
end

// Stage 3: Add/subtract to form complex product
reg signed [31:0] s3_prod_r;  // ar*br - ai*bi
reg signed [31:0] s3_prod_i;  // ar*bi + ai*br
reg signed [31:0] s3_accr, s3_acci;
reg               s3_use_acc, s3_valid;

always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
        s3_prod_r <= 0; s3_prod_i <= 0;
        s3_accr <= 0; s3_acci <= 0; s3_use_acc <= 0; s3_valid <= 0;
    end else begin
        s3_prod_r  <= s2_arr_br - s2_aii_bi;
        s3_prod_i  <= s2_arr_bi + s2_aii_br;
        s3_accr    <= s2_accr;
        s3_acci    <= s2_acci;
        s3_use_acc <= s2_use_acc;
        s3_valid   <= s2_valid;
    end
end

// Stage 4: Accumulate
always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
        result    <= 0;
        valid_out <= 0;
    end else begin
        valid_out       <= s3_valid;
        result[31:0]    <= s3_use_acc ? (s3_prod_r + s3_accr) : s3_prod_r;
        result[63:32]   <= s3_use_acc ? (s3_prod_i + s3_acci) : s3_prod_i;
    end
end

endmodule
