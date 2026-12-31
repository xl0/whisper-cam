// SPDX-License-Identifier: CERN-OHL-S-2.0
// Behavioural models of the ECP5 cells used by the tops, for simulation only.
// Their latencies must agree with IO_LAT in pdm_capture.v; they are NOT checked against silicon.
/* verilator lint_off DECLFILENAME */

// D sampled at the rising and at the falling edge, both shown after the next rising edge
module IDDRX1F (input wire D, input wire SCLK, input wire RST, output reg Q0, output reg Q1);
    reg a, b;
    always @(posedge SCLK) a <= D;
    always @(negedge SCLK) b <= D;
    always @(posedge SCLK) begin Q0 <= a; Q1 <= b; end
endmodule

// D0 and D1 taken at a rising edge, sent in the high and low half of the cycle that follows
module ODDRX1F (input wire D0, input wire D1, input wire SCLK, input wire RST, output wire Q);
    reg r0, r1;
    always @(posedge SCLK) begin r0 <= D0; r1 <= D1; end
    assign Q = SCLK ? r0 : r1;
endmodule

// registers of an I/O cell
module IFS1P3DX (input wire D, input wire SP, input wire SCLK, input wire CD, output reg Q);
    always @(posedge SCLK or posedge CD) if (CD) Q <= 1'b0; else if (SP) Q <= D;
endmodule

module OFS1P3DX (input wire D, input wire SP, input wire SCLK, input wire CD, output reg Q);
    always @(posedge SCLK or posedge CD) if (CD) Q <= 1'b0; else if (SP) Q <= D;
endmodule

// a pin for both directions; T: not driven
module BB (inout wire B, input wire I, input wire T, output wire O);
    assign B = T ? 1'bz : I;
    assign O = B;
endmodule

// the delay is not modelled
module DELAYG #(parameter DEL_MODE = "USER_DEFINED", DEL_VALUE = 0) (input wire A, output wire Z);
    assign Z = A;
endmodule

// no multiplication or division: the testbench drives clk_osc at the frequency of the logic's clock
module EHXPLLL #(
    parameter CLKI_DIV = 1, CLKFB_DIV = 1, CLKOP_DIV = 1, CLKOP_CPHASE = 0, CLKOP_FPHASE = 0,
    parameter CLKOS_DIV = 1, CLKOS_CPHASE = 0, CLKOS_FPHASE = 0, CLKOS_ENABLE = "DISABLED",
    parameter CLKOP_ENABLE = "ENABLED", FEEDBK_PATH = "CLKOP", PLLRST_ENA = "DISABLED"
) (
    input wire CLKI, input wire CLKFB, output wire CLKOP, output wire CLKOS, output wire LOCK,
    input wire RST, input wire STDBY, input wire PHASESEL0, input wire PHASESEL1,
    input wire PHASEDIR, input wire PHASESTEP, input wire PHASELOADREG, input wire ENCLKOP
);
    assign CLKOP = CLKI;
    assign CLKOS = CLKI;
    reg [3:0] n = 4'd0;
    always @(posedge CLKI) if (!n[3]) n <= n + 4'd1;
    assign LOCK = n[3];
endmodule
