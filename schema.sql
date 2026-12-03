-- Employee Management System canonical schema
-- Run with a MySQL account authorized to create this database and tables.

CREATE DATABASE IF NOT EXISTS employee_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE employee_db;

CREATE TABLE IF NOT EXISTS Employee (
  Id INT NOT NULL,
  Name VARCHAR(100) NOT NULL,
  Salary DECIMAL(10, 2) NOT NULL,
  Version INT NOT NULL DEFAULT 1,
  CreatedAt TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UpdatedAt TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  DeletedAt TIMESTAMP NULL DEFAULT NULL,
  PRIMARY KEY (Id),
  INDEX idx_employee_deleted_at (DeletedAt),
  CONSTRAINT chk_employee_id_positive CHECK (Id > 0),
  CONSTRAINT chk_employee_name_not_blank CHECK (CHAR_LENGTH(TRIM(Name)) > 0),
  CONSTRAINT chk_employee_salary_nonnegative CHECK (Salary >= 0),
  CONSTRAINT chk_employee_version_positive CHECK (Version > 0)
) ENGINE = InnoDB;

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
  Action ENUM('INSERT', 'UPDATE', 'DELETE', 'RESTORE') NOT NULL,
  ActorUsername VARCHAR(50) NOT NULL,
  OldName VARCHAR(100) NULL,
  OldSalary DECIMAL(10, 2) NULL,
  NewName VARCHAR(100) NULL,
  NewSalary DECIMAL(10, 2) NULL,
  ChangedAt TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (AuditId),
  INDEX idx_employee_audit_emp_time (EmployeeId, ChangedAt)
) ENGINE = InnoDB;

CREATE TABLE IF NOT EXISTS SchemaMigrations (
  Version VARCHAR(50) NOT NULL,
  AppliedAt TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (Version)
) ENGINE = InnoDB;

-- Least-privilege account template. Replace the placeholder password
-- outside source control and restrict the host to the actual application host.
-- CREATE USER 'employee_app'@'localhost' IDENTIFIED BY '<strong-secret>';
-- GRANT SELECT, INSERT, UPDATE, DELETE ON employee_db.Employee TO 'employee_app'@'localhost';
-- GRANT SELECT, INSERT, UPDATE ON employee_db.AppUser TO 'employee_app'@'localhost';
-- GRANT SELECT, INSERT ON employee_db.EmployeeAudit TO 'employee_app'@'localhost';
-- GRANT SELECT, INSERT ON employee_db.SchemaMigrations TO 'employee_app'@'localhost';
