// SPDX-License-Identifier: CERN-OHL-S-2.0
// Top for the array board, LFE5U-25F (caBGA256): 24 MHz oscillator, 125 MHz from the PHY, which
// also delays RXC. All logic is in io_ecp5.v and core.v.
module top #(
    parameter N_MICS = 208,
    parameter LINES = N_MICS / 2,
    parameter GROUPS = (LINES + 7) / 8,
    // The board has 13 clock buffers, and a partial build's microphones are spread over all of them:
    // its line i is the i-th fitted line of the board, by the constraints (scripts/pins.py).
    parameter CLOCKS = 13,
    parameter MIC_START = 240000,
    parameter [4:0] PHY_ADDR = 5'd1,  // the board's straps
    parameter POLL_BITS = 24,
    parameter COEF_DIR = "coef"
) (
    input  wire              clk_osc,     // 24 MHz
    input  wire              clk125,      // 125 MHz from the PHY's CLKOUT
    output wire [CLOCKS-1:0] pdm_clk,     // one per clock buffer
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
    output wire              led          // see core.v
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

    io_ecp5 #(.N_MICS(N_MICS), .CLOCKS(CLOCKS), .MIC_START(MIC_START), .PHY_ADDR(PHY_ADDR),
              .POLL_BITS(POLL_BITS), .COEF_DIR(COEF_DIR)) u_io (
        .clk(clk), .tx_clk(clk125), .locked(locked),
        .pdm_clk(pdm_clk), .pdm_d(pdm_d), .rgmii_txc(rgmii_txc), .rgmii_txd(rgmii_txd),
        .rgmii_tx_ctl(rgmii_tx_ctl), .rgmii_rxc(rgmii_rxc), .rgmii_rxd(rgmii_rxd),
        .rgmii_rx_ctl(rgmii_rx_ctl), .phy_rst_n(phy_rst_n), .phy_mdc(phy_mdc),
        .phy_mdio(phy_mdio), .led(led),
        .phy_off(1'b0), .board_status(16'd0), .rst(), .ctl_write(), .ctl_addr(), .ctl_data(),
        .board_addr(), .no_link(), .time_mark());
endmodule
