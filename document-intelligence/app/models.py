from pydantic import BaseModel, ConfigDict, Field
from decimal import Decimal
from typing import Literal

class Item(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)
    description: str | None = None
    quantity: Decimal | None = None
    unit_price: Decimal | None = None
    amount: Decimal | None = None

class Invoice(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)
    invoice_number: str | None = None
    invoice_date: str | None = None
    supplier_name: str | None = None
    customer_name: str | None = None
    subtotal: Decimal | None = None
    tax: Decimal | None = None
    total: Decimal | None = None
    currency: str | None = None
    line_items: list[Item] = Field(default_factory=list, max_length=10000)
    source_pages: list[str] = Field(default_factory=list)
    uncertain_fields: list[str] = Field(default_factory=list)

class Extraction(BaseModel):
    model_config = ConfigDict(extra='forbid')
    invoices: list[Invoice]

class Correction(BaseModel):
    version: int
    invoices: list[Invoice] = Field(max_length=1000)
    note: str = Field(min_length=3, max_length=2000)

class Login(BaseModel):
    password: str = Field(max_length=200)

class Compare(BaseModel):
    document_ids: list[str] = Field(min_length=2, max_length=10)

class Issue(BaseModel):
    code: str
    field: str
    message: str
    severity: Literal['error','warning'] = 'error'
