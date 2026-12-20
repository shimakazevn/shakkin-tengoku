#!/usr/bin/env python3
"""Inject a real Godot .pck into an unsigned IPA built from a template project.

Usage:
    python3 inject_pck_ipa.py <unsigned.ipa> <real.pck> <output.ipa>

Finds the single Payload/*.app/*.pck entry in the IPA, replaces its contents
with the real pack (keeping the original entry name, which is what the Godot
iOS shell expects), and writes a new IPA with Payload/ at the zip root.
All other entries are copied through unchanged. The real .pck is streamed,
so multi-GB packs do not need to fit in RAM.
"""
import sys
import zipfile
from pathlib import Path

CHUNK = 8 * 1024 * 1024


def find_pck_entry(names):
    candidates = [
        n for n in names
        if n.startswith("Payload/") and ".app/" in n and n.lower().endswith(".pck")
        and n.count("/") == 2  # Payload/<App>.app/<name>.pck
    ]
    if len(candidates) != 1:
        raise SystemExit(
            f"Expected exactly one Payload/*.app/*.pck entry, found {candidates!r}. "
            "Refusing to guess."
        )
    return candidates[0]


def main(argv):
    if len(argv) != 4:
        raise SystemExit(__doc__)
    src_ipa, real_pck, out_ipa = map(Path, argv[1:])
    if not src_ipa.is_file():
        raise SystemExit(f"IPA not found: {src_ipa}")
    if not real_pck.is_file():
        raise SystemExit(f"PCK not found: {real_pck}")
    with open(real_pck, "rb") as f:
        magic = f.read(4)
    if magic != b"GDPC":
        raise SystemExit(f"{real_pck} does not start with GDPC magic (got {magic!r}); not a Godot pack?")
    if out_ipa.resolve() == src_ipa.resolve():
        raise SystemExit("Output IPA must differ from input IPA.")

    with zipfile.ZipFile(src_ipa) as zin:
        names = zin.namelist()
        pck_entry = find_pck_entry(names)
        print(f"Replacing {pck_entry} with {real_pck} ({real_pck.stat().st_size} bytes)")
        with zipfile.ZipFile(out_ipa, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zout:
            for info in zin.infolist():
                if info.filename == pck_entry:
                    # Store the pack uncompressed: Godot packs are already
                    # compressed internally, and ZIP_STORED keeps injection
                    # of a multi-GB file fast. Zip64 is handled by zipfile.
                    new_info = zipfile.ZipInfo(info.filename, date_time=info.date_time)
                    new_info.compress_type = zipfile.ZIP_STORED
                    new_info.external_attr = info.external_attr
                    with open(real_pck, "rb") as f, zout.open(new_info, "w", force_zip64=True) as dst:
                        while True:
                            buf = f.read(CHUNK)
                            if not buf:
                                break
                            dst.write(buf)
                elif info.is_dir():
                    zout.writestr(info, b"")
                else:
                    # Stream copy to avoid loading large entries into RAM.
                    new_info = zipfile.ZipInfo(info.filename, date_time=info.date_time)
                    new_info.compress_type = info.compress_type
                    new_info.external_attr = info.external_attr
                    with zin.open(info) as src, zout.open(new_info, "w", force_zip64=True) as dst:
                        while True:
                            buf = src.read(CHUNK)
                            if not buf:
                                break
                            dst.write(buf)

    # Verify output structure.
    with zipfile.ZipFile(out_ipa) as z:
        names = z.namelist()
        entry = find_pck_entry(names)
        info = z.getinfo(entry)
        assert info.file_size == real_pck.stat().st_size, (info.file_size, real_pck.stat().st_size)
        with z.open(entry) as f:
            assert f.read(4) == b"GDPC"
        bad = z.testzip()
        assert bad is None, f"CRC check failed for {bad}"
    print(f"OK: {out_ipa} ({out_ipa.stat().st_size} bytes), pck entry {entry} verified.")


if __name__ == "__main__":
    main(sys.argv)
