"""Prepare the work/ folder from the original APK.

Usage:  python tools/extract.py path/to/base.apk

Creates work/Assembly-CSharp.dll (the game code) and work/unitydata/ (the
reassembled Unity data files that hold the built-in config tables).
Requirements: pip install dnfile dncil UnityPy
"""
import os, re, sys, zipfile, collections

def main(apk):
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "work")
    ud = os.path.join(root, "unitydata")
    os.makedirs(ud, exist_ok=True)
    z = zipfile.ZipFile(apk)
    with open(os.path.join(root, "Assembly-CSharp.dll"), "wb") as f:
        f.write(z.read("assets/bin/Data/Managed/Assembly-CSharp.dll"))
    splits = collections.defaultdict(dict)
    for n in z.namelist():
        if not n.startswith("assets/bin/Data/") or "/Managed/" in n:
            continue
        base = n[len("assets/bin/Data/"):]
        m = re.match(r"(.+)\.split(\d+)$", base)
        if m:
            splits[m.group(1)][int(m.group(2))] = n
        elif "/" not in base:
            with open(os.path.join(ud, base), "wb") as f:
                f.write(z.read(n))
    for base, parts in splits.items():
        with open(os.path.join(ud, base), "wb") as f:
            for i in sorted(parts):
                f.write(z.read(parts[i]))
    print("Done:", os.path.abspath(root))

if __name__ == "__main__":
    main(sys.argv[1])
