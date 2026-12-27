#!/usr/bin/env python3
"""Checks the packages and puts them into one signed list: build.py [--serial N] OUT

Writes OUT/catalog.json. It is signed elsewhere: list/catalog.json.sig is Ed25519 over the exact bytes, in hex.
Strizh takes a list only with our signature and a serial number that is not lower than the one it has."""
import argparse, json, pathlib, re, sys, time

HERE = pathlib.Path(__file__).parent
TEXT = {"id", "group", "name", "what", "who"}
CLOUDS = {"drive", "yandex", "onedrive", "dropbox", "box", "pcloud", "mega"}


def check(p, file, groups):
    def bad(why): sys.exit(f"{file.name}: {why}")
    if extra := set(p) - TEXT - {"start", "source", "need", "open", "after"}: bad(f"unknown {sorted(extra)}")
    for k in TEXT:
        if not isinstance(p.get(k), str) or not p[k].strip(): bad(f"{k} is missing")
    if p["id"] != file.stem or not re.fullmatch(r"[a-z0-9-]{2,40}", p["id"]): bad("the id is not the name of the file")
    if p["group"] not in groups: bad("unknown group")
    if not re.fullmatch(r"[\w .()+-]{2,40}", p["name"]): bad("the name cannot name a drive")
    if not p.get("start") or not all(isinstance(s, str) and s for s in p["start"]): bad("say how to start")
    if p.get("after", "defaults") != "defaults": bad("unknown after")
    s = p.get("source", {})
    match sorted(s):
        case ["winget"] if re.fullmatch(r"[A-Za-z0-9][\w+-]*(\.[\w+-]+)+", s["winget"]): pass
        case ["cloud"] | ["cloud", "options"] if s["cloud"] in CLOUDS:
            if not all(k == "scope" and re.fullmatch(r"[a-z.]+", v) for k, v in s.get("options", {}).items()): bad("bad options")
        case ["webdav"] if s["webdav"] is True: pass
        case _: bad("bad source")


def main():
    a = argparse.ArgumentParser(); a.add_argument("out", type=pathlib.Path); a.add_argument("--serial", type=int, default=int(time.time()))
    a = a.parse_args()
    groups = json.loads((HERE / "groups.json").read_text("utf-8")); names = [g["id"] for g in groups]; packages = []
    for f in sorted((HERE / "packages").glob("*.json")):
        p = json.loads(f.read_text("utf-8")); check(p, f, names); packages.append(p)
    if len({p["name"] for p in packages}) != len(packages): sys.exit("two packages have the same name")
    data = json.dumps({"format": 1, "serial": a.serial, "groups": groups, "packages": packages}, ensure_ascii=False, indent=1).encode()
    a.out.mkdir(parents=True, exist_ok=True); (a.out / "catalog.json").write_bytes(data)
    print(f"{len(packages)} packages, serial {a.serial}")


if __name__ == "__main__": main()
