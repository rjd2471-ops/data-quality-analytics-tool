"""
data_loader.py
==============
Reads a CSV / Excel file and returns:

    df -> a pandas DataFrame
    metadata -> a dictionary with information about the file

Design rules (so it keeps working up to version 5):
    1. NO Streamlit code in this file. It is pure Python + pandas.
    2. NO print(). Problems are returned in metadata["warnings"],
       and app.py decides how to show them (st.warning, st.error).
    3. Every failure raises DataLoadError with a clear message.
       DataLoadError is a ValueError, so your old
       `except ValueError` in app.py keeps working.

Usage in app.py:
    from data_loader import load_file, get_excel_sheet_names, DataLoadError

    try:
        df, meta = load_file(uploaded_file)
    except DataLoadError as e:
        st.error(str(e))
        st.stop()

    for w in meta["warnings"]:
        st.warning(w)

Requirements: pandas >= 1.3, openpyxl (xlsx), xlrd (old .xls files)
"""

# Import tools for recognizing text-encoding markers.
import codecs
# Import Python tools for reading CSV structure and guessing separators.
import csv
# Import in-memory file tools so bytes can be read like a file.
import io
# Import Path to handle filenames and extensions safely.
from pathlib import Path

# Import Pandas, the library used to create DataFrames.
import pandas as pd


# ======================================================================
# SETTINGS (change values here, not inside the functions)
# ======================================================================

# Store the result so later steps can use it.
WARN_SIZE_MB = 100 # show a warning above this size
# Store the result so later steps can use it.
MAX_SIZE_MB = 200 # refuse above this size (Streamlit's default limit)
# Store the result so later steps can use it.
SNIFF_BYTES = 64 * 1024 # how much of the file is used to guess delimiter

# Store the result so later steps can use it.
CSV_EXTENSIONS = {"csv", "tsv", "txt"}
# Store the result so later steps can use it.
EXCEL_EXTENSIONS = {"xlsx", "xlsm", "xls"}

# Store the result so later steps can use it.
CANDIDATE_DELIMITERS = [",", ";", "\t", "|"]

# Encodings are tried in this order. latin-1 is last because it can
# decode ANY byte, so it can never fail (it is the safety net).
# Store the result so later steps can use it.
ENCODINGS_TO_TRY = ["utf-8-sig", "cp1252", "latin-1"]

# "Magic bytes": the first bytes of a real file reveal its true type,
# even if the user renamed the extension.
# Store the result so later steps can use it.
ZIP_MAGIC = b"PK\x03\x04" # .xlsx / .xlsm
# Store the result so later steps can use it.
OLE_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" # old .xls


# Define a custom error type for file-loading problems.
class DataLoadError(ValueError):
    """Raised when a file cannot be loaded. The message is user-friendly."""
    pass


# ======================================================================
# STEP 1: read the raw bytes of the file
# ======================================================================

# Define a helper function for one part of the loading process.
def _read_raw_bytes(file):
    """Read the whole upload once as bytes. All later steps reuse these
    bytes, so we never have to worry about the file pointer again."""

    # Check whether a required object or value is missing.
    if file is None:
        # Stop this operation and report a clear loading error.
        raise DataLoadError("No file was provided.")

    # Check size BEFORE reading (Streamlit uploads have .size)
    # Store the size for use in later steps.
    size = getattr(file, "size", None)
    # Check whether this condition is true before continuing.
    if size is not None and size / (1024 ** 2) > MAX_SIZE_MB:
        # Stop this operation and report a clear loading error.
        raise DataLoadError(
            # This line supports the file-loading process.
            f"File is too large ({size / (1024 ** 2):.1f} MB). "
            # This line supports the file-loading process.
            f"The maximum supported size is {MAX_SIZE_MB} MB."
        # Perform this step in the file-loading process.
        )

    # Start a block whose operation may fail.
    try:
        # Move the file pointer to the requested position.
        file.seek(0) # go to the start of the file
    # Handle this specific kind of error.
    except Exception:
        # Do nothing here; this intentionally ignores the failure.
        pass # some file objects cannot seek; that is fine

    # Start a block whose operation may fail.
    try:
        # Store the raw for use in later steps.
        raw = file.read()
    # Handle this specific kind of error.
    except Exception as e:
        # Stop this operation and report a clear loading error.
        raise DataLoadError(f"Could not read the file: {e}") from e

    # Check whether this condition is true before continuing.
    if isinstance(raw, str): # some objects return text instead of bytes
        # Store the raw for use in later steps.
        raw = raw.encode("utf-8")

    # Reject a file that contains no meaningful content.
    if len(raw) == 0 or raw.strip() == b"":
        # Stop this operation and report a clear loading error.
        raise DataLoadError("The file is empty.")

    # Return the result to the code that called this function.
    return raw


# ======================================================================
# STEP 2: find out the real file type
# ======================================================================

# Define a helper function for one part of the loading process.
def _get_extension(file):
    """'Sales Data.CSV' -> 'csv'. Returns '' if there is no extension."""
    # Store the name for use in later steps.
    name = str(getattr(file, "name", "") or "")
    # Return the result to the code that called this function.
    return Path(name).suffix.lower().lstrip(".")


# Define a helper function for one part of the loading process.
def _detect_kind(extension, raw, warnings):
    """
    Decide how to read the file. Returns 'csv', 'xlsx' or 'xls'.
    The CONTENT wins over the extension, because users rename files
    and some tools save CSV text with a .xls extension.
    """

    # Check the file signature to identify its likely format.
    if raw.startswith(ZIP_MAGIC): # modern Excel
        # Check whether this condition is true before continuing.
        if extension not in EXCEL_EXTENSIONS:
            # Add a warning or item to the list.
            warnings.append(
                # This line supports the file-loading process.
                f"The file extension '.{extension}' does not match its "
                # This line supports the file-loading process.
                "content. It was read as an Excel workbook."
            # Perform this step in the file-loading process.
            )
        # Return the result to the code that called this function.
        return "xlsx"

    # Check the file signature to identify its likely format.
    if raw.startswith(OLE_MAGIC): # old Excel
        # Check whether this condition is true before continuing.
        if extension not in EXCEL_EXTENSIONS:
            # Add a warning or item to the list.
            warnings.append(
                # This line supports the file-loading process.
                f"The file extension '.{extension}' does not match its "
                # This line supports the file-loading process.
                "content. It was read as an Excel workbook."
            # Perform this step in the file-loading process.
            )
        # Return the result to the code that called this function.
        return "xls"

    # Check whether this condition is true before continuing.
    if extension in EXCEL_EXTENSIONS:
        # Named .xls/.xlsx, but the content is NOT a real Excel file.
        # Reject a file that contains no meaningful content.
        if raw.lstrip()[:1] == b"<":
            # Stop this operation and report a clear loading error.
            raise DataLoadError(
                # This line supports the file-loading process.
                "This file has an Excel extension but contains HTML/XML, "
                # This line supports the file-loading process.
                "not a real Excel workbook. Open it in Excel and save it "
                # This line supports the file-loading process.
                "again as .xlsx or .csv."
            # Perform this step in the file-loading process.
            )
        # Add a warning or item to the list.
        warnings.append(
            # This line supports the file-loading process.
            "This file has an Excel extension but contains plain text. "
            # This line supports the file-loading process.
            "It was read as a CSV file."
        # Perform this step in the file-loading process.
        )
        # Return the result to the code that called this function.
        return "csv"

    # Check whether this condition is true before continuing.
    if extension in CSV_EXTENSIONS:
        # Return the result to the code that called this function.
        return "csv"

    # Stop this operation and report a clear loading error.
    raise DataLoadError(
        # This line supports the file-loading process.
        f"Unsupported file format '.{extension}'. "
        # This line supports the file-loading process.
        "Please upload a CSV or Excel file (.csv, .tsv, .txt, .xlsx, "
        # This line supports the file-loading process.
        ".xlsm, .xls)."
    # Perform this step in the file-loading process.
    )


# ======================================================================
# STEP 3A: CSV helpers
# ======================================================================

# Define a helper function for one part of the loading process.
def _detect_encoding(raw):
    """Find an encoding that can decode the file without errors."""

    # UTF-16 files start with a special marker (BOM)
    # Check the file signature to identify its likely format.
    if raw.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        # Return the result to the code that called this function.
        return "utf-16"

    # Repeat this operation for each item in the collection.
    for encoding in ENCODINGS_TO_TRY:
        # Start a block whose operation may fail.
        try:
            # Convert bytes into text using the selected encoding.
            raw.decode(encoding)
            # Return the result to the code that called this function.
            return encoding
        # Handle this specific kind of error.
        except UnicodeDecodeError:
            # Skip to the next attempt in the loop.
            continue

    # Return the result to the code that called this function.
    return "latin-1" # safety net (normally never reached)


# Define a helper function for one part of the loading process.
def _detect_delimiter(raw, encoding, extension):
    """Guess what separates the columns: , ; tab or |"""

    # Check whether this condition is true before continuing.
    if extension == "tsv":
        # Return the result to the code that called this function.
        return "\t"

    # Use only the beginning of the file (fast, even for huge files)
    # Store the text for use in later steps.
    text = raw[:SNIFF_BYTES].decode(encoding, errors="ignore")
    # Store the lines for use in later steps.
    lines = [line for line in text.splitlines() if line.strip()][:50]

    # Check whether this condition is true before continuing.
    if not lines:
        # Return the result to the code that called this function.
        return ","

    # Method 1: Python's built-in sniffer (understands quotes and decimals)
    # Start a block whose operation may fail.
    try:
        # Store the result so later steps can use it.
        guess = csv.Sniffer().sniff(
            # Provide the next argument or item in this multi-line statement.
            "\n".join(lines),
            # Store the result so later steps can use it.
            delimiters="".join(CANDIDATE_DELIMITERS)
        # This line supports the file-loading process.
        ).delimiter
        # Check whether this condition is true before continuing.
        if guess in CANDIDATE_DELIMITERS:
            # Return the result to the code that called this function.
            return guess
    # Handle this specific kind of error.
    except csv.Error:
        # Do nothing here; this intentionally ignores the failure.
        pass

    # Method 2 (fallback): pick the delimiter that appears in EVERY line
    # Store the result so later steps can use it.
    best_delimiter, best_score = ",", 0
    # Repeat this operation for each item in the collection.
    for delimiter in CANDIDATE_DELIMITERS:
        # Store the result so later steps can use it.
        score = min(line.count(delimiter) for line in lines)
        # Check whether this condition is true before continuing.
        if score > best_score:
            # Store the result so later steps can use it.
            best_delimiter, best_score = delimiter, score

    # Return the result to the code that called this function.
    return best_delimiter


# Define a helper function for one part of the loading process.
def _read_csv(raw, extension, warnings):
    """Read CSV bytes into a DataFrame. Returns (df, info_dict)."""

    # Store the encoding for use in later steps.
    encoding = _detect_encoding(raw)
    # Store the delimiter for use in later steps.
    delimiter = _detect_delimiter(raw, encoding, extension)

    # We try from strict to forgiving:
    # 1. normal read
    # 2. skip broken lines (fast C engine)
    # 3. skip broken lines (slower but more tolerant Python engine)
    # Store the result so later steps can use it.
    attempts = [
        # Continue defining the collection or function arguments.
        {"engine": "c", "low_memory": False},
        # Continue defining the collection or function arguments.
        {"engine": "c", "low_memory": False, "on_bad_lines": "skip"},
        # Continue defining the collection or function arguments.
        {"engine": "python", "on_bad_lines": "skip"},
    # Complete this expression or definition.
    ]

    # Store the df for use in later steps.
    df = None
    # Store the last error for use in later steps.
    last_error = None

    # Repeat this operation for each item in the collection.
    for attempt_number, options in enumerate(attempts):
        # Start a block whose operation may fail.
        try:
            # Store the df for use in later steps.
            df = pd.read_csv(
                # Provide the next argument or item in this multi-line statement.
                io.BytesIO(raw),
                # Store the result so later steps can use it.
                sep=delimiter,
                # Store the encoding for use in later steps.
                encoding=encoding,
                # This line supports the file-loading process.
                **options
            # Perform this step in the file-loading process.
            )

            # Check whether this condition is true before continuing.
            if attempt_number > 0:
                # Add a warning or item to the list.
                warnings.append(
                    # This line supports the file-loading process.
                    "Some rows were malformed (for example, the wrong "
                    # This line supports the file-loading process.
                    "number of columns) and were skipped while loading."
                # Perform this step in the file-loading process.
                )
            # Stop the loop because the required result was found.
            break

        # Handle this specific kind of error.
        except pd.errors.EmptyDataError as e:
            # Stop this operation and report a clear loading error.
            raise DataLoadError("The CSV file has no data.") from e

        # Handle this specific kind of error.
        except pd.errors.ParserError as e:
            # Store the last error for use in later steps.
            last_error = e # try the next, more forgiving option
            # Skip to the next attempt in the loop.
            continue

        # Handle this specific kind of error.
        except Exception as e:
            # Stop this operation and report a clear loading error.
            raise DataLoadError(f"Could not read the CSV file: {e}") from e

    # Check whether a required object or value is missing.
    if df is None:
        # Stop this operation and report a clear loading error.
        raise DataLoadError(
            # This line supports the file-loading process.
            f"The CSV file is damaged and could not be parsed: {last_error}"
        # Perform this step in the file-loading process.
        )

    # Store information that will be returned to the application.
    info = {"encoding": encoding, "delimiter": delimiter}
    # Return the result to the code that called this function.
    return df, info


# ======================================================================
# STEP 3B: Excel helpers
# ======================================================================

# Define a helper function for one part of the loading process.
def _open_excel(raw, kind):
    """Open an Excel workbook (does not read the sheets yet)."""

    # This line supports the file-loading process.
    engine = "openpyxl" if kind == "xlsx" else "xlrd"

    # Start a block whose operation may fail.
    try:
        # Return the result to the code that called this function.
        return pd.ExcelFile(io.BytesIO(raw), engine=engine)

    # Handle this specific kind of error.
    except ImportError as e:
        # This line supports the file-loading process.
        package = "openpyxl" if kind == "xlsx" else "xlrd"
        # Stop this operation and report a clear loading error.
        raise DataLoadError(
            # This line supports the file-loading process.
            f"A required package is missing. Install it with: "
            # This line supports the file-loading process.
            f"pip install {package}"
        # This line supports the file-loading process.
        ) from e

    # Handle this specific kind of error.
    except Exception as e:
        # Stop this operation and report a clear loading error.
        raise DataLoadError(
            # This line supports the file-loading process.
            "Could not open the Excel file. It may be corrupted or "
            # This line supports the file-loading process.
            f"password-protected. Details: {e}"
        # This line supports the file-loading process.
        ) from e


# Define a helper function for one part of the loading process.
def _read_excel(raw, kind, sheet_name, warnings):
    """Read one sheet from an Excel file. Returns (df, info_dict)."""

    # Store the result so later steps can use it.
    excel_file = _open_excel(raw, kind)
    # Store the sheet names for use in later steps.
    sheet_names = list(excel_file.sheet_names)

    # Check whether this condition is true before continuing.
    if not sheet_names:
        # Stop this operation and report a clear loading error.
        raise DataLoadError("The Excel file contains no sheets.")

    # ---- the user chose a sheet (by name or by number) ----
    # Check whether this condition is true before continuing.
    if sheet_name is not None:
        # Check whether this condition is true before continuing.
        if isinstance(sheet_name, int):
            # Check whether this condition is true before continuing.
            if not 0 <= sheet_name < len(sheet_names):
                # Stop this operation and report a clear loading error.
                raise DataLoadError(
                    # This line supports the file-loading process.
                    f"Sheet number {sheet_name} does not exist. "
                    # Measure how many items or bytes are present.
                    f"This file has {len(sheet_names)} sheet(s)."
                # Perform this step in the file-loading process.
                )
            # Store the chosen for use in later steps.
            chosen = sheet_names[sheet_name]
        # Check another condition if the previous condition was false.
        elif sheet_name in sheet_names:
            # Store the chosen for use in later steps.
            chosen = sheet_name
        # Handle the remaining case when earlier conditions did not match.
        else:
            # Stop this operation and report a clear loading error.
            raise DataLoadError(
                # This line supports the file-loading process.
                f"Sheet '{sheet_name}' was not found. "
                # Work with the names of worksheets in the workbook.
                f"Available sheets: {', '.join(sheet_names)}"
            # Perform this step in the file-loading process.
            )

        # Start a block whose operation may fail.
        try:
            # Store the df for use in later steps.
            df = excel_file.parse(chosen)
        # Handle this specific kind of error.
        except Exception as e:
            # Stop this operation and report a clear loading error.
            raise DataLoadError(
                # This line supports the file-loading process.
                f"Could not read sheet '{chosen}': {e}"
            # This line supports the file-loading process.
            ) from e

    # ---- no sheet chosen: use the first sheet that has data ----
    # Handle the remaining case when earlier conditions did not match.
    else:
        # Store the result so later steps can use it.
        df, chosen = None, None
        # Repeat this operation for each item in the collection.
        for name in sheet_names:
            # Start a block whose operation may fail.
            try:
                # Store the candidate for use in later steps.
                candidate = excel_file.parse(name)
            # Handle this specific kind of error.
            except Exception as e:
                # Stop this operation and report a clear loading error.
                raise DataLoadError(
                    # This line supports the file-loading process.
                    f"Could not read sheet '{name}': {e}"
                # This line supports the file-loading process.
                ) from e

            # Check whether this condition is true before continuing.
            if not candidate.dropna(how="all").empty:
                # Store the result so later steps can use it.
                df, chosen = candidate, name
                # Stop the loop because the required result was found.
                break

        # Check whether a required object or value is missing.
        if df is None:
            # Stop this operation and report a clear loading error.
            raise DataLoadError("All sheets in the Excel file are empty.")

        # Check whether this condition is true before continuing.
        if chosen != sheet_names[0]:
            # Add a warning or item to the list.
            warnings.append(
                # This line supports the file-loading process.
                f"The first sheet(s) were empty, so sheet '{chosen}' "
                # This line supports the file-loading process.
                "was loaded."
            # Perform this step in the file-loading process.
            )

        # Check whether this condition is true before continuing.
        if len(sheet_names) > 1:
            # Add a warning or item to the list.
            warnings.append(
                # Measure how many items or bytes are present.
                f"This workbook has {len(sheet_names)} sheets. "
                # This line supports the file-loading process.
                f"Only sheet '{chosen}' was loaded."
            # Perform this step in the file-loading process.
            )

    # Store information that will be returned to the application.
    info = {"sheet_names": sheet_names, "selected_sheet": chosen}
    # Return the result to the code that called this function.
    return df, info


# ======================================================================
# STEP 4: light tidy-up (structure only, NOT data cleaning)
# ======================================================================

# Define a helper function for one part of the loading process.
def _is_unnamed(column):
    """True for blank headers or pandas' 'Unnamed: 3' placeholders."""
    # Check whether a required object or value is missing.
    if column is None:
        # Return the result to the code that called this function.
        return True
    # Store the text for use in later steps.
    text = str(column).strip()
    # Return the result to the code that called this function.
    return text == "" or text.lower() == "nan" or text.startswith("Unnamed:")


# Define a helper function for one part of the loading process.
def _tidy_dataframe(df, warnings):
    """
    Fixes only STRUCTURAL problems that would break the rest of the app:
      - completely empty rows
      - unnamed columns that are completely empty
      - blank / duplicate / non-text column names
    Your real cleaning (missing values, duplicates, dtypes) stays in
    data_cleaning.py. Columns that HAVE a name but no data are kept,
    because your quality checker should report them.
    """

    # --- remove unnamed + completely empty columns ---
    # Store the junk columns for use in later steps.
    junk_columns = [
        # This line supports the file-loading process.
        column for column in df.columns
        # Check whether this condition is true before continuing.
        if _is_unnamed(column) and df[column].isna().all()
    # Complete this expression or definition.
    ]
    # Check whether this condition is true before continuing.
    if junk_columns:
        # Store the df for use in later steps.
        df = df.drop(columns=junk_columns)

    # --- remove completely empty rows ---
    # Store the rows before for use in later steps.
    rows_before = len(df)
    # Store the df for use in later steps.
    df = df.dropna(axis=0, how="all")
    # Store the empty rows removed for use in later steps.
    empty_rows_removed = rows_before - len(df)

    # --- fix column names ---
    # Store the new names for use in later steps.
    new_names = []
    # Store the used for use in later steps.
    used = set()
    # Store the renamed for use in later steps.
    renamed = {}
    # Store the unnamed count for use in later steps.
    unnamed_count = 0

    # Repeat this operation for each item in the collection.
    for position, column in enumerate(df.columns, start=1):
        # Store the original for use in later steps.
        original = str(column)
        # Store the name for use in later steps.
        name = original.strip()

        # Check whether this condition is true before continuing.
        if _is_unnamed(column):
            # Store the name for use in later steps.
            name = f"column_{position}"
            # Store the result so later steps can use it.
            unnamed_count += 1

        # make duplicates unique: sales, sales_2, sales_3 ...
        # Store the result so later steps can use it.
        base, counter = name, 2
        # Repeat while this condition remains true.
        while name in used:
            # Store the name for use in later steps.
            name = f"{base}_{counter}"
            # Store the result so later steps can use it.
            counter += 1

        # Perform this step in the file-loading process.
        used.add(name)
        # Add a warning or item to the list.
        new_names.append(name)

        # Check whether this condition is true before continuing.
        if name != original:
            # Store the result so later steps can use it.
            renamed[original] = name

    # Store the result so later steps can use it.
    df.columns = new_names
    # Store the df for use in later steps.
    df = df.reset_index(drop=True)

    # --- warnings the app can show ---
    # Check whether this condition is true before continuing.
    if empty_rows_removed:
        # Add a warning or item to the list.
        warnings.append(
            # This line supports the file-loading process.
            f"{empty_rows_removed} completely empty row(s) were removed."
        # Perform this step in the file-loading process.
        )
    # Check whether this condition is true before continuing.
    if junk_columns:
        # Add a warning or item to the list.
        warnings.append(
            # Measure how many items or bytes are present.
            f"{len(junk_columns)} empty unnamed column(s) were removed."
        # Perform this step in the file-loading process.
        )
    # Check whether this condition is true before continuing.
    if renamed:
        # Add a warning or item to the list.
        warnings.append(
            # Measure how many items or bytes are present.
            f"{len(renamed)} column name(s) were adjusted "
            # This line supports the file-loading process.
            "(blank, duplicate or extra spaces)."
        # Perform this step in the file-loading process.
        )
    # Check whether this condition is true before continuing.
    if df.shape[1] > 1 and unnamed_count >= df.shape[1] / 2:
        # Add a warning or item to the list.
        warnings.append(
            # This line supports the file-loading process.
            "Many columns had no name. The header row may not be the "
            # This line supports the file-loading process.
            "first row of the file."
        # Perform this step in the file-loading process.
        )

    # Return the result to the code that called this function.
    return df, {
        # Provide the next argument or item in this multi-line statement.
        "empty_rows_removed": empty_rows_removed,
        # Provide the next argument or item in this multi-line statement.
        "empty_columns_removed": len(junk_columns),
        # Provide the next argument or item in this multi-line statement.
        "renamed_columns": renamed,
    # Complete this expression or definition.
    }


# ======================================================================
# MAIN FUNCTION
# ======================================================================

# Define the main or public function used by the application.
def load_file(file, sheet_name=None):
    """
    Read a CSV or Excel file.

    Parameters:
        file: uploaded file (Streamlit UploadedFile or any file object)
        sheet_name: Excel only. Sheet name or number (0 = first).
                    None = first sheet that contains data.

    Returns:
        df: pandas DataFrame
        metadata: dictionary with file information and warnings

    Raises:
        DataLoadError (a ValueError) with a user-friendly message.
    """

    # Store the warnings for use in later steps.
    warnings = []

    # 1. read bytes + validate
    # Store the raw for use in later steps.
    raw = _read_raw_bytes(file)
    # Store the file size mb for use in later steps.
    file_size_mb = len(raw) / (1024 ** 2)

    # Check whether this condition is true before continuing.
    if file_size_mb > WARN_SIZE_MB:
        # Add a warning or item to the list.
        warnings.append(
            # This line supports the file-loading process.
            f"Large file detected ({file_size_mb:.1f} MB). "
            # This line supports the file-loading process.
            "Processing may take longer."
        # Perform this step in the file-loading process.
        )

    # 2. find the real type
    # Store the extension for use in later steps.
    extension = _get_extension(file)
    # Store the kind for use in later steps.
    kind = _detect_kind(extension, raw, warnings)

    # 3. read the data
    # Check whether this condition is true before continuing.
    if kind == "csv":
        # Store the result so later steps can use it.
        df, info = _read_csv(raw, extension, warnings)
        # Add these fields to the existing dictionary.
        info.update({"sheet_names": [], "selected_sheet": None})
    # Handle the remaining case when earlier conditions did not match.
    else:
        # Store the result so later steps can use it.
        df, info = _read_excel(raw, kind, sheet_name, warnings)
        # Add these fields to the existing dictionary.
        info.update({"encoding": None, "delimiter": None})

    # 4. tidy the structure
    # Store the result so later steps can use it.
    df, tidy_info = _tidy_dataframe(df, warnings)

    # 5. final validation
    # Check whether this condition is true before continuing.
    if df.shape[1] == 0:
        # Stop this operation and report a clear loading error.
        raise DataLoadError("The file has no columns.")
    # Check whether this condition is true before continuing.
    if df.shape[0] == 0:
        # Stop this operation and report a clear loading error.
        raise DataLoadError(
            # This line supports the file-loading process.
            "The file has column headers but no data rows."
        # Perform this step in the file-loading process.
        )

    # 6. build metadata
    # Store information that will be returned to the application.
    metadata = {
        # Provide the next argument or item in this multi-line statement.
        "filename": Path(str(getattr(file, "name", "unknown"))).name,
        # Provide the next argument or item in this multi-line statement.
        "extension": extension,
        # Provide the next argument or item in this multi-line statement.
        "file_type": "csv" if kind == "csv" else "excel",
        # Provide the next argument or item in this multi-line statement.
        "file_size_mb": round(file_size_mb, 3),
        # Provide the next argument or item in this multi-line statement.
        "rows": int(df.shape[0]),
        # Provide the next argument or item in this multi-line statement.
        "columns": int(df.shape[1]),
        # Store the result so later steps can use it.
        "memory_mb": round(df.memory_usage(deep=True).sum() / (1024 ** 2), 3),
        # Provide the next argument or item in this multi-line statement.
        "encoding": info["encoding"],
        # Provide the next argument or item in this multi-line statement.
        "delimiter": info["delimiter"],
        # Provide the next argument or item in this multi-line statement.
        "sheet_names": info["sheet_names"],
        # Provide the next argument or item in this multi-line statement.
        "selected_sheet": info["selected_sheet"],
        # Provide the next argument or item in this multi-line statement.
        "empty_rows_removed": tidy_info["empty_rows_removed"],
        # Provide the next argument or item in this multi-line statement.
        "empty_columns_removed": tidy_info["empty_columns_removed"],
        # Provide the next argument or item in this multi-line statement.
        "renamed_columns": tidy_info["renamed_columns"],
        # Provide the next argument or item in this multi-line statement.
        "warnings": warnings,
    # Complete this expression or definition.
    }

    # leave the file ready to be read again by other code
    # Start a block whose operation may fail.
    try:
        # Move the file pointer to the requested position.
        file.seek(0)
    # Handle this specific kind of error.
    except Exception:
        # Do nothing here; this intentionally ignores the failure.
        pass

    # Return the result to the code that called this function.
    return df, metadata


# ======================================================================
# HELPER: list the sheets of an Excel file (for a sheet selector)
# ======================================================================

# Define the main or public function used by the application.
def get_excel_sheet_names(file):
    """Return the sheet names of an Excel file, or [] for a CSV file."""

    # Store the raw for use in later steps.
    raw = _read_raw_bytes(file)
    # Store the kind for use in later steps.
    kind = _detect_kind(_get_extension(file), raw, [])

    # Start a block whose operation may fail.
    try:
        # Check whether this condition is true before continuing.
        if kind == "csv":
            # Return the result to the code that called this function.
            return []
        # Return the result to the code that called this function.
        return list(_open_excel(raw, kind).sheet_names)
    # Run cleanup code whether the operation succeeds or fails.
    finally:
        # Start a block whose operation may fail.
        try:
            # Move the file pointer to the requested position.
            file.seek(0)
        # Handle this specific kind of error.
        except Exception:
            # Do nothing here; this intentionally ignores the failure.
            pass
