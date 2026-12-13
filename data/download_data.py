"""Download the two UCI datasets used by the credit and retail projects into data/raw/."""
import io
import urllib.request
import zipfile
from pathlib import Path

RAW = Path(__file__).resolve().parent / "raw"
FILES = {
    "uci_credit_default.xls": ("https://archive.ics.uci.edu/static/public/350/default+of+credit+card+clients.zip", ".xls"),
    "uci_online_retail.xlsx": ("https://archive.ics.uci.edu/static/public/352/online+retail.zip", ".xlsx"),
}


def main():
    RAW.mkdir(exist_ok=True)
    for name, (url, ext) in FILES.items():
        target = RAW / name
        if target.exists():
            print(f"{name}: already present")
            continue
        print(f"Downloading {name} ...")
        with urllib.request.urlopen(url) as r:
            z = zipfile.ZipFile(io.BytesIO(r.read()))
        member = next(m for m in z.namelist() if m.lower().endswith(ext))
        target.write_bytes(z.read(member))
        print(f"{name}: saved")


if __name__ == "__main__":
    main()
