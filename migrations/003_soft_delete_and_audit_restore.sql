-- Migration 003: Add soft delete support (DeletedAt) and RESTORE audit action

ALTER TABLE Employee
  ADD COLUMN DeletedAt TIMESTAMP NULL DEFAULT NULL,
  ADD INDEX idx_employee_deleted_at (DeletedAt);

ALTER TABLE EmployeeAudit
  MODIFY COLUMN Action ENUM('INSERT', 'UPDATE', 'DELETE', 'RESTORE') NOT NULL;
