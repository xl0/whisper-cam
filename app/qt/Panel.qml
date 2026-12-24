// SPDX-License-Identifier: MIT
// The 1280 x 800 screen: draws view.screen (ui::Screen) at the places of ui.h. No logic here.
// Red and amber are for alerts alone (the map has its own colour scale).
import QtQuick
import QtMultimedia
import Wcam

Rectangle {
    id: root
    readonly property var geo: view.layout
    readonly property var s: view.screen
    readonly property color white: "#f2f6fa"
    readonly property color dim: "#a9b6c3"
    readonly property color cyan: "#48e0f0"
    readonly property color amber: "#ffb000"
    readonly property color red: "#e8281c"
    readonly property color cursorFill: "#1d4470"
    function colour(level) { return level === 3 ? "#ff5040" : level === 2 ? amber : level === 1 ? cyan : white }

    width: geo.width
    height: geo.height
    color: "#05070a"
    clip: true

    component T: Text {
        color: root.white
        textFormat: Text.PlainText
        font.family: "DejaVu Sans"
        font.pixelSize: 22
    }
    // dark behind words that lie on the camera's picture
    component Shade: Rectangle { color: "#c4000000"; radius: 4 }

    // --- the picture, its map and what is marked on it ---
    Item {
        x: root.geo.picture.x
        y: root.geo.picture.y
        width: root.geo.picture.w
        height: root.geo.picture.h

        Rectangle { anchors.fill: parent; color: "#1b2127"; visible: root.s.picture }
        VideoOutput {
            objectName: "video"
            anchors.fill: parent
            // the report picture whole, under the title; the camera's stretched as the map expects
            anchors.topMargin: root.s.still ? 46 : 0
            fillMode: root.s.still ? VideoOutput.PreserveAspectFit : VideoOutput.Stretch
            visible: root.s.picture && root.s.blank === ""
        }
        MapItem { anchors.fill: parent }
        T {
            visible: root.s.picture && root.s.blank !== ""
            anchors.horizontalCenter: parent.horizontalCenter
            y: root.s.page === "LIVE" ? 40 : 60          // the map lives on below
            text: root.s.blank
            color: root.dim
            font { pixelSize: 30; bold: true }
        }
    }

    Repeater {
        model: root.s.markers.length
        delegate: Item {
            required property int index
            readonly property var m: root.s.markers[index] || ({ x: 0, y: 0, id: 0, text: "" })
            readonly property int r: m.selected ? 28 : 17
            readonly property color ink: m.echo ? root.dim : root.white
            readonly property bool leftwards: m.x > root.geo.picture.x + root.geo.picture.w - 290
            x: m.x
            y: m.y

            // square: the source is outside the picture, this is the edge nearest to it
            Rectangle {
                anchors.centerIn: parent
                width: 2 * r + 4; height: width
                radius: parent.m.in ? width / 2 : 0
                color: "transparent"
                border { color: "black"; width: parent.m.selected ? 9 : 6 }
            }
            Rectangle {
                anchors.centerIn: parent
                width: 2 * r; height: width
                radius: parent.m.in ? width / 2 : 0
                color: "transparent"
                border { color: ink; width: parent.m.selected ? 5 : 2 }
            }
            // the number beside the ring: its middle is where the leak is to be seen
            Shade {
                x: -r - 8
                y: -r - 8
                width: number.implicitWidth + 10
                height: number.implicitHeight
                T { id: number; anchors.centerIn: parent; text: parent.parent.m.id; color: ink; font { pixelSize: 19; bold: true } }
            }
            Shade {
                visible: parent.m.selected === true || root.s.page === "GALLERY" || root.s.page === "DELETE?"
                x: parent.leftwards ? -r - 10 - width : r + 10
                y: -height / 2
                width: tag.implicitWidth + 16
                height: tag.implicitHeight + 8
                T { id: tag; anchors.centerIn: parent; text: parent.parent.m.text; font { pixelSize: 24; bold: true } }
            }
        }
    }

    // the sources heard, by their lasting numbers
    Shade {
        visible: root.s.list.length > 0
        x: root.geo.picture.x + 8
        y: root.geo.picture.y + 8
        width: sources.implicitWidth + 20
        height: sources.implicitHeight + 14
        Column {
            id: sources
            x: 10; y: 7
            Repeater {
                model: Math.min(root.s.list.length, 5)
                delegate: T {
                    required property int index
                    readonly property string line: root.s.list[index] || ""
                    text: line
                    color: line.startsWith(">") ? root.white : root.dim
                    font { pixelSize: 20; bold: line.startsWith(">") }
                }
            }
            T { text: "levels dB (rel.)"; color: root.dim; font.pixelSize: 15 }
        }
    }

    // --- spectrum ---
    Item {
        x: root.geo.spectrum.x
        y: root.geo.spectrum.y
        width: root.geo.spectrum.w
        height: root.geo.spectrum.h
        visible: root.s.spectrum

        SpectrumItem { anchors.fill: parent }
        Repeater {
            model: [20, 40, 60, 80]
            delegate: T {
                required property int modelData
                x: parent.width * modelData * 1000 / root.geo.spectrumTop - width / 2
                y: parent.height - height
                text: modelData + " kHz"
                color: root.dim
                font.pixelSize: 15
            }
        }
        T {
            anchors { right: parent.right; rightMargin: 8 }
            y: 5
            text: root.s.spectrumOf
            color: root.dim
            font.pixelSize: 15
        }
    }

    // --- a clip's position ---
    Item {
        readonly property var box: root.geo.clipBar
        visible: root.s.clipLen > 0
        x: box.x; y: box.y; width: box.w; height: box.h
        Rectangle { anchors.fill: parent; radius: 4; color: "#1b2127"; border { color: "#66737f"; width: 1 } }
        Rectangle { width: parent.width * root.s.clipPos / Math.max(root.s.clipLen, 0.01); height: parent.height; radius: 4; color: "#1b7f92" }
        Rectangle {
            x: parent.width * root.s.clipPos / Math.max(root.s.clipLen, 0.01) - 3
            y: -3
            width: 6; height: parent.height + 6
            color: root.white
        }
        T {
            x: parent.width + 16
            anchors.verticalCenter: parent.verticalCenter
            text: root.s.clipTime
            font { pixelSize: 20; bold: true }
        }
    }

    // --- setup, gallery, note ---
    Shade {
        visible: root.s.title !== ""
        anchors.horizontalCenter: parent.horizontalCenter
        y: root.s.page === "SETUP" ? 62 : 54
        width: title.implicitWidth + 30
        height: title.implicitHeight + 8
        T {
            id: title
            anchors.centerIn: parent
            text: root.s.title
            color: root.s.page === "DELETE?" ? root.amber : root.white
            font { pixelSize: 28; bold: true }
        }
    }
    T {
        visible: root.s.page === "NOTE"
        x: root.geo.picture.x + 20
        width: root.geo.picture.w - 40
        y: 104
        horizontalAlignment: Text.AlignHCenter
        elide: Text.ElideLeft
        text: root.s.entry
        color: root.cyan
        font.pixelSize: 32
    }
    // the phone page's QR codes, at whole pixels: no smoothing
    Repeater {
        model: root.s.codes.length
        delegate: Item {
            id: code
            required property int index
            readonly property var c: root.s.codes[index]
                || ({ title: "", box: { x: 0, y: 0, w: 0, h: 0 }, light: { x: 0, y: 0, w: 0, h: 0 }, dark: [], lines: [] })

            T {
                x: code.c.box.x + (code.c.box.w - width) / 2
                y: code.c.box.y - 30
                text: code.c.title
                font { pixelSize: 22; bold: true }
            }
            Rectangle { x: code.c.light.x; y: code.c.light.y; width: code.c.light.w; height: code.c.light.h; color: "white" }
            Repeater {
                model: code.c.dark
                delegate: Rectangle {
                    required property var modelData
                    x: modelData.x; y: modelData.y; width: modelData.w; height: modelData.h
                    color: "black"
                }
            }
            Column {
                x: code.c.box.x - 40
                width: code.c.box.w + 80
                y: code.c.box.y + code.c.box.h + 6
                spacing: 0
                Repeater {
                    model: code.c.lines
                    delegate: T {
                        required property string modelData
                        width: parent.width
                        horizontalAlignment: Text.AlignHCenter
                        text: modelData
                        fontSizeMode: Text.HorizontalFit
                        font { pixelSize: 28; bold: true }
                    }
                }
            }
        }
    }

    Repeater {
        model: root.s.rows.length
        delegate: Item {
            required property int index
            readonly property var row: root.s.rows[index] || ({ x: 0, y: 0, w: 0, h: 0, text: "", value: "" })
            readonly property bool note: root.s.page === "NOTE"
            readonly property bool list: root.s.page === "GALLERY" || root.s.page === "DELETE?"
            readonly property int size: list ? 21 : 24
            x: row.x; y: row.y; width: row.w; height: row.h

            Rectangle {
                anchors.fill: parent
                radius: 4
                color: parent.row.cursor ? root.cursorFill : "transparent"
                Rectangle { width: 6; height: parent.height; color: root.cyan; visible: parent.parent.row.cursor === true }
            }
            T {
                id: name
                x: note ? (parent.width - width) / 2 : 20
                anchors.verticalCenter: parent.verticalCenter
                text: parent.row.text
                color: note && !parent.row.cursor ? root.dim : root.white
                font { pixelSize: size; bold: parent.row.cursor === true }
            }
            T {
                anchors { right: parent.right; rightMargin: 20; verticalCenter: parent.verticalCenter }
                width: Math.min(implicitWidth, parent.width - name.width - 60)
                elide: Text.ElideRight
                text: parent.row.value
                color: root.cyan
                font.pixelSize: size
            }
        }
    }

    // --- the bar: always there, across the whole width; the battery at its end ---
    Row {
        id: bar
        x: 14
        height: root.geo.status.h
        spacing: 26
        transformOrigin: Item.Left
        scale: Math.min(1, (root.width - 190) / Math.max(implicitWidth, 1))
        Repeater {
            model: Math.max(root.s.status.length - 1, 0)
            delegate: T {
                required property int index
                readonly property var item: root.s.status[index] || ({ text: "", level: 0 })
                height: bar.height
                verticalAlignment: Text.AlignVCenter
                text: item.text
                color: root.colour(item.level)
                font { pixelSize: 24; bold: true }
            }
        }
    }
    T {
        readonly property var item: root.s.status[root.s.status.length - 1] || ({ text: "", level: 0 })
        anchors { right: parent.right; rightMargin: 14 }
        height: root.geo.status.h
        verticalAlignment: Text.AlignVCenter
        text: item.text
        color: root.colour(item.level)
        font { pixelSize: 24; bold: true }
    }

    // --- alerts over the picture's lower edge, the most urgent lowest; a warning is filled ---
    Repeater {
        model: Math.min(root.s.alerts.length, 3)
        delegate: Rectangle {
            required property int index
            readonly property var a: root.s.alerts[index] || ({ text: "", level: 0 })
            anchors.horizontalCenter: parent.horizontalCenter
            y: root.geo.picture.y + root.geo.picture.h - 48 - 46 * index
            width: words.width + 44
            height: 40
            radius: 4
            color: a.level === 3 ? root.red : "#e6000000"
            border { color: a.level === 3 ? root.white : root.colour(a.level); width: 3 }
            T {
                id: words
                anchors.centerIn: parent
                width: Math.min(implicitWidth, root.geo.picture.w - 80)
                elide: Text.ElideRight
                text: parent.a.text
                color: parent.a.level === 3 ? "white" : root.colour(parent.a.level)
                font { pixelSize: 24; bold: true }
            }
        }
    }

    // --- soft keys' words, beside their keys ---
    Repeater {
        model: root.geo.soft.length
        delegate: Item {
            id: soft
            required property int index
            readonly property var box: root.geo.soft[index]
            readonly property var k: root.s.soft[index]
            readonly property bool under: index >= 10
            readonly property bool rightSide: !under && box.x > 0
            readonly property color mark: k.lit || k.down ? root.cyan : "#66737f"
            x: box.x; y: box.y; width: box.w; height: box.h

            // the key is down: at once, the rubber gives little to feel
            Rectangle {
                anchors { fill: parent; margins: 3 }
                radius: 8
                visible: soft.k.down || soft.k.lit
                color: soft.k.down ? "#1b7f92" : "transparent"
                border { color: root.cyan; width: 3 }
            }
            // a mark towards the key, only where the key does something
            Rectangle {
                visible: soft.k.text !== ""
                color: soft.mark
                x: soft.under ? 56 : soft.rightSide ? parent.width - 7 : 0
                y: soft.under ? parent.height - 6 : (parent.height - 72) / 2
                width: soft.under ? parent.width - 112 : 7
                height: soft.under ? 6 : 72
            }
            Column {
                x: soft.under ? 6 : soft.rightSide ? 6 : 16
                width: soft.under ? parent.width - 12 : parent.width - 22
                y: soft.under ? 10 : (parent.height - height) / 2
                T {
                    width: parent.width
                    horizontalAlignment: soft.under ? Text.AlignHCenter : soft.rightSide ? Text.AlignRight : Text.AlignLeft
                    wrapMode: Text.WordWrap
                    lineHeight: 0.95
                    text: soft.k.text
                    font { pixelSize: 24; bold: true }
                }
                T {
                    visible: text !== ""
                    width: parent.width
                    horizontalAlignment: soft.rightSide ? Text.AlignRight : Text.AlignLeft
                    text: soft.k.value
                    color: soft.k.down ? root.white : root.cyan
                    fontSizeMode: Text.HorizontalFit
                    minimumPixelSize: 16
                    font.pixelSize: 22
                }
            }
        }
    }

    // --- knobs, at the lower corners ---
    Repeater {
        model: 2
        delegate: Item {
            id: knob
            required property int index
            readonly property var box: root.geo.knob[index]
            readonly property var k: root.s.knob[index]
            readonly property int room: 134
            x: index ? box.x + box.w - room : box.x
            y: box.y - 2
            width: room; height: box.h + 2

            Rectangle {
                anchors { fill: parent; margins: 1 }
                radius: 6
                visible: knob.k.down === true || knob.k.lit === true
                color: knob.k.down ? "#1b7f92" : "transparent"
                border { color: root.cyan; width: 2 }
            }
            T {
                x: 6; y: 3
                width: knob.room - 12
                horizontalAlignment: knob.index ? Text.AlignRight : Text.AlignLeft
                text: knob.k.text
                color: knob.k.lit ? root.cyan : root.dim
                font { pixelSize: 17; bold: true }
            }
            T {
                x: 6; y: 23
                width: knob.room - 12
                horizontalAlignment: knob.index ? Text.AlignRight : Text.AlignLeft
                text: knob.k.value
                fontSizeMode: Text.HorizontalFit
                minimumPixelSize: 14
                font.pixelSize: 22
            }
        }
    }

    T {
        x: root.geo.hints.x
        y: root.geo.hints.y
        width: root.geo.hints.w
        height: root.geo.hints.h
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        text: root.s.hints
        color: root.dim
        font.pixelSize: 18
    }

    // a finger (or the mouse): ui-core knows what is under it
    MouseArea {
        anchors.fill: parent
        onPressed: e => view.pointer(e.x, e.y, true, false)
        onPositionChanged: e => view.pointer(e.x, e.y, false, false)
        onReleased: e => view.pointer(e.x, e.y, false, true)
    }
}
