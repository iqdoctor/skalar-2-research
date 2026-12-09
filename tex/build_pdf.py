#!/usr/bin/env python3
"""Typeset the TeX reconstruction and append unchanged source PDF pages."""

from __future__ import annotations

import hashlib
import os
import subprocess
import tempfile
from pathlib import Path

from pypdf import PdfReader, PdfWriter


TEX_DIR = Path(__file__).resolve().parent
REPO_ROOT = TEX_DIR.parent
OUTPUT_PDF = TEX_DIR / "spuntik-skalar-methodology.pdf"
SOURCES = (
    (
        "S-02 — Том 5, страницы 11–129",
        REPO_ROOT / "sources/originals/Kuznetsov-Nauka-Razvitiya-Zhizni-Vol5-2021.pdf",
        11,
        129,
    ),
    (
        "S-01 — Книга 1996 года, страницы 111–118",
        REPO_ROOT
        / "sources/originals/Obraztsova-Kuznetsov-Pshenichnikov-Transport-Systems-1996.pdf",
        111,
        118,
    ),
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    original_hashes = {source[1]: sha256(source[1]) for source in SOURCES}

    with tempfile.TemporaryDirectory(prefix="skalar-tex-build-") as temp_name:
        temp_dir = Path(temp_name)
        subprocess.run(
            [
                "tectonic",
                "-X",
                "compile",
                "--reruns",
                "2",
                "--outdir",
                str(temp_dir),
                "spuntik-skalar-methodology.tex",
            ],
            cwd=TEX_DIR,
            check=True,
        )
        typeset_pdf = temp_dir / "spuntik-skalar-methodology.pdf"
        if not typeset_pdf.is_file():
            raise FileNotFoundError(f"Tectonic did not create {typeset_pdf}")

        typeset_reader = PdfReader(typeset_pdf)
        writer = PdfWriter()
        writer.append(typeset_reader)
        typeset_page_count = len(typeset_reader.pages)
        source_page_counts: list[int] = []

        for title, source_path, first_page, last_page in SOURCES:
            source_reader = PdfReader(source_path)
            if last_page > len(source_reader.pages):
                raise ValueError(
                    f"{source_path.name} has {len(source_reader.pages)} pages; "
                    f"requested {first_page}–{last_page}"
                )

            bookmark_page = len(writer.pages)
            writer.add_outline_item(title, bookmark_page)
            for page_index in range(first_page - 1, last_page):
                writer.add_page(source_reader.pages[page_index])
            source_page_counts.append(last_page - first_page + 1)

        writer.page_mode = "/UseOutlines"
        writer.add_metadata(
            {
                "/Title": "Методические материалы СПУТНИК / СКАЛАР-2",
                "/Subject": "Наборная реконструкция по первичным изданиям",
                "/Creator": "Tectonic and pypdf; source facsimiles appended unchanged",
            }
        )

        staged_output = temp_dir / OUTPUT_PDF.name
        with staged_output.open("wb") as stream:
            writer.write(stream)
        os.replace(staged_output, OUTPUT_PDF)

    final_reader = PdfReader(OUTPUT_PDF)
    expected_count = typeset_page_count + sum(source_page_counts)
    if len(final_reader.pages) != expected_count:
        raise AssertionError(
            f"Expected {expected_count} pages, received {len(final_reader.pages)}"
        )

    if final_reader.get_fields():
        raise AssertionError("Unexpected AcroForm in the composed PDF")

    for source_path, expected_hash in original_hashes.items():
        if sha256(source_path) != expected_hash:
            raise AssertionError(f"Source PDF changed during build: {source_path}")

    print(f"Typeset pages: {typeset_page_count}")
    print(f"Facsimile pages: {sum(source_page_counts)}")
    print(f"Final pages: {len(final_reader.pages)}")
    print(f"Output: {OUTPUT_PDF}")


if __name__ == "__main__":
    main()
