# SPDX-License-Identifier: MIT
"""The carrier board's set-up: 4 layers in JLC's stack JLC04161H-3313 (1.6 mm), net classes, design rules.
In hardware/carrier: `kc py ../lib-tools/setup_carrier_board.py`, then `kc save`. Widths are from `kp calc impedance` over the
0.0994 mm prepreg (er 4.1) to the ground plane; let the fab confirm them. None of this is undone by `kc undo`."""
from kipy.board_types import BoardLayer as L
from kipy.project_types import NetClass, NetClassAssignments, NetClassPatternAssignment

b = pcb.api
if b.get_copper_layer_count() != 4:
    b.set_enabled_layers(4, [l for l in b.get_enabled_layers() if not L.Name(l).endswith('_Cu')])
stack = b.get_stackup()
dielectrics = iter([(99400, 4.1, '3313 RC57'), (1265000, 4.6, 'FR4 core'), (99400, 4.1, '3313 RC57')])
for l in stack.layers:
    if l.type == 2:                                                   # a dielectric
        t, er, name = next(dielectrics)
        l.thickness = l.dielectric.layers[0].thickness = t
        l.dielectric.layers[0].epsilon_r = er
        l.dielectric.layers[0].material_name = name
    elif l.type == 1:                                                 # copper: 1 oz outside, 0.5 oz inside
        l.thickness = 15200 if L.Name(l.layer).startswith('BL_In') else 35000
b.update_stackup(stack)

project = b.get_project()
default = next(c for c in project.get_net_classes() if c.name == 'Default')
nm = lambda v: round(v * 1e6)


def netclass(name, priority, width, clearance, gap=None, via=(0.45, 0.25)):
    c = NetClass(proto=type(default.proto)())
    c.proto.CopyFrom(default.proto)
    c.proto.name, c.priority = name, priority
    c.track_width, c.clearance = nm(width), nm(clearance)
    c.via_diameter, c.via_drill = nm(via[0]), nm(via[1])
    if gap:
        c.diff_pair_track_width, c.diff_pair_gap = nm(width), nm(gap)
    return c


default.track_width, default.clearance, default.via_diameter, default.via_drill = nm(0.127), nm(0.127), nm(0.45), nm(0.25)
project.set_net_classes([default,
                         netclass('USB_90', 1, 0.148, 0.127, gap=0.15),
                         netclass('HDMI_100', 2, 0.115, 0.127, gap=0.15),
                         netclass('ETH_100', 3, 0.115, 0.127, gap=0.15),
                         netclass('PCIE_85', 4, 0.168, 0.127, gap=0.15),
                         netclass('PCIE_CLK_100', 4, 0.115, 0.127, gap=0.15),
                         netclass('POWER', 5, 0.5, 0.2, via=(0.8, 0.4))])

PATTERNS = {'USB_90': ['*/USB0_D?', '*/USB1_D?', '*/USB_OTG_D?', '*/M2_USB_D?', '*/KEYS_D?', '*/TOUCH_D?', '*/SPARE_D?'],
            'HDMI_100': ['*/TMDS_*', '*/HDMI_D?_?', '*/HDMI_CK_?'],
            'ETH_100': ['*/MDI*', '*/ETH?'],
            'PCIE_85': ['*/PCIE_TX*', '*/PCIE_RX_*'],
            'PCIE_CLK_100': ['*/PCIE_CLK_?'],
            'POWER': ['BUS', 'BATA', 'BATB', 'VBUS', 'VM', '5V', '*/CONVM', '*/CONV5', '3V3W', '2V2', 'Net-(C?06-Pad2)', 'Net-(U204-SW)']}
rules = []
for cls, patterns in PATTERNS.items():
    for p in patterns:
        a = NetClassPatternAssignment()
        a.pattern, a.netclass = p, cls
        rules.append(a)
for a in project.get_net_class_assignments().pattern_assignments:        # those of an earlier run that are not wanted now
    if not any(a.pattern == p for ps in PATTERNS.values() for p in ps):
        a.netclass = ''
        rules.append(a)
project.set_net_class_assignments(NetClassAssignments(pattern_assignments=rules))

# what JLC makes on 4 layers without extra cost (0.09 mm track is their limit)
r = b.get_design_rules().rules
k = r.proto.constraints
k.min_clearance.value_nm = nm(0.1)
k.min_track_width.value_nm = nm(0.1)
k.min_via_size.value_nm = nm(0.45)
k.min_through_drill.value_nm = nm(0.25)
k.min_via_annular_width.value_nm = nm(0.1)
k.copper_edge_clearance.value_nm = nm(0.3)
b.set_design_rules(r)

applied = b.get_netclass_for_nets(b.get_nets())
count = {}
for net, c in applied.items():
    n = c.constituents[0] if c.constituents else c.name
    count[n] = count.get(n, 0) + 1
print(count)
