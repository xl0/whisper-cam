// SPDX-License-Identifier: CERN-OHL-S-2.0
// Everything but the vendor primitives: capture, decimation, packets, control.
// Three unrelated clocks: clk (96 MHz), tx_clk and rx_clk (125 MHz, RGMII).
module core #(
    parameter N_MICS = 208,          // even, 32..208: two per data line
    // PDM periods at 2.4 MHz after reset (100 ms) before the clock goes up: SPH0641LU4H must not
    // power up into its ultrasonic clock. 0: none.
    parameter MIC_START = 240000,
    parameter [4:0] PHY_ADDR = 5'd1,  // where to look for the PHY first
    parameter POLL_BITS = 24,         // the PHY is polled every 2^POLL_BITS clocks
    parameter LINES = N_MICS / 2,
    parameter GROUPS = (LINES + 7) / 8,
    parameter COEF_DIR = "coef",
    // a second ring of 2^USB_BITS packets, read in usb_clk; 0: none
    parameter USB_BITS = 0,
    parameter USB_TOP = USB_BITS == 0 ? 1 : USB_BITS
) (
    input  wire             clk,
    input  wire             rst,
    output wire             pdm_clk,
    input  wire [LINES-1:0] q0,      // data pins sampled at the rising edge of clk
    input  wire [LINES-1:0] q1,      // and at the falling edge
    input  wire             tx_clk,
    input  wire             tx_rst,
    output wire [7:0]       txd,
    output wire             tx_en,
    input  wire             rx_clk,
    input  wire             rx_rst,
    input  wire [7:0]       rxd,
    input  wire             rx_dv,
    input  wire             rx_err,
    output wire             mdc,
    output wire             mdio_o,
    output wire             mdio_oe,
    input  wire             mdio_i,
    // For what only one board has: every control write goes out, registers from 0x40 on are the
    // board's; its status words 56 to 63 come in one clock after board_addr.
    input  wire             phy_off,     // turn the PHY off (all but its MDIO)
    output wire             ctl_write,
    output wire [15:0]      wr_addr,
    output wire [15:0]      wr_data,
    output wire [2:0]       board_addr,
    input  wire [15:0]      board_status,
    output wire             no_link,     // the PHY answers and has no link
    output wire             time_mark,   // bit 20 of the time stamps' counter: 45.8 Hz
    // The stream over USB, and control writes from there. Each way has its own sequence numbers and its own
    // count of dropped packets (status word 2), from 0 at each start of usb_run.
    input  wire             usb_ready,   // a host has taken the board
    input  wire             to_usb,      // the stream goes there, and by the network only with
    input  wire             to_both,
    input  wire             stop,        // stream off
    input  wire [32:0]      usb_ctl,     // {toggles with each write, address, value}, in any clock
    output reg              usb_run,
    output wire [5:0]       usb_most,    // most packets that waited, since the start or register 0x01
    input  wire             usb_clk,
    input  wire [USB_TOP+9:0] usb_addr,  // as the packetizer's
    output wire [15:0]      usb_data,
    output wire [10:0]      usb_length,
    output wire [USB_TOP:0] usb_wr_gray,
    input  wire [USB_TOP:0] usb_rd_gray,
    // On while streaming; else blinks: fast, the PHY does not answer; slow, no link; short bursts,
    // a link below gigabit; off, ready.
    output reg              led
);
    // ---- control: from the receiver to clk ----
    wire        ctl_toggle;
    wire [15:0] net_addr, net_data;
    wire [47:0] src_mac;
    wire [31:0] src_ip;
    wire [15:0] src_port;

    eth_rx u_rx (
        .clk(rx_clk), .rst(rx_rst), .rxd(rxd), .rx_dv(rx_dv), .rx_err(rx_err),
        .toggle(ctl_toggle), .src_mac(src_mac), .src_ip(src_ip), .src_port(src_port),
        .wr_addr(net_addr), .wr_data(net_data));

    // the addresses and values stand still long enough; one from USB waits while one from the network counts
    reg  [2:0]  ctl_sync, usb_sync;
    reg         usb_waits;
    wire        net_write = ctl_sync[2] ^ ctl_sync[1];
    assign      ctl_write = net_write || usb_waits;
    assign      {wr_addr, wr_data} = net_write ? {net_addr, net_data} : usb_ctl[31:0];

    // ---- microphone start-up: 2.4 MHz (clk / 40), low half first; then a datapath restart ----
    reg [17:0] start_left;
    reg [5:0]  start_div;
    reg        start_clk;
    reg        starting;                 // start_left != 0, registered: it reaches every PDM clock
    reg        restart;                  // asked for, not yet begun
    wire       cap_clk;
    assign pdm_clk = starting ? start_clk : cap_clk;

    reg              enable, raw, rate_reg, rate;
    reg [2:0]        gain;
    reg [GROUPS*6-1:0] offsets;
    reg              clear;
    reg [4:0]        flush;     // datapath reset after a mode change
    wire             dp_rst = rst || flush != 0 || starting;
    reg [47:0]       now;
    assign           time_mark = now[20];

    // RXC is 125, 25 or 2.5 MHz by the link's speed. Below gigabit the transmitter's bytes would
    // go out garbled: nothing is streamed. Measured here, not asked of the PHY: it is this port's.
    reg [7:0] rx_div = 8'd0;          // toggles bit 7 every 128 RXC periods: 98 clocks at gigabit
    always @(posedge rx_clk) rx_div <= rx_div + 8'd1;
    reg [2:0] rxc_sync;
    reg [8:0] rxc_since;              // clocks since the last toggle; stops at 511
    reg       rxc_fast;
    wire      rxc_edge = rxc_sync[2] ^ rxc_sync[1];
    always @(posedge clk) begin
        rxc_sync  <= {rxc_sync[1:0], rx_div[7]};
        rxc_since <= rxc_edge ? 9'd0 : &rxc_since ? rxc_since : rxc_since + 9'd1;
        if (rxc_edge) rxc_fast <= !rxc_since[8];
        else if (&rxc_since) rxc_fast <= 1'b0;
        if (rst) begin
            rxc_since <= 9'h1FF;
            rxc_fast  <= 1'b0;
        end
    end

    wire [5:0]  status_addr;
    wire        phy_answered, phy_link;
    wire [15:0] phy_status;
    mdio #(.PHY_ADDR(PHY_ADDR), .POLL_BITS(POLL_BITS)) u_mdio (
        .clk(clk), .rst(rst), .mdc(mdc), .mdio_o(mdio_o), .mdio_oe(mdio_oe), .mdio_i(mdio_i),
        .data_write(ctl_write && wr_addr == 16'h0030),
        .cmd_write(ctl_write && wr_addr == 16'h0031),
        .addr_write(ctl_write && wr_addr == 16'h0032),
        .value(wr_data), .off(phy_off), .clear(clear), .rxc_fast(rxc_fast), .status_addr(status_addr[2:0]),
        .status(phy_status), .answered(phy_answered), .link(phy_link));

    always @(posedge clk)
        led <= usb_run ? 1'b1 :
               phy_answered && !phy_link ? now[26] :
               !rxc_fast ? now[26] && now[23] :
               enable || (!phy_answered && now[23]);

    // raw PDM of more than 128 mics only fits the link at 3.84 MHz
    localparam RAW_SLOW = N_MICS > 128;


    integer g;
    always @(posedge clk) begin
        ctl_sync <= {ctl_sync[1:0], ctl_toggle};
        usb_sync <= {usb_sync[1:0], usb_ctl[32]};
        usb_waits <= usb_sync[2] ^ usb_sync[1] || (usb_waits && net_write);
        now      <= now + 48'd1;
        rate     <= rate_reg | (raw && RAW_SLOW);
        clear    <= 1'b0;
        if (flush != 0) flush <= flush - 5'd1;
        if (ctl_write) begin
            if (wr_addr == 16'h0000) begin
                enable   <= wr_data[0];
                raw      <= wr_data[1];
                rate_reg <= wr_data[2];
                gain     <= wr_data[6:4];
                if (wr_data[1] != raw || (wr_data[2] | (wr_data[1] && RAW_SLOW)) != rate)
                    flush <= 5'h1f;
            end
            if (wr_addr == 16'h0001) clear <= 1'b1;
            for (g = 0; g < GROUPS; g = g + 1)
                if (wr_addr == 16'h0010 + g) offsets[6*g +: 6] <= wr_data[5:0];
        end
        if (stop) enable <= 1'b0;
        start_clk <= starting && start_div >= 6'd20;
        start_div <= !starting || start_div == 6'd39 ? 6'd0 : start_div + 6'd1;
        if (starting && start_div == 6'd39) begin
            start_left <= start_left - 18'd1;
            if (start_left == 18'd1) begin
                starting <= 1'b0;
                flush    <= 5'h1f;
            end
        end
        // begin while the capture clock is low, so that no high pulse is cut short
        if (ctl_write && wr_addr == 16'h0002) restart <= 1'b1;
        if (restart && !cap_clk) begin
            restart    <= 1'b0;
            start_left <= MIC_START;
            starting   <= MIC_START != 0;
            start_div  <= 6'd0;
        end
        if (rst) begin
            restart    <= 1'b0;
            usb_sync   <= 3'd0;
            usb_waits  <= 1'b0;
            start_left <= MIC_START;
            starting   <= MIC_START != 0;
            start_div  <= 6'd0;
            enable   <= 1'b0;
            raw      <= 1'b0;
            rate_reg <= 1'b0;
            gain     <= 3'd0;
            offsets  <= {GROUPS{6'd23}};
            flush    <= 5'd0;
            now      <= 48'd0;
        end
    end

    // ---- datapath ----
    wire                 row_valid;
    wire [2*LINES-1:0]   row;
    wire [GROUPS*6-1:0]  offsets_eff;

    pdm_capture #(.LINES(LINES)) u_capture (
        .clk(clk), .rst(dp_rst), .rate(rate), .offsets(offsets), .offsets_eff(offsets_eff),
        .q0(q0), .q1(q1), .pdm_clk(cap_clk), .row_valid(row_valid), .row(row));

    wire               raw_valid, raw_first;
    wire [15:0]        raw_word;
    wire [47:0]        raw_time, frame_time;
    wire               s1_valid, s1_last;
    wire signed [16:0] s1_a, s1_b;
    wire [15:0]        bad_word;
    wire [8:0]         bad_count;

    decim_s1 #(.LINES(LINES), .COEF_DIR(COEF_DIR)) u_s1 (
        .clk(clk), .rst(dp_rst), .rate(rate), .row_valid(row_valid), .row(row), .now(now),
        .raw_valid(raw_valid), .raw_first(raw_first), .raw_word(raw_word), .raw_time(raw_time),
        .out_valid(s1_valid), .out_last(s1_last), .out_a(s1_a), .out_b(s1_b),
        .frame_time(frame_time), .bad_addr(status_addr[3:0]), .bad_word(bad_word),
        .bad_count(bad_count));

    wire        pcm_valid, pcm_first;
    wire [15:0] pcm_data;
    wire [47:0] pcm_time;

    decim_s2 #(.LINES(LINES), .COEF_DIR(COEF_DIR)) u_s2 (
        .clk(clk), .rst(dp_rst), .rate(rate), .gain(gain),
        .in_valid(s1_valid), .in_last(s1_last), .in_a(s1_a), .in_b(s1_b), .in_time(frame_time),
        .out_valid(pcm_valid), .out_first(pcm_first), .out_data(pcm_data), .out_time(pcm_time));

    // ---- packets ----
    wire [15:0] overflows;               // of the ring whose turn it is to ask for a status word
    reg  [15:0] status_data;
    integer h;
    always @(posedge clk) begin
        status_data <= 16'd0;
        case (status_addr[5:4])
            2'd0: case (status_addr[3:0])
                4'd0: status_data <= {9'd0, gain, 1'b0, rate_reg, raw, enable};
                4'd1: status_data <= N_MICS;
                4'd2: status_data <= overflows;
                4'd3: status_data <= {7'd0, bad_count};
                default: ;
            endcase
            2'd1: for (h = 0; h < GROUPS; h = h + 1)
                if (status_addr[3:0] == h) status_data <= {10'd0, offsets_eff[6*h +: 6]};
            2'd2: if (status_addr[3:0] < (2*LINES + 15) / 16) status_data <= bad_word;
            default: ;
        endcase
    end
    // words 48 to 52 are the PHY's, 56 to 63 the board's
    wire        status_phy = status_addr[5:4] == 2'd3 && status_addr[3:0] < 4'd5;
    reg         status_is_phy;
    reg         status_is_board;
    always @(posedge clk) begin
        status_is_phy   <= status_phy;
        status_is_board <= &status_addr[5:3];
    end
    assign board_addr = status_addr[2:0];
    assign no_link    = phy_answered && !phy_link;

    wire        buf_clk = tx_clk;
    wire [11:0] buf_addr;
    wire [15:0] buf_data;
    wire [2:0]  wr_gray, rd_gray;
    wire [43:0] lengths;

    reg send;                            // registered: the reset terms reach far
    always @(posedge clk) send <= enable && !dp_rst && rxc_fast && (!to_usb || to_both);

    reg         in_valid, in_first;
    reg  [15:0] in_data;
    reg  [47:0] in_time;
    always @(posedge clk) begin
        in_valid <= raw ? raw_valid : pcm_valid;
        in_first <= raw ? raw_first : pcm_first;
        in_data  <= raw ? raw_word : pcm_data;
        in_time  <= raw ? raw_time : pcm_time;
    end
    wire [15:0] status_word = status_is_board ? board_status : status_is_phy ? phy_status : status_data;
    wire [5:0]  net_status_addr;
    wire [15:0] net_status, net_overflows;

    packetizer #(.N_MICS(N_MICS)) u_packetizer (
        .clk(clk), .rst(rst), .restart(dp_rst), .enable(send), .raw(raw),
        .rate(rate), .gain(gain), .bad_count(bad_count), .status_addr(net_status_addr),
        .status_data(net_status), .overflows(net_overflows), .clear(clear),
        .in_valid(in_valid), .in_first(in_first), .in_data(in_data), .in_time(in_time),
        .tx_clk(buf_clk), .tx_addr(buf_addr), .tx_data(buf_data), .tx_wr_gray(wr_gray),
        .tx_rd_gray(rd_gray), .tx_lengths(lengths), .tx_length(), .most());

    generate
        if (USB_BITS == 0) begin : no_usb
            assign status_addr = net_status_addr;
            assign net_status  = status_word;
            assign overflows   = net_overflows;
            assign {usb_most, usb_data, usb_length, usb_wr_gray} = 0;
            always @(posedge clk) usb_run <= 1'b0;
        end else begin : usb
            reg usb_send;
            always @(posedge clk) begin
                usb_run  <= enable && to_usb && usb_ready && !stop;
                usb_send <= usb_run && !dp_rst;
            end

            // the two rings take turns of 16 clocks at the status words
            wire [5:0]  usb_status_addr;
            wire [15:0] usb_overflows;
            reg  [4:0]  turn;
            reg  [15:0] net_word, usb_word;
            assign status_addr = turn[4] ? usb_status_addr : net_status_addr;
            assign overflows   = turn[4] ? usb_overflows : net_overflows;
            assign net_status  = net_word;
            always @(posedge clk) begin
                turn <= rst ? 5'd0 : turn + 5'd1;
                if (turn == 5'd15) net_word <= status_word;
                if (turn == 5'd31) usb_word <= status_word;
            end
            packetizer #(.N_MICS(N_MICS), .SLOT_BITS(USB_BITS)) u_ring (
                .clk(clk), .rst(rst || !usb_run), .restart(dp_rst), .enable(usb_send), .raw(raw),
                .rate(rate), .gain(gain), .bad_count(bad_count), .status_addr(usb_status_addr),
                .status_data(usb_word), .overflows(usb_overflows), .clear(clear), .most(usb_most),
                .in_valid(in_valid), .in_first(in_first), .in_data(in_data), .in_time(in_time),
                .tx_clk(usb_clk), .tx_addr(usb_addr), .tx_data(usb_data), .tx_wr_gray(usb_wr_gray),
                .tx_rd_gray(usb_rd_gray), .tx_length(usb_length), .tx_lengths());
        end
    endgenerate

    // destination: copied from the receiver's clock to the transmitter's
    reg [2:0]  dst_sync;
    reg        dest_valid;
    reg [47:0] dest_mac;
    reg [31:0] dest_ip;
    reg [15:0] dest_port;
    always @(posedge tx_clk) begin
        dst_sync <= {dst_sync[1:0], ctl_toggle};
        if (dst_sync[2] ^ dst_sync[1]) begin
            dest_valid <= 1'b1;
            dest_mac   <= src_mac;
            dest_ip    <= src_ip;
            dest_port  <= src_port;
        end
        if (tx_rst) begin
            dest_valid <= 1'b0;
            dst_sync   <= 3'd0;
        end
    end

    eth_tx u_tx (
        .clk(tx_clk), .rst(tx_rst), .dest_valid(dest_valid), .dest_mac(dest_mac),
        .dest_ip(dest_ip), .dest_port(dest_port), .buf_addr(buf_addr), .buf_data(buf_data),
        .wr_gray(wr_gray), .rd_gray(rd_gray), .lengths(lengths), .txd(txd), .tx_en(tx_en));
endmodule
