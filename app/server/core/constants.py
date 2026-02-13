"""
Constants for file processing.

This module defines configuration values used across the file processing system,
particularly for flattening nested JSON structures into flat table schemas.
"""

# Delimiter for flattening nested objects
# Example: {"user": {"name": "John"}} becomes {"user__name": "John"}
NESTED_FIELD_DELIMITER = "__"

# Delimiter for flattening array items
# Example: {"tags": ["python", "sql"]} becomes {"tags_0": "python", "tags_1": "sql"}
ARRAY_INDEX_DELIMITER = "_"
