#!/usr/bin/python3
"""Build-time helper: copy Xfce's default keyboard shortcuts and add FelOS bindings.

The custom section must contain the full list (override=true), so we clone the
defaults into it and then add/replace our own commands.
"""
import copy
import sys
import xml.etree.ElementTree as ET

# The Super key alone opens the menu through xcape (Super_L tap -> Alt+F1), see
# /etc/xdg/autostart/felos-xcape.desktop, so Super+<key> combos keep working.
FELOS = {
    "<Alt>F1": "xfce4-popup-whiskermenu",
    "<Primary>Escape": "xfce4-popup-whiskermenu",
    "<Primary><Alt>t": "kitty",
    "<Super>Return": "kitty",
    "<Super>t": "kitty",
    "<Super>e": "thunar",
    "<Super>b": "firefox-esr",
    "<Super>i": "felos-control",
    "<Super>p": "felos-tools",
    "<Super>l": "xflock4",
    "<Primary><Alt>l": "xflock4",
    "<Primary><Alt>Delete": "xfce4-session-logout",
    "<Primary><Shift>Escape": "xfce4-taskmanager",
    "Print": "xfce4-screenshooter",
    "<Shift>Print": "xfce4-screenshooter -r",
    "<Super><Shift>s": "xfce4-screenshooter -r",
    # emergency: back to the safe glass effects (e.g. black screen with blur on a bad driver)
    "<Primary><Alt><Shift>F12": "felos-theme effects light",
}


def section(root, path):
    node = root
    for name in path:
        nxt = None
        for child in node.findall("property"):
            if child.get("name") == name:
                nxt = child
                break
        if nxt is None:
            nxt = ET.SubElement(node, "property", {"name": name, "type": "empty"})
        node = nxt
    return node


def main(src, dst):
    tree = ET.parse(src)
    root = tree.getroot()
    for kind in ("commands", "xfwm4"):
        default = section(root, [kind, "default"])
        custom = section(root, [kind, "custom"])
        for child in list(custom):
            custom.remove(child)
        for child in default:
            custom.append(copy.deepcopy(child))
        ET.SubElement(custom, "property", {"name": "override", "type": "bool", "value": "true"})
    custom = section(root, ["commands", "custom"])
    for key, cmd in FELOS.items():
        for child in list(custom):
            if child.get("name") == key:
                custom.remove(child)
        ET.SubElement(custom, "property", {"name": key, "type": "string", "value": cmd})
    # remove the Xfce default that steals <Super> for xfce4-appfinder variants
    tree.write(dst, encoding="UTF-8", xml_declaration=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
