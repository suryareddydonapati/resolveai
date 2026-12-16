CREATE TABLE customers (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL CHECK(trim(name) <> ''),
    email TEXT NOT NULL UNIQUE CHECK(email GLOB '?*@example.invalid')
) STRICT;

CREATE TABLE orders (
    id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL REFERENCES customers(id),
    placed_on TEXT NOT NULL CHECK(date(placed_on, '+0 days') IS placed_on),
    status TEXT NOT NULL CHECK(status IN ('processing','shipped','delivered','cancelled')),
    currency TEXT NOT NULL DEFAULT 'INR' CHECK(currency = 'INR')
) STRICT;

CREATE TABLE order_items (
    order_id TEXT NOT NULL REFERENCES orders(id),
    sku TEXT NOT NULL,
    product TEXT NOT NULL CHECK(trim(product) <> ''),
    quantity INTEGER NOT NULL CHECK(quantity > 0),
    unit_paise INTEGER NOT NULL CHECK(unit_paise > 0),
    PRIMARY KEY(order_id, sku)
) STRICT;

CREATE TABLE support_tickets (
    id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL REFERENCES orders(id),
    subject TEXT NOT NULL CHECK(trim(subject) <> ''),
    status TEXT NOT NULL CHECK(status IN ('open','closed'))
) STRICT;

CREATE TABLE action_proposals (
    id TEXT PRIMARY KEY,
    ticket_id TEXT NOT NULL REFERENCES support_tickets(id),
    action TEXT NOT NULL CHECK(trim(action) <> ''),
    payload TEXT NOT NULL CHECK(json_valid(payload)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
) STRICT;

CREATE TABLE approval_decisions (
    id TEXT PRIMARY KEY,
    proposal_id TEXT NOT NULL UNIQUE REFERENCES action_proposals(id),
    reviewer TEXT NOT NULL CHECK(trim(reviewer) <> ''),
    decision TEXT NOT NULL CHECK(decision IN ('approved','rejected')),
    decided_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
) STRICT;

CREATE TABLE audit_events (
    id INTEGER PRIMARY KEY,
    proposal_id TEXT REFERENCES action_proposals(id),
    event TEXT NOT NULL CHECK(trim(event) <> ''),
    recorded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
) STRICT;
