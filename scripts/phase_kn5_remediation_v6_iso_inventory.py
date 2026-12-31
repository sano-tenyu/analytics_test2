"""Read and verify the approved synthetic ISO; no extraction or guest execution."""
import argparse
import ast
import csv
import hashlib
import io
import json
import subprocess
import tarfile
from pathlib import Path
from zipfile import ZipFile


ISO_DIGEST = "2db29249aa417bb9cc58e74ba2ee5b3a754518fe18292ae586ba0ab250afdf00"
DUMMIES = {"dummy_inputs/synthetic_2022_ref.zip": 2022,
           "dummy_inputs/synthetic_2023_confirm.zip": 2023}
MANIFESTS = {"TRANSFER_MANIFEST.csv", "TRANSFER_MANIFEST.sha256"}
WRAPPERS = {"pkg.tar.gz", "pkg.tar.gz.sha256", "run.sh"}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def approved_source_map(repo):
    builder = repo / "scripts/build_blind_qa_transfer_package.py"
    tree = ast.parse(builder.read_text())
    node = next(node for node in tree.body if isinstance(node, ast.AnnAssign)
                and isinstance(node.target, ast.Name) and node.target.id == "ALLOWLIST")
    sources = {target: source for source, target, _ in ast.literal_eval(node.value)}
    if len(sources) != 14 or any(
        not source.startswith(("src/g_blind_qa/", "output/G_K_N5_Blind_QA_Setup_",
                               "tests/test_g_blind_qa_", "scripts/"))
        or ".." in Path(source).parts for source in sources.values()
    ):
        raise ValueError("Unexpected transfer allowlist")
    return sources


def expected_source(source):
    data = source.read_bytes()
    if source.suffix != ".py":
        return data
    name = 'G_K_N5_Blind_QA_Setup_Input_Output_Contract.json'
    return data.decode().replace(
        f'Path(__file__).resolve().parents[2] / "output" / "{name}"',
        f'Path(__file__).resolve().parents[3] / "config" / "{name}"',
    ).replace(
        f'ROOT / "output" / "{name}"', f'ROOT.parent / "config" / "{name}"',
    ).encode()


def check_synthetic(data, year):
    with ZipFile(io.BytesIO(data)) as archive:
        name = f"{year}plays.csv"
        if archive.namelist() != [name] or archive.getinfo(name).file_size > 128000:
            raise ValueError("Unexpected synthetic member")
        table = list(csv.DictReader(io.StringIO(archive.read(name).decode())))
    game_keys = {row["gid"] for row in table}
    assert game_keys == {f"TEST-G{i:04d}" for i in range(22)}
    assert len(table) == 440
    assert all(row["gametype"] == "regular" and row["batteam"] in {"VIS", "HOM"}
               and row["pitches"] == "SBX" for row in table)
    assert all(row["batter"] in {"b0", "b1", "b2", "b3", "b4"}
               and row["pitcher"] in {"p0", "p1"} for row in table)
    return {"games": len(game_keys), "rows": len(table), "p_column_present": "p_pre" in table[0], "p_timestamps_present":
            "p_available_date" in table[0] and "pa_start_date" in table[0]}


def inspect(repo, mount, source_snapshot):
    iso = repo / "blind_qa_transfer_pkg_v6.iso"
    iso_data = iso.read_bytes()
    assert digest(iso_data) == ISO_DIGEST
    source_map = approved_source_map(source_snapshot)
    core = set(source_map) | set(DUMMIES)
    expected = core | MANIFESTS | WRAPPERS
    staged = repo / "blind_qa_transfer_pkg"
    for location in (mount, staged):
        entries = list(location.rglob("*"))
        assert all(not path.is_symlink() and (path.is_file() or path.is_dir()) for path in entries)
        assert {path.relative_to(location).as_posix() for path in entries if path.is_file()} == expected
    files = {name: (mount/name).read_bytes() for name in expected}
    assert all(data == (staged/name).read_bytes() for name, data in files.items())
    listed = list(csv.DictReader(io.StringIO(files["TRANSFER_MANIFEST.csv"].decode())))
    assert len(listed) == len(core) == 16
    assert {record["path"] for record in listed} == core
    assert all(int(r["bytes"]) == len(files[r["path"]]) and digest(files[r["path"]]) == r["sha256"]
               for r in listed)
    assert files["TRANSFER_MANIFEST.sha256"].decode().splitlines() == [
        f'{r["sha256"]}  {r["path"]}' for r in listed]
    assert files["pkg.tar.gz.sha256"].decode().split() == [digest(files["pkg.tar.gz"]), "pkg.tar.gz"]
    with tarfile.open(fileobj=io.BytesIO(files["pkg.tar.gz"]), mode="r:gz") as archive:
        members = archive.getmembers()
        assert len(members) == 18 and {item.name for item in members} == core | MANIFESTS
        for item in members:
            assert item.mtime == item.uid == item.gid == 0
            assert item.isfile() and item.size == len(files[item.name])
            with archive.extractfile(item) as stream:
                assert stream.read() == files[item.name]
    different = [target for target, source in source_map.items()
                 if expected_source(source_snapshot/source) != files[target]]
    relocated = [target for target, source in source_map.items()
                 if (source_snapshot/source).read_bytes() != files[target] and target not in different]
    for shell in ("run.sh", "code/scripts/vm_guest_rejection_tests.sh"):
        subprocess.run(["bash", "-n", str(mount/shell)], check=True)
    return {
        "iso_sha256": ISO_DIGEST, "iso_bytes": len(iso_data),
        "core_files": len(core), "all_regular_files": len(expected),
        "tar_files": len(members), "source_byte_match_after_relocation": len(source_map)-len(different),
        "source_differences": sorted(different),
        "current_hash_for_differing_sources": {name: digest((source_snapshot/source_map[name]).read_bytes()) for name in different}, "expected_path_relocation": sorted(relocated),
        "dummy_archives": {path: check_synthetic(files[path], year) for path, year in DUMMIES.items()},
        "host_script_syntax_ok": True,
        "gzip_mtime": int.from_bytes(files["pkg.tar.gz"][4:8], "little"),
        "prior_iso_sha256_at_audit": {name: digest((repo/name).read_bytes()) for name in (
            "blind_qa_transfer_pkg.iso", "blind_qa_transfer_pkg_v2.iso", "blind_qa_transfer_pkg_v3.iso", "blind_qa_transfer_pkg_v4.iso", "blind_qa_transfer_pkg_v5.iso")},
        "guest_results": {f"VM{n:02}": "NOT_RUN" for n in range(1, 8)},
        "files": {name: digest(data) for name,data in sorted(files.items())},
    }


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run audit checks without Python optimization")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gemini", type=Path, required=True)
    parser.add_argument("--source-snapshot", type=Path, required=True)
    parser.add_argument("--readonly-host-mount", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = inspect(args.gemini, args.readonly_host_mount, args.source_snapshot)
    with args.out.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
