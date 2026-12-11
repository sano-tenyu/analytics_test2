"""Fail-closed train/validation inputs. Held-out payloads are never value-parsed.

The explicit preparation step physically streams source bytes, extracts only game_pk,
and copies allowed records verbatim. It does not decode/parse other fields in held-out
records. Normal model readers can open only independently sealed partition files.
"""
from pathlib import Path
import csv
import hashlib
import json
import os

PARTITIONS = ("train", "validation")


def sha(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def game_id(record, column):
    # Locate CSV field boundaries without materializing or decoding payload fields.
    start = field = i = 0
    quoted = False
    while i < len(record):
        c = record[i]
        if c == 34:
            if quoted and i + 1 < len(record) and record[i + 1] == 34:
                i += 2
                continue
            quoted = not quoted
        elif not quoted and c in (44, 10, 13):
            if field == column:
                token = record[start:i].strip(b'"')
                if not token.isdigit():
                    raise ValueError("Noninteger/missing game_pk; refusing payload parsing")
                return int(token)
            field += 1
            start = i + 1
        i += 1
    if not quoted and field == column:
        token = record[start:].strip(b'"\r\n')
        if token.isdigit():
            return int(token)
    raise ValueError("Unsupported/multiline CSV record before game_pk")


def split_games(path):
    with Path(path).open(newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows or len({r["game_pk"] for r in rows}) != len(rows):
        raise ValueError("Missing or duplicate split keys")
    result = {}
    for r in rows:
        if r["dataset_split"] not in (*PARTITIONS, "test"):
            raise ValueError("Unknown partition")
        result[int(r["game_pk"])] = r["dataset_split"]
    if not all(p in result.values() for p in (*PARTITIONS, "test")):
        raise ValueError("Incomplete fixed split")
    return result


def partition_file(source, split, folder):
    source, folder = Path(source).resolve(), Path(folder)
    folder.mkdir(parents=True, exist_ok=False)
    counts = dict.fromkeys((*PARTITIONS, "test"), 0)
    fingerprints = {p: hashlib.sha256() for p in PARTITIONS}
    paths = {p: folder / (p + ".csv") for p in PARTITIONS}
    handles = {p: paths[p].open("xb") for p in PARTITIONS}
    original = hashlib.sha256()
    try:
        with source.open("rb") as f:
            header = f.readline()
            original.update(header)
            names = next(csv.reader([header.decode("utf-8-sig")]))
            if names.count("game_pk") != 1:
                raise ValueError("Exactly one game_pk is required")
            column = names.index("game_pk")
            for p in PARTITIONS:
                handles[p].write(header)
                fingerprints[p].update(header)
            for record in f:
                original.update(record)
                pk = game_id(record, column)
                if pk not in split:
                    raise ValueError("Unknown game ID; no all-game fallback")
                partition = split[pk]
                counts[partition] += 1
                if partition in PARTITIONS:
                    handles[partition].write(record)
                    fingerprints[partition].update(record)
                # Test bytes are discarded; no payload decoding, CSV value parse or output.
    finally:
        for f in handles.values():
            f.close()
    return dict(source=str(source), source_sha256=original.hexdigest(), counts=counts,
                files={p:dict(path=str(paths[p].resolve()), sha256=fingerprints[p].hexdigest(),
                              rows=counts[p], verbatim_records=True) for p in PARTITIONS})


def prepare(paths, split_path, destination):
    destination = Path(destination).resolve()
    if destination.exists():
        raise ValueError("Safe input destination must be new")
    games = split_games(split_path)
    destination.mkdir(parents=True)
    tables = {}
    for i, path in enumerate(dict.fromkeys(str(Path(p).resolve()) for p in paths)):
        print("Partitioning", Path(path).name, flush=True)
        tables[path] = partition_file(path, games, destination / f"table_{i:02}")
    index = dict(version="H2_key_only_verbatim_v1", split_sha256=sha(split_path), tables=tables,
                 policy="physical source byte streaming; only game_pk decoded in test records; no test Y values parsed or emitted")
    (destination / "index.json").write_text(json.dumps(index, indent=2))
    return index


class SafeInputs:
    def __init__(self, split_path, folder=None):
        folder = folder or os.environ.get("MLB_SAFE_INPUTS_ROOT")
        self.folder = Path(folder).resolve() if folder else None
        self.split_path = Path(split_path)
        self.games = split_games(split_path)
        self.index = None
        self.checked = {}
        self.access = []

    def resolve(self, original, partition):
        if partition not in PARTITIONS:
            raise ValueError("Final test access is disabled in G/H/H2")
        if self.folder is None:
            raise ValueError("Sealed train/validation inputs required: set MLB_SAFE_INPUTS_ROOT; no mixed-file fallback")
        if self.index is None:
            self.index = json.loads((self.folder / "index.json").read_text())
            if self.index["version"] != "H2_key_only_verbatim_v1" or self.index["split_sha256"] != sha(self.split_path):
                raise ValueError("Input seal/fixed split mismatch")
        key = str(Path(original).resolve())
        if key not in self.index["tables"]:
            raise ValueError("Unregistered input file")
        table = self.index["tables"][key]
        info = table["files"][partition]
        path = Path(info["path"]).resolve()
        if not path.is_relative_to(self.folder):
            raise ValueError("Partition escaped sealed directory")
        stat = path.stat()
        stamp = (stat.st_ino, stat.st_size, stat.st_mtime_ns)
        if self.checked.get(path) != stamp:
            if sha(path) != info["sha256"]:
                raise ValueError("Partition fingerprint changed")
            # Check IDs before allowing a general CSV parser to open payload values.
            with path.open("rb") as f:
                header = next(csv.reader([f.readline().decode("utf-8-sig")]))
                col = header.index("game_pk")
                count = 0
                for record in f:
                    pk = game_id(record, col)
                    if self.games.get(pk) != partition:
                        raise ValueError("Unauthorized game in partition; payload parser blocked")
                    count += 1
            if count != info["rows"]:
                raise ValueError("Partition row count mismatch")
            self.checked[path] = stamp
        self.access.append(dict(source=key, partition=partition, file=str(path), payload_test_rows=0))
        return path, table
