#!/bin/bash
# List Recommends of installed packages (in the build chroot) that are not installed.
cat > /tmp/mr.py <<'EOF'
import subprocess
adm = "--admindir=/srv/felos-work/chroot/var/lib/dpkg"
out = subprocess.run(["dpkg-query", adm, "-W", "-f", "${Package}\t${Recommends}\n"],
                     capture_output=True, text=True).stdout
inst = {l.split("\t")[0] for l in out.splitlines()}
miss = {}
for line in out.splitlines():
    pkg, _, rec = line.partition("\t")
    for alt in filter(None, (x.strip() for x in rec.split(","))):
        names = [a.strip().split()[0].split(":")[0] for a in alt.split("|")]
        if not any(n in inst for n in names):
            miss.setdefault(names[0], []).append(pkg)
for k in sorted(miss):
    print("%-38s <- %s" % (k, " ".join(sorted(miss[k])[:5])))
EOF
python3 /tmp/mr.py
