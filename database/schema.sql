-- Public schema extracted from the project database script.
-- Sample rows and device addresses were intentionally removed.

SET FOREIGN_KEY_CHECKS = 0;
SET NAMES utf8mb4;
-- sensor_data DDL
CREATE TABLE `sensor_data` (`id` INT NOT NULL AUTO_INCREMENT Comment "主键",
`sensor_id` VARCHAR(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL Comment "传感器名字",
`ts` DATETIME(3) NULL,
`value` DOUBLE NULL,
`quality` TINYINT UNSIGNED NULL DEFAULT 0,
`unit` VARCHAR(16) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL,
`extra` VARCHAR(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL,
`ingested_at` TIMESTAMP(3) NULL DEFAULT CURRENT_TIMESTAMP(3),
`machine` INT NULL Comment "机器码(1-5",
`ip_address` VARCHAR(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL Comment "ip地址(展板plc的地址",
INDEX `idx_ts`(`ts` ASC) USING BTREE,
PRIMARY KEY (`id`)) ENGINE = InnoDB CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci AUTO_INCREMENT = 64081 ROW_FORMAT = Dynamic;
-- sensor_data DML
SET FOREIGN_KEY_CHECKS = 1;
