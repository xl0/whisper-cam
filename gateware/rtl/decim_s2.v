// SPDX-License-Identifier: CERN-OHL-S-2.0
// Second decimator: symmetric 48-tap FIR, 480 to 240 kS/s, which also undoes the droop of stage 1.
//
// Q lanes run in parallel, each holding the histories of up to 16 lines (two mics each) and two
// multipliers. Even and odd input frames go to separate RAMs, so the two samples that share a
// coefficient are read in one clock. A pass takes ceil(LINES/Q) * 24 of the 400 clocks per sample.
module decim_s2 #(
    parameter LINES = 104,
    parameter Q = (LINES + 15) / 16,
    parameter COEF_DIR = "coef",
    parameter SETTLE = 32             // samples dropped after reset while the histories fill
) (
    input  wire               clk,
    input  wire               rst,
    input  wire               rate,
    input  wire [2:0]         gain,   // output is multiplied by 2**gain, saturating
    input  wire               in_valid,
    input  wire               in_last,
    input  wire signed [16:0] in_a,
    input  wire signed [16:0] in_b,
    input  wire [47:0]        in_time,
    output reg                out_valid,
    output reg                out_first,   // first mic of a sample
    output reg  [15:0]        out_data,    // mics 0, 1, 2, ... in order
    output reg  [47:0]        out_time
);
    localparam G = (LINES + Q - 1) / Q;

    reg [17:0] coef [0:63];
    initial $readmemh({COEF_DIR, "/s2_coef.hex"}, coef);

    // ---- write side: line -> (lane, row), frame -> (parity, slot) ----
    reg [3:0] wq;
    reg [3:0] wg;
    reg       parity;
    reg [4:0] wslot;
    reg       start;
    reg [4:0] newest;
    reg [47:0] pass_time;

    always @(posedge clk) begin
        start <= 1'b0;
        if (in_valid) begin
            wq <= wq == Q - 1 ? 4'd0 : wq + 4'd1;
            if (wq == Q - 1) wg <= wg + 4'd1;
            if (in_last) begin
                wq     <= 4'd0;
                wg     <= 4'd0;
                parity <= !parity;
                if (parity) begin
                    wslot     <= wslot + 5'd1;
                    newest    <= wslot;
                    start     <= 1'b1;
                    pass_time <= in_time;
                end
            end
        end
        if (rst) begin
            wq     <= 4'd0;
            wg     <= 4'd0;
            parity <= 1'b0;
            wslot  <= 5'd0;
            start  <= 1'b0;
        end
    end

    // ---- pass: for each row of lanes, 24 terms ----
    reg       run;
    reg [3:0] rg;
    reg [4:0] m;
    reg       c1_v, c2_v, c3_v;
    reg       c1_first, c2_first, c3_first;
    reg       c1_last, c2_last, c3_last;
    reg       done;
    reg signed [17:0] c2_coef, c2_coef_q;

    wire [8:0] addr_new = {rg, newest - m};
    wire [8:0] addr_old = {rg, newest - 5'd23 + m};

    always @(posedge clk) begin
        if (start) begin
            run <= 1'b1;
            rg  <= 4'd0;
            m   <= 5'd0;
        end else if (run) begin
            if (m == 5'd23) begin
                m  <= 5'd0;
                rg <= rg + 4'd1;
                if (rg == G - 1) run <= 1'b0;
            end else
                m <= m + 5'd1;
        end
        // c1: RAM and coefficient read, c2: pre-adder, c3: multiplier, then accumulate
        c1_v      <= run;
        c1_first  <= m == 5'd0;
        c1_last   <= m == 5'd23;
        c2_coef   <= coef[{rate, m}];
        {c2_v, c2_first, c2_last} <= {c1_v, c1_first, c1_last};
        c2_coef_q <= c2_coef;
        {c3_v, c3_first, c3_last} <= {c2_v, c2_first, c2_last};
        done      <= c3_v && c3_last;
        if (rst) begin
            run  <= 1'b0;
            c1_v <= 1'b0;
            c2_v <= 1'b0;
            c3_v <= 1'b0;
            done <= 1'b0;
        end
    end

    wire [2*Q*29-1:0] results;   // lane q: mic a at 2q, mic b at 2q+1

    genvar q, c;
    generate
        for (q = 0; q < Q; q = q + 1) begin : lane
            (* no_rw_check *) reg [35:0] even_ram [0:G*32-1];
            (* no_rw_check *) reg [35:0] odd_ram  [0:G*32-1];
            reg [35:0] even_q, odd_q;
            wire       we = in_valid && wq == q;
            wire [8:0] waddr = {wg, wslot};
            wire [35:0] wdata = {{in_b[16], in_b}, {in_a[16], in_a}};

            always @(posedge clk) begin
                if (we && !parity) even_ram[waddr] <= wdata;
                if (we &&  parity) odd_ram[waddr]  <= wdata;
                odd_q  <= odd_ram[addr_new];
                even_q <= even_ram[addr_old];
            end

            for (c = 0; c < 2; c = c + 1) begin : mic
                reg signed [17:0] sum;
                reg signed [35:0] prod;
                reg signed [39:0] acc;
                always @(posedge clk) begin
                    // both are 17-bit values sign-extended to 18, so the sum fits
                    sum  <= $signed(odd_q[18*c +: 18]) + $signed(even_q[18*c +: 18]);
                    prod <= sum * c2_coef_q;
                    if (c3_v) acc <= c3_first ? prod : acc + prod;
                end
                assign results[29*(2*q + c) +: 29] = acc[37:9];
            end
        end
    endgenerate

    // ---- serialise: 2Q words per row, then round, scale and saturate ----
    reg [2*Q*29-1:0] sh;
    reg [4:0]        left;
    reg [8:0]        sent;       // mics of this sample already out
    reg [5:0]        settle;
    reg signed [28:0] pick;
    reg              pick_v, pick_first;

    // gain in one clock, rounding and saturation in the next
    reg signed [29:0] scaled;
    reg               scaled_v, scaled_first;
    wire signed [29:0] rounded = $signed(scaled + 30'sd1) >>> 1;
    wire               over    = rounded[29:15] != {15{rounded[29]}};

    always @(posedge clk) begin
        pick_v <= 1'b0;
        if (done) begin
            sh   <= results;
            left <= 2*Q;
        end else if (left != 0) begin
            sh   <= sh >> 29;
            left <= left - 5'd1;
            if (sent < 2*LINES) begin
                pick       <= sh[28:0];
                pick_v     <= settle == SETTLE;
                pick_first <= sent == 0;
                sent       <= sent + 9'd1;
            end
        end
        if (start) begin
            sent     <= 9'd0;
            out_time <= pass_time;
            if (settle != SETTLE) settle <= settle + 6'd1;
        end
        scaled       <= $signed({pick[28], pick}) >>> (3'd7 - gain);
        scaled_v     <= pick_v;
        scaled_first <= pick_first;
        out_valid <= scaled_v;
        out_first <= scaled_first;
        out_data  <= over ? {rounded[29], {15{!rounded[29]}}} : rounded[15:0];
        if (rst) begin
            left      <= 5'd0;
            settle    <= 6'd0;
            pick_v    <= 1'b0;
            scaled_v  <= 1'b0;
            out_valid <= 1'b0;
        end
    end
endmodule
