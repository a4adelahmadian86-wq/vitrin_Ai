ALTER TABLE approval_requests ADD COLUMN message_text TEXT NOT NULL DEFAULT '';
ALTER TABLE approval_requests ADD COLUMN attachments_json TEXT NOT NULL DEFAULT '[]';
ALTER TABLE approval_requests ADD COLUMN payload_json TEXT NOT NULL DEFAULT '{}';
ALTER TABLE approval_requests ADD COLUMN approved_hash TEXT;
