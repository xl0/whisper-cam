// SPDX-License-Identifier: CERN-OHL-S-2.0
// Top for the small board (hardware/tile), LFE5U-25F (caBGA256): 32 microphones, the array's
// oscillator and PHY, and a USB3320 whose USB device is still to be written: so far it is held in
// reset, and the host may let it go and read its registers. Registers 0x40 to 0x42 and status
// words 56 to 59: ../README.md.
module top_tile #(
    parameter N_MICS = 32,
    parameter LINES = N_MICS / 2,
    parameter GROUPS = (LINES + 7) / 8,   // clock buffers: FCLK0 clocks lines 0-7, FCLK1 8-15
    parameter MIC_START = 240000,
    parameter [4:0] PHY_ADDR = 5'd1,      // the board's straps
    parameter POLL_BITS = 24,
    parameter NO_LINK_BITS = 30,          // 11 s without a link before the PHY may go off by itself
    parameter COEF_DIR = "coef"
) (
    input  wire              clk_osc,     // 24 MHz
    input  wire              clk125,      // 125 MHz from the PHY's CLKOUT; stops when the PHY is off
    output wire [GROUPS-1:0] pdm_clk,
    input  wire [LINES-1:0]  pdm_d,
    output wire              rgmii_txc,   // the PHY adds the TXC delay (straps)
    output wire [3:0]        rgmii_txd,
    output wire              rgmii_tx_ctl,
    input  wire              rgmii_rxc,
    input  wire [3:0]        rgmii_rxd,
    input  wire              rgmii_rx_ctl,
    output wire              phy_rst_n,
    output wire              phy_mdc,
    inout  wire              phy_mdio,
    output wire              led,         // see core.v
    input  wire              ulpi_clk,    // 60 MHz from the USB3320, once out of reset
    inout  wire [7:0]        ulpi_d,
    input  wire              ulpi_dir,
    input  wire              ulpi_nxt,
    output wire              ulpi_stp,
    output wire              ulpi_rst_n,
    input  wire              usb_vbus,    // the socket "Data" has 5 V
    input  wire              car_on,      // the carrier feeds the board
    inout  wire [1:0]        dbg,         // to the carrier: the time stamps' bit 20; the LED
    output wire              uart_tx,     // sends back what comes in: to try the pins
    input  wire              uart_rx
);
    // 24 MHz * 4 = 96 MHz (VCO 576 MHz)
    wire clk, locked;
    (* FREQUENCY_PIN_CLKI="24", FREQUENCY_PIN_CLKOP="96" *)
    EHXPLLL #(
        .CLKI_DIV(1), .CLKFB_DIV(4), .CLKOP_DIV(6), .CLKOP_CPHASE(2), .CLKOP_FPHASE(0),
        .CLKOP_ENABLE("ENABLED"), .FEEDBK_PATH("CLKOP"), .PLLRST_ENA("DISABLED")
    ) pll (
        .CLKI(clk_osc), .CLKFB(clk), .CLKOP(clk), .LOCK(locked),
        .RST(1'b0), .STDBY(1'b0), .PHASESEL0(1'b0), .PHASESEL1(1'b0), .PHASEDIR(1'b0),
        .PHASESTEP(1'b0), .PHASELOADREG(1'b0), .ENCLKOP(1'b0));

    wire        rst, ctl_write, no_link, time_mark;
    wire [15:0] ctl_addr, ctl_data;
    wire [2:0]  status_addr;
    reg  [15:0] status;
    reg         phy_off;

    io_ecp5 #(.N_MICS(N_MICS), .MIC_START(MIC_START), .PHY_ADDR(PHY_ADDR), .POLL_BITS(POLL_BITS),
              .COEF_DIR(COEF_DIR)) u_io (
        .clk(clk), .tx_clk(clk125), .locked(locked),
        .pdm_clk(pdm_clk), .pdm_d(pdm_d), .rgmii_txc(rgmii_txc), .rgmii_txd(rgmii_txd),
        .rgmii_tx_ctl(rgmii_tx_ctl), .rgmii_rxc(rgmii_rxc), .rgmii_rxd(rgmii_rxd),
        .rgmii_rx_ctl(rgmii_rx_ctl), .phy_rst_n(phy_rst_n), .phy_mdc(phy_mdc),
        .phy_mdio(phy_mdio), .led(led),
        .phy_off(phy_off), .rst(rst), .ctl_write(ctl_write), .ctl_addr(ctl_addr),
        .ctl_data(ctl_data), .board_addr(status_addr), .board_status(status), .no_link(no_link),
        .time_mark(time_mark));

    // ---- plugs: sampled every 0.7 ms ----
    reg [15:0] tick;
    reg [1:0]  vbus_s, car_s, rx_s;
    reg        vbus, car;
    always @(posedge clk) begin
        tick   <= tick + 16'd1;
        vbus_s <= {vbus_s[0], usb_vbus};
        car_s  <= {car_s[0], car_on};
        rx_s   <= {rx_s[0], uart_rx};
        if (&tick) {vbus, car} <= {vbus_s[1], car_s[1]};
        if (rst) {tick, vbus, car} <= 0;
    end
    assign uart_tx = rx_s[1];
    // a carrier without power must not be fed through these: off at once
    wire dbg_on = car && car_on;
    assign dbg[0] = dbg_on ? time_mark : 1'bz;
    assign dbg[1] = dbg_on ? led : 1'bz;

    // ---- the PHY's power: off only while "Data" is plugged, so that pulling the plug always
    // brings the network back ----
    reg                    off_now, off_auto, usb_stream;
    reg [NO_LINK_BITS-1:0] alone;        // clocks for which the PHY has said "no link"
    always @(posedge clk) begin
        alone   <= !no_link ? 0 : &alone ? alone : alone + 1'b1;
        phy_off <= vbus && (off_now || (off_auto && usb_stream && &alone));
        if (rst) {alone, phy_off} <= 0;
    end

    // ---- USB3320: one register access at a time. The request and its answer cross as toggles, the
    // words beside them stand still meanwhile ----
    reg         usb_on, ask, busy;
    reg  [15:0] cmd;                      // bit 15 write, 13:8 address, 7:0 data
    reg  [15:0] answer;                   // as cmd, bit 14 toggles
    reg  [15:0] line;                     // times it was told, the last RX CMD
    reg  [2:0]  said_s, rx_told_s, beat_s;
    reg  [12:0] beats, beats_seen;

    reg  [3:0]  usb_rst_n;                // in the chip's clock, which stands while it is in reset
    wire        usb_rst = !usb_rst_n[3];
    always @(posedge ulpi_clk or negedge usb_on)
        if (!usb_on) usb_rst_n <= 4'd0; else usb_rst_n <= {usb_rst_n[2:0], 1'b1};

    reg  [2:0]  ask_s;
    reg         said, rx_told, rx_wait;
    reg  [2:0]  rx_heard_s;
    reg  [7:0]  rdata_q, rx_q;
    reg  [2:0]  beat;                     // 60 MHz / 8
    wire        done, rxcmd_new;
    wire [7:0]  rdata, rxcmd;
    always @(posedge ulpi_clk or posedge usb_rst)
        if (usb_rst) {ask_s, said, rx_told, rx_wait, rx_heard_s, rdata_q, rx_q, beat} <= 0;
        else begin
            beat       <= beat + 3'd1;
            ask_s      <= {ask_s[1:0], ask};
            rx_heard_s <= {rx_heard_s[1:0], rx_told_s[2]};
            if (done) begin
                rdata_q <= rdata;
                said    <= !said;
            end
            // the newest state of the lines, as soon as the last one has got across
            if (rxcmd_new) rx_wait <= 1'b1;
            else if (rx_wait && rx_heard_s[2] == rx_told) begin
                rx_wait <= 1'b0;
                rx_q    <= rxcmd;
                rx_told <= !rx_told;
            end
        end

    ulpi u_ulpi (
        .clk(ulpi_clk), .rst(usb_rst), .data(ulpi_d), .dir(ulpi_dir), .nxt(ulpi_nxt), .stp(ulpi_stp),
        .start(ask_s[2] ^ ask_s[1]), .write(cmd[15]), .addr(cmd[13:8]), .wdata(cmd[7:0]),
        .done(done), .rdata(rdata), .rxcmd_new(rxcmd_new), .rxcmd(rxcmd));

    assign ulpi_rst_n = usb_on;
    always @(posedge clk) begin
        said_s    <= {said_s[1:0], said};
        rx_told_s <= {rx_told_s[1:0], rx_told};
        beat_s    <= {beat_s[1:0], beat[2]};
        // periods of 7.5 MHz in 65536 clocks: 5120 if the chip gives 60 MHz
        beats <= beats + (beat_s[2:1] == 2'b01);
        if (&tick) {beats_seen, beats} <= {beats, 13'd0};

        if (ctl_write && ctl_addr == 16'h0040) {usb_stream, off_auto, off_now} <= ctl_data[2:0];
        if (ctl_write && ctl_addr == 16'h0041) usb_on <= ctl_data[0];
        if (ctl_write && ctl_addr == 16'h0042 && usb_on && !busy) begin
            cmd  <= ctl_data;
            ask  <= !ask;
            busy <= 1'b1;
        end
        if (said_s[2] ^ said_s[1]) begin
            busy   <= 1'b0;
            answer <= {cmd[15], !answer[14], cmd[13:8], cmd[15] ? cmd[7:0] : rdata_q};
        end
        if (rx_told_s[2] ^ rx_told_s[1]) line <= {line[15:8] + 8'd1, rx_q};

        case (status_addr)
            3'd0: status <= {11'd0, busy, usb_on, phy_off, car, vbus};
            3'd1: status <= answer;
            3'd2: status <= line;
            3'd3: status <= {3'd0, beats_seen};
            default: status <= 16'd0;
        endcase
        if (!usb_on) {ask, busy, said_s, rx_told_s, line} <= 0;
        if (rst) {off_now, off_auto, usb_stream, usb_on, cmd, answer, beats, beats_seen} <= 0;
    end
endmodule
