#!/usr/bin/env python3
"""Generate src/share/tools/catalog.json (FelOS Tools packs) from the curated lists
below, enriched with descriptions/sizes from the Kali Packages index.

  python devtools/build_catalog.py <kali-index-dir>

Packs overlap on purpose: a tool can live in several packs.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "src", "share", "tools", "catalog.json")

# id, name, icon, description, kali metapackage (optional), tools
PACKS = [
    ("essentials", "Essentials", "kali-reconnaissance",
     "The everyday pentest kit: scanning, web, passwords, exploitation, AD basics.", None,
     "nmap netcat-traditional ncat socat wireshark tcpdump whois gobuster ffuf feroxbuster sqlmap "
     "hydra john hashcat burpsuite metasploit-framework exploitdb nikto whatweb wfuzz dirb "
     "enum4linux-ng smbclient smbmap netexec impacket-scripts responder evil-winrm proxychains4 "
     "seclists wordlists cewl crunch libimage-exiftool-perl binwalk python3-pwntools gdb"),
    ("network", "Network & Recon", "kali-network-service-discovery",
     "Host discovery, port scanning, DNS and network services enumeration, pivoting.", "kali-tools-information-gathering",
     "nmap masscan rustscan netdiscover arp-scan nbtscan fping hping3 zmap dnsrecon dnsenum fierce dnsx "
     "traceroute mtr-tiny iperf3 ncat socat netcat-traditional tcpdump wireshark tshark onesixtyone "
     "snmpcheck smtp-user-enum ike-scan sslscan ssh-audit autorecon enum4linux-ng proxychains4 sshuttle "
     "chisel ligolo-ng macchanger"),
    ("web", "Web Applications", "kali-web-scanning",
     "Proxies, scanners, fuzzers, CMS scanners and crawlers for web app testing.", "kali-tools-web",
     "burpsuite zaproxy caido sqlmap nikto gobuster ffuf feroxbuster dirb dirsearch wfuzz whatweb wpscan "
     "nuclei httpx-toolkit subfinder amass commix xsser wafw00f sslscan sslyze testssl.sh arjun katana "
     "cewl joomscan cmseek skipfish davtest cadaver hakrawler seclists"),
    ("wireless", "Wireless & Bluetooth", "kali-wifi",
     "Wi-Fi auditing (WPA/WPS/handshakes/PMKID), rogue APs and Bluetooth tools.", "kali-tools-wireless",
     "aircrack-ng wifite reaver bully pixiewps hcxtools hcxdumptool kismet mdk4 mdk3 cowpatty "
     "fern-wifi-cracker airgeddon eaphammer hostapd-wpe spooftooph bluelog btscanner crackle iw "
     "wireless-tools macchanger"),
    ("passwords", "Passwords", "kali-password-cracking",
     "Hash cracking, online brute force, wordlist generation and hash identification.", "kali-tools-passwords",
     "john hashcat hydra medusa ncrack patator cewl crunch hashid hash-identifier name-that-hash "
     "ophcrack rainbowcrack chntpw samdump2 wordlists seclists hashcat-utils thc-pptp-bruter"),
    ("exploitation", "Exploitation", "kali-execution",
     "Exploit frameworks, exploit databases and payload generators.", "kali-tools-exploitation",
     "metasploit-framework exploitdb sqlmap beef-xss set routersploit commix msfpc armitage"),
    ("activedirectory", "Active Directory & Windows", "kali-active-directory",
     "Enumerate and attack AD: SMB/LDAP/Kerberos, BloodHound, relays, PEAS, Windows binaries.", "kali-tools-windows-resources",
     "netexec impacket-scripts python3-impacket bloodhound bloodhound.py responder evil-winrm "
     "enum4linux-ng smbmap smbclient ldap-utils certipy-ad coercer mimikatz powersploit python3-ldapdomaindump "
     "mitm6 bloodyad nishang peass windows-binaries sharphound krb5-user"),
    ("osint", "OSINT", "kali-identity-information",
     "Open-source intelligence: people, domains, emails, metadata, subdomains.", None,
     "theharvester recon-ng spiderfoot maltego sherlock osrframework metagoofil photon sublist3r amass "
     "subfinder libimage-exiftool-perl dmitry"),
    ("forensics", "Forensics", "kali-digital-forensics",
     "Disk, memory and file forensics, carving, recovery and rootkit detection.", "kali-tools-forensics",
     "autopsy sleuthkit binwalk foremost scalpel bulk-extractor testdisk gddrescue dc3dd "
     "guymager libimage-exiftool-perl chkrootkit rkhunter yara extundelete pdf-parser pdfid regripper "
     "hashdeep magicrescue recoverjpeg safecopy xxd"),
    ("reverse", "Reverse Engineering", "kali-ghidra",
     "Disassemblers, decompilers, debuggers and binary analysis helpers.", "kali-tools-reverse-engineering",
     "ghidra radare2 rizin gdb gdb-peda edb-debugger jadx apktool binwalk ltrace strace checksec "
     "python3-pwntools ropper nasm upx-ucl patchelf hexedit"),
    ("mobile", "Mobile", "kali-apktool",
     "Android application analysis and device tooling.", None,
     "apktool jadx dex2jar adb fastboot"),
    ("cryptostego", "Crypto & Stego", "kali-forensic-carving-tools",
     "Steganography, file analysis and the CyberChef swiss-army knife.", "kali-tools-crypto-stego",
     "steghide stegseek stegcracker stegsnow libimage-exiftool-perl binwalk foremost cyberchef "
     "hashcat john"),
    ("ctf", "CTF Kit", "kali-laboratories",
     "A well rounded set for Capture The Flag: pwn, web, crypto, stego, forensics.", None,
     "python3-pwntools gdb gdb-peda radare2 ghidra binwalk steghide stegseek john hashcat sqlmap ffuf "
     "burpsuite nmap cyberchef libimage-exiftool-perl foremost netcat-traditional socat checksec ropper "
     "ltrace strace seclists wordlists"),
    ("bugbounty", "Bug Bounty", "kali-web-vulnerability-scanning",
     "Recon at scale and web testing for bug bounty programs.", None,
     "subfinder amass httpx-toolkit nuclei ffuf katana dnsx naabu assetfinder hakrawler gowitness "
     "eyewitness burpsuite caido sqlmap feroxbuster arjun seclists"),
    ("redteam", "Red Team & C2", "kali-command-and-control",
     "Command & control frameworks, tunnelling, credential and lateral-movement tooling.", "kali-tools-post-exploitation",
     "metasploit-framework sliver powershell-empire starkiller villain netexec impacket-scripts "
     "bloodhound chisel ligolo-ng evil-winrm mimikatz nishang peass responder mitm6 proxychains4 "
     "sshuttle socat dnscat2 iodine msfpc"),
    ("blueteam", "Blue Team & Defense", "kali-detect",
     "Monitoring, IDS, malware scanning, hardening audits.", None,
     "wireshark tshark suricata yara lynis chkrootkit rkhunter clamav fail2ban auditd tcpdump ufw aide "
     "apparmor-utils"),
    ("sniffing", "Sniffing & Spoofing", "kali-network-sniffing",
     "MITM, ARP/DNS spoofing, traffic capture and interception proxies.", "kali-tools-sniffing-spoofing",
     "bettercap ettercap-graphical responder mitmproxy dsniff wireshark tshark tcpdump macchanger "
     "yersinia dnschef sslsplit netsniff-ng mitm6"),
    ("vuln", "Vulnerability Analysis", "kali-vulnerability-scanning",
     "Vulnerability scanners, auditing and privilege-escalation checkers.", "kali-tools-vulnerability",
     "nmap nikto nuclei gvm lynis sqlmap wpscan sslscan testssl.sh legion unix-privesc-check "
     "linux-exploit-suggester exploitdb"),
    ("sdr", "SDR & Hardware", "kali-radio-frequency",
     "Software defined radio, RFID and hardware hacking.", "kali-tools-sdr",
     "gqrx-sdr rtl-sdr hackrf gnuradio inspectrum kalibrate-rtl proxmark3 minicom flashrom "
     "multimon-ng gr-osmosdr chirp"),
    ("social", "Social Engineering", "kali-setoolkit",
     "Phishing simulation and browser exploitation (authorized engagements only).", "kali-tools-social-engineering",
     "set beef-xss gophish evilginx2 wifiphisher"),
    ("privacy", "Privacy & Anonymity", "kali-protocol-tunneling",
     "Tor, proxies, VPN clients and MAC address spoofing.", None,
     "tor torbrowser-launcher proxychains4 torsocks macchanger openvpn wireguard-tools nyx obfs4proxy"),
    ("wordlists", "Wordlists", "kali-password-profiling-wordlists",
     "rockyou, SecLists and generators.", None,
     "wordlists seclists dirb crunch cewl"),
    ("dev", "Development", "applications-development",
     "Compilers and runtimes for building/running tools: Go, Rust, Node, Docker, VS Code OSS.", None,
     "build-essential golang rustc cargo nodejs npm python3-dev docker.io docker-compose code-oss make "
     "cmake jq httpie"),
    ("utilities", "Utilities", "applications-utilities",
     "Notes, password manager, screenshots, remote desktop, file transfer.", None,
     "cherrytree keepassxc flameshot remmina filezilla meld vlc"),
    ("desktop", "Desktops", "preferences-desktop",
     "Alternative desktop environments (log out and pick the session at the login screen).", None,
     "kde-plasma-desktop"),
    ("kali-default", "Kali Default (metapackage)", "kali-menu",
     "The full default tool set of Kali Linux (~ 10 GB once installed).", None,
     "kali-linux-default"),
    ("kali-large", "Kali Large (metapackage)", "kali-menu",
     "Everything in Kali default plus many more tools (~ 20 GB).", None,
     "kali-linux-large"),
]


def main():
    idx_dir = sys.argv[1]
    with open(os.path.join(idx_dir, "index.json"), encoding="utf-8") as fh:
        idx = json.load(fh)
    pkgs, prov = idx["pkgs"], idx["provides"]
    tools, packs, missing = {}, [], []
    for pid, name, icon, desc, meta, names in PACKS:
        lst = []
        for n in names.split():
            if n in pkgs:
                p = pkgs[n]
                tools[n] = {"desc": p["d"], "size_kb": p["s"], "section": p["sec"]}
                lst.append(n)
            elif n in prov:
                real = prov[n][0]
                tools[n] = {"desc": pkgs[real]["d"], "size_kb": pkgs[real]["s"], "section": pkgs[real]["sec"]}
                lst.append(n)
            else:
                missing.append(f"{pid}:{n}")
        if meta and meta not in pkgs:
            missing.append(f"{pid}:META:{meta}")
            meta = None
        packs.append({"id": pid, "name": name, "icon": icon, "description": desc,
                      "kali_meta": meta, "tools": sorted(set(lst), key=lst.index)})
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump({"version": 1, "packs": packs, "tools": tools}, fh, indent=1, sort_keys=False)
    print(f"{len(packs)} packs, {len(tools)} unique tools -> {os.path.relpath(OUT)}")
    if missing:
        print("MISSING (skipped):", " ".join(missing))


if __name__ == "__main__":
    main()
