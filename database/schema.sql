-- Mini Shop Database Schema
-- PostgreSQL 15+
-- All business tables in 'app' schema; auth tables in 'auth' schema (managed by Better Auth/Prisma)

CREATE SCHEMA IF NOT EXISTS app;

-- =============================================================================
-- SEQUENCES
-- =============================================================================
CREATE SEQUENCE IF NOT EXISTS app.order_number_seq START 1;

-- =============================================================================
-- TABLES
-- =============================================================================

CREATE TABLE app.categories (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name        VARCHAR(100) NOT NULL,
    slug        VARCHAR(120) NOT NULL,
    description TEXT,
    parent_id   UUID REFERENCES app.categories(id) ON DELETE SET NULL,
    is_active   BOOLEAN NOT NULL DEFAULT TRUE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_categories_name UNIQUE (name),
    CONSTRAINT uq_categories_slug UNIQUE (slug)
);

CREATE TABLE app.products (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name        VARCHAR(200) NOT NULL,
    slug        VARCHAR(220) NOT NULL,
    description TEXT,
    price       NUMERIC(12,2) NOT NULL,
    category_id UUID NOT NULL REFERENCES app.categories(id) ON DELETE RESTRICT,
    image_url   TEXT,
    is_active   BOOLEAN NOT NULL DEFAULT TRUE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_products_slug UNIQUE (slug),
    CONSTRAINT chk_products_price CHECK (price > 0)
);

CREATE TABLE app.inventory (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    product_id          UUID NOT NULL UNIQUE REFERENCES app.products(id) ON DELETE RESTRICT,
    quantity            INTEGER NOT NULL DEFAULT 0,
    reserved            INTEGER NOT NULL DEFAULT 0,
    low_stock_threshold INTEGER NOT NULL DEFAULT 10,
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT chk_inventory_quantity CHECK (quantity >= 0),
    CONSTRAINT chk_inventory_reserved CHECK (reserved >= 0),
    CONSTRAINT chk_inventory_reserved_lte_quantity CHECK (reserved <= quantity)
);

CREATE TABLE app.stock_movements (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    product_id      UUID NOT NULL REFERENCES app.products(id) ON DELETE RESTRICT,
    quantity_change  INTEGER NOT NULL,
    movement_type   VARCHAR(30) NOT NULL,
    reference_id    UUID,
    notes           TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT chk_stock_movements_type CHECK (
        movement_type IN ('purchase', 'sale', 'adjustment', 'return', 'reservation', 'reservation_release')
    )
);

CREATE TABLE app.orders (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id             UUID NOT NULL,
    idempotency_key     UUID NOT NULL,
    order_number        VARCHAR(20) NOT NULL,
    status              VARCHAR(20) NOT NULL DEFAULT 'pending',
    total_amount        NUMERIC(12,2) NOT NULL,
    shipping_address    JSONB,
    notes               TEXT,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    cancelled_at        TIMESTAMPTZ,
    cancellation_reason TEXT,
    CONSTRAINT uq_orders_idempotency_key UNIQUE (idempotency_key),
    CONSTRAINT uq_orders_order_number UNIQUE (order_number),
    CONSTRAINT chk_orders_total CHECK (total_amount >= 0),
    CONSTRAINT chk_orders_status CHECK (
        status IN ('pending', 'confirmed', 'processing', 'shipped', 'delivered', 'cancelled')
    )
);

CREATE TABLE app.order_items (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    order_id    UUID NOT NULL REFERENCES app.orders(id) ON DELETE CASCADE,
    product_id  UUID NOT NULL REFERENCES app.products(id) ON DELETE RESTRICT,
    quantity    INTEGER NOT NULL,
    unit_price  NUMERIC(12,2) NOT NULL,
    total_price NUMERIC(12,2) NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_order_items_order_product UNIQUE (order_id, product_id),
    CONSTRAINT chk_order_items_quantity CHECK (quantity > 0),
    CONSTRAINT chk_order_items_unit_price CHECK (unit_price > 0),
    CONSTRAINT chk_order_items_total_price CHECK (total_price > 0)
);

CREATE TABLE app.audit_logs (
    id          BIGSERIAL PRIMARY KEY,
    table_name  VARCHAR(50) NOT NULL,
    record_id   UUID NOT NULL,
    action      VARCHAR(10) NOT NULL,
    old_data    JSONB,
    new_data    JSONB,
    changed_by  UUID,
    changed_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT chk_audit_logs_action CHECK (action IN ('INSERT', 'UPDATE', 'DELETE'))
);

-- =============================================================================
-- INDEXES
-- =============================================================================

-- categories
CREATE INDEX idx_categories_parent_id ON app.categories(parent_id);
CREATE INDEX idx_categories_slug ON app.categories(slug);
CREATE INDEX idx_categories_is_active ON app.categories(is_active);

-- products
CREATE INDEX idx_products_category_id ON app.products(category_id);
CREATE INDEX idx_products_slug ON app.products(slug);
CREATE INDEX idx_products_is_active ON app.products(is_active);

-- inventory (product_id already unique)

-- stock_movements
CREATE INDEX idx_stock_movements_product_id ON app.stock_movements(product_id);
CREATE INDEX idx_stock_movements_created_at ON app.stock_movements(created_at);
CREATE INDEX idx_stock_movements_reference_id ON app.stock_movements(reference_id);
CREATE INDEX idx_stock_movements_movement_type ON app.stock_movements(movement_type);

-- orders
CREATE INDEX idx_orders_user_id ON app.orders(user_id);
CREATE INDEX idx_orders_status ON app.orders(status);
CREATE INDEX idx_orders_created_at ON app.orders(created_at);

-- order_items
CREATE INDEX idx_order_items_order_id ON app.order_items(order_id);
CREATE INDEX idx_order_items_product_id ON app.order_items(product_id);

-- audit_logs
CREATE INDEX idx_audit_logs_table_record ON app.audit_logs(table_name, record_id);
CREATE INDEX idx_audit_logs_changed_at ON app.audit_logs(changed_at);

-- =============================================================================
-- TRIGGER FUNCTIONS
-- =============================================================================

-- Auto-update updated_at timestamp
CREATE OR REPLACE FUNCTION app.update_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Audit log trigger: captures all changes with user context
CREATE OR REPLACE FUNCTION app.audit_log_trigger()
RETURNS TRIGGER AS $$
DECLARE
    v_old_data JSONB;
    v_new_data JSONB;
    v_record_id UUID;
    v_changed_by UUID;
BEGIN
    -- Get current user from session variable (set by application middleware)
    BEGIN
        v_changed_by := current_setting('app.current_user_id', true)::UUID;
    EXCEPTION WHEN OTHERS THEN
        v_changed_by := NULL;
    END;

    IF TG_OP = 'DELETE' THEN
        v_old_data := to_jsonb(OLD);
        v_record_id := OLD.id;
        v_new_data := NULL;
    ELSIF TG_OP = 'UPDATE' THEN
        v_old_data := to_jsonb(OLD);
        v_new_data := to_jsonb(NEW);
        v_record_id := NEW.id;
    ELSIF TG_OP = 'INSERT' THEN
        v_old_data := NULL;
        v_new_data := to_jsonb(NEW);
        v_record_id := NEW.id;
    END IF;

    INSERT INTO app.audit_logs (table_name, record_id, action, old_data, new_data, changed_by)
    VALUES (TG_TABLE_NAME, v_record_id, TG_OP, v_old_data, v_new_data, v_changed_by);

    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Prevent modification of stock_movements (append-only enforcement)
CREATE OR REPLACE FUNCTION app.prevent_stock_movement_modification()
RETURNS TRIGGER AS $$
BEGIN
    RAISE EXCEPTION 'stock_movements table is append-only. % operations are not allowed.', TG_OP;
END;
$$ LANGUAGE plpgsql;

-- =============================================================================
-- TRIGGERS
-- =============================================================================

-- updated_at triggers
CREATE TRIGGER trg_categories_updated_at
    BEFORE UPDATE ON app.categories
    FOR EACH ROW EXECUTE FUNCTION app.update_updated_at();

CREATE TRIGGER trg_products_updated_at
    BEFORE UPDATE ON app.products
    FOR EACH ROW EXECUTE FUNCTION app.update_updated_at();

CREATE TRIGGER trg_inventory_updated_at
    BEFORE UPDATE ON app.inventory
    FOR EACH ROW EXECUTE FUNCTION app.update_updated_at();

CREATE TRIGGER trg_orders_updated_at
    BEFORE UPDATE ON app.orders
    FOR EACH ROW EXECUTE FUNCTION app.update_updated_at();

-- Audit log triggers
CREATE TRIGGER trg_categories_audit
    AFTER INSERT OR UPDATE OR DELETE ON app.categories
    FOR EACH ROW EXECUTE FUNCTION app.audit_log_trigger();

CREATE TRIGGER trg_products_audit
    AFTER INSERT OR UPDATE OR DELETE ON app.products
    FOR EACH ROW EXECUTE FUNCTION app.audit_log_trigger();

CREATE TRIGGER trg_inventory_audit
    AFTER INSERT OR UPDATE OR DELETE ON app.inventory
    FOR EACH ROW EXECUTE FUNCTION app.audit_log_trigger();

CREATE TRIGGER trg_orders_audit
    AFTER INSERT OR UPDATE OR DELETE ON app.orders
    FOR EACH ROW EXECUTE FUNCTION app.audit_log_trigger();

-- Append-only enforcement for stock_movements
CREATE TRIGGER trg_stock_movements_no_modify
    BEFORE UPDATE OR DELETE ON app.stock_movements
    FOR EACH ROW EXECUTE FUNCTION app.prevent_stock_movement_modification();

-- =============================================================================
-- PL/pgSQL PROCEDURES
-- =============================================================================

-- Place Order: idempotent, with inventory locking and reservation
CREATE OR REPLACE FUNCTION app.place_order(
    p_user_id           UUID,
    p_idempotency_key   UUID,
    p_items             JSONB,       -- [{"product_id": "...", "quantity": N}, ...]
    p_shipping_address  JSONB DEFAULT NULL,
    p_notes             TEXT DEFAULT NULL
) RETURNS UUID AS $$
DECLARE
    v_order_id      UUID;
    v_order_number  VARCHAR(20);
    v_total_amount  NUMERIC(12,2) := 0;
    v_item          JSONB;
    v_product_id    UUID;
    v_quantity      INTEGER;
    v_price         NUMERIC(12,2);
    v_available     INTEGER;
    v_item_total    NUMERIC(12,2);
BEGIN
    -- Idempotency check: return existing order if already created
    SELECT id INTO v_order_id
    FROM app.orders
    WHERE idempotency_key = p_idempotency_key;

    IF v_order_id IS NOT NULL THEN
        RETURN v_order_id;
    END IF;

    -- Validate items array
    IF p_items IS NULL OR jsonb_array_length(p_items) = 0 THEN
        RAISE EXCEPTION 'Order must contain at least one item';
    END IF;

    -- Generate order number
    v_order_number := 'ORD-' || to_char(now(), 'YYYYMMDD') || '-' ||
                      lpad(nextval('app.order_number_seq')::TEXT, 6, '0');

    -- Generate order ID
    v_order_id := gen_random_uuid();

    -- Lock inventory rows in product_id order to prevent deadlocks
    -- First pass: validate and lock
    FOR v_item IN SELECT * FROM jsonb_array_elements(p_items) ORDER BY (value->>'product_id')
    LOOP
        v_product_id := (v_item->>'product_id')::UUID;
        v_quantity := (v_item->>'quantity')::INTEGER;

        IF v_quantity <= 0 THEN
            RAISE EXCEPTION 'Quantity must be positive for product %', v_product_id;
        END IF;

        -- Lock inventory row and check availability
        SELECT i.quantity - i.reserved, p.price
        INTO v_available, v_price
        FROM app.inventory i
        JOIN app.products p ON p.id = i.product_id
        WHERE i.product_id = v_product_id
        FOR UPDATE OF i;

        IF NOT FOUND THEN
            RAISE EXCEPTION 'Product % not found or has no inventory record', v_product_id;
        END IF;

        -- Check product is active
        IF NOT EXISTS (SELECT 1 FROM app.products WHERE id = v_product_id AND is_active = TRUE) THEN
            RAISE EXCEPTION 'Product % is not available', v_product_id;
        END IF;

        IF v_available < v_quantity THEN
            RAISE EXCEPTION 'Insufficient stock for product %. Available: %, requested: %',
                v_product_id, v_available, v_quantity;
        END IF;

        v_item_total := v_price * v_quantity;
        v_total_amount := v_total_amount + v_item_total;

        -- Reserve stock
        UPDATE app.inventory
        SET reserved = reserved + v_quantity
        WHERE product_id = v_product_id;

        -- Record stock movement
        INSERT INTO app.stock_movements (product_id, quantity_change, movement_type, reference_id, notes)
        VALUES (v_product_id, -v_quantity, 'reservation', v_order_id,
                'Reserved for order ' || v_order_number);

        -- Create order item
        INSERT INTO app.order_items (order_id, product_id, quantity, unit_price, total_price)
        VALUES (v_order_id, v_product_id, v_quantity, v_price, v_item_total);
    END LOOP;

    -- Create order
    INSERT INTO app.orders (id, user_id, idempotency_key, order_number, status, total_amount, shipping_address, notes)
    VALUES (v_order_id, p_user_id, p_idempotency_key, v_order_number, 'pending', v_total_amount, p_shipping_address, p_notes);

    RETURN v_order_id;
END;
$$ LANGUAGE plpgsql;

-- Confirm Order: deduct reserved stock, mark as confirmed
CREATE OR REPLACE FUNCTION app.confirm_order(p_order_id UUID)
RETURNS VOID AS $$
DECLARE
    v_status        VARCHAR(20);
    v_order_number  VARCHAR(20);
    v_item          RECORD;
BEGIN
    -- Lock and validate order
    SELECT status, order_number INTO v_status, v_order_number
    FROM app.orders
    WHERE id = p_order_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Order % not found', p_order_id;
    END IF;

    IF v_status != 'pending' THEN
        RAISE EXCEPTION 'Order % cannot be confirmed. Current status: %', p_order_id, v_status;
    END IF;

    -- Process each item: lock inventory in product_id order, deduct stock
    FOR v_item IN
        SELECT oi.product_id, oi.quantity
        FROM app.order_items oi
        WHERE oi.order_id = p_order_id
        ORDER BY oi.product_id
    LOOP
        -- Lock inventory row
        PERFORM 1 FROM app.inventory
        WHERE product_id = v_item.product_id
        FOR UPDATE;

        -- Deduct from quantity and reserved
        UPDATE app.inventory
        SET quantity = quantity - v_item.quantity,
            reserved = reserved - v_item.quantity
        WHERE product_id = v_item.product_id;

        -- Record stock movement
        INSERT INTO app.stock_movements (product_id, quantity_change, movement_type, reference_id, notes)
        VALUES (v_item.product_id, -v_item.quantity, 'sale', p_order_id,
                'Confirmed sale for order ' || v_order_number);
    END LOOP;

    -- Update order status
    UPDATE app.orders
    SET status = 'confirmed'
    WHERE id = p_order_id;
END;
$$ LANGUAGE plpgsql;

-- Cancel Order: release reservations or return stock, mark as cancelled
CREATE OR REPLACE FUNCTION app.cancel_order(
    p_order_id  UUID,
    p_reason    TEXT DEFAULT NULL
) RETURNS VOID AS $$
DECLARE
    v_status        VARCHAR(20);
    v_order_number  VARCHAR(20);
    v_item          RECORD;
    v_movement_type VARCHAR(30);
    v_qty_change    INTEGER;
BEGIN
    -- Lock and validate order
    SELECT status, order_number INTO v_status, v_order_number
    FROM app.orders
    WHERE id = p_order_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Order % not found', p_order_id;
    END IF;

    IF v_status NOT IN ('pending', 'confirmed') THEN
        RAISE EXCEPTION 'Order % cannot be cancelled. Current status: %', p_order_id, v_status;
    END IF;

    -- Process each item: restore stock based on previous status
    FOR v_item IN
        SELECT oi.product_id, oi.quantity
        FROM app.order_items oi
        WHERE oi.order_id = p_order_id
        ORDER BY oi.product_id
    LOOP
        -- Lock inventory row
        PERFORM 1 FROM app.inventory
        WHERE product_id = v_item.product_id
        FOR UPDATE;

        IF v_status = 'pending' THEN
            -- Release reservation only
            UPDATE app.inventory
            SET reserved = reserved - v_item.quantity
            WHERE product_id = v_item.product_id;

            v_movement_type := 'reservation_release';
            v_qty_change := v_item.quantity;
        ELSIF v_status = 'confirmed' THEN
            -- Return stock (was already deducted from quantity)
            UPDATE app.inventory
            SET quantity = quantity + v_item.quantity
            WHERE product_id = v_item.product_id;

            v_movement_type := 'return';
            v_qty_change := v_item.quantity;
        END IF;

        -- Record stock movement
        INSERT INTO app.stock_movements (product_id, quantity_change, movement_type, reference_id, notes)
        VALUES (v_item.product_id, v_qty_change, v_movement_type, p_order_id,
                'Cancelled order ' || v_order_number || COALESCE(': ' || p_reason, ''));
    END LOOP;

    -- Update order status
    UPDATE app.orders
    SET status = 'cancelled',
        cancelled_at = now(),
        cancellation_reason = p_reason
    WHERE id = p_order_id;
END;
$$ LANGUAGE plpgsql;
