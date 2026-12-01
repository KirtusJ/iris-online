"""Stamp the printed map book's PDF metadata.   python3 book_meta.py PDF"""
import sys
from pypdf import PdfReader, PdfWriter

src = sys.argv[1]
w = PdfWriter(clone_from=PdfReader(src))
w.add_metadata({"/Title": "PENSTOCK · Map book", "/Author": "Z4 (experimental work)",
                "/Subject": "An experimental Search & Destroy map for Iris Online, designed under Adversarial Claim Review and built in Blender",
                "/Keywords": "Iris Online; Search & Destroy; PENSTOCK; map; ACR; Blender"})
with open(src, "wb") as fh:
    w.write(fh)
print("META", src)
