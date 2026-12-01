# Database schema

The executable DDL is `SCHEMA` in `app/db.py`. SQLite foreign keys are enabled and child rows cascade on document deletion. Monetary values are JSON decimal strings, never binary floating point for arithmetic.

```mermaid
erDiagram
    DOCUMENTS ||--o{ PAGES : contains
    DOCUMENTS ||--o{ HISTORY : records
    DOCUMENTS ||--o{ VECTORS : indexes
    DOCUMENTS {
      text id PK
      text filename
      text extension
      integer size
      text sha256
      text status
      integer progress
      text stage
      real created
      real updated
      integer attempts
      real lease_until
      text worker
      text error
      text result
      text validation
      integer version
      real duration
      text extraction_mode
    }
    PAGES {
      text document_id FK
      integer ordinal
      text location
      text text
      text method
      text warnings
    }
    HISTORY {
      integer id PK
      text document_id FK
      real at
      text event
      text details
    }
    VECTORS {
      text document_id FK
      text provider
      text embedding
    }
```

Pages use composite key (document_id, ordinal). Vectors use (document_id, provider). Documents have indexes on (status, created) and sha256. `result` contains invoices, extraction mode and limitations. Every invoice has nullable scalar fields, nullable finite decimal values, line_items, source_pages, and uncertain_fields. `validation` contains code, field, message, severity and invoice_index. Review status is recalculated across all completed results when a new result or correction changes duplicates.
