-- ============================================================
-- init_db.sql —— MySQL 数据库初始化脚本
-- 用途：创建表结构 + 插入测试数据
-- 执行方式：Docker 启动时自动执行（挂载到 /docker-entrypoint-initdb.d/）
-- ============================================================

-- 设置字符集
SET NAMES utf8mb4;

-- 使用指定数据库
USE device_after_sale_db;

-- ==================== 1. 客户表 ====================
CREATE TABLE IF NOT EXISTS `customer` (
  `id` INT PRIMARY KEY AUTO_INCREMENT COMMENT '自增ID',
  `customer_name` VARCHAR(50) NOT NULL COMMENT '客户姓名',
  `customer_code` VARCHAR(20) UNIQUE NOT NULL COMMENT '客户编号',
  `contact_phone` VARCHAR(20) COMMENT '联系电话',
  `register_time` DATE COMMENT '注册日期'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='客户信息表';

-- ==================== 2. 产品订单表 ====================
CREATE TABLE IF NOT EXISTS `product_order` (
  `id` INT PRIMARY KEY AUTO_INCREMENT COMMENT '自增ID',
  `order_no` VARCHAR(30) UNIQUE NOT NULL COMMENT '订单编号',
  `customer_code` VARCHAR(20) NOT NULL COMMENT '客户编号',
  `product_model` VARCHAR(50) NOT NULL COMMENT '设备型号',
  `buy_num` INT NOT NULL DEFAULT 1 COMMENT '购买数量',
  `order_date` DATE NOT NULL COMMENT '下单日期',
  `region` VARCHAR(30) COMMENT '所属地区'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='产品订单表';

-- ==================== 3. 售后工单表 ====================
CREATE TABLE IF NOT EXISTS `service_workorder` (
  `id` INT PRIMARY KEY AUTO_INCREMENT COMMENT '自增ID',
  `workorder_no` VARCHAR(30) UNIQUE NOT NULL COMMENT '工单编号',
  `customer_code` VARCHAR(20) NOT NULL COMMENT '客户编号',
  `product_model` VARCHAR(50) NOT NULL COMMENT '设备型号',
  `fault_code` VARCHAR(20) COMMENT '故障代码',
  `fault_desc` TEXT COMMENT '故障简单描述',
  `create_time` DATETIME NOT NULL COMMENT '报修时间',
  `status` VARCHAR(20) DEFAULT '待处理' COMMENT '工单状态'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='售后工单表';

-- ==================== 4. 备件库存表 ====================
CREATE TABLE IF NOT EXISTS `spare_parts` (
  `id` INT PRIMARY KEY AUTO_INCREMENT COMMENT '自增ID',
  `part_code` VARCHAR(30) UNIQUE NOT NULL COMMENT '备件编码',
  `part_name` VARCHAR(50) NOT NULL COMMENT '备件名称',
  `product_model` VARCHAR(50) NOT NULL COMMENT '适配设备型号',
  `stock_num` INT NOT NULL DEFAULT 0 COMMENT '库存数量',
  `supplier` VARCHAR(50) COMMENT '供应商'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='备件库存表';

-- ==================== 插入测试数据 ====================

-- 客户数据
INSERT INTO customer (customer_name, customer_code, contact_phone, register_time)
VALUES
('李四', 'C1008', '13800138000', '2024-01-10'),
('张三', 'C1009', '13900139000', '2024-02-15'),
('王五', 'C1010', '13700137000', '2024-03-20');

-- 产品订单数据
INSERT INTO product_order (order_no, customer_code, product_model, buy_num, order_date, region)
VALUES
('ORD20260101', 'C1008', 'B-200工业水泵', 2, '2026-01-05', '华东'),
('ORD20260102', 'C1009', 'A-100空压机', 1, '2026-01-12', '华北'),
('ORD20260201', 'C1010', 'B-200工业水泵', 3, '2026-02-08', '华东');

-- 售后工单数据
INSERT INTO service_workorder (workorder_no, customer_code, product_model, fault_code, fault_desc, create_time, status)
VALUES
('WO20260301', 'C1008', 'B-200工业水泵', 'E01', '设备开机报错，无法启动', '2026-03-10 09:20:00', '已完成'),
('WO20260401', 'C1008', 'B-200工业水泵', 'E02', '运行噪音过大', '2026-04-15 14:30:00', '已完成'),
('WO20260501', 'C1009', 'A-100空压机', 'E03', '气压不足', '2026-05-02 10:10:00', '待处理');

-- 备件库存数据
INSERT INTO spare_parts (part_code, part_name, product_model, stock_num, supplier)
VALUES
('P001', '启动继电器', 'B-200工业水泵', 25, '晨光配件厂'),
('P002', '减震垫片', 'B-200工业水泵', 18, '晨光配件厂'),
('P003', '压力传感器', 'A-100空压机', 9, '恒通机械');
