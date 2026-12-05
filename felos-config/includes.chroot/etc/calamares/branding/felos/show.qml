/* FelOS installer slideshow (Calamares slideshow API 2) */
import QtQuick 2.0;
import calamares.slideshow 1.0;

Presentation
{
    id: presentation

    function nextSlide() { presentation.goToNextSlide(); }

    Timer {
        id: advanceTimer
        interval: 9000
        running: presentation.activatedInCalamares
        repeat: true
        onTriggered: nextSlide()
    }

    Rectangle { anchors.fill: parent; color: "#0E0B10"; z: -1 }

    Slide {
        Rectangle { anchors.fill: parent; color: "#0E0B10" }
        Rectangle { x: 0; y: parent.height - 6; width: parent.width; height: 6; color: "#FA1E4E" }
        Text {
            anchors.centerIn: parent
            width: parent.width * 0.8
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.WordWrap
            color: "#ECE6E9"
            font.pixelSize: 18
            textFormat: Text.RichText
            text: "<h1 style='color:#FA1E4E'>FelOS is being installed</h1>"
                + "<p>A light cyber security workstation built on Kali rolling.<br/>"
                + "No tools are forced on you: pick your packs after the first boot.</p>"
        }
    }
    Slide {
        Rectangle { anchors.fill: parent; color: "#0E0B10" }
        Rectangle { x: 0; y: parent.height - 6; width: parent.width; height: 6; color: "#FA1E4E" }
        Text {
            anchors.centerIn: parent
            width: parent.width * 0.8
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.WordWrap
            color: "#ECE6E9"
            font.pixelSize: 18
            textFormat: Text.RichText
            text: "<h1 style='color:#FA1E4E'>FelOS Tools</h1>"
                + "<p>27 overlapping packs: Essentials, Network, Web, Wireless, Active Directory, OSINT, "
                + "Forensics, Reverse, CTF, Bug Bounty, Red Team, Blue Team…<br/>Super + P to open it.</p>"
        }
    }
    Slide {
        Rectangle { anchors.fill: parent; color: "#0E0B10" }
        Rectangle { x: 0; y: parent.height - 6; width: parent.width; height: 6; color: "#FA1E4E" }
        Text {
            anchors.centerIn: parent
            width: parent.width * 0.8
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.WordWrap
            color: "#ECE6E9"
            font.pixelSize: 18
            textFormat: Text.RichText
            text: "<h1 style='color:#FA1E4E'>Make it yours</h1>"
                + "<p>Accent color, wallpaper, dock layout, glass effects and folder colors "
                + "change live from the FelOS Control Center (Super + I).</p>"
        }
    }
    Slide {
        Rectangle { anchors.fill: parent; color: "#0E0B10" }
        Rectangle { x: 0; y: parent.height - 6; width: parent.width; height: 6; color: "#FA1E4E" }
        Text {
            anchors.centerIn: parent
            width: parent.width * 0.8
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.WordWrap
            color: "#ECE6E9"
            font.pixelSize: 18
            textFormat: Text.RichText
            text: "<h1 style='color:#FA1E4E'>Dual boot friendly</h1>"
                + "<p>FelOS installs its own boot entry (EFI/felos) and lists your other systems "
                + "(Kali, Windows…) in its GRUB menu.</p>"
        }
    }
}
