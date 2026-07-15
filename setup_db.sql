-- Face Attendance System - Database Setup
-- Run: mysql -u root -p < setup_db.sql

CREATE DATABASE IF NOT EXISTS attendance
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE attendance;

-- ── Users (login accounts) ───────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS users (
    id       INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(255) NOT NULL UNIQUE,
    password VARCHAR(255) NOT NULL,
    role     ENUM('admin', 'user') NOT NULL DEFAULT 'user'
) ENGINE=InnoDB;

-- Default admin account (change password after first login!)
INSERT IGNORE INTO users (username, password, role)
VALUES ('admin', 'admin123', 'admin');

-- ── Student details ──────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS studentdetails (
    id      INT AUTO_INCREMENT PRIMARY KEY,
    name    VARCHAR(255) NOT NULL,
    roll_no VARCHAR(50)  NOT NULL UNIQUE,
    class   VARCHAR(50)  NOT NULL
) ENGINE=InnoDB;

-- ── Attendance records ───────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS attendance (
    id      INT AUTO_INCREMENT PRIMARY KEY,
    name    VARCHAR(255) NOT NULL,
    time    TIME         NOT NULL,
    date    DATE         NOT NULL,
    roll_no VARCHAR(50)  NOT NULL,
    CONSTRAINT unique_name_date UNIQUE (name, date)
) ENGINE=InnoDB;
