// SPDX-License-Identifier: CERN-OHL-S-2.0
// Sends each committed packet buffer slot as one Ethernet / IPv4 / UDP frame (GMII, 1 Gbit/s).
// No ARP: the destination is the source of the last control packet. UDP checksum 0 (none).
module eth_tx #(
    parameter [47:0] SRC_MAC = 48'h02_57_43_00_00_01,
    parameter [31:0] SRC_IP = {8'd192, 8'd168, 8'd77, 8'd2},
    parameter [15:0] SRC_PORT = 16'd5000
) (
    input  wire        clk,          // 125 MHz
    input  wire        rst,
    input  wire        dest_valid,
    input  wire [47:0] dest_mac,
    input  wire [31:0] dest_ip,
    input  wire [15:0] dest_port,
    output wire [11:0] buf_addr,
    input  wire [15:0] buf_data,
    input  wire [2:0]  wr_gray,
    output reg  [2:0]  rd_gray,
    input  wire [43:0] lengths,
    output reg  [7:0]  txd,
    output reg         tx_en
);
    localparam S_IDLE = 3'd0, S_SUM = 3'd1, S_PRE = 3'd2, S_HDR = 3'd3, S_DATA = 3'd4,
               S_FCS = 3'd5, S_GAP = 3'd6;

    reg [2:0]  state;
    reg [10:0] cnt;
    reg [2:0]  rd, wr_s1, wr_s2;
    reg [10:0] plen;
    reg [31:0] crc;
    reg [19:0] sum;
    reg [47:0] mac;
    reg [31:0] ip;
    reg [15:0] port;

    reg [15:0]  ip_len, udp_len;    // registered ahead of the checksum, which needs its own adder
    wire [16:0] fold1 = {1'b0, sum[15:0]} + {13'd0, sum[19:16]};
    wire [15:0] fold2 = fold1[15:0] + {15'd0, fold1[16]};
    wire [15:0] ip_sum = ~fold2;

    function [31:0] crc_next(input [31:0] c, input [7:0] d);
        integer k;
        begin
            crc_next = c ^ {24'd0, d};
            for (k = 0; k < 8; k = k + 1)
                crc_next = crc_next[0] ? (crc_next >> 1) ^ 32'hEDB88320 : crc_next >> 1;
        end
    endfunction

    // 42 header bytes, first byte in the top bits
    wire [335:0] hdr = {mac, SRC_MAC, 16'h0800,
                        8'h45, 8'h00, ip_len, 16'h0000, 16'h4000, 8'd64, 8'd17, ip_sum,
                        SRC_IP, ip,
                        SRC_PORT, port, udp_len, 16'h0000};
    reg [335:0] hdr_sh;

    // payload byte `cnt`: the address runs two bytes ahead because the buffer read takes two clocks
    wire [10:0] next_byte = state == S_DATA ? cnt + 11'd2 : 11'd0;
    assign buf_addr = {rd[1:0], next_byte[10:1]};

    // The byte is chosen in one clock and sent, and added to the CRC, in the next.
    reg [7:0] byte_out, b;
    reg       en, in_crc, fcs, b_en, b_crc, b_fcs;
    always @* begin
        byte_out = 8'd0;
        en = 1'b0;
        in_crc = 1'b0;
        fcs = 1'b0;
        case (state)
            S_PRE:  begin en = 1'b1; byte_out = cnt == 11'd7 ? 8'hD5 : 8'h55; end
            S_HDR:  begin en = 1'b1; in_crc = 1'b1; byte_out = hdr_sh[335:328]; end
            S_DATA: begin en = 1'b1; in_crc = 1'b1; byte_out = cnt[0] ? buf_data[15:8] : buf_data[7:0]; end
            S_FCS:  begin en = 1'b1; fcs = 1'b1; end
            default: ;
        endcase
    end

    wire [2:0] rd_next = rd + 3'd1;

    always @(posedge clk) begin
        ip_len  <= 16'd28 + plen;
        udp_len <= 16'd8 + plen;
        wr_s1 <= wr_gray;
        wr_s2 <= wr_s1;
        b     <= byte_out;
        b_en  <= en;
        b_crc <= in_crc;
        b_fcs <= fcs;
        txd   <= b_fcs ? ~crc[7:0] : b;
        tx_en <= b_en;
        cnt   <= cnt + 11'd1;
        if (!b_en)      crc <= 32'hFFFFFFFF;
        else if (b_crc) crc <= crc_next(crc, b);
        else if (b_fcs) crc <= crc >> 8;
        case (state)
            S_IDLE: begin
                cnt <= 11'd0;
                if (wr_s2 != rd_gray) begin
                    plen <= lengths[11*rd[1:0] +: 11];
                    mac  <= dest_mac;
                    ip   <= dest_ip;
                    port <= dest_port;
                    if (dest_valid)
                        state <= S_SUM;
                    else begin
                        rd      <= rd_next;
                        rd_gray <= rd_next ^ (rd_next >> 1);
                    end
                end
            end
            S_SUM: begin
                // IPv4 header checksum, one word per clock
                case (cnt[3:0])
                    4'd0: sum <= 20'h4500 + 20'h4000;
                    4'd1: sum <= sum + 20'h4011;
                    4'd2: sum <= sum + ip_len;
                    4'd3: sum <= sum + SRC_IP[31:16];
                    4'd4: sum <= sum + SRC_IP[15:0];
                    4'd5: sum <= sum + ip[31:16];
                    4'd6: sum <= sum + ip[15:0];
                    default: begin state <= S_PRE; cnt <= 11'd0; end
                endcase
            end
            S_PRE: if (cnt == 11'd7) begin state <= S_HDR; cnt <= 11'd0; hdr_sh <= hdr; end
            S_HDR: begin
                hdr_sh <= hdr_sh << 8;
                if (cnt == 11'd41) begin state <= S_DATA; cnt <= 11'd0; end
            end
            S_DATA: if (cnt == plen - 11'd1) begin state <= S_FCS; cnt <= 11'd0; end
            S_FCS: begin
                if (cnt == 11'd3) begin
                    state   <= S_GAP;
                    cnt     <= 11'd0;
                    rd      <= rd_next;
                    rd_gray <= rd_next ^ (rd_next >> 1);
                end
            end
            S_GAP: if (cnt == 11'd11) state <= S_IDLE;
            default: state <= S_IDLE;
        endcase
        if (rst) begin
            state   <= S_IDLE;
            rd      <= 3'd0;
            rd_gray <= 3'd0;
            tx_en   <= 1'b0;
            b_en    <= 1'b0;
        end
    end
endmodule
