"""
data_loader 模块的单元测试
"""
import sys
import os
from pathlib import Path

# 确保项目根目录在Python路径中
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from datetime import datetime
import pytest
from src.core.data_loader import (
    parse_date,
    clean_string,
    parse_float,
    validate_order_columns,
    validate_charge_columns,
    normalize_headers,
    load_orders_from_csv,
    load_charges_from_csv,
    group_orders_by_patient,
    group_charges_by_patient,
    create_patient_data,
    load_all_patient_data,
)


class TestParseDate:
    """parse_date 函数测试"""

    def test_parse_standard_format(self):
        """测试标准日期格式"""
        result = parse_date("2024-01-15 10:30:00")
        assert result == datetime(2024, 1, 15, 10, 30, 0)

    def test_parse_date_only_format(self):
        """测试只有日期的格式"""
        result = parse_date("2024-01-15")
        assert result == datetime(2024, 1, 15)

    def test_parse_slash_format(self):
        """测试斜杠分隔的日期格式"""
        result = parse_date("2024/01/15 10:30:00")
        assert result == datetime(2024, 1, 15, 10, 30, 0)

    def test_parse_compact_format(self):
        """测试紧凑日期格式"""
        result = parse_date("20240115")
        assert result == datetime(2024, 1, 15)

    def test_parse_invalid_date(self):
        """测试无效日期"""
        result = parse_date("invalid-date")
        assert result is None

    def test_parse_empty_string(self):
        """测试空字符串"""
        result = parse_date("")
        assert result is None

    def test_parse_none(self):
        """测试None值"""
        result = parse_date(None)
        assert result is None

    def test_parse_whitespace(self):
        """测试空白字符串"""
        result = parse_date("   ")
        assert result is None


class TestCleanString:
    """clean_string 函数测试"""

    def test_clean_normal_string(self):
        """测试正常字符串"""
        result = clean_string("hello")
        assert result == "hello"

    def test_clean_string_with_whitespace(self):
        """测试带空白的字符串"""
        result = clean_string("  hello  ")
        assert result == "hello"

    def test_clean_none(self):
        """测试None值"""
        result = clean_string(None)
        assert result == ""

    def test_clean_number(self):
        """测试数字"""
        result = clean_string(123)
        assert result == "123"


class TestParseFloat:
    """parse_float 函数测试"""

    def test_parse_normal_float(self):
        """测试正常浮点数"""
        result = parse_float("123.45")
        assert result == 123.45

    def test_parse_integer_string(self):
        """测试整数字符串"""
        result = parse_float("123")
        assert result == 123.0

    def test_parse_empty_string(self):
        """测试空字符串"""
        result = parse_float("")
        assert result == 0.0

    def test_parse_none(self):
        """测试None值"""
        result = parse_float(None)
        assert result == 0.0

    def test_parse_invalid_string(self):
        """测试无效字符串"""
        result = parse_float("invalid")
        assert result == 0.0

    def test_parse_with_default(self):
        """测试自定义默认值"""
        result = parse_float(None, default=99.0)
        assert result == 99.0


class TestValidateColumns:
    """validate_order_columns 和 validate_charge_columns 测试"""

    def test_validate_order_columns_valid(self):
        """测试有效的医嘱列"""
        headers = ["order_id", "patient_id", "order_time", "dept", "order_type", "item_code", "item_name"]
        valid, missing = validate_order_columns(headers)
        assert valid is True
        assert missing == []

    def test_validate_order_columns_missing(self):
        """测试缺少列的医嘱"""
        headers = ["order_id", "patient_id", "order_time"]
        valid, missing = validate_order_columns(headers)
        assert valid is False
        assert "dept" in missing
        assert "order_type" in missing
        assert "item_code" in missing
        assert "item_name" in missing

    def test_validate_charge_columns_valid(self):
        """测试有效的计费列"""
        headers = ["item_id", "patient_id", "charge_time", "item_code", "item_name", "unit_price", "quantity", "total_cost"]
        valid, missing = validate_charge_columns(headers)
        assert valid is True
        assert missing == []

    def test_validate_charge_columns_missing(self):
        """测试缺少列的计费"""
        headers = ["item_id", "patient_id"]
        valid, missing = validate_charge_columns(headers)
        assert valid is False
        assert "charge_time" in missing
        assert "item_code" in missing


class TestNormalizeHeaders:
    """normalize_headers 函数测试"""

    def test_normalize_headers(self):
        """测试header标准化"""
        headers = ["Order_ID", "Patient_ID", "ORDER_TIME"]
        result = normalize_headers(headers)
        assert result == {"order_id": 0, "patient_id": 1, "order_time": 2}

    def test_normalize_headers_with_whitespace(self):
        """测试带空白的header"""
        headers = [" Order_ID ", " Patient_ID "]
        result = normalize_headers(headers)
        assert result == {"order_id": 0, "patient_id": 1}


class TestLoadOrdersFromCSV:
    """load_orders_from_csv 函数测试"""

    def test_load_orders_success(self, orders_csv_path):
        """测试成功加载医嘱数据"""
        orders = load_orders_from_csv(orders_csv_path)
        assert len(orders) == 3
        assert orders[0].order_id == "ORD001"
        assert orders[0].patient_id == "P001"
        assert orders[0].item_code == "CT001"

    def test_load_orders_file_not_found(self):
        """测试文件不存在"""
        with pytest.raises(FileNotFoundError):
            load_orders_from_csv("nonexistent.csv")

    def test_load_orders_missing_columns(self, tmp_path):
        """测试缺少必需列"""
        csv_content = "order_id,patient_id\nORD001,P001"
        csv_file = tmp_path / "invalid.csv"
        csv_file.write_text(csv_content, encoding="utf-8-sig")
        with pytest.raises(ValueError, match="缺少必需列"):
            load_orders_from_csv(str(csv_file))


class TestLoadChargesFromCSV:
    """load_charges_from_csv 函数测试"""

    def test_load_charges_success(self, charges_csv_path):
        """测试成功加载计费数据"""
        charges = load_charges_from_csv(charges_csv_path)
        assert len(charges) == 3
        assert charges[0].item_id == "CHG001"
        assert charges[0].patient_id == "P001"
        assert charges[0].item_code == "CT001"

    def test_load_charges_file_not_found(self):
        """测试文件不存在"""
        with pytest.raises(FileNotFoundError):
            load_charges_from_csv("nonexistent.csv")


class TestGroupByPatient:
    """group_orders_by_patient 和 group_charges_by_patient 测试"""

    def test_group_orders_by_patient(self, orders_csv_path):
        """测试按患者ID分组医嘱"""
        orders = load_orders_from_csv(orders_csv_path)
        grouped = group_orders_by_patient(orders)
        assert len(grouped) == 2  # P001 和 P002
        assert len(grouped["P001"]) == 2
        assert len(grouped["P002"]) == 1

    def test_group_charges_by_patient(self, charges_csv_path):
        """测试按患者ID分组计费"""
        charges = load_charges_from_csv(charges_csv_path)
        grouped = group_charges_by_patient(charges)
        assert len(grouped) == 2  # P001 和 P002
        assert len(grouped["P001"]) == 2
        assert len(grouped["P002"]) == 1


class TestCreatePatientData:
    """create_patient_data 函数测试"""

    def test_create_patient_data(self, orders_csv_path, charges_csv_path):
        """测试创建患者数据"""
        orders = load_orders_from_csv(orders_csv_path)
        charges = load_charges_from_csv(charges_csv_path)
        patient_data = create_patient_data("P001", orders[:2], charges[:2])

        assert patient_data.patient_id == "P001"
        assert len(patient_data.orders) == 2
        assert len(patient_data.charges) == 2
        assert patient_data.match_results == []
        assert patient_data.anomalies == []


class TestLoadAllPatientData:
    """load_all_patient_data 函数测试"""

    def test_load_all_patient_data(self, orders_csv_path, charges_csv_path):
        """测试加载所有患者数据"""
        patient_data = load_all_patient_data(orders_csv_path, charges_csv_path)
        assert len(patient_data) == 2
        assert "P001" in patient_data
        assert "P002" in patient_data
