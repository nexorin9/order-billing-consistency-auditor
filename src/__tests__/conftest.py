"""
pytest配置文件和共享fixtures
"""
import sys
import os
from datetime import datetime, timedelta
from pathlib import Path

# 确保项目根目录在Python路径中
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

import pytest
from src.core.models import OrderRecord, ChargeItem, PatientData, MatchResult, MatchType


@pytest.fixture
def sample_order():
    """创建示例医嘱记录"""
    return OrderRecord(
        order_id="ORD001",
        patient_id="P001",
        order_time=datetime(2024, 1, 15, 10, 30, 0),
        dept="内科",
        order_type="检查",
        item_code="CT001",
        item_name="CT扫描",
        dosage=1.0,
        dosage_unit="次",
        frequency="1次",
        unit="次",
        price=500.0,
        total_price=500.0
    )


@pytest.fixture
def sample_charge():
    """创建示例计费记录"""
    return ChargeItem(
        item_id="CHG001",
        patient_id="P001",
        charge_time=datetime(2024, 1, 15, 10, 35, 0),
        item_code="CT001",
        item_name="CT扫描",
        unit_price=500.0,
        quantity=1.0,
        total_cost=500.0,
        order_id="ORD001",
        dept="内科",
        operator="张三"
    )


@pytest.fixture
def sample_patient_data(sample_order, sample_charge):
    """创建示例患者数据"""
    return PatientData(
        patient_id="P001",
        orders=[sample_order],
        charges=[sample_charge],
        match_results=[],
        anomalies=[]
    )


@pytest.fixture
def orders_csv_path(tmp_path):
    """创建临时医嘱CSV文件"""
    csv_content = """order_id,patient_id,order_time,dept,order_type,item_code,item_name,dosage,dosage_unit,frequency,unit,price,total_price
ORD001,P001,2024-01-15 10:30:00,内科,检查,CT001,CT扫描,1.0,次,1次,次,500.0,500.0
ORD002,P001,2024-01-15 11:00:00,内科,检验,LAB001,血常规,1.0,次,1次,次,30.0,30.0
ORD003,P002,2024-01-16 09:00:00,外科,治疗,TRS001,输液,1.0,次,1次,次,50.0,50.0"""
    csv_file = tmp_path / "orders.csv"
    csv_file.write_text(csv_content, encoding="utf-8-sig")
    return str(csv_file)


@pytest.fixture
def charges_csv_path(tmp_path):
    """创建临时计费CSV文件"""
    csv_content = """item_id,patient_id,charge_time,item_code,item_name,unit_price,quantity,total_cost,order_id,dept,operator
CHG001,P001,2024-01-15 10:35:00,CT001,CT扫描,500.0,1.0,500.0,ORD001,内科,张三
CHG002,P001,2024-01-15 11:05:00,LAB001,血常规,30.0,1.0,30.0,ORD002,内科,张三
CHG003,P002,2024-01-16 09:15:00,TRS001,输液,50.0,1.0,50.0,ORD003,外科,李四"""
    csv_file = tmp_path / "charges.csv"
    csv_file.write_text(csv_content, encoding="utf-8-sig")
    return str(csv_file)
