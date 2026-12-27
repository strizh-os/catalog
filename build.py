#!/usr/bin/env python3
"""Checks the packages and puts them into one signed list: build.py [--key KEY.pem] [--serial N] OUT

Writes OUT/catalog.json and, with a key, OUT/catalog.json.sig (Ed25519 over the exact bytes, in hex).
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
        case ["winget"] if re.fullmatch(r"[\w+-]+(\.[\w+-]+)+", s["winget"]): pass
        case ["cloud"] | ["cloud", "options"] if s["cloud"] in CLOUDS:
            if not all(re.fullmatch(r"[a-z_]+", k) and re.fullmatch(r"[\w.]+", v) for k, v in s.get("options", {}).items()): bad("bad options")
        case ["webdav"] if s["webdav"] is True: pass
        case ["msi", "sha256", "version"]:
            if not s["msi"].startswith("https://github.com/") or not re.fullmatch(r"[0-9a-f]{64}", s["sha256"]): bad("bad file")
        case _: bad("bad source")


def main():
    a = argparse.ArgumentParser(); a.add_argument("out", type=pathlib.Path); a.add_argument("--key", type=pathlib.Path); a.add_argument("--serial", type=int, default=int(time.time()))
    a = a.parse_args()
    groups = json.loads((HERE / "groups.json").read_text("utf-8")); names = [g["id"] for g in groups]; packages = []
    for f in sorted((HERE / "packages").glob("*.json")):
        p = json.loads(f.read_text("utf-8")); check(p, f, names); packages.append(p)
    if len({p["name"] for p in packages}) != len(packages): sys.exit("two packages have the same name")
    data = json.dumps({"format": 1, "serial": a.serial, "groups": groups, "packages": packages}, ensure_ascii=False, indent=1).encode()
    a.out.mkdir(parents=True, exist_ok=True); (a.out / "catalog.json").write_bytes(data)
    if a.key:
        from cryptography.hazmat.primitives.serialization import load_pem_private_key
        (a.out / "catalog.json.sig").write_text(load_pem_private_key(a.key.read_bytes(), None).sign(data).hex())
    print(f"{len(packages)} packages, serial {a.serial}")


if __name__ == "__main__": main()
