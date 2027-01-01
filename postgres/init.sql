CREATE EXTENSION IF NOT EXISTS "pgcrypto";

CREATE TABLE IF NOT EXISTS credit_applications (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    channel VARCHAR(50) NOT NULL DEFAULT 'web_form',
    external_user_id VARCHAR(100),
    applicant_name VARCHAR(150),
    document_id VARCHAR(30) NOT NULL,
    declared_income NUMERIC(15, 2) NOT NULL,
    requested_amount NUMERIC(15, 2) NOT NULL,
    raw_input TEXT,
    extracted_json JSONB,
    bureau_reference_id VARCHAR(64),
    bureau_score INTEGER,
    bureau_has_mora BOOLEAN,
    bureau_max_capacity NUMERIC(15, 2),
    bureau_raw_response JSONB,
    status VARCHAR(30) NOT NULL DEFAULT 'PENDING',
    decision_reason TEXT,
    reviewer_name VARCHAR(100),
    reviewer_notes TEXT,
    reviewed_at TIMESTAMP WITH TIME ZONE,
    n8n_execution_id VARCHAR(100)
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id BIGSERIAL PRIMARY KEY,
    application_id UUID NOT NULL REFERENCES credit_applications(id) ON DELETE CASCADE,
    actor VARCHAR(50) NOT NULL,
    action VARCHAR(80) NOT NULL,
    details JSONB,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_credit_apps_status ON credit_applications(status);
CREATE INDEX IF NOT EXISTS idx_credit_apps_document_id ON credit_applications(document_id);
CREATE INDEX IF NOT EXISTS idx_audit_logs_app_id ON audit_logs(application_id);
