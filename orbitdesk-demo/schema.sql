-- Postgres-ready equivalent of the SQLite schema in app.py
CREATE TABLE leads(
 id BIGSERIAL PRIMARY KEY, name TEXT NOT NULL, business_name TEXT NOT NULL,
 email TEXT NOT NULL, phone_e164 TEXT NOT NULL, consent BOOLEAN NOT NULL DEFAULT FALSE,
 source TEXT NOT NULL, demo_number TEXT NOT NULL,
 created_at TIMESTAMPTZ NOT NULL DEFAULT now(), updated_at TIMESTAMPTZ NOT NULL DEFAULT now());
CREATE INDEX idx_leads_phone ON leads(phone_e164, id DESC);
CREATE TABLE bookings(
 id BIGSERIAL PRIMARY KEY, lead_id BIGINT REFERENCES leads(id), caller_phone TEXT,
 service TEXT, starts_at TIMESTAMPTZ NOT NULL, timezone TEXT NOT NULL DEFAULT 'America/Toronto',
 status TEXT NOT NULL DEFAULT 'demo_booked', created_at TIMESTAMPTZ NOT NULL DEFAULT now());
CREATE TABLE calls(
 id BIGSERIAL PRIMARY KEY, lead_id BIGINT REFERENCES leads(id), caller_phone TEXT,
 demo_number TEXT, source TEXT, summary TEXT, transcript TEXT,
 booking_json JSONB, raw_json JSONB, created_at TIMESTAMPTZ NOT NULL DEFAULT now());
