# Data Quality & Analytics Tool

Upload a CSV or Excel file, find data quality problems, clean the data and explore it through charts, all in a Streamlit dashboard.

## Why I built it
Raw data often has problems that can lead to wrong conclusions. This tool brings checking, cleaning and analysis into one place.
## Live Link :- https://data-quality-analytics-tool.streamlit.app/
## How it works
```mermaid
flowchart LR
    A[Upload file] --> B[Profile data]
    B --> C[Check quality]
    C --> D[Clean data]
    D --> E[Statistics and charts]
    D --> F[Export CSV or Excel]
```

## Features
- **Load:** CSV and Excel files.
- **Profile:** rows, columns, data types, missing and unique values, summary statistics.
- **Check:** detect supported data quality issues.
- **Clean:** apply selected operations and review a cleaning log.
- **Analyse:** numerical and categorical statistics.
- **Visualise:** charts built with Matplotlib.
- **Export:** download cleaned data as CSV or Excel.

## Tech stack
Python, Pandas, NumPy, Matplotlib, Streamlit, OpenPyXL

## Project structure
| File | Job |
|---|---|
| `app.py` | Dashboard and workflow |
| `data_loader.py` | Loads files |
| `data_profiling.py` | Profiles the dataset |
| `data_quality_checker.py` | Finds quality issues |
| `data_cleaning.py` | Cleans data |
| `Dataanalyser.py` | Calculates statistics |
| `data_visulazer.py` | Draws charts |

## Run locally
```bash
git clone https://github.com/rjd2471-ops/data-quality-analytics-tool.git
cd data-quality-analytics-tool
pip install -r requirements.txt
streamlit run app.py
```

## Current version and next steps
This is V1. Further improvements will be based on testing and user needs.
