# Feature: JSONL File Upload Support

## Feature Description
Add support for uploading JSONL (JSON Lines) files to the application. JSONL files contain one JSON object per line, making them ideal for large datasets and streaming data. This feature will parse JSONL files, handle nested objects and arrays by flattening them with a delimiter-based naming convention, and create a single SQLite table just like CSV and JSON uploads. The system will scan the entire file to discover all possible fields across all records before creating the table schema.

## User Story
As a data analyst
I want to upload JSONL files to the natural language SQL interface
So that I can query line-delimited JSON datasets using natural language without manually converting them to CSV or JSON arrays

## Problem Statement
Currently, the application only supports CSV and JSON (array of objects) file formats. Many data systems export data in JSONL format (one JSON object per line), which is common in log files, data pipelines, and streaming applications. Users with JSONL files must manually convert them before uploading, creating an unnecessary barrier to using the tool. Additionally, JSONL files often contain nested objects and arrays that need to be flattened for SQL querying.

## Solution Statement
Extend the file upload functionality to accept .jsonl files alongside the existing .csv and .json formats. The solution will:
1. Parse JSONL files line by line to handle large files efficiently
2. Scan the entire file to discover all possible fields across all records (schema union)
3. Flatten nested objects using `__` as a delimiter (e.g., `user.name` becomes `user__name`)
4. Flatten arrays by appending `_0`, `_1`, `_2` indices (e.g., `tags[0]` becomes `tags_0`)
5. Create a single SQLite table with all discovered columns
6. Update the UI to inform users that JSONL files are supported
7. Use only Python standard library for parsing (no new dependencies)

## Relevant Files
Use these files to implement the feature:

- `app/server/core/file_processor.py` - Contains CSV and JSON processing logic; needs new `convert_jsonl_to_sqlite()` function
  - Has existing `convert_csv_to_sqlite()` and `convert_json_to_sqlite()` functions that can serve as templates
  - Uses pandas for data transformation and sqlite3 for database operations
  - Implements column name cleaning and sanitization
  - Returns schema, row count, and sample data

- `app/server/server.py` - Main FastAPI application with upload endpoint
  - Line 72-109: `/api/upload` endpoint that validates file types and routes to appropriate converter
  - Line 77: File validation logic that needs to accept `.jsonl` extension
  - Line 87-90: Routing logic that needs to handle JSONL files

- `app/client/src/main.ts` - Frontend TypeScript application
  - Line 92-106: `handleFileUpload()` function that sends files to the API
  - Line 54-90: File upload UI with drag-and-drop functionality
  - No changes needed here, but should work seamlessly with new backend support

- `app/client/index.html` - Main HTML file with UI text
  - Contains text that mentions supported file types; needs update to include ".jsonl"

- `README.md` - Project documentation
  - Line 8: Feature list mentions ".csv and .json" - needs update to include ".jsonl"
  - Line 86: Usage instructions mention file types - needs update

- `app/server/tests/core/test_file_processor.py` - Existing test suite for file processors
  - Contains test patterns for CSV and JSON processing
  - Needs new tests for JSONL processing

### New Files

- `app/server/tests/assets/test_events.jsonl` - Test file with simple JSONL data
  - Contains 5-10 simple event records (id, timestamp, event_type, user_id)
  - Tests basic JSONL parsing without nested structures

- `app/server/tests/assets/test_nested.jsonl` - Test file with nested objects and arrays
  - Contains 5-10 records with nested objects (user.name, user.email)
  - Contains records with arrays (tags[0], tags[1], tags[2])
  - Tests field flattening with `__` delimiter and `_N` array indices
  - Tests schema union (different records have different fields)

- `app/server/core/constants.py` - Constants file for shared configuration values
  - `NESTED_FIELD_DELIMITER = "__"` - Delimiter for flattening nested objects
  - `ARRAY_INDEX_DELIMITER = "_"` - Delimiter for flattening array items
  - Used across file_processor.py to ensure consistent naming

## Implementation Plan

### Phase 1: Foundation
Create the shared constants file and utility functions for field flattening. This establishes the naming conventions that will be used consistently across JSONL processing. The constants file centralizes configuration values that may need to be adjusted in the future.

### Phase 2: Core Implementation
Implement the JSONL parsing and conversion logic in `file_processor.py`. This includes:
- Reading JSONL line by line
- Flattening nested objects and arrays using the defined delimiters
- Scanning all records to build a union schema
- Converting to pandas DataFrame and loading into SQLite
- Following the same patterns as existing CSV/JSON converters

### Phase 3: Integration
Update the FastAPI server endpoint to accept and route JSONL files, update the UI to communicate JSONL support, create comprehensive test files, and update documentation.

## Step by Step Tasks

### 1. Create Constants File
- Create `app/server/core/constants.py` with configuration constants
- Define `NESTED_FIELD_DELIMITER = "__"` for flattening nested objects (e.g., user.name → user__name)
- Define `ARRAY_INDEX_DELIMITER = "_"` for flattening array items (e.g., tags[0] → tags_0)
- Add docstring explaining the purpose of these delimiters

### 2. Implement Field Flattening Utilities
- In `app/server/core/file_processor.py`, import constants from constants.py
- Create `flatten_json_object(obj: Dict[str, Any], parent_key: str = "") -> Dict[str, Any]` function
  - Recursively flatten nested dictionaries using `NESTED_FIELD_DELIMITER`
  - Handle arrays by creating separate columns with `ARRAY_INDEX_DELIMITER` + index (e.g., tags_0, tags_1)
  - Handle primitive values (strings, numbers, booleans, None) directly
  - Handle nested arrays by flattening each element with index
  - Return flattened dictionary with all nested paths as top-level keys

### 3. Implement JSONL Parser with Schema Union
- In `app/server/core/file_processor.py`, create `convert_jsonl_to_sqlite(jsonl_content: bytes, table_name: str) -> Dict[str, Any]` function
- Sanitize table name using existing `sanitize_table_name()` function
- Parse JSONL content:
  - Decode bytes to string
  - Split by newlines to get individual lines
  - Skip empty lines and whitespace-only lines
  - Parse each line as JSON
- Build schema union:
  - Iterate through all records first
  - Flatten each record using `flatten_json_object()`
  - Collect all unique field names across all records (union of all fields)
  - This ensures the final table has columns for every field that appears in any record
- Create data rows:
  - Iterate through records again
  - Flatten each record
  - Fill in missing fields with None (for records that don't have all fields)
- Convert to pandas DataFrame with all discovered columns
- Clean column names (lowercase, replace spaces/hyphens with underscores) to match existing behavior
- Connect to SQLite and create table using `df.to_sql()`
- Query schema information using `execute_query_safely()` with PRAGMA table_info
- Get sample data (first 5 rows) using `execute_query_safely()`
- Get row count using `execute_query_safely()`
- Return dictionary with table_name, schema, row_count, and sample_data (matching existing format)
- Wrap all logic in try-except to raise `Exception(f"Error converting JSONL to SQLite: {str(e)}")` on failure

### 4. Add Error Handling for Edge Cases
- Handle empty JSONL files (raise ValueError)
- Handle JSONL files with invalid JSON lines (raise ValueError with line number)
- Handle JSONL files with non-object lines (raise ValueError requiring objects)
- Handle files with inconsistent schemas gracefully (union approach handles this)
- Ensure error messages are descriptive and include context

### 5. Update Server Upload Endpoint
- In `app/server/server.py`, line 77, update file validation to accept `.jsonl` extension
  - Change: `if not file.filename.endswith(('.csv', '.json')):`
  - To: `if not file.filename.endswith(('.csv', '.json', '.jsonl')):`
- Update error message on line 78 to include JSONL: `"Only .csv, .json, and .jsonl files are supported"`
- Add routing logic after line 90 to handle JSONL files:
  ```python
  elif file.filename.endswith('.jsonl'):
      result = convert_jsonl_to_sqlite(content, table_name)
  ```
- Import `convert_jsonl_to_sqlite` at the top of the file with other imports (around line 40)

### 6. Create Test Asset: Simple JSONL File
- Create `app/server/tests/assets/test_events.jsonl` with 5 event records
- Each line should be a valid JSON object with fields: id (int), timestamp (string), event_type (string), user_id (int), message (string)
- Include variety in data types to test schema inference
- Example record: `{"id": 1, "timestamp": "2024-01-15T10:30:00", "event_type": "login", "user_id": 101, "message": "User logged in"}`

### 7. Create Test Asset: Nested JSONL File
- Create `app/server/tests/assets/test_nested.jsonl` with 5-7 records featuring nested structures
- Include nested objects (e.g., `{"user": {"name": "John", "email": "john@example.com"}}`)
- Include arrays (e.g., `{"tags": ["python", "sql", "data"]}`)
- Include records with different schemas (some have extra fields, some missing fields) to test union behavior
- Example with all features:
  ```json
  {"id": 1, "user": {"name": "Alice", "email": "alice@example.com"}, "tags": ["admin", "active"], "score": 95}
  {"id": 2, "user": {"name": "Bob"}, "tags": ["user"], "premium": true}
  {"id": 3, "user": {"name": "Charlie", "email": "charlie@example.com", "age": 30}, "tags": ["user", "premium", "verified"]}
  ```

### 8. Write Unit Tests for JSONL Processing
- In `app/server/tests/core/test_file_processor.py`, add test class or functions for JSONL
- `test_convert_jsonl_to_sqlite_success()` - Test basic JSONL file conversion using test_events.jsonl
  - Verify table_name, schema, row_count, sample_data in result
  - Verify row count matches number of lines in file
  - Verify schema contains expected columns
  - Verify sample data content matches source data
- `test_convert_jsonl_to_sqlite_nested_flattening()` - Test nested object flattening using test_nested.jsonl
  - Verify nested objects are flattened with `__` delimiter (user__name, user__email)
  - Verify arrays are flattened with `_N` indices (tags_0, tags_1, tags_2)
  - Verify schema includes all flattened fields
- `test_convert_jsonl_to_sqlite_schema_union()` - Test that schema includes all fields from all records
  - Use test_nested.jsonl which has varying schemas
  - Verify that fields appearing in only some records are included in schema
  - Verify records with missing fields have None/NULL values
- `test_convert_jsonl_to_sqlite_invalid_json()` - Test error handling for invalid JSON lines
  - Create invalid JSONL content with malformed JSON on one line
  - Verify appropriate exception is raised
- `test_convert_jsonl_to_sqlite_empty_file()` - Test error handling for empty files
  - Create empty JSONL content (empty string or just whitespace)
  - Verify appropriate exception is raised
- `test_convert_jsonl_to_sqlite_non_object_lines()` - Test error handling for non-object JSON
  - Create JSONL with array or primitive on a line
  - Verify appropriate exception is raised with clear message
- All tests should use the same patterns as existing CSV/JSON tests (fixtures, mocking, etc.)

### 9. Update UI Text to Show JSONL Support
- In `app/client/index.html`, find text that mentions supported file types
  - Update "drag and drop your own .csv or .json files" to ".csv, .json, or .jsonl files"
  - Update any other UI text that lists supported formats
  - Search for "csv" or "json" to find all instances

### 10. Update README Documentation
- In `README.md`, line 8, update feature list
  - Change: "📁 Drag-and-drop file upload (.csv and .json)"
  - To: "📁 Drag-and-drop file upload (.csv, .json, and .jsonl)"
- In `README.md`, line 86, update usage instructions
  - Change: "Or drag and drop your own .csv or .json files"
  - To: "Or drag and drop your own .csv, .json, or .jsonl files"
- Add a brief note about JSONL format in the usage section explaining the flattening behavior for nested structures

### 11. Run Unit Tests to Verify Implementation
- Execute `cd app/server && uv run pytest tests/core/test_file_processor.py -v` to run file processor tests
- Verify all new JSONL tests pass
- Verify existing CSV and JSON tests still pass (no regressions)

### 12. Run Full Test Suite for Regression Testing
- Execute `cd app/server && uv run pytest` to run all server tests
- Verify zero test failures
- Verify no regressions in existing functionality (SQL injection tests, processor tests, etc.)

### 13. Manual End-to-End Testing
- Start the server with `./scripts/start.sh`
- Test uploading test_events.jsonl through the UI
  - Verify file uploads successfully
  - Verify table is created with correct schema
  - Verify data is queryable via natural language
- Test uploading test_nested.jsonl through the UI
  - Verify nested objects are flattened (user__name, user__email columns visible)
  - Verify arrays are flattened (tags_0, tags_1, tags_2 columns visible)
  - Verify all records are loaded despite schema differences
  - Query the data to confirm flattened fields work correctly
- Test error handling by creating invalid JSONL and attempting upload
  - Verify appropriate error messages are displayed

## Testing Strategy

### Unit Tests
- **JSONL Parsing**: Test basic JSONL file reading and JSON parsing per line
- **Field Flattening**: Test flattening of nested objects with `__` delimiter
- **Array Handling**: Test flattening of arrays with `_N` index notation
- **Schema Union**: Test that all fields from all records are discovered
- **Column Cleaning**: Test that flattened column names follow SQLite naming conventions
- **Error Cases**: Test empty files, invalid JSON, non-object lines
- **Integration**: Test that JSONL files create valid SQLite tables with correct data

### Integration Tests
- **Server Endpoint**: Test that `/api/upload` accepts .jsonl files and returns correct response
- **File Validation**: Test that .jsonl extension passes validation
- **Database Creation**: Test that JSONL uploads create queryable SQLite tables
- **Schema Retrieval**: Test that `/api/schema` correctly reports JSONL table structure

### Edge Cases
- Empty JSONL files (no content)
- JSONL with single record (edge case for schema union)
- JSONL with completely different schemas per record (extreme union test)
- JSONL with deeply nested objects (e.g., user.profile.address.city)
- JSONL with empty arrays
- JSONL with mixed data types in same field across records
- JSONL with very long field names after flattening
- JSONL with special characters in field names (should be sanitized)
- Very large JSONL files (performance test - though this is manual)
- JSONL with Unicode characters in data and field names
- JSONL where every record has a unique set of fields

## Acceptance Criteria
- [ ] `.jsonl` files are accepted by the `/api/upload` endpoint alongside `.csv` and `.json`
- [ ] JSONL files are parsed line-by-line correctly, with each line treated as a separate JSON object
- [ ] Entire JSONL file is scanned to discover all possible fields across all records (schema union)
- [ ] Nested objects are flattened using `__` delimiter (e.g., `user.name` → `user__name`)
- [ ] Arrays are flattened using `_N` index notation (e.g., `tags[0]` → `tags_0`, `tags[1]` → `tags_1`)
- [ ] Constants for delimiters are defined in `constants.py` and used consistently
- [ ] JSONL upload creates a single SQLite table with all discovered columns
- [ ] Records with missing fields have NULL/None values in corresponding columns
- [ ] Column names are cleaned (lowercase, underscores) consistently with CSV/JSON behavior
- [ ] The UI text indicates that JSONL files are supported (in addition to CSV and JSON)
- [ ] README.md documentation is updated to mention JSONL support
- [ ] No new external dependencies are added (uses Python standard library + existing pandas/sqlite3)
- [ ] Empty JSONL files and invalid JSON lines produce clear error messages
- [ ] Non-object JSON lines (arrays, primitives) produce clear error messages requiring objects
- [ ] Unit tests cover success cases, nested flattening, schema union, and error cases
- [ ] All existing tests pass (zero regressions)
- [ ] Manual testing confirms JSONL files upload and are queryable through the UI

## Validation Commands
Execute every command to validate the feature works correctly with zero regressions.

- `cd app/server && uv run pytest tests/core/test_file_processor.py::test_convert_jsonl_to_sqlite_success -v` - Test basic JSONL conversion
- `cd app/server && uv run pytest tests/core/test_file_processor.py::test_convert_jsonl_to_sqlite_nested_flattening -v` - Test nested object and array flattening
- `cd app/server && uv run pytest tests/core/test_file_processor.py::test_convert_jsonl_to_sqlite_schema_union -v` - Test schema union across varying records
- `cd app/server && uv run pytest tests/core/test_file_processor.py -v` - Run all file processor tests
- `cd app/server && uv run pytest` - Run all server tests to validate zero regressions
- `./scripts/start.sh` - Start the application for manual testing
  - Navigate to http://localhost:5173
  - Upload `app/server/tests/assets/test_events.jsonl` via drag-and-drop
  - Verify table creation success message
  - Verify table appears in tables list with correct row/column counts
  - Run natural language query: "Show all events"
  - Verify results display correctly
  - Upload `app/server/tests/assets/test_nested.jsonl`
  - Verify nested fields are flattened (check for user__name, tags_0 columns)
  - Run query: "Show all users and their first tag"
  - Verify flattened fields work in queries

## Notes
- **No New Dependencies**: Implementation uses only Python standard library (json module) along with existing pandas and sqlite3 dependencies
- **Delimiter Choice**: Using `__` (double underscore) for nested objects is common in data engineering (similar to dbt, BigQuery) and unlikely to conflict with natural field names. Using `_N` for arrays follows common indexing conventions.
- **Schema Union Approach**: Scanning the entire file first ensures we capture all possible fields, even if they only appear in a subset of records. This is crucial for JSONL where schemas can vary per line.
- **Memory Considerations**: For very large JSONL files (>1GB), the current implementation loads all data into memory via pandas DataFrame. This is acceptable for V1 but could be optimized with chunked processing in the future if needed.
- **Field Name Sanitization**: After flattening, field names go through the same cleaning process as CSV/JSON (lowercase, replace spaces/hyphens with underscores) to ensure SQLite compatibility.
- **Consistent Behavior**: The implementation follows the exact same patterns as `convert_csv_to_sqlite()` and `convert_json_to_sqlite()` for consistency - same return structure, same error handling, same security measures.
- **Extensibility**: The constants file makes it easy to change delimiters in the future if needed (e.g., if users request a different convention).
