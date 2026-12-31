// SPDX-License-Identifier: CERN-OHL-S-2.0
// The PHY's management port (IEEE 802.3 clause 22): a poller of the standard registers, so that any
// gigabit PHY will do, and one register read or write at a time for the host.
//
// Polled every 2^POLL_BITS clocks: registers 1, 4, 5, 9, 10. A PHY is one that answers a read of
// register 1: it pulls the second turnaround bit low. Until one has answered, every address from
// PHY_ADDR on is tried in turn.
//
// status, by status_addr:
//   0  bit 0 answered, 1 link, 3:2 speed (0 10M, 1 100M, 2 1000M, 3 not negotiated), 4 full duplex,
//      5 RXC runs at 125 MHz (from the top level, not from the PHY), 12:8 PHY address
//   1  times the link was lost
//   2  idle errors the PHY's 1000BASE-T receiver has counted (register 10), summed; stops at 65535
//   3  the host's last finished access: bit 15 write, 14 answered (reads only), 13 toggles with each,
//      12:8 PHY address, 4:0 register
//   4  what that access read
module mdio #(
    parameter [4:0] PHY_ADDR = 5'd1,
    parameter POLL_BITS = 24          // 175 ms at 96 MHz
) (
    input  wire        clk,           // 96 MHz; MDC is clk / 64 = 1.5 MHz
    input  wire        rst,
    output reg         mdc,
    output reg         mdio_o,
    output reg         mdio_oe,
    input  wire        mdio_i,
    input  wire        cmd_write,     // host access: cmd = {write, 2'b0, phy, 3'b0, register}
    input  wire        data_write,    // the data of the next write
    input  wire        addr_write,    // poll this address from now on
    input  wire [15:0] value,         // for the three above
    input  wire        off,           // the PHY is to be off but for this port (register 0, bit 11)
    input  wire        clear,         // the two counters
    input  wire        rxc_fast,
    input  wire [2:0]  status_addr,
    output reg  [15:0] status,
    output reg         answered,
    output reg         link
);
    reg [15:0] wdata, pending_cmd;
    reg        pending;
    reg [4:0]  phy;
    reg        found;                  // a PHY has answered: stay at its address

    reg [POLL_BITS-1:0] timer;
    reg        due;                    // a poll is to start

    // one frame: 64 bits of 64 clocks; MDC is low in the first half of each
    reg        busy, host, power;      // whose frame this is: the host's, power's, else the poll's
    reg        is_off;                 // what the PHY was last told
    reg        done;                   // a frame has just ended: rx holds what it read
    reg [11:0] at;                     // bit, phase
    reg        write;
    reg [31:0] out;                    // the frame after the preamble
    reg [16:0] rx;                     // the second turnaround bit, then the data
    reg        in_meta, in;
    wire [5:0] bit_n = at[11:6];

    reg [2:0]  step;                   // of a poll: registers 1, 4, 5, 9, 10
    reg        polling;
    wire [4:0] poll_reg = step == 3'd0 ? 5'd1 : step == 3'd1 ? 5'd4 : step == 3'd2 ? 5'd5 :
                          step == 3'd3 ? 5'd9 : 5'd10;
    // what the poll has read so far
    reg        up;
    reg [3:0]  common;                 // abilities of both ends: 100 full, half, 10 full, half
    reg [1:0]  gig_adv;                // we offer 1000 full, half

    reg [1:0]  speed;
    reg        full;
    reg [15:0] losses, errors;
    reg        echo_write, echo_ok, echo_toggle;
    reg [4:0]  echo_phy, echo_reg;
    reg [15:0] read_data;

    wire       gig_full = gig_adv[1] && rx[11], gig_half = gig_adv[0] && rx[10];
    wire [16:0] error_sum = errors + rx[7:0];

    wire start_power = !busy && !done && !polling && found && off != is_off;
    wire start_host  = !busy && !done && !polling && pending && !start_power;
    wire start_poll  = !busy && !done && (polling || (!pending && due && !start_power));

    always @(posedge clk) begin
        in_meta <= mdio_i;
        in      <= in_meta;
        timer   <= timer + 1'b1;
        if (&timer) due <= 1'b1;
        done <= 1'b0;

        if (data_write) wdata <= value;

        if (start_power || start_host || start_poll) begin
            busy  <= 1'b1;
            host  <= start_host;
            power <= start_power;
            at    <= 12'd0;
            if (start_power) begin
                // the register's reset value and the bit; the PHY begins anew when it is cleared
                is_off <= off;
                write  <= 1'b1;
                out    <= {2'b01, 2'b01, phy, 5'd0, 2'b10, 16'h1040 | off << 11};
            end else if (start_host) begin
                pending <= 1'b0;
                write   <= pending_cmd[15];
                out     <= {2'b01, pending_cmd[15] ? 2'b01 : 2'b10, pending_cmd[12:8],
                            pending_cmd[4:0], 2'b10, wdata};
                echo_phy <= pending_cmd[12:8];
                echo_reg <= pending_cmd[4:0];
            end else begin
                due     <= 1'b0;
                polling <= 1'b1;
                write   <= 1'b0;
                out     <= {2'b01, 2'b10, phy, poll_reg, 2'b10, 16'd0};
            end
        end else if (busy) begin
            at  <= at + 12'd1;
            mdc <= at[5];
            if (at[5:0] == 6'd0) begin
                mdio_o  <= bit_n < 6'd32 || out[31];
                mdio_oe <= write || bit_n < 6'd46;
                if (bit_n >= 6'd32) out <= out << 1;
            end
            // the end of the low phase: a PHY's bit has had a whole MDC period to get here
            if (at[5:0] == 6'd31 && bit_n >= 6'd47) rx <= {rx[15:0], in};
            if (&at) begin
                busy    <= 1'b0;
                done    <= 1'b1;
                mdc     <= 1'b0;
                mdio_oe <= 1'b0;
            end
        end

        if (done && host) begin
            echo_write  <= write;
            echo_ok     <= !write && !rx[16];
            echo_toggle <= !echo_toggle;
            read_data   <= rx[15:0];
        end
        if (done && !host && !power) begin
            step <= step + 3'd1;
            // register 1 has bits that are always 1: all zeros is a line stuck low
            if (rx[16] || (step == 3'd0 && rx[15:0] == 16'd0)) begin
                // nothing there: not a link, whatever the data says
                answered <= 1'b0;
                link     <= 1'b0;
                speed    <= 2'd0;
                full     <= 1'b0;
                if (link && !(&losses)) losses <= losses + 16'd1;
                polling <= 1'b0;
                step    <= 3'd0;
                if (!found) begin
                    phy <= phy + 5'd1;
                    if (phy + 5'd1 != PHY_ADDR) due <= 1'b1;
                end
            end else case (step)
                3'd0: begin
                    answered <= 1'b1;
                    found    <= 1'b1;
                    up       <= rx[2];
                end
                3'd1: common <= rx[8:5];
                3'd2: common <= common & rx[8:5];
                3'd3: gig_adv <= rx[9:8];
                default: begin
                    step    <= 3'd0;
                    polling <= 1'b0;
                    errors  <= error_sum[16] ? 16'hFFFF : error_sum[15:0];
                    link    <= up;
                    if (link && !up && !(&losses)) losses <= losses + 16'd1;
                    if (!up)                 {speed, full} <= {2'd0, 1'b0};
                    else if (gig_full)       {speed, full} <= {2'd2, 1'b1};
                    else if (gig_half)       {speed, full} <= {2'd2, 1'b0};
                    else if (common[3])      {speed, full} <= {2'd1, 1'b1};
                    else if (common[2])      {speed, full} <= {2'd1, 1'b0};
                    else if (common[1])      {speed, full} <= {2'd0, 1'b1};
                    else if (common[0])      {speed, full} <= {2'd0, 1'b0};
                    else                     {speed, full} <= {2'd3, 1'b0};
                end
            endcase
        end

        // after the above: what the host asks for now wins
        if (cmd_write) begin
            pending     <= 1'b1;
            pending_cmd <= value;
        end
        if (addr_write) begin
            phy   <= value[4:0];
            found <= 1'b1;
        end
        if (clear) begin
            losses <= 16'd0;
            errors <= 16'd0;
        end

        case (status_addr)
            3'd0: status <= {3'd0, phy, 2'd0, rxc_fast, full, speed, link, answered};
            3'd1: status <= losses;
            3'd2: status <= errors;
            3'd3: status <= {echo_write, echo_ok, echo_toggle, echo_phy, 3'd0, echo_reg};
            3'd4: status <= read_data;
            default: status <= 16'd0;
        endcase

        if (rst) begin
            {mdc, mdio_oe, busy, done, pending, polling, due, found, answered, link, is_off} <= 0;
            {step, timer, speed, full, losses, errors, echo_write, echo_ok, echo_toggle} <= 0;
            {echo_phy, echo_reg, read_data} <= 0;
            mdio_o <= 1'b1;
            phy    <= PHY_ADDR;
        end
    end
endmodule
