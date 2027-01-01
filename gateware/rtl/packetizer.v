// SPDX-License-Identifier: CERN-OHL-S-2.0
// Builds UDP payloads (at most 723 words; 637 at 208 microphones) in a ring of 2 KiB slots, four
// for the network, read by the transmitter in another clock domain. Data format: ../README.md, "Stream packets".
module packetizer #(
    parameter N_MICS = 208,
    parameter SLOT_BITS = 2          // 2^SLOT_BITS slots, a block RAM each
) (
    input  wire        clk,
    input  wire        rst,
    input  wire        restart,      // drop the packet being filled
    input  wire        enable,
    input  wire        raw,
    // header fields
    input  wire        rate,
    input  wire [2:0]  gain,
    input  wire [8:0]  bad_count,
    output reg  [5:0]  status_addr,
    input  wire [15:0] status_data,
    output reg  [15:0] overflows,    // packets dropped because the link was full
    output reg  [5:0]  most,         // most slots in use at once; both counted since `clear`
    input  wire        clear,
    // words of one record at a time (all mics of one sample, or of one PDM period)
    input  wire        in_valid,
    input  wire        in_first,
    input  wire [15:0] in_data,
    input  wire [47:0] in_time,
    // transmitter side
    input  wire        tx_clk,
    input  wire [SLOT_BITS+9:0] tx_addr,      // {slot, word}; tx_data follows two clocks later
    output reg  [15:0] tx_data,
    output wire [SLOT_BITS:0]   tx_wr_gray,   // slots committed
    input  wire [SLOT_BITS:0]   tx_rd_gray,   // slots released
    output wire [43:0] tx_lengths,   // payload bytes of the first four slots, 11 bits each
    output wire [10:0] tx_length     // of the slot in tx_addr
);
    localparam HDR = 13;                              // header words
    localparam RAW_W = (N_MICS / 2 + 7) / 8;
    localparam PCM_K = (723 - HDR) / N_MICS;
    localparam RAW_K = (723 - HDR) / RAW_W;
    localparam PCM_N = N_MICS * PCM_K;                // payload words per packet
    localparam RAW_N = RAW_W * RAW_K;

    // after a change of `raw` comes a restart, long enough for these
    reg [9:0] pkt_words, last_at, rec_per_pkt;     // words with the header; address of the last
    always @(posedge clk) begin
        pkt_words   <= (raw ? RAW_N : PCM_N) + HDR;
        last_at     <= pkt_words - 10'd1;
        rec_per_pkt <= raw ? RAW_K : PCM_K;
    end

    localparam SLOTS = 1 << SLOT_BITS;
    reg [15:0] mem [0:1024*SLOTS-1];

    reg  [SLOT_BITS:0] wr_done, fill;  // slot counters, one extra bit
    reg  [SLOT_BITS:0] wr_gray, rd_s1, rd_s2;
    wire [SLOT_BITS:0] rd_bin;
    reg  [SLOT_BITS:0] used;           // a clock late: two packets never begin that close
    wire               full = used[SLOT_BITS];
    genvar             b;
    generate
        for (b = 0; b <= SLOT_BITS; b = b + 1) begin : gray
            assign rd_bin[b] = ^rd_s2[SLOT_BITS:b];
        end
    endgenerate
    assign tx_wr_gray = wr_gray;

    reg [9:0]  pos;                    // buffer address of the next payload word
    reg        active, dropping;
    reg [31:0] seq;
    reg        over_flag;

    // header of the packet waiting for it to be written
    reg        hdr_pending, hdr_new;   // new: for its first clock
    reg [3:0]  hdr_idx;
    reg [SLOT_BITS-1:0] hdr_slot;
    reg [31:0] pkt_seq, hdr_seq;
    reg [47:0] pkt_time, hdr_time;
    reg [9:0]  hdr_nrec;
    reg        pkt_raw, hdr_raw, pkt_rate, hdr_rate, pkt_over, hdr_over;
    reg [2:0]  pkt_gain, hdr_gain;
    reg [10:0] len [0:SLOTS-1];
    assign tx_lengths = {len[3], len[2], len[1], len[0]};
    assign tx_length  = len[tx_addr[SLOT_BITS+9:10]];

    reg [15:0] hdr_word;
    always @* case (hdr_idx)
        4'd0:    hdr_word = 16'h4357;                        // "WC"
        4'd1:    hdr_word = {7'd0, hdr_raw, 8'd1};           // format, version
        4'd2:    hdr_word = N_MICS;
        4'd3:    hdr_word = {6'd0, hdr_nrec};
        4'd4:    hdr_word = hdr_seq[15:0];
        4'd5:    hdr_word = hdr_seq[31:16];
        4'd6:    hdr_word = hdr_time[15:0];
        4'd7:    hdr_word = hdr_time[31:16];
        4'd8:    hdr_word = hdr_time[47:32];
        4'd9:    hdr_word = {6'd0, hdr_over, hdr_rate, 5'd0, hdr_gain};
        4'd10:   hdr_word = {7'd0, bad_count};
        4'd11:   hdr_word = {10'd0, status_addr};
        default: hdr_word = status_data;
    endcase

    // a record is taken from its first word on; a packet is kept or dropped as a whole
    wire new_pkt = in_valid && in_first && !active && enable;
    wire take = in_valid && (active || new_pkt);
    wire drop_now = new_pkt ? full : dropping;
    wire [9:0] cur = new_pkt ? HDR : pos;
    wire last_word = take && cur == last_at;

    wire        data_we = take && !drop_now;
    wire        hdr_we = hdr_pending && !data_we;
    wire [SLOT_BITS+9:0] waddr = data_we ? {fill[SLOT_BITS-1:0], cur} : {hdr_slot, 6'd0, hdr_idx};
    wire [15:0] wdata = data_we ? in_data : hdr_word;

    reg                  mem_we;       // on its way to many block RAMs
    reg  [SLOT_BITS+9:0] mem_waddr;
    reg  [15:0]          mem_wdata;
    always @(posedge clk) begin
        mem_we    <= data_we || hdr_we;
        mem_waddr <= waddr;
        mem_wdata <= wdata;
        if (mem_we) mem[mem_waddr] <= mem_wdata;
        used    <= fill - rd_bin;
        rd_s1   <= tx_rd_gray;
        rd_s2   <= rd_s1;
        wr_gray <= wr_done ^ (wr_done >> 1);

        hdr_new <= 1'b0;
        if (hdr_new) len[hdr_slot] <= {pkt_words, 1'b0};
        if (hdr_we) begin
            hdr_idx <= hdr_idx + 4'd1;
            if (hdr_idx == HDR - 1) begin
                hdr_pending <= 1'b0;
                wr_done     <= wr_done + 1'b1;
                status_addr <= status_addr + 6'd1;
            end
        end

        if (take) begin
            pos <= cur + 10'd1;
            if (new_pkt) begin
                active   <= 1'b1;
                dropping <= full;
                pkt_seq  <= seq;
                seq      <= seq + 32'd1;
                pkt_time <= in_time;
                pkt_raw  <= raw;
                pkt_rate <= rate;
                pkt_gain <= gain;
                pkt_over <= over_flag;
                if (full) begin
                    overflows <= overflows + 16'd1;
                    over_flag <= 1'b1;
                end else
                    over_flag <= 1'b0;
            end
            if (last_word) begin
                active <= 1'b0;
                if (!drop_now) begin
                    hdr_pending  <= 1'b1;
                    hdr_idx      <= 4'd0;
                    hdr_slot     <= fill[SLOT_BITS-1:0];
                    hdr_seq      <= pkt_seq;
                    hdr_time     <= pkt_time;
                    hdr_nrec     <= rec_per_pkt;
                    hdr_raw      <= pkt_raw;
                    hdr_rate     <= pkt_rate;
                    hdr_gain     <= pkt_gain;
                    hdr_over     <= pkt_over;
                    hdr_new      <= 1'b1;
                    fill         <= fill + 1'b1;
                end
            end
        end

        if (used > most) most <= used;
        if (clear) {overflows, most} <= 0;
        if (restart) active <= 1'b0;
        if (rst) begin
            wr_done     <= 0;
            fill        <= 0;
            active      <= 1'b0;
            hdr_pending <= 1'b0;
            seq         <= 32'd0;
            overflows   <= 16'd0;
            most        <= 6'd0;
            over_flag   <= 1'b0;
            status_addr <= 6'd0;
        end
    end

    // two stages: the block RAM's clock-to-out alone is 5 ns of the 8
    reg [15:0] tx_q;
    always @(posedge tx_clk) begin
        tx_q    <= mem[tx_addr];
        tx_data <= tx_q;
    end
endmodule
