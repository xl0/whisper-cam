// SPDX-License-Identifier: CERN-OHL-S-2.0
// PDM clock generator and data capture with an adjustable sampling point per group of 8 lines.
//
// Time is counted in half cycles of clk ("hc", 5.2 ns at 96 MHz). A group's `offset` is the
// sampling point of its rising-edge microphones, in hc after the PDM rising edge at the FPGA pin;
// the falling-edge microphones are sampled the same time after the falling edge. It is clamped so
// that it cannot wander into the partner microphone's time slot (see README, "Sampling point").
module pdm_capture #(
    parameter LINES = 104,
    parameter GROUPS = (LINES + 7) / 8,
    // clk cycles from the phase counter to the clock pin, plus from the data pin back to q0/q1
    parameter IO_LAT = 3
) (
    input  wire                  clk,
    input  wire                  rst,
    input  wire                  rate,        // 0: clk/20 (4.8 MHz), 1: clk/25 (3.84 MHz)
    input  wire [GROUPS*6-1:0]   offsets,     // requested sampling point per group, hc
    output wire [GROUPS*6-1:0]   offsets_eff, // after clamping
    input  wire [LINES-1:0]      q0,          // data pin at the rising edge of clk
    input  wire [LINES-1:0]      q1,          // data pin at the following falling edge
    output reg                   pdm_clk,
    output reg                   row_valid,   // once per PDM period
    output reg  [2*LINES-1:0]    row          // [2i]: line i rising-edge mic, [2i+1]: falling
);
    localparam OFF_MIN = 6'd10;               // 52 ns
    wire [4:0] div     = rate ? 5'd25 : 5'd20;
    wire [4:0] high    = rate ? 5'd12 : 5'd10;
    wire [5:0] half    = {high, 1'b0};          // hc from the rising edge to the falling one
    wire [5:0] off_max = half + 6'd3;           // the shorter phase + 3 hc: 120 or 141 ns
    wire [5:0] wrap    = rate ? 6'd26 : 6'd20;  // hc from the falling edge to the next rising one

    reg [4:0] phase;
    reg [4:0] pin;      // phase of the data now on q0/q1, referred to the clock pin
    reg [4:0] pin_next;

    always @* pin_next = (pin == div - 5'd1) ? 5'd0 : pin + 5'd1;

    always @(posedge clk) begin
        if (rst) begin
            phase   <= 5'd0;
            pin     <= (rate ? 5'd25 : 5'd20) - IO_LAT;
            pdm_clk <= 1'b0;
        end else begin
            phase   <= (phase == div - 5'd1) ? 5'd0 : phase + 5'd1;
            pin     <= pin_next;
            pdm_clk <= phase < high;
        end
    end

    reg [2*LINES-1:0] pair;
    reg [LINES-1:0]   rise_hold;

    genvar g, i;
    generate
        for (g = 0; g < GROUPS; g = g + 1) begin : grp
            wire [5:0] req = offsets[6*g +: 6];
            wire [5:0] off = req < OFF_MIN ? OFF_MIN : req > off_max ? off_max : req;
            // Two register stages: the settings only change rarely (with the datapath in reset
            // for a rate change), and the arithmetic is too long for one clock.
            reg [5:0]  at_r, at_f;
            reg        en_r, en_f;
            wire       sel_r = at_r[0], sel_f = at_f[0];
            assign offsets_eff[6*g +: 6] = at_r;

            always @(posedge clk) begin
                at_r <= off;
                at_f <= at_r >= wrap ? at_r - wrap : at_r + half;
                en_r <= !rst && pin_next == at_r[5:1];
                en_f <= !rst && pin_next == at_f[5:1];
            end

            for (i = 8*g; i < 8*g + 8 && i < LINES; i = i + 1) begin : line
                always @(posedge clk) begin
                    if (en_r) rise_hold[i] <= sel_r ? q1[i] : q0[i];
                    if (en_f) begin
                        pair[2*i]     <= rise_hold[i];
                        pair[2*i + 1] <= sel_f ? q1[i] : q0[i];
                    end
                end
            end
        end
    endgenerate

    // By phase 4 every falling-edge sample of the previous period is in, and none of the next.
    // The first time after reset nothing has been sampled yet.
    reg primed;
    always @(posedge clk) begin
        row_valid <= primed && pin == 5'd4;
        if (pin == 5'd4) begin
            row    <= pair;
            primed <= 1'b1;
        end
        if (rst) begin
            primed    <= 1'b0;
            row_valid <= 1'b0;
        end
    end
endmodule
