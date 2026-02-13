import json
import pandas as pd
import sqlite3
import io
import re
from typing import Dict, Any, List
from .sql_security import (
    execute_query_safely,
    validate_identifier,
    SQLSecurityError
)
from .constants import NESTED_FIELD_DELIMITER, ARRAY_INDEX_DELIMITER

def sanitize_table_name(table_name: str) -> str:
    """
    Sanitize table name for SQLite by removing/replacing bad characters
    and validating against SQL injection
    """
    # Remove file extension if present
    if '.' in table_name:
        table_name = table_name.rsplit('.', 1)[0]
    
    # Replace bad characters with underscores
    sanitized = re.sub(r'[^a-zA-Z0-9_]', '_', table_name)
    
    # Ensure it starts with a letter or underscore
    if sanitized and not sanitized[0].isalpha() and sanitized[0] != '_':
        sanitized = '_' + sanitized
    
    # Ensure it's not empty
    if not sanitized:
        sanitized = 'table'
    
    # Validate the sanitized name
    try:
        validate_identifier(sanitized, "table")
    except SQLSecurityError:
        # If validation fails, use a safe default
        sanitized = f"table_{hash(table_name) % 100000}"
    
    return sanitized

def convert_csv_to_sqlite(csv_content: bytes, table_name: str) -> Dict[str, Any]:
    """
    Convert CSV file content to SQLite table
    """
    try:
        # Sanitize table name
        table_name = sanitize_table_name(table_name)
        
        # Read CSV into pandas DataFrame
        df = pd.read_csv(io.BytesIO(csv_content))
        
        # Clean column names
        df.columns = [col.lower().replace(' ', '_').replace('-', '_') for col in df.columns]
        
        # Connect to SQLite database
        conn = sqlite3.connect("db/database.db")
        
        # Write DataFrame to SQLite
        df.to_sql(table_name, conn, if_exists='replace', index=False)
        
        # Get schema information using safe query execution
        cursor_info = execute_query_safely(
            conn,
            "PRAGMA table_info({table})",
            identifier_params={'table': table_name}
        )
        columns_info = cursor_info.fetchall()
        
        schema = {}
        for col in columns_info:
            schema[col[1]] = col[2]  # column_name: data_type
        
        # Get sample data using safe query execution
        cursor_sample = execute_query_safely(
            conn,
            "SELECT * FROM {table} LIMIT 5",
            identifier_params={'table': table_name}
        )
        sample_rows = cursor_sample.fetchall()
        column_names = [col[1] for col in columns_info]
        sample_data = [dict(zip(column_names, row)) for row in sample_rows]
        
        # Get row count using safe query execution
        cursor_count = execute_query_safely(
            conn,
            "SELECT COUNT(*) FROM {table}",
            identifier_params={'table': table_name}
        )
        row_count = cursor_count.fetchone()[0]
        
        conn.close()
        
        return {
            'table_name': table_name,
            'schema': schema,
            'row_count': row_count,
            'sample_data': sample_data
        }
        
    except Exception as e:
        raise Exception(f"Error converting CSV to SQLite: {str(e)}")

def convert_json_to_sqlite(json_content: bytes, table_name: str) -> Dict[str, Any]:
    """
    Convert JSON file content to SQLite table
    """
    try:
        # Sanitize table name
        table_name = sanitize_table_name(table_name)
        
        # Parse JSON
        data = json.loads(json_content.decode('utf-8'))
        
        # Ensure it's a list of objects
        if not isinstance(data, list):
            raise ValueError("JSON must be an array of objects")
        
        if not data:
            raise ValueError("JSON array is empty")
        
        # Convert to pandas DataFrame
        df = pd.DataFrame(data)
        
        # Clean column names
        df.columns = [col.lower().replace(' ', '_').replace('-', '_') for col in df.columns]
        
        # Connect to SQLite database
        conn = sqlite3.connect("db/database.db")
        
        # Write DataFrame to SQLite
        df.to_sql(table_name, conn, if_exists='replace', index=False)
        
        # Get schema information using safe query execution
        cursor_info = execute_query_safely(
            conn,
            "PRAGMA table_info({table})",
            identifier_params={'table': table_name}
        )
        columns_info = cursor_info.fetchall()
        
        schema = {}
        for col in columns_info:
            schema[col[1]] = col[2]  # column_name: data_type
        
        # Get sample data using safe query execution
        cursor_sample = execute_query_safely(
            conn,
            "SELECT * FROM {table} LIMIT 5",
            identifier_params={'table': table_name}
        )
        sample_rows = cursor_sample.fetchall()
        column_names = [col[1] for col in columns_info]
        sample_data = [dict(zip(column_names, row)) for row in sample_rows]
        
        # Get row count using safe query execution
        cursor_count = execute_query_safely(
            conn,
            "SELECT COUNT(*) FROM {table}",
            identifier_params={'table': table_name}
        )
        row_count = cursor_count.fetchone()[0]
        
        conn.close()
        
        return {
            'table_name': table_name,
            'schema': schema,
            'row_count': row_count,
            'sample_data': sample_data
        }
        
    except Exception as e:
        raise Exception(f"Error converting JSON to SQLite: {str(e)}")

def flatten_json_object(obj: Dict[str, Any], parent_key: str = "") -> Dict[str, Any]:
    """
    Recursively flatten a nested JSON object into a flat dictionary.

    Nested objects are flattened using NESTED_FIELD_DELIMITER (e.g., user.name -> user__name).
    Arrays are flattened by creating separate columns with ARRAY_INDEX_DELIMITER + index
    (e.g., tags[0] -> tags_0, tags[1] -> tags_1).

    Args:
        obj: The JSON object to flatten
        parent_key: The parent key for nested fields (used in recursion)

    Returns:
        A flattened dictionary with all nested paths as top-level keys
    """
    flattened = {}

    for key, value in obj.items():
        # Build the new key name
        new_key = f"{parent_key}{NESTED_FIELD_DELIMITER}{key}" if parent_key else key

        if isinstance(value, dict):
            # Recursively flatten nested dictionaries
            flattened.update(flatten_json_object(value, new_key))
        elif isinstance(value, list):
            # Flatten arrays by creating indexed columns
            for i, item in enumerate(value):
                array_key = f"{new_key}{ARRAY_INDEX_DELIMITER}{i}"
                if isinstance(item, dict):
                    # Nested object in array
                    flattened.update(flatten_json_object(item, array_key))
                else:
                    # Primitive value in array
                    flattened[array_key] = item
        else:
            # Primitive value (string, number, boolean, None)
            flattened[new_key] = value

    return flattened

def convert_jsonl_to_sqlite(jsonl_content: bytes, table_name: str) -> Dict[str, Any]:
    """
    Convert JSONL (JSON Lines) file content to SQLite table.

    JSONL files contain one JSON object per line. This function:
    1. Parses each line as a separate JSON object
    2. Flattens nested objects and arrays
    3. Builds a union schema of all fields across all records
    4. Creates a SQLite table with all discovered columns

    Args:
        jsonl_content: Raw bytes of the JSONL file
        table_name: Name for the resulting SQLite table

    Returns:
        Dictionary containing table_name, schema, row_count, and sample_data

    Raises:
        ValueError: If the file is empty, contains invalid JSON, or non-object lines
        Exception: For other processing errors
    """
    try:
        # Sanitize table name
        table_name = sanitize_table_name(table_name)

        # Decode bytes to string
        content = jsonl_content.decode('utf-8')

        # Split into lines and parse JSON
        lines = content.strip().split('\n')
        records = []

        for line_num, line in enumerate(lines, start=1):
            # Skip empty lines
            line = line.strip()
            if not line:
                continue

            try:
                obj = json.loads(line)
            except json.JSONDecodeError as e:
                raise ValueError(f"Invalid JSON on line {line_num}: {str(e)}")

            # Ensure each line is a JSON object (not array or primitive)
            if not isinstance(obj, dict):
                raise ValueError(f"Line {line_num} must be a JSON object, not {type(obj).__name__}")

            records.append(obj)

        # Validate we have data
        if not records:
            raise ValueError("JSONL file is empty or contains no valid records")

        # Build schema union: collect all unique field names across all records
        all_fields = set()
        flattened_records = []

        for record in records:
            flattened = flatten_json_object(record)
            flattened_records.append(flattened)
            all_fields.update(flattened.keys())

        # Create data rows with all fields (fill missing fields with None)
        data_rows = []
        for flattened in flattened_records:
            row = {field: flattened.get(field) for field in all_fields}
            data_rows.append(row)

        # Convert to pandas DataFrame
        df = pd.DataFrame(data_rows)

        # Clean column names (lowercase, replace spaces/hyphens with underscores)
        df.columns = [col.lower().replace(' ', '_').replace('-', '_') for col in df.columns]

        # Connect to SQLite database
        conn = sqlite3.connect("db/database.db")

        # Write DataFrame to SQLite
        df.to_sql(table_name, conn, if_exists='replace', index=False)

        # Get schema information using safe query execution
        cursor_info = execute_query_safely(
            conn,
            "PRAGMA table_info({table})",
            identifier_params={'table': table_name}
        )
        columns_info = cursor_info.fetchall()

        schema = {}
        for col in columns_info:
            schema[col[1]] = col[2]  # column_name: data_type

        # Get sample data using safe query execution
        cursor_sample = execute_query_safely(
            conn,
            "SELECT * FROM {table} LIMIT 5",
            identifier_params={'table': table_name}
        )
        sample_rows = cursor_sample.fetchall()
        column_names = [col[1] for col in columns_info]
        sample_data = [dict(zip(column_names, row)) for row in sample_rows]

        # Get row count using safe query execution
        cursor_count = execute_query_safely(
            conn,
            "SELECT COUNT(*) FROM {table}",
            identifier_params={'table': table_name}
        )
        row_count = cursor_count.fetchone()[0]

        conn.close()

        return {
            'table_name': table_name,
            'schema': schema,
            'row_count': row_count,
            'sample_data': sample_data
        }

    except Exception as e:
        raise Exception(f"Error converting JSONL to SQLite: {str(e)}")