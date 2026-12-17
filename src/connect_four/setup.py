"""Build all data from scratch. Running it again is safe.

    python -m src.connect_four.setup

1. Download the official UCI Connect-4 zip (skipped when the raw file is already correct).
2. Decompress data/raw/connect-4.data from it.
3. Check the SHA-256 hash of connect-4.data.
4. Create the database data/connect_four.db from data/schema.sql.
5. Generate the 200 baseline games (the old baseline games are replaced).
6. Clean the UCI data into the uci_positions table (the old rows are replaced).
Human games and evaluation games already in the database are kept.
"""

import hashlib
import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

import unlzw3

from . import database, generate_games, uci_preprocess

UCI_PAGE = "https://archive.ics.uci.edu/dataset/26/connect+4"
UCI_ZIP_URL = "https://archive.ics.uci.edu/static/public/26/connect+4.zip"
RAW_SHA256 = "063152e6eadbb424c7ef4645df76e493a43812edd9c992400983da4fa54f8cba"
ZIP_NAME = "connect+4.zip"
DATA_NAME = "connect-4.data"
NAMES_NAME = "connect-4.names"


def sha256_of(path):
    """SHA-256 hash of a file, as 64 hexadecimal characters."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def manual_download_help(raw_dir):
    """What to do when the download is not possible."""
    return (f"Download the zip by hand from {UCI_PAGE} (button 'Download') and put it here:\n"
            f"  {Path(raw_dir) / ZIP_NAME}\n"
            f"or put the decompressed file here:\n  {Path(raw_dir) / DATA_NAME}\n"
            "Then run this script again.")


def download_zip(zip_path, url=UCI_ZIP_URL):
    """Download the UCI zip to zip_path. Returns an error message, or None if it worked."""
    try:
        with urllib.request.urlopen(url, timeout=60) as response:
            data = response.read()
    except (urllib.error.URLError, OSError) as error:
        return f"The download failed ({error})."
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    zip_path.write_bytes(data)
    return None


def decompress(zip_path, raw_dir):
    """Save connect-4.data (and connect-4.names) from the zip. Returns an error message or None."""
    try:
        with zipfile.ZipFile(zip_path) as archive:
            names = archive.namelist()
            if DATA_NAME + ".Z" in names:
                data = unlzw3.unlzw(archive.read(DATA_NAME + ".Z"))
            elif DATA_NAME in names:
                data = archive.read(DATA_NAME)
            else:
                return f"{zip_path.name} does not contain {DATA_NAME}.Z"
            if NAMES_NAME in names:
                (raw_dir / NAMES_NAME).write_bytes(archive.read(NAMES_NAME))
    except zipfile.BadZipFile:
        return f"{zip_path} is not a valid zip file."
    (raw_dir / DATA_NAME).write_bytes(data)
    return None


def get_raw_file(raw_dir, url=UCI_ZIP_URL):
    """Steps 1-3. Returns True if raw_dir holds a connect-4.data with the expected hash."""
    raw_dir = Path(raw_dir)
    raw_path, zip_path = raw_dir / DATA_NAME, raw_dir / ZIP_NAME
    raw_dir.mkdir(parents=True, exist_ok=True)
    if raw_path.exists() and sha256_of(raw_path) == RAW_SHA256:
        print(f"Steps 1-3: {raw_path} is already there and its SHA-256 is correct, nothing to download.")
        return True
    if zip_path.exists():
        print(f"Step 1: using the zip that is already there: {zip_path}")
    else:
        print(f"Step 1: downloading {url} ...")
        error = download_zip(zip_path, url)
        if error:
            print(f"{error}\n{manual_download_help(raw_dir)}")
            return False
        print(f"  Saved {zip_path} ({zip_path.stat().st_size:,} bytes)")
    print(f"Step 2: decompressing {DATA_NAME} ...")
    error = decompress(zip_path, raw_dir)
    if error:
        print(f"{error}\n{manual_download_help(raw_dir)}")
        return False
    print(f"  Saved {raw_path} ({raw_path.stat().st_size:,} bytes)")
    print("Step 3: checking the SHA-256 hash ...")
    found = sha256_of(raw_path)
    if found != RAW_SHA256:
        print(f"  The hash is {found}, expected {RAW_SHA256}.\n"
              f"  The file is not the original UCI file. Delete {raw_path} and {zip_path}, then run this "
              f"script again.")
        return False
    print("  The hash is correct.")
    return True


def setup(raw_dir=database.RAW_DIR, db_path=database.DB_PATH, export_dir=database.EXPORT_DIR,
          url=UCI_ZIP_URL):
    """Run all six steps. Returns the summary of the UCI cleaning, or None if a step failed."""
    if not get_raw_file(raw_dir, url):
        return None
    print(f"Step 4: creating the database {db_path} ...")
    database.create_database(db_path).close()
    print("Step 5: generating the 200 baseline games ...")
    games = generate_games.generate_games(db_path, export_dir=export_dir)
    print(f"  {games} baseline games saved.")
    print("Step 6: cleaning the UCI data ...")
    summary = uci_preprocess.preprocess(Path(raw_dir) / DATA_NAME, db_path,
                                        export_path=None if export_dir is None else Path(export_dir) / "uci_positions.csv",
                                        verbose=False)
    print(f"  {summary['rows_loaded']} rows loaded, {summary['rows_saved']} positions saved "
          f"({summary['duplicate_rows_removed']} duplicates removed).")
    conn = database.connect(db_path)
    counts = dict(conn.execute("SELECT source, COUNT(*) FROM games GROUP BY source").fetchall())
    conn.close()
    print(f"Done. Games in the database: {counts}")
    return summary


def main():
    if setup() is None:
        sys.exit(1)


if __name__ == "__main__":
    main()
