// SPDX-License-Identifier: CERN-OHL-S-2.0
// Receives control packets: UDP to port 5000 with a 6-byte payload "WC", address, value (both
// 16 bit, little-endian). The MAC and IP destination are not checked, so broadcast works and no ARP
// is needed. A packet with a good FCS updates the outputs and flips `toggle`.
module eth_rx #(
    parameter [15:0] PORT = 16'd5000
) (
    input  wire        clk,
    input  wire        rst,
    input  wire [7:0]  rxd,
    input  wire        rx_dv,
    input  wire        rx_err,
    output reg         toggle,
    output reg  [47:0] src_mac,
    output reg  [31:0] src_ip,
    output reg  [15:0] src_port,
    output reg  [15:0] wr_addr,
    output reg  [15:0] wr_data
);
    reg        in_frame, ok, done, long_enough;
    reg [6:0]  n;              // byte index after the SFD, saturates
    reg [31:0] crc;
    reg [47:0] mac;
    reg [31:0] ip;
    reg [15:0] port, addr, data;

    function [31:0] crc_next(input [31:0] c, input [7:0] d);
        integer k;
        begin
            crc_next = c ^ {24'd0, d};
            for (k = 0; k < 8; k = k + 1)
                crc_next = crc_next[0] ? (crc_next >> 1) ^ 32'hEDB88320 : crc_next >> 1;
        end
    endfunction

    // byte n of an accepted frame must equal this, where it is fixed
    reg [7:0] want;
    reg       fixed;
    always @* begin
        fixed = 1'b1;
        case (n)
            7'd12: want = 8'h08;
            7'd13: want = 8'h00;
            7'd14: want = 8'h45;
            7'd23: want = 8'd17;
            7'd36: want = PORT[15:8];
            7'd37: want = PORT[7:0];
            7'd42: want = "W";
            7'd43: want = "C";
            default: begin want = 8'h00; fixed = 1'b0; end
        endcase
    end

    always @(posedge clk) begin
        done <= 1'b0;
        if (!rx_dv) begin
            if (in_frame) done <= 1'b1;
            in_frame <= 1'b0;
            n        <= 7'd0;
            if (!in_frame) begin
                crc         <= 32'hFFFFFFFF;
                ok          <= 1'b1;
                long_enough <= 1'b0;
            end
        end else if (!in_frame) begin
            if (rxd == 8'hD5) in_frame <= 1'b1;
        end else begin
            if (n != 7'd127) n <= n + 7'd1;
            crc <= crc_next(crc, rxd);
            if (n == 7'd47) long_enough <= 1'b1;
            if (rx_err || (fixed && rxd != want)) ok <= 1'b0;
            if (n >= 7'd6 && n < 7'd12) mac <= {mac[39:0], rxd};
            if (n >= 7'd26 && n < 7'd30) ip <= {ip[23:0], rxd};
            if (n >= 7'd34 && n < 7'd36) port <= {port[7:0], rxd};
            if (n >= 7'd44 && n < 7'd46) addr <= {rxd, addr[15:8]};
            if (n >= 7'd46 && n < 7'd48) data <= {rxd, data[15:8]};
        end
        // the CRC of a frame with its own FCS appended leaves this residue
        if (done && ok && long_enough && crc == 32'hDEBB20E3) begin
            toggle   <= !toggle;
            src_mac  <= mac;
            src_ip   <= ip;
            src_port <= port;
            wr_addr  <= addr;
            wr_data  <= data;
        end
        if (rst) begin
            in_frame <= 1'b0;
            done     <= 1'b0;
            toggle   <= 1'b0;
        end
    end
endmodule
