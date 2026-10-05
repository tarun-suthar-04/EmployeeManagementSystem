-- Employee Management System schema
-- Run with a MySQL account authorized to create this database.

CREATE DATABASE IF NOT EXISTS employee_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE employee_db;

CREATE TABLE IF NOT EXISTS Employee (
  Id INT NOT NULL,
  Name VARCHAR(100) NOT NULL,
  Salary DECIMAL(10, 2) NOT NULL,
  PRIMARY KEY (Id),
  CONSTRAINT chk_employee_id_positive CHECK (Id > 0),
  CONSTRAINT chk_employee_name_not_blank CHECK (CHAR_LENGTH(TRIM(Name)) > 0),
  CONSTRAINT chk_employee_salary_nonnegative CHECK (Salary >= 0)
) ENGINE = InnoDB;

-- Optional least-privilege account template. Replace the placeholder password
-- outside source control and restrict the host to the actual application host.
-- CREATE USER 'employee_app'@'localhost' IDENTIFIED BY '<strong-secret>';
-- GRANT SELECT, INSERT, UPDATE, DELETE ON employee_db.Employee
--   TO 'employee_app'@'localhost';
