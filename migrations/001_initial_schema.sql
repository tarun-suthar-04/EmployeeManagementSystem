-- Migration 001: Baseline Employee table

CREATE TABLE IF NOT EXISTS Employee (
  Id INT NOT NULL,
  Name VARCHAR(100) NOT NULL,
  Salary DECIMAL(10, 2) NOT NULL,
  PRIMARY KEY (Id),
  CONSTRAINT chk_employee_id_positive CHECK (Id > 0),
  CONSTRAINT chk_employee_name_not_blank CHECK (CHAR_LENGTH(TRIM(Name)) > 0),
  CONSTRAINT chk_employee_salary_nonnegative CHECK (Salary >= 0)
) ENGINE = InnoDB;
