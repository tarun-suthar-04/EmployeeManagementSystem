-- Migration 002: Add optimistic locking columns, AppUser RBAC table, and EmployeeAudit table

ALTER TABLE Employee
  ADD COLUMN Version INT NOT NULL DEFAULT 1,
  ADD COLUMN CreatedAt TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  ADD COLUMN UpdatedAt TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  ADD CONSTRAINT chk_employee_version_positive CHECK (Version > 0);

CREATE TABLE IF NOT EXISTS AppUser (
  Id INT NOT NULL AUTO_INCREMENT,
  Username VARCHAR(50) NOT NULL,
  PasswordHash VARCHAR(255) NOT NULL,
  Role ENUM('admin', 'editor', 'viewer') NOT NULL DEFAULT 'viewer',
  IsActive BOOLEAN NOT NULL DEFAULT TRUE,
  CreatedAt TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (Id),
  UNIQUE KEY uq_appuser_username (Username),
  CONSTRAINT chk_appuser_username_not_blank CHECK (CHAR_LENGTH(TRIM(Username)) > 0)
) ENGINE = InnoDB;

CREATE TABLE IF NOT EXISTS EmployeeAudit (
  AuditId BIGINT NOT NULL AUTO_INCREMENT,
  EmployeeId INT NOT NULL,
  Action ENUM('INSERT', 'UPDATE', 'DELETE') NOT NULL,
  ActorUsername VARCHAR(50) NOT NULL,
  OldName VARCHAR(100) NULL,
  OldSalary DECIMAL(10, 2) NULL,
  NewName VARCHAR(100) NULL,
  NewSalary DECIMAL(10, 2) NULL,
  ChangedAt TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (AuditId),
  INDEX idx_employee_audit_emp_time (EmployeeId, ChangedAt)
) ENGINE = InnoDB;
