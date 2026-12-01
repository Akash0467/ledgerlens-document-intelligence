"""Incremental page extraction; every parser is executed by a separate worker process."""
import csv, io, subprocess, tempfile, zipfile, shutil, os
from pathlib import Path
from dataclasses import dataclass, field
import fitz
import pandas as pd
from PIL import Image, ImageOps, ImageEnhance, ImageFilter, ImageSequence
from .config import MAX_PAGES, MAX_CELLS
from .runtime import find_tesseract

Image.MAX_IMAGE_PIXELS=40_000_000
@dataclass
class Page:
    location: str
    text: str
    method: str
    warnings: list[str] = field(default_factory=list)
    total: int = 1


def ocr(image):
    if image.width * image.height > 40_000_000:
        raise ValueError('Image exceeds 40 megapixels')
    gray=ImageOps.exif_transpose(image).convert('L')
    if gray.width < 1600:
        scale=min(3,1600/gray.width)
        gray=gray.resize((int(gray.width*scale),int(gray.height*scale)))
    gray=ImageOps.autocontrast(gray).filter(ImageFilter.SHARPEN)
    with tempfile.TemporaryDirectory() as td:
        src=Path(td)/'input.png'; gray.save(src)
        command=find_tesseract()
        if not command:raise ValueError('Tesseract OCR engine not found. Set TESSERACT_CMD to the full executable path in .env and restart the server.')
        p=subprocess.run([command,str(src),'stdout','-l','eng','--psm','6'],capture_output=True,timeout=90)
        if p.returncode: raise ValueError('OCR engine failed; verify Tesseract installation and English language data')
        text=p.stdout.decode('utf-8','replace').strip()
        warnings=['OCR text requires human verification; numeric recognition may be imperfect.']
        if len(text) < 10: warnings.append('Very little readable text; upload a clearer scan.')
        return text,warnings


def spreadsheet(path, ext):
    if ext=='.xlsx':
        with zipfile.ZipFile(path) as z:
            if sum(i.file_size for i in z.infolist()) > 200_000_000:
                raise ValueError('Expanded spreadsheet exceeds safety limit')
    if ext=='.csv':
        raw=path.read_bytes()
        try: value=raw.decode('utf-8-sig')
        except UnicodeDecodeError: value=raw.decode('cp1252')
        try: dialect=csv.Sniffer().sniff(value[:8192],delimiters=',;\t|')
        except csv.Error: dialect=csv.excel
        rows=list(csv.reader(io.StringIO(value),dialect))
        sheets=[('CSV',rows)]
    else:
        # XLSX streaming avoids eagerly loading a multi-sheet workbook into memory.
        if ext=='.xlsx':
            from openpyxl import load_workbook
            book=load_workbook(path,read_only=True,data_only=True)
            try:
                if len(book.worksheets)>MAX_PAGES: raise ValueError('Too many sheets')
                sheets=[]
                for sheet in book.worksheets:
                    if sheet.max_row*sheet.max_column>MAX_CELLS: raise ValueError('Spreadsheet cell limit exceeded')
                    sheets.append((sheet.title,list(sheet.values)))
            finally: book.close()
        else:
            import xlrd
            book=xlrd.open_workbook(path,on_demand=True)
            try:
                sheets=[]
                for sheet in book.sheets():
                    if sheet.nrows*sheet.ncols>MAX_CELLS: raise ValueError('Spreadsheet cell limit exceeded')
                    sheets.append((sheet.name,[sheet.row_values(i) for i in range(sheet.nrows)]))
            finally: book.release_resources()
    cells=0
    for name,rows in sheets:
        cells+=sum(len(r) for r in rows)
        if cells>MAX_CELLS: raise ValueError('Spreadsheet cell limit exceeded')
        text='\n'.join(' | '.join('' if x is None else str(x) for x in r).rstrip(' |') for r in rows)
        yield Page('Sheet: '+name,text,'spreadsheet',total=len(sheets))


def pages(path,ext):
    path=Path(path)
    if ext=='.pdf':
        with fitz.open(path) as doc:
            if doc.needs_pass: raise ValueError('Password-protected PDF; upload an unlocked copy')
            if not 0<len(doc)<=MAX_PAGES: raise ValueError(f'PDF page count must be 1–{MAX_PAGES}')
            for i,page in enumerate(doc):
                txt=page.get_text(sort=True).strip(); warnings=[]; method='digital_pdf'
                if len(txt)<30:
                    bounds=page.rect
                    scale=min(2, (35_000_000/max(1,bounds.width*bounds.height))**0.5)
                    pix=page.get_pixmap(matrix=fitz.Matrix(scale,scale),alpha=False)
                    txt,warnings=ocr(Image.open(io.BytesIO(pix.tobytes('png')))); method='ocr'
                yield Page(f'Page {i+1}',txt,method,warnings,len(doc))
    elif ext in {'.png','.jpg','.jpeg','.tiff','.tif'}:
        with Image.open(path) as image:
            count=getattr(image,'n_frames',1)
            if count>MAX_PAGES: raise ValueError('Image page limit exceeded')
            for i,frame in enumerate(ImageSequence.Iterator(image)):
                text,warnings=ocr(frame.copy())
                yield Page(f'Frame {i+1}',text,'ocr',warnings,count)
    else:
        yield from spreadsheet(path,ext)
