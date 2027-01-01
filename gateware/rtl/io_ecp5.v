// SPDX-License-Identifier: CERN-OHL-S-2.0
// What the board tops share: resets, the I/O cells and the core. Every PDM and RGMII signal is
// registered in its I/O cell.
module io_ecp5 #(
    parameter N_MICS = 208,
    parameter LINES = N_MICS / 2,
    parameter GROUPS = (LINES + 7) / 8,
    parameter CLOCKS = GROUPS,      // copies of the PDM clock
    parameter MIC_START = 240000,
    // DELAYG steps of 25 ps on RXD and RX_CTL. The clock reaches the I/O registers late: without a
    // delay they need 3.0 ns of hold (ECP5 datasheet, table 3.22), and a PHY gives 1.2. 39 is
    // Lattice's SCLK_CENTERED, for a PHY that delays RXC: 0.52 ns of setup and of hold are enough.
    // The simulation has no such delays, and nextpnr does not check them.
    parameter RX_DELAY = 39,
    parameter [4:0] PHY_ADDR = 5'd1,  // see mdio.v
    parameter POLL_BITS = 24,
    parameter COEF_DIR = "coef",
    parameter USB_BITS = 0,           // see core.v
    parameter USB_TOP = USB_BITS == 0 ? 1 : USB_BITS
) (
    input  wire              clk,         // 96 MHz
    input  wire              tx_clk,      // 125 MHz
    input  wire              locked,      // PLLs
    output wire [CLOCKS-1:0] pdm_clk,     // one per clock buffer, all alike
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
    // for what only one board has: see core.v
    input  wire              phy_off,
    output wire              rst,
    output wire              ctl_write,
    output wire [15:0]       ctl_addr,
    output wire [15:0]       ctl_data,
    output wire [2:0]        board_addr,
    input  wire [15:0]       board_status,
    output wire              no_link,
    output wire              time_mark,
    input  wire              usb_ready,
    input  wire              to_usb,
    input  wire              to_both,
    input  wire              stop,
    input  wire [32:0]       usb_ctl,
    output wire              usb_run,
    output wire [5:0]        usb_most,
    input  wire              usb_clk,
    input  wire [USB_TOP+9:0] usb_addr,
    output wire [15:0]       usb_data,
    output wire [10:0]       usb_length,
    output wire [USB_TOP:0]  usb_wr_gray,
    input  wire [USB_TOP:0]  usb_rd_gray
);
    // reset: held until the PLL locks, then released in each clock domain
    reg [3:0] rst_sys = 4'hf, rst_tx = 4'hf, rst_rx = 4'hf;
    always @(posedge clk or negedge locked)
        if (!locked) rst_sys <= 4'hf; else rst_sys <= rst_sys << 1;
    always @(posedge tx_clk or negedge locked)
        if (!locked) rst_tx <= 4'hf; else rst_tx <= rst_tx << 1;
    always @(posedge rgmii_rxc or negedge locked)
        if (!locked) rst_rx <= 4'hf; else rst_rx <= rst_rx << 1;

    assign rst = rst_sys[3];

    // PHY reset: released 11 ms after lock
    reg [20:0] phy_cnt = 21'd0;
    always @(posedge clk)
        if (rst_sys[3]) phy_cnt <= 21'd0;
        else if (!phy_cnt[20]) phy_cnt <= phy_cnt + 21'd1;
    assign phy_rst_n = phy_cnt[20];

    wire             pdm_clk_i, tx_en, mdio_o, mdio_oe;
    assign phy_mdio = mdio_oe ? mdio_o : 1'bz;
    wire [7:0]       txd, rxd;
    wire [1:0]       rx_ctl;
    wire [LINES-1:0] q0, q1;

    genvar i;
    generate
        for (i = 0; i < LINES; i = i + 1) begin : data_in
            IDDRX1F u (.D(pdm_d[i]), .SCLK(clk), .RST(1'b0), .Q0(q0[i]), .Q1(q1[i]));
        end
        for (i = 0; i < CLOCKS; i = i + 1) begin : clock_out
            ODDRX1F u (.D0(pdm_clk_i), .D1(pdm_clk_i), .SCLK(clk), .RST(1'b0), .Q(pdm_clk[i]));
        end
        // RGMII: low nibble and TX_EN on the rising edge, high nibble and EN^ERR on the falling
        for (i = 0; i < 4; i = i + 1) begin : rgmii
            wire d;
            ODDRX1F tx (.D0(txd[i]), .D1(txd[i+4]), .SCLK(tx_clk), .RST(1'b0), .Q(rgmii_txd[i]));
            DELAYG #(.DEL_MODE("USER_DEFINED"), .DEL_VALUE(RX_DELAY)) dly (.A(rgmii_rxd[i]), .Z(d));
            IDDRX1F rx (.D(d), .SCLK(rgmii_rxc), .RST(1'b0), .Q0(rxd[i]), .Q1(rxd[i+4]));
        end
    endgenerate
    ODDRX1F u_txc (.D0(1'b1), .D1(1'b0), .SCLK(tx_clk), .RST(1'b0), .Q(rgmii_txc));
    ODDRX1F u_txctl (.D0(tx_en), .D1(tx_en), .SCLK(tx_clk), .RST(1'b0), .Q(rgmii_tx_ctl));
    wire rx_ctl_d;
    DELAYG #(.DEL_MODE("USER_DEFINED"), .DEL_VALUE(RX_DELAY)) u_rxctl_dly (.A(rgmii_rx_ctl), .Z(rx_ctl_d));
    IDDRX1F u_rxctl (.D(rx_ctl_d), .SCLK(rgmii_rxc), .RST(1'b0), .Q0(rx_ctl[0]), .Q1(rx_ctl[1]));

    core #(.N_MICS(N_MICS), .MIC_START(MIC_START), .PHY_ADDR(PHY_ADDR),
           .POLL_BITS(POLL_BITS), .COEF_DIR(COEF_DIR), .USB_BITS(USB_BITS)) u_core (
        .clk(clk), .rst(rst_sys[3]), .pdm_clk(pdm_clk_i), .q0(q0), .q1(q1),
        .tx_clk(tx_clk), .tx_rst(rst_tx[3]), .txd(txd), .tx_en(tx_en),
        .rx_clk(rgmii_rxc), .rx_rst(rst_rx[3]), .rxd(rxd), .rx_dv(rx_ctl[0]),
        .rx_err(rx_ctl[0] ^ rx_ctl[1]), .mdc(phy_mdc), .mdio_o(mdio_o), .mdio_oe(mdio_oe),
        .mdio_i(phy_mdio), .led(led), .phy_off(phy_off), .ctl_write(ctl_write), .wr_addr(ctl_addr),
        .wr_data(ctl_data), .board_addr(board_addr), .board_status(board_status), .no_link(no_link),
        .time_mark(time_mark), .usb_ready(usb_ready), .to_usb(to_usb), .to_both(to_both), .stop(stop),
        .usb_ctl(usb_ctl), .usb_run(usb_run), .usb_most(usb_most), .usb_clk(usb_clk), .usb_addr(usb_addr),
        .usb_data(usb_data), .usb_length(usb_length), .usb_wr_gray(usb_wr_gray), .usb_rd_gray(usb_rd_gray));
endmodule
