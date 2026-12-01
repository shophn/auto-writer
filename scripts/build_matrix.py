"""Combine the source workbooks without editing the input archive."""

import argparse
import re
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from openpyxl import Workbook, load_workbook
from openpyxl.cell import WriteOnlyCell


def build(source, output):
    index = []
    master = Workbook(write_only=True)
    summary = master.create_sheet("INDEX")
    summary.freeze_panes = "A2"
    summary.append(("Tệp nguồn", "SHA-256 tệp nguồn", "Sheet gốc", "Sheet tổng", "Vai trò", "Số dòng Matrix"))
    with ZipFile(source) as archive:
        names = sorted(name for name in archive.namelist() if name.endswith(".xlsx"))
        if len(names) != 34:
            raise ValueError(f"Cần 34 workbook, nhận được {len(names)}")
        for name in names:
            code = re.fullmatch(r"LAB-PSEO-([A-Z]+)-MASTER-V1\.xlsx", name)[1]
            data = archive.read(name)
            source_book = load_workbook(BytesIO(data), read_only=True)
            try:
                source_master, = [sheet for sheet in source_book if "MASTER" in sheet.title]
                renamed = {sheet.title: f"{code}_{'MASTER' if sheet == source_master else sheet.title}"
                           for sheet in source_book}
                references = re.compile(
                    rf"(?<![\w'])'?({'|'.join(map(re.escape, renamed))})'?!"
                )
                for sheet in source_book:
                    dest = master.create_sheet(renamed[sheet.title])
                    is_master = sheet == source_master
                    if is_master:
                        dest.freeze_panes = "F2"
                    row_count = 0
                    for number, row in enumerate(sheet.rows, 1):
                        cells = []
                        for cell in row:
                            if cell.value is None:
                                cells.append(None)
                                continue
                            value = cell.value
                            if cell.data_type == "f":
                                value = references.sub(lambda match: f"'{renamed[match[1]]}'!", value)
                            copy = WriteOnlyCell(dest, value)
                            copy.data_type = cell.data_type
                            copy.number_format = cell.number_format
                            cells.append(copy)
                        dest.append(cells)
                        if is_master and number > 1 and any(cell.value is not None for cell in row):
                            row_count += 1
                    summary.append((name, sha256(data).hexdigest(), sheet.title, dest.title,
                                    "MASTER" if is_master else "REFERENCE", row_count if is_master else None))
                    if is_master:
                        index.append(row_count)
            finally:
                source_book.close()
    if len(index) != 34 or sum(index) != 13_420:
        raise ValueError(f"Tổng dòng Master Matrix không khớp: {sum(index)}")
    output.parent.mkdir(parents=True, exist_ok=True)
    master.save(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    build(args.source, args.output)
