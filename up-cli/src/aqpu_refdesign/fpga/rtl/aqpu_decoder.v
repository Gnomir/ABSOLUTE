// AQPU Instruction Decoder — RISC-V CUSTOM1 (opcode 0x2B) R-type
// ISA v2.0 — RealityForge Ω-7 MAXIMA
// Author: Mironov Mykhailo Viktorovych
// Target: Lattice iCE40 (synthesizable, pure combinational)

`timescale 1ns/1ps

module aqpu_decoder (
    input  wire [31:0] instr,

    output wire [4:0]  rd,        // destination register
    output wire [4:0]  rs1,       // source register 1
    output wire [4:0]  rs2,       // source register 2
    output wire [2:0]  funct3,    // AQPU operation selector
    output wire [6:0]  funct7,    // reserved (must be 7'b0000000 for AQPU)
    output wire        valid_aqpu // 1 if CUSTOM1 opcode and funct7==0
);

// RISC-V R-type encoding:
//  [6:0]   opcode
//  [11:7]  rd
//  [14:12] funct3
//  [19:15] rs1
//  [24:20] rs2
//  [31:25] funct7

localparam [6:0] CUSTOM1_OPCODE = 7'h2B;
localparam [6:0] FUNCT7_AQPU    = 7'h00;

assign rd      = instr[11:7];
assign funct3  = instr[14:12];
assign rs1     = instr[19:15];
assign rs2     = instr[24:20];
assign funct7  = instr[31:25];

assign valid_aqpu = (instr[6:0] == CUSTOM1_OPCODE) &&
                    (funct7     == FUNCT7_AQPU);

endmodule
