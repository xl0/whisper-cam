// SPDX-License-Identifier: CERN-OHL-S-2.0
// The FPGA's side of a USB3320's bus (ULPI, 60 MHz from the chip): registers read and written, and
// the bytes by which the chip tells the state of the USB lines. No packets yet. With its I/O cells.
//
// Who drives the bus is said by DIR; at each change there is one cycle in which nobody does. The
// chip may take the bus at any time, also in the middle of an access: that is begun again.
module ulpi #(
    // DELAYG steps of 25 ps on all that comes from the chip. It holds its outputs 1.0 ns only
    // (DS00001792E, table 4-3), and a register in the I/O cell wants 3.0 ns (speed 7) or 3.3
    // (speed 6; ECP5 datasheet, table 3.22) because the clock reaches it late: 127 steps are 3.2.
    // Neither simulated nor checked by nextpnr; scripts/build.py adds it all up.
    parameter RX_DELAY = 127
) (
    input  wire       clk,
    input  wire       rst,        // asynchronous: the chip in reset gives no clock
    inout  wire [7:0] data,
    input  wire       dir,
    input  wire       nxt,
    output wire       stp,
    // an access: `start` for one clock, `write`, `addr` (not 0x2F, extended) and `wdata` until `done`
    input  wire       start,
    input  wire       write,
    input  wire [5:0] addr,
    input  wire [7:0] wdata,
    output reg        done,       // one clock; `rdata` is valid with it
    output reg  [7:0] rdata,
    // the chip's last RX CMD: 1:0 D- and D+, 3:2 VBUS (3 valid), 5:4 packet and error, 6 ID
    output reg        rxcmd_new,  // one clock
    output reg  [7:0] rxcmd
);
    localparam IDLE = 3'd0, CMD = 3'd1, DATA = 3'd2, STOP = 3'd3, TURN = 3'd4, READ = 3'd5, LAST = 3'd6;

    wire       dir_d, nxt_d;
    wire [7:0] in;                // the bus one clock ago
    reg  [2:0] state;
    reg        dir_q, pending, is_rxcmd;

    // what the bus carries in the next clock; combined with NXT, so not before a register
    reg  [2:0] next;
    reg  [7:0] out_next;
    always @* begin
        next     = state;
        out_next = 8'd0;
        case (state)
            IDLE: if (pending && !dir_d && !dir_q) next = CMD;
            CMD:  if (dir_d)                       next = IDLE;
                  else if (nxt_d)                  next = write ? DATA : TURN;
            DATA: if (dir_d)                       next = IDLE;
                  else if (nxt_d)                  next = STOP;
            // taken in this very clock, was it written? Again, it does no harm
            STOP:                                  next = dir_d ? IDLE : LAST;
            // the chip takes the bus for its answer; with NXT it is a packet instead
            TURN:                                  next = dir_d && !nxt_d ? READ : IDLE;
            READ:                                  next = dir_d && !nxt_d ? LAST : IDLE;
            default:                               next = IDLE;
        endcase
        if (next == CMD)  out_next = {1'b1, !write, addr};
        if (next == DATA) out_next = wdata;
    end

    always @(posedge clk or posedge rst)
        if (rst) begin
            state     <= IDLE;
            dir_q     <= 1'b1;
            pending   <= 1'b0;
            is_rxcmd  <= 1'b0;
            done      <= 1'b0;
            rdata     <= 8'd0;
            rxcmd_new <= 1'b0;
            rxcmd     <= 8'd0;
        end else begin
            state <= next;
            dir_q <= dir_d;
            if (start) pending <= 1'b1;
            if (state == LAST) pending <= 1'b0;
            done <= state == LAST;
            if (state == LAST) rdata <= in;
            is_rxcmd  <= dir_d && dir_q && !nxt_d && state != READ;
            rxcmd_new <= is_rxcmd;
            if (is_rxcmd) rxcmd <= in;
        end

    // off as soon as DIR rises and in reset, on one clock after DIR fell
    wire       off = dir_d || dir_q;
    wire [7:0] out;
    genvar i;
    generate
        for (i = 0; i < 8; i = i + 1) begin : bits
            wire pin, d;
            BB io (.B(data[i]), .I(out[i]), .T(off), .O(pin));
            DELAYG #(.DEL_MODE("USER_DEFINED"), .DEL_VALUE(RX_DELAY)) dly (.A(pin), .Z(d));
            IFS1P3DX rx (.D(d), .SP(1'b1), .SCLK(clk), .CD(rst), .Q(in[i]));
            OFS1P3DX tx (.D(out_next[i]), .SP(1'b1), .SCLK(clk), .CD(rst), .Q(out[i]));
        end
    endgenerate
    OFS1P3DX u_stp (.D(next == STOP), .SP(1'b1), .SCLK(clk), .CD(rst), .Q(stp));
    DELAYG #(.DEL_MODE("USER_DEFINED"), .DEL_VALUE(RX_DELAY)) u_dir (.A(dir), .Z(dir_d));
    DELAYG #(.DEL_MODE("USER_DEFINED"), .DEL_VALUE(RX_DELAY)) u_nxt (.A(nxt), .Z(nxt_d));
endmodule
