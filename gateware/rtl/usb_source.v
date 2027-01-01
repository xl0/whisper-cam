// SPDX-License-Identifier: CERN-OHL-S-2.0
// Brings the packets of a packetizer's ring to the USB device, byte by byte; `last` ends a packet and so a
// USB transfer. Or, with `test`, transfers of 4095 words that count up (u32, little-endian, on over the
// transfers): to try the cable and the host before the sound.
module usb_source #(
    parameter SLOT_BITS = 5
) (
    input  wire                 clk,       // the USB chip's, 60 MHz
    input  wire                 rst,       // asynchronous
    input  wire                 run,       // low: the ring is being emptied, both ends begin at slot 0
    input  wire                 test,
    output wire [SLOT_BITS+9:0] buf_addr,
    input  wire [15:0]          buf_data,  // two clocks after the address
    input  wire [10:0]          length,    // of the packet in the slot of buf_addr
    input  wire [SLOT_BITS:0]   wr_gray,
    output reg  [SLOT_BITS:0]   rd_gray,
    output wire [7:0]           data,
    output wire                 valid,
    output wire                 last,
    input  wire                 ready
);
    reg [SLOT_BITS:0] wr_s1, wr_s2, rd;
    wire [SLOT_BITS:0] rd_next = rd + 1'b1;
    reg        active;          // in a packet
    reg        begun;           // its first byte is gone
    reg        cut;             // end a packet that was begun: one more byte, a transfer too short
    reg [9:0]  at, words;       // the next word to ask for, and how many there are
    reg        v1, v2, l1, l2;  // asked for, not yet here; the packet's last
    reg [16:0] fifo [0:3];      // {last, word}
    reg [1:0]  wp, rp;
    reg [2:0]  room;            // words that may still be asked for
    reg        half;

    reg        counting;
    reg [29:0] count;
    reg [1:0]  lane;
    reg [11:0] left;
    wire [31:0] number = {2'd0, count};

    wire       have  = active && wp != rp;
    wire       ask   = active && at != words && room != 3'd0;
    wire       taken = valid && ready;
    wire       pop   = taken && have && half;
    wire [16:0] head = fifo[rp];
    assign buf_addr = {rd[SLOT_BITS-1:0], at};
    assign valid = cut || counting || have;
    assign last  = cut || (counting ? left == 12'd0 && lane == 2'd3 : half && head[16]);
    assign data  = counting ? number[8*lane +: 8] : half ? head[15:8] : head[7:0];

    always @(posedge clk or posedge rst)
        if (rst) begin
            {wr_s1, wr_s2, rd, rd_gray, active, begun, cut, at, words, v1, v2, l1, l2, wp, rp, half} <= 0;
            {counting, count, lane, left} <= 0;
            room <= 3'd3;
        end else begin
            wr_s1 <= wr_gray;
            wr_s2 <= wr_s1;
            if (cut && ready) cut <= 1'b0;

            {v1, l1} <= {ask, at == words - 10'd1};
            {v2, l2} <= {v1, l1};
            if (ask) at <= at + 10'd1;
            if (v2) begin
                fifo[wp] <= {l2, buf_data};
                wp       <= wp + 2'd1;
            end
            room <= room - ask + pop;
            if (taken && have) begin
                half  <= !half;
                begun <= 1'b1;
            end
            if (pop) rp <= rp + 2'd1;
            if (pop && head[16]) begin
                active  <= 1'b0;
                rd      <= rd_next;
                rd_gray <= rd_next ^ (rd_next >> 1);
            end
            if (!active && run && !cut && !counting && wr_s2 != rd_gray) begin
                active <= 1'b1;
                begun  <= 1'b0;
                at     <= 10'd0;
                words  <= length[10:1];
            end
            if (!run) begin
                // not if its last byte goes in this very clock
                if (active && (begun || (taken && have)) && !(pop && head[16])) cut <= 1'b1;
                {active, rd, rd_gray, v1, v2, wp, rp, half} <= 0;
                room <= 3'd3;
            end

            if (!counting) begin
                counting <= test && !active && !cut && !run;
                left     <= 12'd4094;
                lane     <= 2'd0;
                count    <= 30'd0;
            end else if (ready) begin
                lane <= lane + 2'd1;
                if (lane == 2'd3) begin
                    count <= count + 30'd1;
                    left  <= left == 12'd0 ? 12'd4094 : left - 12'd1;
                    if (left == 12'd0) counting <= test;
                end
            end
        end
endmodule
