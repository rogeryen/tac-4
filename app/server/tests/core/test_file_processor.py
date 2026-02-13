import pytest
import json
import pandas as pd
import sqlite3
import os
import io
from pathlib import Path
from unittest.mock import patch
from core.file_processor import convert_csv_to_sqlite, convert_json_to_sqlite, convert_jsonl_to_sqlite


@pytest.fixture
def test_db():
    """Create an in-memory test database"""
    # Create in-memory database
    conn = sqlite3.connect(':memory:')
    
    # Patch the database connection to use our in-memory database
    with patch('core.file_processor.sqlite3.connect') as mock_connect:
        mock_connect.return_value = conn
        yield conn
    
    conn.close()


@pytest.fixture
def test_assets_dir():
    """Get the path to test assets directory"""
    return Path(__file__).parent.parent / "assets"


class TestFileProcessor:
    
    def test_convert_csv_to_sqlite_success(self, test_db, test_assets_dir):
        # Load real CSV file
        csv_file = test_assets_dir / "test_users.csv"
        with open(csv_file, 'rb') as f:
            csv_data = f.read()
        
        table_name = "users"
        result = convert_csv_to_sqlite(csv_data, table_name)
        
        # Verify return structure
        assert result['table_name'] == table_name
        assert 'schema' in result
        assert 'row_count' in result
        assert 'sample_data' in result
        
        # Test the returned data
        assert result['row_count'] == 4  # 4 users in test file
        assert len(result['sample_data']) <= 5  # Should return up to 5 samples
        
        # Verify schema has expected columns (cleaned names)
        assert 'name' in result['schema']
        assert 'age' in result['schema'] 
        assert 'city' in result['schema']
        assert 'email' in result['schema']
        
        # Verify sample data structure and content
        john_data = next((item for item in result['sample_data'] if item['name'] == 'John Doe'), None)
        assert john_data is not None
        assert john_data['age'] == 25
        assert john_data['city'] == 'New York'
        assert john_data['email'] == 'john@example.com'
    
    def test_convert_csv_to_sqlite_column_cleaning(self, test_db, test_assets_dir):
        # Test column name cleaning with real file
        csv_file = test_assets_dir / "column_names.csv"
        with open(csv_file, 'rb') as f:
            csv_data = f.read()
        
        table_name = "test_users"
        result = convert_csv_to_sqlite(csv_data, table_name)
        
        # Verify columns were cleaned in the schema
        assert 'full_name' in result['schema']
        assert 'birth_date' in result['schema']
        assert 'email_address' in result['schema']
        assert 'phone_number' in result['schema']
        
        # Verify sample data has cleaned column names and actual content
        sample = result['sample_data'][0]
        assert 'full_name' in sample
        assert 'birth_date' in sample
        assert 'email_address' in sample
        assert sample['full_name'] == 'John Doe'
        assert sample['birth_date'] == '1990-01-15'
    
    def test_convert_csv_to_sqlite_with_inconsistent_data(self, test_db, test_assets_dir):
        # Test with CSV that has inconsistent row lengths - should raise error
        csv_file = test_assets_dir / "invalid.csv"
        with open(csv_file, 'rb') as f:
            csv_data = f.read()
        
        table_name = "inconsistent_table"
        
        # Pandas will fail on inconsistent CSV data
        with pytest.raises(Exception) as exc_info:
            convert_csv_to_sqlite(csv_data, table_name)
        
        assert "Error converting CSV to SQLite" in str(exc_info.value)
    
    def test_convert_json_to_sqlite_success(self, test_db, test_assets_dir):
        # Load real JSON file
        json_file = test_assets_dir / "test_products.json"
        with open(json_file, 'rb') as f:
            json_data = f.read()
        
        table_name = "products"
        result = convert_json_to_sqlite(json_data, table_name)
        
        # Verify return structure
        assert result['table_name'] == table_name
        assert 'schema' in result
        assert 'row_count' in result
        assert 'sample_data' in result
        
        # Test the returned data
        assert result['row_count'] == 3  # 3 products in test file
        assert len(result['sample_data']) == 3
        
        # Verify schema has expected columns
        assert 'id' in result['schema']
        assert 'name' in result['schema']
        assert 'price' in result['schema']
        assert 'category' in result['schema']
        assert 'in_stock' in result['schema']
        
        # Verify sample data structure and content
        laptop_data = next((item for item in result['sample_data'] if item['name'] == 'Laptop'), None)
        assert laptop_data is not None
        assert laptop_data['price'] == 999.99
        assert laptop_data['category'] == 'Electronics'
        assert laptop_data['in_stock'] == True
    
    def test_convert_json_to_sqlite_invalid_json(self):
        # Test with invalid JSON
        json_data = b'invalid json'
        table_name = "test_table"
        
        with pytest.raises(Exception) as exc_info:
            convert_json_to_sqlite(json_data, table_name)
        
        assert "Error converting JSON to SQLite" in str(exc_info.value)
    
    def test_convert_json_to_sqlite_not_array(self):
        # Test with JSON that's not an array
        json_data = b'{"name": "John", "age": 25}'
        table_name = "test_table"
        
        with pytest.raises(Exception) as exc_info:
            convert_json_to_sqlite(json_data, table_name)
        
        assert "JSON must be an array of objects" in str(exc_info.value)
    
    def test_convert_json_to_sqlite_empty_array(self):
        # Test with empty JSON array
        json_data = b'[]'
        table_name = "test_table"

        with pytest.raises(Exception) as exc_info:
            convert_json_to_sqlite(json_data, table_name)

        assert "JSON array is empty" in str(exc_info.value)

    def test_convert_jsonl_to_sqlite_success(self, test_db, test_assets_dir):
        # Load real JSONL file
        jsonl_file = test_assets_dir / "test_events.jsonl"
        with open(jsonl_file, 'rb') as f:
            jsonl_data = f.read()

        table_name = "events"
        result = convert_jsonl_to_sqlite(jsonl_data, table_name)

        # Verify return structure
        assert result['table_name'] == table_name
        assert 'schema' in result
        assert 'row_count' in result
        assert 'sample_data' in result

        # Test the returned data
        assert result['row_count'] == 5  # 5 events in test file
        assert len(result['sample_data']) <= 5

        # Verify schema has expected columns (cleaned names)
        assert 'id' in result['schema']
        assert 'timestamp' in result['schema']
        assert 'event_type' in result['schema']
        assert 'user_id' in result['schema']
        assert 'message' in result['schema']

        # Verify sample data structure and content
        login_data = next((item for item in result['sample_data'] if item['id'] == 1), None)
        assert login_data is not None
        assert login_data['event_type'] == 'login'
        assert login_data['user_id'] == 101
        assert login_data['message'] == 'User logged in'

    def test_convert_jsonl_to_sqlite_nested_flattening(self, test_db, test_assets_dir):
        # Load JSONL file with nested structures
        jsonl_file = test_assets_dir / "test_nested.jsonl"
        with open(jsonl_file, 'rb') as f:
            jsonl_data = f.read()

        table_name = "nested"
        result = convert_jsonl_to_sqlite(jsonl_data, table_name)

        # Verify return structure
        assert result['table_name'] == table_name
        assert 'schema' in result

        # Verify nested objects are flattened with __ delimiter
        assert 'user__name' in result['schema']
        assert 'user__email' in result['schema']

        # Verify arrays are flattened with _N indices
        assert 'tags_0' in result['schema']
        assert 'tags_1' in result['schema']
        assert 'tags_2' in result['schema']

        # Verify sample data has flattened fields
        alice_data = next((item for item in result['sample_data'] if item['id'] == 1), None)
        assert alice_data is not None
        assert alice_data['user__name'] == 'Alice'
        assert alice_data['user__email'] == 'alice@example.com'
        assert alice_data['tags_0'] == 'admin'
        assert alice_data['tags_1'] == 'active'
        assert alice_data['score'] == 95

    def test_convert_jsonl_to_sqlite_schema_union(self, test_db, test_assets_dir):
        # Load JSONL file with varying schemas
        jsonl_file = test_assets_dir / "test_nested.jsonl"
        with open(jsonl_file, 'rb') as f:
            jsonl_data = f.read()

        table_name = "union"
        result = convert_jsonl_to_sqlite(jsonl_data, table_name)

        # Verify that fields appearing in only some records are included in schema
        assert 'user__age' in result['schema']  # Only in record 3
        assert 'premium' in result['schema']  # Only in records 2 and 5
        assert 'score' in result['schema']  # Only in records 1 and 5

        # Verify records with missing fields have None/NULL values
        alice_data = next((item for item in result['sample_data'] if item['id'] == 1), None)
        assert alice_data is not None
        assert alice_data.get('premium') is None  # Alice doesn't have premium field
        assert alice_data.get('user__age') is None  # Alice doesn't have age

        bob_data = next((item for item in result['sample_data'] if item['id'] == 2), None)
        assert bob_data is not None
        assert bob_data['premium'] == True
        assert bob_data.get('user__email') is None  # Bob doesn't have email
        assert bob_data.get('score') is None  # Bob doesn't have score

    def test_convert_jsonl_to_sqlite_invalid_json(self):
        # Test with invalid JSON on one line
        jsonl_data = b'{"id": 1, "name": "John"}\ninvalid json\n{"id": 2, "name": "Jane"}'
        table_name = "test_table"

        with pytest.raises(Exception) as exc_info:
            convert_jsonl_to_sqlite(jsonl_data, table_name)

        error_msg = str(exc_info.value)
        assert "Error converting JSONL to SQLite" in error_msg
        assert "Invalid JSON on line 2" in error_msg

    def test_convert_jsonl_to_sqlite_empty_file(self):
        # Test with empty file
        jsonl_data = b''
        table_name = "test_table"

        with pytest.raises(Exception) as exc_info:
            convert_jsonl_to_sqlite(jsonl_data, table_name)

        error_msg = str(exc_info.value)
        assert "Error converting JSONL to SQLite" in error_msg
        assert "empty" in error_msg.lower()

    def test_convert_jsonl_to_sqlite_whitespace_only(self):
        # Test with whitespace-only file
        jsonl_data = b'   \n\n   \n'
        table_name = "test_table"

        with pytest.raises(Exception) as exc_info:
            convert_jsonl_to_sqlite(jsonl_data, table_name)

        error_msg = str(exc_info.value)
        assert "Error converting JSONL to SQLite" in error_msg
        assert "empty" in error_msg.lower()

    def test_convert_jsonl_to_sqlite_non_object_lines(self):
        # Test with non-object JSON (array on a line)
        jsonl_data = b'{"id": 1, "name": "John"}\n["not", "an", "object"]\n{"id": 2, "name": "Jane"}'
        table_name = "test_table"

        with pytest.raises(Exception) as exc_info:
            convert_jsonl_to_sqlite(jsonl_data, table_name)

        error_msg = str(exc_info.value)
        assert "Error converting JSONL to SQLite" in error_msg
        assert "must be a JSON object" in error_msg
        assert "Line 2" in error_msg