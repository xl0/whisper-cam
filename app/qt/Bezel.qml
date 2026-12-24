// SPDX-License-Identifier: MIT
// The device's keys round the screen, for trying it on a monitor. A cap is down while the mouse
// button (or the keyboard's key) is.
import QtQuick

Rectangle {
    color: "#2b2e31"

    Repeater {
        model: view.layout.keys
        delegate: Rectangle {
            required property var modelData
            readonly property bool down: view.screen.held.indexOf(modelData.key) >= 0
            x: modelData.x
            y: modelData.y
            width: modelData.w
            height: modelData.h
            radius: 12
            color: down ? "#40d8e8" : "#121416"
            border { color: "#6a737c"; width: 2 }

            Column {
                anchors.centerIn: parent
                Text {
                    anchors.horizontalCenter: parent.horizontalCenter
                    text: modelData.text
                    color: down ? "black" : "#e8edf2"
                    font { family: "DejaVu Sans"; pixelSize: 18; bold: true }
                }
                Text {
                    anchors.horizontalCenter: parent.horizontalCenter
                    text: modelData.pc
                    color: down ? "black" : "#8a96a3"
                    font { family: "DejaVu Sans"; pixelSize: 13 }
                }
            }
            MouseArea {
                anchors.fill: parent
                onPressed: view.press(modelData.key, true)
                onReleased: view.press(modelData.key, false)
                onCanceled: view.press(modelData.key, false)
                // the wheel over a knob turns it
                onWheel: wheel => {
                    const knob = modelData.key.substring(0, 2)
                    if ((knob !== "KL" && knob !== "KR") || !wheel.angleDelta.y)
                        return
                    const key = knob + (wheel.angleDelta.y > 0 ? "+" : "-")
                    view.press(key, true)
                    view.press(key, false)
                }
            }
        }
    }
}
