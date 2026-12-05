"""Fetch only the predeclared GRABMyo 1–3 development participants; no parsing.

Uses release indexes and verifies every file against the release checksums.
The destination must be outside this repository. Existing matching files are
reused; an existing mismatched file is reported, never overwritten.
"""

from concurrent.futures import ThreadPoolExecutor, as_completed
from hashlib import sha256
from pathlib import Path
import csv
import os
import re
import sys
import threading

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


BASE = "https://physionet.org/files/grabmyo/1.1.0/"
# This mirror is advertised on the pinned PhysioNet release page. Indexes
# still come from PhysioNet; both sources serve the same checksummed bytes.
MIRROR = "https://physionet-open.s3.amazonaws.com/grabmyo/1.1.0/"
CONNECTION = threading.local()
DATA = Path(os.environ.get("GRABMYO_DATA", "~/Documents/TryOutProject/grabmyo-data")).expanduser().resolve()
REPO = Path(__file__).resolve().parents[1]
# Default: development participants 1–3. `4` fetches only the participant-4
# confirmation reserved by the amendment accepted 2026-12-05; use a separate
# GRABMYO_DATA folder so the development inventory is not replaced.
PARTICIPANTS = (4,) if sys.argv[1:] == ["4"] else (1, 2, 3)


def get(path, mirror=False):
    if not hasattr(CONNECTION, "session"):
        CONNECTION.session = requests.Session()
        CONNECTION.session.mount("https://", HTTPAdapter(max_retries=Retry(
            total=3, backoff_factor=0.5, allowed_methods={"GET"},
            status_forcelist=(429, 500, 502, 503, 504),
        )))
    response = CONNECTION.session.get((MIRROR if mirror else BASE) + path, timeout=90)
    response.raise_for_status()
    return response.content


def links(path):
    return re.findall(r'href="([^"]+)"', get(path).decode())


def main():
    if DATA == REPO or REPO in DATA.parents:
        raise ValueError("GRABMYO_DATA must be outside the repository")
    DATA.mkdir(parents=True, exist_ok=True)
    checksum_bytes = get("SHA256SUMS.txt", mirror=True)
    checksums = {}
    for line in checksum_bytes.decode().splitlines():
        digest, name = line.split(maxsplit=1)
        checksums[name.lstrip("*./")] = digest
    (DATA / "SHA256SUMS.txt").write_bytes(checksum_bytes)

    paths = []
    root_links = links("")
    for session in (1, 2, 3):
        session_name = f"Session{session}/"
        assert session_name in root_links
        participant_links = links(session_name)
        for participant in PARTICIPANTS:
            folder = f"session{session}_participant{participant}/"
            assert folder in participant_links
            prefix = session_name + folder
            names = [n for n in links(prefix) if re.fullmatch(
                rf"session{session}_participant{participant}_gesture(?:[1-9]|1[0-7])_trial[1-7]\.(dat|hea)", n)]
            assert len(set(names)) == 238, (prefix, len(names))
            assert {Path(n).stem for n in names if n.endswith(".dat")} == {
                Path(n).stem for n in names if n.endswith(".hea")}
            paths.extend(prefix + name for name in sorted(names))
    assert len(paths) == 714 * len(PARTICIPANTS)
    paths.extend(["LICENSE.txt", "readme.txt", "MotionSequence.txt", "DeviceInfo.pdf"])
    assert all(path in checksums for path in paths)
    print(f"Declared: participants {PARTICIPANTS}, sessions 1–3; {len(paths) - 4} signal/header files. Nothing else.", flush=True)

    def fetch(path):
        target = DATA / path
        payload = target.read_bytes() if target.exists() else get(path, mirror=True)
        digest = sha256(payload).hexdigest()
        if digest != checksums[path]:
            raise ValueError(f"Checksum mismatch: {path}")
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            partial = target.with_suffix(target.suffix + ".partial")
            partial.write_bytes(payload)
            partial.replace(target)
        return path, len(payload), digest

    rows = []
    with ThreadPoolExecutor(max_workers=6) as pool:
        for future in as_completed([pool.submit(fetch, p) for p in paths]):
            rows.append(future.result())
            if len(rows) % 200 == 0:
                print(f"Verified {len(rows)}/{len(paths)} files", flush=True)
    with (DATA / "development-inventory.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["release_path", "bytes", "sha256"])
        writer.writerows(sorted(rows))
    print(f"Complete: {len(rows)} verified files, {sum(row[1] for row in rows)} bytes; {DATA / 'development-inventory.csv'}", flush=True)


if __name__ == "__main__":
    main()
