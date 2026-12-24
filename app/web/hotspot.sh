#!/bin/sh
# SPDX-License-Identifier: MIT
# The camera's own Wi-Fi, by NetworkManager, for wcamd --hotspot: run as "hotspot.sh on|off" with
# WCAM_SSID and WCAM_PASSWORD from wcamd. UNTESTED: never run against NetworkManager or a radio.
# For the device; not for a PC, whose network it would change.
# WCAM_WIFI: the Wi-Fi interface (wlan0).
set -eu
name=wcam-phone

off() {
    all=$(nmcli -g NAME connection show)          # by itself: a NetworkManager that fails is a failure
    if printf '%s\n' "$all" | grep -qx "$name"; then nmcli connection delete "$name"; fi
}

case $1 in
on)
    off
    # the password is neither saved by NetworkManager (psk-flags 2) nor among anyone's arguments
    nmcli connection add type wifi ifname "${WCAM_WIFI:-wlan0}" con-name "$name" autoconnect no \
        ssid "$WCAM_SSID" 802-11-wireless.mode ap 802-11-wireless.band bg \
        wifi-sec.key-mgmt wpa-psk wifi-sec.proto rsn wifi-sec.psk-flags 2 \
        ipv4.method shared ipv4.addresses 10.42.0.1/24 ipv6.method disabled
    printf '802-11-wireless-security.psk:%s\n' "$WCAM_PASSWORD" |
        nmcli connection up "$name" passwd-file /dev/stdin
    ;;
off)
    off
    ;;
*)
    echo "usage: hotspot.sh on|off" >&2
    exit 2
    ;;
esac
