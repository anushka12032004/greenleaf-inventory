# ER Diagram (renders automatically on GitHub)

```mermaid
erDiagram
    USERS ||--o{ SALES : "makes"
    SUPPLIERS ||--o{ PRODUCTS : "supplies"
    SALES ||--|{ SALE_ITEMS : "contains"
    PRODUCTS ||--o{ SALE_ITEMS : "sold as"
    USERS { int user_id PK
            string username UK
            string password_hash
            string role "admin or cashier" }
    SUPPLIERS { int supplier_id PK
                string name
                string phone
                string email }
    PRODUCTS { int product_id PK
               string name UK
               string category
               real unit_price "CHECK >= 0"
               int stock_qty "CHECK >= 0"
               int reorder_level
               date expiry_date
               int supplier_id FK }
    SALES { int sale_id PK
            date sale_date
            time sale_time
            int user_id FK
            real discount_pct "0 to 100"
            real total_amount }
    SALE_ITEMS { int sale_item_id PK
                 int sale_id FK
                 int product_id FK
                 int quantity "CHECK > 0"
                 real price "price at time of sale" }
```

**Normalisation (3NF):** every non-key column depends only on its table's key. Supplier details live in `suppliers`, not in `products`; bill lines live in `sale_items`, not in `sales`. `sale_items.price` is stored on purpose, so old bills stay correct when a product's price changes later.
