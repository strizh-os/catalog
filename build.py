#!/usr/bin/env python3
"""Checks the packages and puts them into one signed list: build.py [--serial N] OUT

Writes OUT/catalog.json. It is signed elsewhere: list/catalog.json.sig is Ed25519 over the exact bytes, in hex.
Strizh takes a list only with our signature and a serial number that is not lower than the one it has."""
import argparse, hashlib, json, pathlib, re, sys, time

HERE = pathlib.Path(__file__).parent
TEXT = {"id", "group", "name", "what", "author", "license", "site", "icon"}
# The version of StrizhOS that understands everything in the list.
NEEDS = "0.9.4"
CLOUDS = {"drive", "onedrive", "dropbox", "box", "pcloud", "mega"}


def check(p, file, groups):
    def bad(why): sys.exit(f"{file.name}: {why}")
    if extra := set(p) - TEXT - {"about", "start", "source", "open", "after", "version", "shots"}: bad(f"unknown {sorted(extra)}")
    for k in TEXT:
        if not isinstance(p.get(k), str) or not p[k].strip(): bad(f"{k} is missing")
    if p["id"] != file.stem or not re.fullmatch(r"[a-z0-9-]{2,40}", p["id"]): bad("the id is not the name of the file")
    if p["group"] not in groups: bad("unknown group")
    if not re.fullmatch(r"[\w .()+-]{2,40}", p["name"]): bad("the name cannot name a drive")
    if not p.get("start") or not all(isinstance(s, str) and s for s in p["start"]): bad("say how to start")
    if not p.get("about") or not all(isinstance(s, str) and s for s in p["about"]): bad("about is missing")
    if not re.fullmatch(r"https://[\w./-]+", p["site"], re.A): bad("bad site")
    if not re.fullmatch(r"free|service|[A-Za-z]+-\d\.\d", p["license"]): bad("license is free, service or an SPDX name")
    if not re.fullmatch(r"\d[\w.]{0,39}", p.get("version", "0"), re.A): bad("bad version")
    for m in [p["icon"], *p.get("shots", [])]:
        if not re.fullmatch(r"[0-9a-f]{64}", m) or not (f := HERE / "media" / f"{m}.webp").exists() or hashlib.sha256(f.read_bytes()).hexdigest() != m: bad(f"no picture {m}")
    if p.get("after", "defaults") not in ("defaults", "clouds"): bad("unknown after")
    s = p.get("source", {})
    match sorted(s):
        case ["winget"] if re.fullmatch(r"[A-Za-z0-9][\w+-]*(\.[\w+-]+)+", s["winget"]): pass
        case ["cloud"] | ["cloud", "options"] if s["cloud"] in CLOUDS:
            if not all(k == "scope" and re.fullmatch(r"[a-z.]+", v) for k, v in s.get("options", {}).items()): bad("bad options")
        case ["release", "sha256", "size"] if re.fullmatch(r"https://github\.com/strizh-os/[\w-]+/releases/download/[\w.-]+/[\w.-]+\.msi", s["release"], re.A) and ".." not in s["release"]:
            if not re.fullmatch(r"[0-9a-f]{64}", s["sha256"]) or type(s["size"]) is not int or not 0 < s["size"] <= 1 << 30: bad("bad file")
            if not p.get("open"): bad("open is how it is known to be installed")
        case ["webdav"] if s["webdav"] is True: pass
        case _: bad("bad source")


def main():
    a = argparse.ArgumentParser(); a.add_argument("out", type=pathlib.Path); a.add_argument("--serial", type=int, default=int(time.time()))
    a = a.parse_args()
    groups = json.loads((HERE / "groups.json").read_text("utf-8")); names = [g["id"] for g in groups]; packages = []
    for f in sorted((HERE / "packages").glob("*.json")):
        p = json.loads(f.read_text("utf-8")); check(p, f, names); packages.append(p)
    # What a group wants to show first; the rest follows by the name of the file.
    first = [i for g in groups for i in g.pop("first", [])]
    if lost := set(first) - {p["id"] for p in packages}: sys.exit(f"no such package {sorted(lost)}")
    packages.sort(key=lambda p: first.index(p["id"]) if p["id"] in first else len(first))
    if len({p["name"] for p in packages}) != len(packages): sys.exit("two packages have the same name")
    used = {m for p in packages for m in [p["icon"], *p.get("shots", [])]}
    if spare := [f.name for f in (HERE / "media").iterdir() if f.stem not in used]: sys.exit(f"nobody uses {spare}")
    data = json.dumps({"format": 1, "needs": NEEDS, "serial": a.serial, "groups": groups, "packages": packages}, ensure_ascii=False, indent=1).encode()
    a.out.mkdir(parents=True, exist_ok=True); (a.out / "catalog.json").write_bytes(data)
    print(f"{len(packages)} packages, serial {a.serial}")


if __name__ == "__main__": main()
