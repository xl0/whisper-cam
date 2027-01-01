// SPDX-License-Identifier: CERN-OHL-S-2.0
// Top for the Colorlight i5 v7.0 (LFE5U-25F-6BG381C, B50612D PHY) with the 32-microphone tile.
// The module has a 25 MHz oscillator only, and the PHY gives the FPGA no 125 MHz but RXC: the
// stream is sent on that, so it needs a gigabit link.
module top_i5 #(
    parameter N_MICS = 32,
    parameter LINES = N_MICS / 2,
    parameter GROUPS = (LINES + 7) / 8,
    parameter MIC_START = 240000,
    // Where the module's B50612Ds answer is in none of our sources: the search starts at 0 and takes
    // the first. Both PHYs share MDC and MDIO, so that may be the other port's (register 0x32).
    parameter [4:0] PHY_ADDR = 5'd0,
    parameter POLL_BITS = 24,
    parameter COEF_DIR = "coef"
) (
    input  wire              clk_osc,     // 25 MHz
    output wire [GROUPS-1:0] pdm_clk,     // one per clock buffer: 8 lines, 16 mics
    input  wire [LINES-1:0]  pdm_d,
    output wire              rgmii_txc,   // the PHY adds the TXC delay
    output wire [3:0]        rgmii_txd,
    output wire              rgmii_tx_ctl,
    input  wire              rgmii_rxc,
    input  wire [3:0]        rgmii_rxd,
    input  wire              rgmii_rx_ctl,
    output wire              phy_rst_n,
    output wire              phy_mdc,
    inout  wire              phy_mdio,
    output wire              led_n        // low while streaming; see core.v
);
    // 96 MHz from 25 needs two PLLs: 25 -> 120 (VCO 600), then 120 / 5 * 4 = 96 (VCO 576)
    wire clk100, clk120, clk, locked1, locked2;
    (* FREQUENCY_PIN_CLKI="25", FREQUENCY_PIN_CLKOP="100", FREQUENCY_PIN_CLKOS="120" *)
    EHXPLLL #(
        .CLKI_DIV(1), .CLKFB_DIV(4), .CLKOP_DIV(6), .CLKOP_CPHASE(2), .CLKOP_FPHASE(0),
        .CLKOS_DIV(5), .CLKOS_CPHASE(2), .CLKOS_FPHASE(0),
        .CLKOP_ENABLE("ENABLED"), .CLKOS_ENABLE("ENABLED"), .FEEDBK_PATH("CLKOP"),
        .PLLRST_ENA("DISABLED")
    ) pll1 (
        .CLKI(clk_osc), .CLKFB(clk100), .CLKOP(clk100), .CLKOS(clk120), .LOCK(locked1),
        .RST(1'b0), .STDBY(1'b0), .PHASESEL0(1'b0), .PHASESEL1(1'b0), .PHASEDIR(1'b0),
        .PHASESTEP(1'b0), .PHASELOADREG(1'b0), .ENCLKOP(1'b0));
    (* FREQUENCY_PIN_CLKI="120", FREQUENCY_PIN_CLKOP="96" *)
    EHXPLLL #(
        .CLKI_DIV(5), .CLKFB_DIV(4), .CLKOP_DIV(6), .CLKOP_CPHASE(2), .CLKOP_FPHASE(0),
        .CLKOP_ENABLE("ENABLED"), .FEEDBK_PATH("CLKOP"), .PLLRST_ENA("ENABLED")
    ) pll2 (
        .CLKI(clk120), .CLKFB(clk), .CLKOP(clk), .LOCK(locked2),
        .RST(!locked1), .STDBY(1'b0), .PHASESEL0(1'b0), .PHASESEL1(1'b0), .PHASEDIR(1'b0),
        .PHASESTEP(1'b0), .PHASELOADREG(1'b0), .ENCLKOP(1'b0));

    wire led;
    assign led_n = !led;

    // The default RX_DELAY: the B50612D delays RXC after reset. LiteEth uses 80 on this module, which
    // by the datasheets needs up to 2 ns of setup where the PHY promises 1.2: try it if frames fail.
    io_ecp5 #(.N_MICS(N_MICS), .MIC_START(MIC_START), .PHY_ADDR(PHY_ADDR), .POLL_BITS(POLL_BITS),
              .COEF_DIR(COEF_DIR)) u_io (
        .clk(clk), .tx_clk(rgmii_rxc), .locked(locked1 && locked2),
        .pdm_clk(pdm_clk), .pdm_d(pdm_d), .rgmii_txc(rgmii_txc), .rgmii_txd(rgmii_txd),
        .rgmii_tx_ctl(rgmii_tx_ctl), .rgmii_rxc(rgmii_rxc), .rgmii_rxd(rgmii_rxd),
        .rgmii_rx_ctl(rgmii_rx_ctl), .phy_rst_n(phy_rst_n), .phy_mdc(phy_mdc),
        .phy_mdio(phy_mdio), .led(led),
        .phy_off(1'b0), .board_status(16'd0), .rst(), .ctl_write(), .ctl_addr(), .ctl_data(),
        .board_addr(), .no_link(), .time_mark(),
        .usb_ready(1'b0), .to_usb(1'b0), .to_both(1'b0), .stop(1'b0), .usb_ctl(33'd0), .usb_run(),
        .usb_most(), .usb_clk(1'b0), .usb_addr(11'd0), .usb_data(), .usb_length(), .usb_wr_gray(),
        .usb_rd_gray(2'd0));
endmodule
