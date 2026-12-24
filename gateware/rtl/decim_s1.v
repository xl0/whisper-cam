// SPDX-License-Identifier: CERN-OHL-S-2.0
// First decimator: 48-tap FIR on the 1-bit streams, to 480 kS/s, one data line (two mics) per clock.
//
// Rows of one bit per mic come in once per PDM period. They are stored 16 mics to a word, read back
// 8 lines at a time over R1 periods ("corner turn"), appended to each mic's 48-bit history, and
// the history addresses table ROMs, 8 taps at a time. R1 is 10 (4.8 MHz) or 8 (3.84 MHz).
//
// The same word stream is the raw PDM format of the packets. Bad-mic detection lives here too:
// a mic is bad if its bit never changes, or never differs from its partner's (a dead mic leaves
// the line holding the partner's bit), over 8192 output periods (17 ms).
module decim_s1 #(
    parameter LINES = 104,
    parameter GROUPS = (LINES + 7) / 8,
    parameter COEF_DIR = "coef"
) (
    input  wire                 clk,
    input  wire                 rst,
    input  wire                 rate,
    input  wire                 row_valid,
    input  wire [2*LINES-1:0]   row,
    input  wire [47:0]          now,
    // raw words: 16 mics each, GROUPS per PDM period, mic 0 in bit 0
    output reg                  raw_valid,
    output reg                  raw_first,
    output reg  [15:0]          raw_word,
    output reg  [47:0]          raw_time,
    // samples, lines in order, one frame every 200 clocks
    output reg                  out_valid,
    output reg                  out_last,    // last line of the frame
    output reg  signed [16:0]   out_a,       // rising-edge mic
    output reg  signed [16:0]   out_b,
    output reg  [47:0]          frame_time,  // time of the newest bit of the frame
    // status
    input  wire [3:0]           bad_addr,    // 8 lines per word
    output wire [15:0]          bad_word,
    output reg  [8:0]           bad_count
);
    wire [3:0] r1 = rate ? 4'd8 : 4'd10;

    // ---- rows into the RAM: bank, time within chunk, group of 8 lines ----
    wire [GROUPS*16-1:0] row_pad = {{(GROUPS*16 - 2*LINES){1'b0}}, row};
    (* no_rw_check *) reg [15:0] rows [0:511];
    reg [GROUPS*16-1:0] shift;
    reg [3:0] wg, wt;
    reg       writing, wbank, chunk_ready;
    reg [47:0] row_time, chunk_time;

    always @(posedge clk) begin
        raw_valid   <= 1'b0;
        chunk_ready <= 1'b0;
        if (row_valid) begin
            shift    <= row_pad;
            writing  <= 1'b1;
            wg       <= 4'd0;
            row_time <= now;
        end else if (writing) begin
            shift     <= shift >> 16;
            raw_valid <= 1'b1;
            raw_first <= wg == 4'd0;
            raw_word  <= shift[15:0];
            raw_time  <= row_time;
            wg        <= wg + 4'd1;
            if (wg == GROUPS - 1) begin
                writing <= 1'b0;
                if (wt == r1 - 4'd1) begin
                    wt          <= 4'd0;
                    wbank       <= !wbank;
                    chunk_ready <= 1'b1;
                    chunk_time  <= row_time;
                end else
                    wt <= wt + 4'd1;
            end
        end
        if (writing) rows[{wbank, wt, wg}] <= shift[15:0];
        if (rst) begin
            writing <= 1'b0;
            wt      <= 4'd0;
            wbank   <= 1'b0;
        end
    end

    // ---- corner turn: 11 clocks per group: R1 reads, then load the emit registers ----
    reg       running;
    reg [3:0] rg, step;
    reg [15:0] rq;
    reg        rq_valid;
    reg [9:0]  gather [0:15];
    reg [9:0]  emit   [0:15];
    reg        load;
    reg [3:0]  load_g;
    reg        emitting;
    reg [3:0]  eg;
    reg [2:0]  ek;

    always @(posedge clk) begin
        rq       <= rows[{!wbank, step, rg}];
        rq_valid <= running && step < r1;
        load     <= running && step == 4'd10;
        load_g   <= rg;
        if (chunk_ready) begin
            running <= 1'b1;
            rg      <= 4'd0;
            step    <= 4'd0;
        end else if (running) begin
            if (step == 4'd10) begin
                step <= 4'd0;
                rg   <= rg + 4'd1;
                if (rg == GROUPS - 1) running <= 1'b0;
            end else
                step <= step + 4'd1;
        end
        if (rst) running <= 1'b0;
    end

    wire [7:0] eline = {1'b0, eg, ek};
    integer n;
    always @(posedge clk) begin
        for (n = 0; n < 16; n = n + 1)
            if (rq_valid) gather[n] <= {gather[n][8:0], rq[n]};
        if (load) begin
            for (n = 0; n < 16; n = n + 1) emit[n] <= gather[n];
            emitting <= 1'b1;
            eg       <= load_g;
            ek       <= 3'd0;
        end else if (emitting) begin
            ek <= ek + 3'd1;
            if (ek == 3'd7) emitting <= 1'b0;
        end
        if (rst) emitting <= 1'b0;
    end

    // ---- per line: history update (p0 read, p2 write), table lookup (p3, p4), sum (p5..p7) ----
    // p1 only holds the read data: block RAM out, multiplexer and block RAM in are too much for
    // one clock.
    (* no_rw_check *) reg [95:0] hist [0:127];
    reg [95:0] hq, hq1;
    reg        v0, v1, v2, v3, v4, v5, v6;
    reg [6:0]  l0, l1, l2, l3, l4, l5, l6;
    reg [9:0]  ca, cb, ca1, cb1;
    reg [47:0] ha, hb;

    wire [9:0] mask = rate ? 10'h0ff : 10'h3ff;
    wire [47:0] na = rate ? {hq1[39:0],  ca1[7:0]} : {hq1[37:0],  ca1};
    wire [47:0] nb = rate ? {hq1[87:48], cb1[7:0]} : {hq1[85:48], cb1};

    always @(posedge clk) begin
        v0 <= !rst && emitting && eline < LINES;
        l0 <= eline[6:0];
        ca <= emit[{ek, 1'b0}] & mask;
        cb <= emit[{ek, 1'b1}] & mask;
        hq <= hist[eline[6:0]];

        {v1, l1} <= {v0, l0};
        hq1 <= hq;
        ca1 <= ca;
        cb1 <= cb;

        {v2, l2} <= {v1, l1};
        ha <= na;
        hb <= nb;
        if (v1) hist[l1] <= {nb, na};

        {v3, l3} <= {v2, l2};
        {v4, l4} <= {v3, l3};
        {v5, l5} <= {v4, l4};
        {v6, l6} <= {v5, l5};
    end

    wire signed [17:0] ta [0:5];
    wire signed [17:0] tb_ [0:5];
    genvar j;
    generate
        for (j = 0; j < 6; j = j + 1) begin : rom
            reg [17:0] mem [0:511];
            reg [17:0] qa, qb;
            reg [17:0] ra, rb;    // the block RAM's clock-to-out leaves no room for an adder
            initial case (j)
                0: $readmemh({COEF_DIR, "/s1_rom0.hex"}, mem);
                1: $readmemh({COEF_DIR, "/s1_rom1.hex"}, mem);
                2: $readmemh({COEF_DIR, "/s1_rom2.hex"}, mem);
                3: $readmemh({COEF_DIR, "/s1_rom3.hex"}, mem);
                4: $readmemh({COEF_DIR, "/s1_rom4.hex"}, mem);
                default: $readmemh({COEF_DIR, "/s1_rom5.hex"}, mem);
            endcase
            always @(posedge clk) begin
                qa <= mem[{rate, ha[8*j +: 8]}];
                qb <= mem[{rate, hb[8*j +: 8]}];
                ra <= qa;
                rb <= qb;
            end
            assign ta[j]  = ra;
            assign tb_[j] = rb;
        end
    endgenerate

    // Sum of six lookups, rounded to 17 bits (full scale of the output is +-2^15).
    reg signed [18:0] a01, a23, a45, b01, b23, b45;
    reg signed [19:0] a03, b03;
    reg signed [18:0] a45d, b45d;
    wire signed [20:0] suma = a03 + a45d + 21'sd2;
    wire signed [20:0] sumb = b03 + b45d + 21'sd2;

    always @(posedge clk) begin
        a01 <= ta[0] + ta[1];   b01 <= tb_[0] + tb_[1];
        a23 <= ta[2] + ta[3];   b23 <= tb_[2] + tb_[3];
        a45 <= ta[4] + ta[5];   b45 <= tb_[4] + tb_[5];
        a03 <= a01 + a23;       b03 <= b01 + b23;
        a45d <= a45;            b45d <= b45;
        out_valid <= !rst && v6;
        out_last  <= l6 == LINES - 1;
        out_a     <= suma[18:2];
        out_b     <= sumb[18:2];
        if (chunk_ready) frame_time <= chunk_time;
    end

    // ---- bad microphones ----
    // flags: {differed, b was 0, b was 1, a was 0, a was 1}
    // Three stages (read the flags, judge, collect): nothing here is in a hurry, a line comes by
    // once per frame.
    reg [4:0]  flags [0:127];
    reg [4:0]  fq, nf;
    reg        f1, f2;
    reg [6:0]  fl1, fl2;
    reg        bad_a, bad_b;
    reg [12:0] frames;
    wire [4:0] now_flags = {|(ca ^ cb), |(~cb & mask), |cb, |(~ca & mask), |ca};
    wire [4:0] acc = fq | nf;
    wire       window_end = &frames;    // changes after the last line's last stage
    reg        primed;                  // a whole window has been seen since reset
    reg [15:0] bad_ram [0:15];
    reg [15:0] bad_sh;
    reg [8:0]  bad_sum;
    wire [15:0] bad_next = {bad_b, bad_a, bad_sh[15:2]};
    wire       word_end = &fl2[2:0] || fl2 == LINES - 1;
    // the last word of a build with a partial group is not full: shift it down into place
    wire [15:0] bad_aligned = bad_next >> (2 * (3'd7 - fl2[2:0]));
    wire [8:0] sum_next = (fl2 == 0 ? 9'd0 : bad_sum) + {8'd0, bad_a} + {8'd0, bad_b};

    assign bad_word = bad_ram[bad_addr];

    always @(posedge clk) begin
        f1  <= v0;
        fl1 <= l0;
        nf  <= now_flags;
        fq  <= flags[l0];

        f2    <= f1;
        fl2   <= fl1;
        bad_a <= primed && !(acc[0] && acc[1] && acc[4]);
        bad_b <= primed && !(acc[2] && acc[3] && acc[4]);
        if (f1) flags[fl1] <= window_end ? 5'd0 : acc;

        if (f2) begin
            if (window_end) begin
                bad_sh  <= bad_next;
                bad_sum <= sum_next;
                if (word_end) bad_ram[fl2[6:3]] <= bad_aligned;
            end
            if (fl2 == LINES - 1) begin
                frames <= frames + 13'd1;
                if (window_end) begin
                    bad_count <= sum_next;
                    primed    <= 1'b1;
                end
            end
        end
        // one window of clearing before the first result
        if (rst) begin
            frames <= 13'h1fff;
            primed <= 1'b0;
            f1     <= 1'b0;
            f2     <= 1'b0;
        end
    end
endmodule
