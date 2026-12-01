from decimal import Decimal
from collections import Counter
import re,json
from .models import Invoice
from .db import connect
TOL=Decimal('0.01')
def identity(inv):
    norm=lambda x: re.sub(r'\s+','',str(x or '')).casefold()
    return (norm(inv.invoice_number),norm(inv.supplier_name)) if inv.invoice_number else None

def validate(invoices,duplicate_keys=None):
    errors=[]
    def add(index,field,code,msg,severity='error'):
        errors.append({'invoice_index':index,'field':field,'code':code,'message':msg,'severity':severity})
    if not invoices:
        add(None,'document','no_invoices','No invoice records were extracted. Review the source or try AI extraction.')
    own=Counter(identity(i) for i in invoices if identity(i))
    for n,inv in enumerate(invoices):
        for f in ['invoice_number','invoice_date','supplier_name','customer_name','subtotal','tax','total','currency']:
            value=getattr(inv,f)
            if value is None or (isinstance(value,str) and not value.strip()): add(n,f,'missing_field',f'{f.replace("_"," ").title()} is missing.')
        for f in ['subtotal','tax','total']:
            v=getattr(inv,f)
            if v is not None and v<0: add(n,f,'negative_amount',f'{f.title()} is negative; confirm a credit note manually.')
        if inv.currency and not re.fullmatch('[A-Z]{3}',inv.currency):
            add(n,'currency','ambiguous_currency','Use an explicit three-letter currency code; confirm it against the source.')
        if all(getattr(inv,k) is not None for k in ['subtotal','tax','total']):
            if abs(inv.subtotal+inv.tax-inv.total)>TOL: add(n,'total','total_mismatch','Subtotal + tax does not equal total (tolerance 0.01).')
        if not inv.line_items: add(n,'line_items','missing_items','No line items extracted; confirm against the original.','warning')
        else:
            amounts=[]
            for j,item in enumerate(inv.line_items):
                for f in ['description','quantity','unit_price','amount']:
                    v=getattr(item,f)
                    if v is None or v=='': add(n,f'line_items.{j}.{f}','missing_item_field',f'Line {j+1}: {f.replace("_"," ")} is missing.')
                    elif f!='description' and v<0: add(n,f'line_items.{j}.{f}','negative_item',f'Line {j+1}: negative {f}.')
                if all(getattr(item,k) is not None for k in ['quantity','unit_price','amount']):
                    if abs(item.quantity*item.unit_price-item.amount)>TOL:
                        add(n,f'line_items.{j}.amount','line_mismatch',f'Line {j+1}: quantity × unit price differs from amount.')
                if item.amount is not None: amounts.append(item.amount)
            if len(amounts)==len(inv.line_items) and inv.subtotal is not None and abs(sum(amounts)-inv.subtotal)>TOL:
                add(n,'subtotal','items_mismatch','Sum of line amounts does not equal subtotal; discounts/fees require review.')
        for f in set(inv.uncertain_fields): add(n,f,'uncertain_field',f'{f} is uncertain or has conflicting source values.','warning')
        ident=identity(inv)
        if ident and (own[ident]>1 or ident in (duplicate_keys or set())):
            add(n,'invoice_number','duplicate_invoice','The same invoice number and supplier appears more than once.','warning')
    return errors

def revalidate_all(c=None):
    if c is None:
        with connect() as db: return revalidate_all(db)
    rows=c.execute("SELECT id,result FROM documents WHERE result IS NOT NULL AND status IN ('completed','needs_review')").fetchall()
    parsed={r['id']:[Invoice.model_validate(i) for i in json.loads(r['result'])['invoices']] for r in rows}
    counts=Counter(identity(i) for values in parsed.values() for i in values if identity(i))
    for did,invoices in parsed.items():
        issues=validate(invoices,{k for k,n in counts.items() if n>1})
        c.execute('UPDATE documents SET validation=?,status=? WHERE id=?',
                  (json.dumps(issues), 'needs_review' if issues else 'completed',did))
