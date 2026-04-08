-- 标书分析系统 - 数据库 Schema（可选，用于持久化分析结果）
-- 数据库: MySQL 8.0
-- 编码: utf8mb4

CREATE DATABASE IF NOT EXISTS bid_analyzer DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE bid_analyzer;

-- 分析任务表
CREATE TABLE IF NOT EXISTS analysis_task (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    file_name VARCHAR(500) NOT NULL COMMENT '文件名',
    file_path VARCHAR(1000) NOT NULL COMMENT '文件路径',
    file_size_mb DECIMAL(10, 2) NOT NULL DEFAULT 0 COMMENT '文件大小(MB)',
    total_pages INT NOT NULL DEFAULT 0 COMMENT '总页数',
    ocr_pages INT NOT NULL DEFAULT 0 COMMENT 'OCR页数',
    status ENUM('pending', 'processing', 'completed', 'failed') NOT NULL DEFAULT 'pending' COMMENT '状态',
    error_message TEXT COMMENT '错误信息',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_status (status),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB COMMENT='分析任务';

-- 分析结果表
CREATE TABLE IF NOT EXISTS analysis_result (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    task_id BIGINT NOT NULL COMMENT '任务ID',
    chunk_index INT NOT NULL DEFAULT 0 COMMENT '文本块索引',
    analysis_type VARCHAR(50) NOT NULL COMMENT '分析类型: summary/requirements/criteria/section',
    result_json JSON COMMENT '分析结果(JSON)',
    raw_response TEXT COMMENT 'LLM原始响应',
    success TINYINT(1) NOT NULL DEFAULT 1 COMMENT '是否成功',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (task_id) REFERENCES analysis_task(id) ON DELETE CASCADE,
    INDEX idx_task_type (task_id, analysis_type)
) ENGINE=InnoDB COMMENT='分析结果';

-- 报告表
CREATE TABLE IF NOT EXISTS report (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    task_id BIGINT NOT NULL COMMENT '任务ID',
    report_type ENUM('json', 'markdown') NOT NULL COMMENT '报告类型',
    file_path VARCHAR(1000) NOT NULL COMMENT '报告文件路径',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (task_id) REFERENCES analysis_task(id) ON DELETE CASCADE,
    INDEX idx_task_id (task_id)
) ENGINE=InnoDB COMMENT='分析报告';
