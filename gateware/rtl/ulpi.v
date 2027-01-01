// SPDX-License-Identifier: CERN-OHL-S-2.0
// The FPGA's side of a USB3320's bus (ULPI, 60 MHz from the chip), with its I/O cells: towards the USB
// device (usb_device.v) it is a UTMI chip, towards the host's register 0x42 it reads and writes the chip's
// registers. LUNA has such a translator too, but takes what the bus brings without registers in the pins.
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
    output reg  [7:0] rxcmd,
    // UTMI. The mode goes to the chip's function control register as soon as it changes, and before all else
    input  wire [1:0] xcvr_select, // 0 high speed, 1 full speed
    input  wire       term_select, // with full speed: the pull-up at D+; with high speed: chirp
    input  wire [1:0] op_mode,     // 0 normal, 2 chirp
    output wire       busy,        // the bus is in use, or the mode not there yet
    input  wire [7:0] tx_data,     // a packet: its bytes without a gap while `tx_valid`, PID first
    input  wire       tx_valid,
    output wire       tx_ready,
    output wire [7:0] rx_data,
    output wire       rx_valid,
    output wire       rx_active,
    output wire [1:0] line_state
);
    localparam IDLE = 4'd0, CMD = 4'd1, DATA = 4'd2, STOP = 4'd3, TURN = 4'd4, READ = 4'd5, LAST = 4'd6,
               TXCMD = 4'd7, TXDATA = 4'd8, TXSTOP = 4'd9;

    wire       dir_d, nxt_d;
    wire [7:0] in;                // the bus one clock ago
    reg  [3:0] state;
    reg        dir_q, pending;
    reg        is_rxcmd, is_start, is_data, is_off, active_q;      // what `in` is

    // the access that is next or runs: our own writes go before the host's
    reg        armed, own, a_write;
    reg  [5:0] a_addr;
    reg  [7:0] a_wdata;
    reg        otg_ok;            // register 0x0A written: no pull-downs, they are a host's
    reg  [7:0] func;              // what register 0x04 holds
    wire [7:0] func_want = {3'b010, op_mode, term_select, xcvr_select};
    wire       stale = !otg_ok || func != func_want;

    // bytes to send, a ring of four. What hangs on NXT and DIR is late in the clock: as little as possible
    reg  [7:0] q [0:3];
    reg  [2:0] wp, rp;            // q[rp] is on the bus or goes there next
    reg        drop, broken;      // the chip has broken a packet off: swallow the rest of it
    wire [2:0] rp1 = rp + 3'd1;
    wire       some = wp != rp;
    wire       chirp = op_mode[1];
    wire       more = wp != rp1 || (chirp && state == TXCMD);
    wire [7:0] q0 = q[rp[1:0]], q1 = q[rp1[1:0]];
    wire       may_pop = state == TXDATA || (state == TXCMD && !chirp);
    wire       cancel = broken || (is_start && some);
    assign     tx_ready = wp - rp != 3'd4;

    // The next state for each of the three things the pins can say: DIR, NXT, neither. They come late, so they
    // only choose at the end (`keep`, or synthesis mixes them in earlier), and what we put on the bus
    // need not look at DIR: with DIR nobody sees it.
    reg  [3:0] on_dir, on_nxt, on_none;
    always @* begin
        on_dir  = IDLE;
        on_nxt  = IDLE;
        on_none = state;
        case (state)
            IDLE: begin
                if (!dir_q) on_none = some && !stale ? TXCMD : armed ? CMD : IDLE;
                on_nxt = on_none;
            end
            CMD:    on_nxt = a_write ? DATA : TURN;
            DATA:   on_nxt = STOP;
            // taken in this very clock, was it written? Again, it does no harm
            STOP:   {on_nxt, on_none} = {LAST, LAST};
            // the chip takes the bus for its answer; with NXT it is a packet instead
            TURN:   {on_dir, on_none} = {READ, IDLE};
            READ:   {on_dir, on_none} = {LAST, IDLE};
            TXCMD, TXDATA: on_nxt = more ? TXDATA : TXSTOP;
            default: on_none = IDLE;
        endcase
    end
    wire [7:0] reg_cmd = {1'b1, !a_write, a_addr}, tx_cmd = {4'b0100, chirp ? 4'd0 : q0[3:0]};
    wire [7:0] tx_end = {8{chirp}};             // without bit stuffing this says "broken off": as LUNA does
    function [7:0] carries(input [3:0] s, input [7:0] rc, rd, tc, td, te);
        carries = s == CMD ? rc : s == DATA ? rd : s == TXCMD ? tc : s == TXDATA ? td : s == TXSTOP ? te : 8'd0;
    endfunction
    (* keep *) wire [3:0] next_dir = on_dir, next_nxt = on_nxt, next_none = on_none;
    (* keep *) wire [7:0] out_nxt  = carries(on_nxt, reg_cmd, a_wdata, tx_cmd, may_pop ? q1 : q0, tx_end);
    (* keep *) wire [7:0] out_none = carries(on_none, reg_cmd, a_wdata, tx_cmd, q0, tx_end);
    (* keep *) wire       stp_nxt = on_nxt == STOP || on_nxt == TXSTOP;
    wire both_idle = dir_d && nxt_d;            // a packet begins or goes on: whatever we did is off
    wire [3:0] next     = both_idle ? IDLE : dir_d ? next_dir : nxt_d ? next_nxt : next_none;
    wire [7:0] out_next = nxt_d ? out_nxt : out_none;

    wire active = is_start || (is_rxcmd ? in[4] : active_q && !is_off);
    assign rx_data   = in;
    assign rx_valid  = is_data && active;
    assign rx_active = active;
    // a packet at high speed: the chip need not say that the lines moved
    assign line_state = active_q && xcvr_select == 2'd0 && !term_select ? 2'd1 : rxcmd[1:0];
    assign busy = state != IDLE || armed || some || stale || dir_q;

    always @(posedge clk or posedge rst)
        if (rst) begin
            state     <= IDLE;
            dir_q     <= 1'b1;
            pending   <= 1'b0;
            {armed, own, a_write, a_addr, a_wdata} <= 0;
            otg_ok    <= 1'b0;
            func      <= 8'h41;
            {wp, rp, drop, broken} <= 0;
            {is_rxcmd, is_start, is_data, active_q} <= 0;
            is_off    <= 1'b1;
            done      <= 1'b0;
            rdata     <= 8'd0;
            rxcmd_new <= 1'b0;
            rxcmd     <= 8'd0;
        end else begin
            state <= next;
            dir_q <= dir_d;

            // ---- registers ----
            if (start) pending <= 1'b1;
            if (state == IDLE && !armed) begin
                armed <= stale || pending;
                own   <= stale;
                {a_write, a_addr, a_wdata} <= !stale ? {write, addr, wdata} :
                                              otg_ok ? {1'b1, 6'h04, func_want} : {1'b1, 6'h0A, 8'h00};
            end
            done <= 1'b0;
            if (state == LAST) begin
                armed <= 1'b0;
                if (!own) begin
                    pending <= 1'b0;
                    done    <= 1'b1;
                    rdata   <= in;
                end else if (a_addr == 6'h04)
                    func   <= a_wdata;
                else
                    otg_ok <= 1'b1;
            end

            // ---- to send ----
            broken <= state == TXDATA && dir_d;
            if (may_pop && nxt_d && !dir_d) rp <= rp1;
            if (tx_valid && tx_ready && !drop) wp <= wp + 3'd1;
            if (cancel) begin
                rp   <= wp;
                drop <= 1'b1;
            end else if (!tx_valid)
                drop <= 1'b0;

            // ---- received ----
            is_start  <= dir_d && !dir_q && nxt_d;
            is_data   <= dir_d && dir_q && nxt_d;
            is_rxcmd  <= dir_d && dir_q && !nxt_d && state != READ;
            is_off    <= !dir_d;
            active_q  <= active;
            rxcmd_new <= is_rxcmd;
            if (is_rxcmd) rxcmd <= in;
        end

    always @(posedge clk) if (tx_valid && tx_ready) q[wp[1:0]] <= tx_data;

    // off as soon as DIR rises and in reset, on one clock after DIR fell
    // (a register of its own, the reverse of dir_q, so that it can lie near the pins)
    reg        free;
    always @(posedge clk or posedge rst) if (rst) free <= 1'b0; else free <= !dir_d;
    wire       off = dir_d || !free;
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
    OFS1P3DX u_stp (.D(stp_nxt && nxt_d && !dir_d), .SP(1'b1), .SCLK(clk), .CD(rst), .Q(stp));
    DELAYG #(.DEL_MODE("USER_DEFINED"), .DEL_VALUE(RX_DELAY)) u_dir (.A(dir), .Z(dir_d));
    DELAYG #(.DEL_MODE("USER_DEFINED"), .DEL_VALUE(RX_DELAY)) u_nxt (.A(nxt), .Z(nxt_d));
endmodule
