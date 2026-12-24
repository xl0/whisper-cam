import QtQuick
import QtMultimedia
import Hello

// An Item, not a Window: main.cpp puts it in one that renders into a texture.
Rectangle {
    id: screen
    width: 1280
    height: 800
    color: "#101010"
    property int captures: 0
    property alias sink: video.videoSink
    property alias map: map

    VideoOutput {
        id: video
        width: 1280
        height: 720
    }
    MapItem {
        id: map
        anchors.fill: video
    }
    Text {
        objectName: "label"
        anchors { left: parent.left; bottom: parent.bottom; margins: 24 }
        color: "white"
        font.pixelSize: 32
        text: "Space: capture. Captures: " + screen.captures
    }
    Item {
        focus: true
        Keys.onSpacePressed: screen.captures++
    }
}
