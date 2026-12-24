"""Deterministic raw dataset provisioning and SHA-256 verification."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import shutil
import urllib.parse
import urllib.request
from pathlib import Path

from scripts.config import DATASET_METADATA, RAW_CSV_PATH, RAW_DATA_DIR, RAW_DESC_PATH, RAW_GZ_PATH

EXPECTED_RAW_CSV_SHA256 = "994b3c8d24049cc46bf20e8161fedece9a9b95376cc0dc929921d76cf6b9bc0d"
EXPECTED_DESC_CSV_SHA256 = "1812b786861128b67c88dd979379b124915b43da099e0617a34c11d4daea03b7"


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    """Compute lowercase SHA-256 hex digest of a file."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()


def _download_file(url: str, destination: Path) -> None:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https" or not parsed.netloc:
        raise ValueError(f"Only HTTPS download URLs are permitted, got: {url!r}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(url, headers={"User-Agent": "retail-sales-analytics/1.0"})
    with urllib.request.urlopen(request, timeout=180) as response, destination.open("wb") as out:  # nosec B310
        shutil.copyfileobj(response, out)


def decompress_raw_csv(gz_path: Path = RAW_GZ_PATH, csv_path: Path = RAW_CSV_PATH) -> Path:
    """Decompress the committed gzipped CSV archive into the working raw CSV."""
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(gz_path, "rb") as src, csv_path.open("wb") as dst:
        shutil.copyfileobj(src, dst)
    return csv_path


def ensure_raw_data(verify_hash: bool = True) -> dict[str, str]:
    """Ensure raw CSV and data dictionary exist locally and verify integrity."""
    RAW_DATA_DIR.mkdir(parents=True, exist_ok=True)

    if not RAW_DESC_PATH.exists():
        print(f"Downloading data dictionary from {DATASET_METADATA['mirror_desc_url']}...")
        _download_file(DATASET_METADATA["mirror_desc_url"], RAW_DESC_PATH)

    if not RAW_CSV_PATH.exists():
        if RAW_GZ_PATH.exists():
            print(f"Decompressing {RAW_GZ_PATH.name} -> {RAW_CSV_PATH.name}...")
            decompress_raw_csv(RAW_GZ_PATH, RAW_CSV_PATH)
        else:
            print(f"Downloading raw dataset from {DATASET_METADATA['mirror_csv_url']}...")
            _download_file(DATASET_METADATA["mirror_csv_url"], RAW_CSV_PATH)

    csv_hash = sha256_file(RAW_CSV_PATH)
    desc_hash = sha256_file(RAW_DESC_PATH)

    if verify_hash:
        if csv_hash != EXPECTED_RAW_CSV_SHA256:
            raise ValueError(
                f"SHA-256 mismatch for {RAW_CSV_PATH.name}: "
                f"expected {EXPECTED_RAW_CSV_SHA256}, got {csv_hash}"
            )
        if desc_hash != EXPECTED_DESC_CSV_SHA256:
            raise ValueError(
                f"SHA-256 mismatch for {RAW_DESC_PATH.name}: "
                f"expected {EXPECTED_DESC_CSV_SHA256}, got {desc_hash}"
            )

    print(f"Verified {RAW_CSV_PATH.name}: {RAW_CSV_PATH.stat().st_size:,} bytes (sha256={csv_hash[:12]}...)")
    print(f"Verified {RAW_DESC_PATH.name}: {RAW_DESC_PATH.stat().st_size:,} bytes (sha256={desc_hash[:12]}...)")
    return {"raw_csv": csv_hash, "description_csv": desc_hash}


def main() -> None:
    parser = argparse.ArgumentParser(description="Provision and verify the DataCo CC BY 4.0 raw dataset.")
    parser.add_argument(
        "--ensure-raw",
        action="store_true",
        help="Decompress data/raw/DataCoSupplyChainDataset.csv.gz (or download if absent) and verify SHA-256.",
    )
    parser.add_argument("--no-verify", action="store_true", help="Skip SHA-256 verification.")
    args = parser.parse_args()
    if args.ensure_raw or True:
        ensure_raw_data(verify_hash=not args.no_verify)


if __name__ == "__main__":
    main()
