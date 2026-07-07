CREATE TABLE IF NOT EXISTS biodocs (
    id SERIAL PRIMARY KEY,
    drug_name TEXT NOT NULL,
    trial_phase TEXT,
    company TEXT,
    indication TEXT,
    created_at TIMESTAMPTZ DEFAULT now()
);

INSERT INTO biodocs (drug_name, trial_phase, company, indication) VALUES
    ('Xelbicor', 'Phase 2', 'NovaTherapeutics', 'Non-small cell lung cancer'),
    ('Ravamet', 'Phase 3', 'Heliox Biosciences', 'Type 2 diabetes'),
    ('Cortiflex', 'Phase 1', 'Arbor Genomics', 'Rheumatoid arthritis'),
    ('Nexovir', 'Phase 3', 'Solenix Pharma', 'Hepatitis C'),
    ('Thalamex', 'Phase 2', 'Meridian Biotech', 'Alzheimer''s disease');
