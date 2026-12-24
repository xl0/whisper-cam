// SPDX-License-Identifier: MIT
// The screen, alone or inside the drawn bezel, scaled to the window.
import QtQuick

Item {
    id: scene
    readonly property var geo: view.layout
    width: stage.width
    height: stage.height

    Item {
        id: stage
        width: view.bezel ? scene.geo.bezelWidth : scene.geo.width
        height: view.bezel ? scene.geo.bezelHeight : scene.geo.height
        anchors.centerIn: parent
        scale: Math.min(scene.width / width, scene.height / height)

        Loader {
            anchors.fill: parent
            active: view.bezel
            sourceComponent: Bezel {}
        }
        Panel {
            x: view.bezel ? scene.geo.screenX : 0
            y: view.bezel ? scene.geo.screenY : 0
        }
    }
}
