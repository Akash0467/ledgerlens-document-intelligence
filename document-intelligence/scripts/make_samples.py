"""Synthetic, labeled, public-safe evaluation fixtures. No client or patient data."""
from pathlib import Path
import sys,json,csv,io
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from reportlab.pdfgen.canvas import Canvas
from PIL import Image,ImageDraw,ImageFont,ImageEnhance,ImageFilter
from openpyxl import Workbook
import fitz,xlwt
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'samples';OUT.mkdir(exist_ok=True)
FONT=next((Path(p) for p in ['/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf','/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf'] if Path(p).exists()),None)

def record(n,supplier='Northstar Medical Supplies',total='110.00'):
    return {'invoice_number':f'INV-{n:04d}','invoice_date':'2026-11-25','supplier_name':supplier,'customer_name':'Cottage Care Services','subtotal':'100.00','tax':'10.00','total':total,'currency':'BDT','line_items':[{'description':'Medical gloves','quantity':'2','unit_price':'50.00','amount':'100.00'}]}

def lines(r):
    labels={'invoice_number':'Invoice Number','invoice_date':'Invoice Date','supplier_name':'Supplier','customer_name':'Customer','subtotal':'Subtotal','tax':'Tax','total':'Total','currency':'Currency'}
    return ['INVOICE']+[f'{label}: {r[k]}' for k,label in labels.items() if r.get(k) is not None]+['','Description | Quantity | Unit Price | Amount']+[' | '.join(str(item.get(k,'')) for k in ['description','quantity','unit_price','amount']) for item in r.get('line_items',[])]

def pdf(path,pages):
    c=Canvas(str(path),pagesize=(612,792))
    for content in pages:
        c.setFont('Helvetica',11)
        for y,line in enumerate(content):c.drawString(45,745-y*23,line)
        c.showPage()
    c.save()

def image(r):
    im=Image.new('RGB',(1800,1500),'white');d=ImageDraw.Draw(im);font=ImageFont.truetype(str(FONT),30) if FONT else ImageFont.load_default()
    for i,l in enumerate(lines(r)):d.text((65,60+i*75),l,font=font,fill='#222222')
    return im

def main():
    labels=[]
    def add(name,records,expect_success=True):labels.append({'file':name,'invoices':records,'expect_success':expect_success})
    r=record(1);pdf(OUT/'01-digital-invoice.pdf',[lines(r)]);add('01-digital-invoice.pdf',[r])
    r=record(2);image(r).save(OUT/'02-scanned-invoice.png');add('02-scanned-invoice.png',[r])
    r=record(3);image(r).save(OUT/'03-photo-invoice.jpg',quality=80);add('03-photo-invoice.jpg',[r])
    r=record(4);r2=record(5,'Greenfield Grocery');image(r).save(OUT/'04-multipage-invoices.tiff',save_all=True,append_images=[image(r2)],compression='tiff_deflate');add('04-multipage-invoices.tiff',[r,r2])
    r=record(6);image(r).save(OUT/'05-scanned-invoice.pdf','PDF',resolution=150);add('05-scanned-invoice.pdf',[r])
    r=record(7);r2=record(8,'Harbor Delivery Services');pdf(OUT/'06-multiple-invoices.pdf',[lines(r),lines(r2)]);add('06-multiple-invoices.pdf',[r,r2])
    r=record(9);book=Workbook();sheet=book.active;sheet.title='Invoice'
    for line in lines(r):sheet.append([v.strip() for v in line.split('|')] if '|' in line else line.split(': ',1))
    r2=record(10,'Cedar Electronics');sheet=book.create_sheet('Second invoice')
    for line in lines(r2):sheet.append([v.strip() for v in line.split('|')] if '|' in line else line.split(': ',1))
    book.save(OUT/'07-multiple-sheets.xlsx');add('07-multiple-sheets.xlsx',[r,r2])
    r=record(11);book=xlwt.Workbook();sheet=book.add_sheet('Invoice')
    for i,line in enumerate(lines(r)):
        for j,v in enumerate([x.strip() for x in line.split('|')] if '|' in line else line.split(': ',1)):sheet.write(i,j,v)
    book.save(str(OUT/'08-legacy-invoice.xls'));add('08-legacy-invoice.xls',[r])
    r=record(12)
    with (OUT/'09-invoice.csv').open('w',newline='') as f:
        w=csv.writer(f)
        for line in lines(r):w.writerow([x.strip() for x in line.split('|')] if '|' in line else line.split(': ',1))
    add('09-invoice.csv',[r])
    r=record(13,total='125.00');pdf(OUT/'10-incorrect-total.pdf',[lines(r)]);add('10-incorrect-total.pdf',[r])
    r=record(14);r['customer_name']=None;r['tax']=None;pdf(OUT/'11-missing-fields.pdf',[lines(r)]);add('11-missing-fields.pdf',[r])
    r=record(15);im=image(r).convert('L');im=ImageEnhance.Contrast(im).enhance(.35).filter(ImageFilter.GaussianBlur(.65));im.save(OUT/'12-low-contrast.png');add('12-low-contrast.png',[r])
    (OUT/'13-corrupted.pdf').write_bytes(b'%PDF-1.4\nthis is deliberately corrupted');add('13-corrupted.pdf',[],False)
    pdf(OUT/'14-non-invoice.pdf',[['Meeting notes','Schedule a team meeting next week.']]);add('14-non-invoice.pdf',[])
    r=record(16);pdf(OUT/'15-duplicate-original.pdf',[lines(r)]);add('15-duplicate-original.pdf',[r])
    book=Workbook();s=book.active
    for line in lines(r):s.append([v.strip() for v in line.split('|')] if '|' in line else line.split(': ',1))
    book.save(OUT/'16-duplicate-copy.xlsx');add('16-duplicate-copy.xlsx',[r])
    r=record(17);r['line_items']=[];r2=record(18,'Riverside Transport');r2['line_items']=[]
    with (OUT/'17-invoice-register.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=[k for k in r if k!='line_items']);w.writeheader();w.writerows([{k:v for k,v in x.items() if k!='line_items'} for x in [r,r2]])
    add('17-invoice-register.csv',[r,r2])
    (ROOT/'evaluation/labels.json').write_text(json.dumps(labels,indent=2))
    # Separate performance fixture: repeated invoice headers on continuation pages.
    r=record(1000);content=lines(r)
    pdf(OUT/'scale-1000-pages.pdf',[content]+[['Invoice Number: INV-1000',f'Continuation page {i+1}. No additional line items.'] for i in range(1,1000)])
    print(f'Generated {len(labels)} labeled files and 1000-page performance fixture.')
if __name__=='__main__':main()
