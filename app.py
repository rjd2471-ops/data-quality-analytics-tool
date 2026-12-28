import matplotlib.pyplot as plt 
import streamlit as st
import data_loader as dl
import data_profiling as dp
import data_quality_checker as dqc
import data_cleaning as dc
import Dataanalyser as da
import data_visulazer as dv
import pandas as pd
import io
from pathlib import Path

def show_welcome_screen():

    st.subheader("👋 Welcome!")

    st.write(
        "Upload your dataset to get started with "
        "data profiling, quality checking, cleaning, "
        "statistical analysis and visualization."
    )

    st.info(
        "Choose a CSV, TSV or Excel file from the sidebar "
        "to begin working with your data."
    )

    st.markdown("### What you can do with this tool")

    col1, col2 = st.columns(2)

    with col1:

        st.write("🔍 **Inspect Data**")
        st.write("Explore rows, columns and missing values.")

        st.write("🧹 **Clean Data**")
        st.write("Apply different data cleaning operations.")

    with col2:

        st.write("🛡️ **Check Quality**")
        st.write("Identify data quality issues.")

        st.write("📊 **Analyze Data**")
        st.write("Generate statistics and visualizations.")

@st.cache_data(show_spinner=False)
def to_excel_bytes(data):
    excel_buffer = io.BytesIO()
    
    with pd.ExcelWriter(excel_buffer, engine="openpyxl") as writer:
        data.to_excel(writer, index=False, sheet_name="Cleaned Data")
    
    excel_data = excel_buffer.getvalue()
    return excel_data

def show_table(data):
    st.dataframe(data,use_container_width=True,hide_index=True)

#cleaning options dictionary.
cleaning_options = {
            "Remove duplicates": "remove_duplicates",
            "Remove missing values": "remove_missing_values",
            "Trim whitespace": "trim_whitespace",
            "Standardize categories": "standardize_categories",
            "Standardize column names": "standardize_column_names"
        }

def apply_cleaning():
    chosen = st.session_state.get("selected_actions", [])

    if not chosen:
        st.session_state.flash = ("warning","Select at least one cleaning operation first.")
        return

    choices = {
        code: (label in chosen)
        for label, code in cleaning_options.items()
    }

    cleaner = dc.DataCleaner(st.session_state.cleaned_df)

    new_df, new_log = cleaner.user_control_actions(choices)

    if new_df.empty:
        st.session_state.flash = ("error","These operations would remove every row, so nothing was changed.")
        return

    st.session_state.cleaned_df = new_df
    st.session_state.cleaning_log.extend(new_log)

    st.session_state.flash = ("success","Cleaning applied successfully.")

def reset_cleaning():
    st.session_state.cleaned_df = st.session_state.original_df.copy()
    st.session_state.cleaning_log = []
    st.session_state.flash = ("info","Data reset to the original uploaded version.")

@st.cache_data(show_spinner=False)
def run_quality_check(df):
    dq_checker = dqc.Data_quality_Checker(df)
    quality = dq_checker.detect_all_issues()
    return quality

@st.cache_data(show_spinner=False)
def run_analysis(data):
    try:
        analyser = da.Dataanalyser(data)
        results = analyser.analyze()
        return results
    except Exception as e:
        return {"error": str(e)}

SEVERITY_PENALTY = {"high": 15,"medium": 7,"low": 3}

def health_score(issues):
    penalty = sum(SEVERITY_PENALTY.get(issue["severity"], 0)for issue in issues)
    return max(0, 100 - penalty)

def summarize(data):
    profile = dp.profiling(data)

    try:
        issues = run_quality_check(data)
        error = None
    except Exception as exc:
        issues, error = [], str(exc)

    missing = int(sum(profile["missing_values"].values()))

    return {
        "profile": profile,
        "issues": issues,
        "error": error,
        "rows": profile["num_rows"],
        "cols": profile["num_columns"],
        "missing": missing,
        "duplicates": int(profile["duplicate_rows"]),
        "score": health_score(issues) if error is None else None
    }

st.set_page_config(page_title="Data Quality & Analytics Tool",page_icon="📊",layout="wide")

st.title("📊 Data Quality & Analytics Tool")

st.write("Upload your data, explore its profile, find quality issues, "
         "clean it, analyze it, and visualize insights.")


st.sidebar.subheader("📁 Upload Data")
st.sidebar.caption("Supported: CSV, TSV, TXT, Excel (.xlsx, .xlsm, .xls)")
SUPPORTED_TYPES = ["csv", "tsv", "txt", "xlsx", "xlsm", "xls"]
file = st.sidebar.file_uploader("Choose a file",type=SUPPORTED_TYPES)
st.caption("Upload → Inspect → Clean → Analyze → Visualize → Export")

def kpi(column, label, value, delta=None, delta_color="normal", tip=None):
    with column:
        with st.container(border=True):
            st.metric(label, value, delta=delta, delta_color=delta_color, help=tip)

if file is None:
    show_welcome_screen()
    st.stop()


tab_overview, tab_quality, tab_cleaning, tab_analysis, tab_visual, tab_export = st.tabs(
    ["🏠 Overview", "🔍 Quality", "🧹 Cleaning", "📈 Analysis", "🎨 Visualize", "📤 Export"]
)
# 1. Data loading*===================================================================================

file_id = (file.name, file.size)

if st.session_state.get("loaded_file_id") != file_id:
    try:
        df, metadata = dl.load_file(file)
    except dl.DataLoadError as e:
        st.error(str(e))
        st.stop()

    if df.empty:
        st.error("The uploaded dataset is empty. Please upload a dataset containing rows and columns.")
        st.stop()

    st.session_state.loaded_file_id = file_id
    st.session_state.original_df = df
    st.session_state.metadata = metadata
    st.session_state.cleaned_df = df.copy()
    st.session_state.cleaning_log = []
    st.session_state.selected_actions = []

df = st.session_state.original_df
metadata = st.session_state.metadata
cleaned_df = st.session_state.cleaned_df
before = summarize(df)
now = summarize(cleaned_df)

if now["score"] is not None:
    st.sidebar.metric("Data Health Score", f"{now['score']}/100")
    st.sidebar.progress(now["score"] / 100)
else:
    st.sidebar.warning("Data health score unavailable.")

with tab_overview:
    st.subheader("Data Overview")

    preview_col, metadata_col = st.columns([3, 2])

    with preview_col:
        st.caption("First 5 rows")
        show_table(df.head())

    with metadata_col:
        st.caption("File Metadata")

        metadata_df = pd.DataFrame(list(metadata.items()),columns=["Property", "Value"])

        show_table(metadata_df)
#-----------------------------------------------------------------------------------------------


#-----------------------------------------------------------------------------------------------
# 2. Data Profiling
with tab_overview:
    st.subheader("Data Profiling")
    profile = dp.profiling(df)

    # Summary metrics
    col1, col2, col3, col4 = st.columns(4)

    kpi(col1, "Total Rows", profile["num_rows"])
    kpi(col2, "Total Columns", profile["num_columns"])
    kpi(col3, "Duplicate Rows", profile["duplicate_rows"])
    kpi(col4, "Memory (MB)", round(profile["memory_usage"], 2))

    # Missing-value summary
    total_missing = sum(profile["missing_values"].values())
    total_cells = df.shape[0] * df.shape[1]
    missing_percentage = ((total_missing / total_cells) * 100 if total_cells else 0)

    col5, col6, col7, col8 = st.columns(4)

    kpi(col5, "Missing Cells", total_missing)
    kpi(col6, "Missing Cells (%)", f"{missing_percentage:.2f}%")
    kpi(col7, "Duplicate Rows (%)", f"{profile['duplicate_percentage']:.2f}%")

    columns_with_missing = sum(count > 0 for count in profile["missing_values"].values())
    kpi(col8, "Columns with Missing Values", columns_with_missing)

    # Column-level profiling table
    st.subheader("Column Details")

    column_details = pd.DataFrame({
        "Data Type": profile["data_types"],
        "Missing Values": profile["missing_values"],
        "Missing (%)": profile["missing_percentage"],
        "Unique Values": profile["unique_values"]
    })

    show_table(column_details)

    # Summary statistics
    st.subheader("Summary Statistics")

    summary_df = pd.DataFrame(profile["summary_statistics"])
    show_table(summary_df)
#----------------------------------------------------------------------------------


#---------------------------------------------------------------------------------
# 3. Data quality checking =================================================================================
with tab_quality:
    st.subheader("Data Quality Issues")
    
    quality = run_quality_check(cleaned_df)

    # Calculate issue counts
    total_issues = len(quality)
    high_count = sum(issue["severity"] == "high" for issue in quality)
    medium_count = sum(issue["severity"] == "medium" for issue in quality)
    low_count = sum(issue["severity"] == "low" for issue in quality)

    # Display summary metrics
    col1, col2, col3, col4 = st.columns(4)

    kpi(col1, "Total Issues", total_issues)
    kpi(col2, "High Severity", high_count)
    kpi(col3, "Medium Severity", medium_count)
    kpi(col4, "Low Severity", low_count)

    
    # Display detailed issues
    if quality:
        quality_df = pd.DataFrame(quality)

        # Make column names easier to read
        quality_df = quality_df.rename(columns={
            "issue_type": "Issue Type",
            "affected_column": "Affected Column",
            "count": "Affected Count",
            "percentage": "Affected (%)",
            "severity": "Severity",
            "description": "Description",
            "recommendation": "Recommendation"
        })

        # Format percentage values
        quality_df["Affected (%)"] = quality_df["Affected (%)"].map(lambda value: f"{value:.2f}%")

        show_table(quality_df)
    else:
        st.success("No data quality issues detected.")

#---------------------------------------------------------------------------------


#--------------------------------------------------------------------------------
# 4. Data cleaning =================================================================================
with tab_cleaning:
    st.subheader("Data Cleaning")
    c1, c2, c3, c4, c5 = st.columns(5)

    kpi(c1,"Missing cells",f"{now['missing']:,}",delta=int(now["missing"] - before["missing"]),delta_color="inverse")

    kpi(c2,"Duplicate rows",f"{now['duplicates']:,}",delta=int(now["duplicates"] - before["duplicates"]),delta_color="inverse")

    kpi(
        c3,
        "Total rows",
        f"{now['rows']:,}",
        delta=int(now["rows"] - before["rows"]),
        delta_color="off"
    )

    kpi(
        c4,
        "Total columns",
        f"{now['cols']:,}",
        delta=int(now["cols"] - before["cols"]),
        delta_color="off"
    )

    if now["score"] is not None and before["score"] is not None:
        kpi(
            c5,
            "Health score",
            f"{now['score']}/100",
            delta=now["score"] - before["score"]
        )
    else:
        kpi(c5, "Health score", "Unavailable")

    flash = st.session_state.pop("flash", None)

    if flash:
        level, message = flash
        getattr(st, level)(message)

    st.multiselect("Choose cleaning operations",options=list(cleaning_options.keys()),key="selected_actions")

    b1, b2 = st.columns(2)

    b1.button("✅ Apply cleaning",on_click=apply_cleaning,type="primary")

    b2.button("↩️ Reset to original",on_click=reset_cleaning)

    cleaned_df = st.session_state.cleaned_df
    cleaning_log = st.session_state.cleaning_log

    st.subheader("Cleaned Data")

    show_table(cleaned_df)

    st.subheader("Cleaning Log")

    if cleaning_log:
        show_table(cleaning_log)
    else:
        st.info("No cleaning actions have been performed yet.")
#-----------------------------------------------------------------------------       


#-----------------------------------------------------------------------------
# 5. Statistical analysis=================================================================================
with tab_analysis:
    st.subheader("Statistical Analysis")
    
    results = run_analysis(cleaned_df)
    if "error" in results:
        st.error(f"Error during analysis: {results['error']}")

    else:
        numerical_results = results["numerical_statistics"]
        categorical_results = results["categorical_statistics"]

        st.write("Numerical Statistics")
        if numerical_results:
            show_table(numerical_results)
        else:
            st.info("No numerical columns found.")

        st.write("Categorical Statistics")
        if categorical_results:
            show_table(categorical_results)
        else:
            st.info("No categorical columns found.")


    
    # Data visualization================================================================================

# 5. Data Visualization

with tab_visual:

    st.subheader("Data Visualizer")

    # Step 1: Separate numerical and categorical columns

    numeric_cols = cleaned_df.select_dtypes(include="number").columns.tolist()

    text_cols = cleaned_df.select_dtypes(include=["object", "category", "string"]).columns.tolist()

    # Step 2: Divide the interface into two columns

    control_col, chart_col = st.columns([1, 2])

    with control_col:

        # Step 3: Select chart type

        chart_type = st.radio("Select Chart Type",["Histogram","Box Plot","Bar Chart","Missing Values Heatmap"])

        selected_column = None
        top_n = None

        # Step 4: Select a suitable column

        if chart_type in ["Histogram", "Box Plot"]:

            if numeric_cols:
                selected_column = st.selectbox("Select Numerical Column",numeric_cols)

            else:
                st.warning("No numerical columns available.")

        elif chart_type == "Bar Chart":

            if text_cols:
                selected_column = st.selectbox("Select Categorical Column",text_cols)
                counts = cleaned_df[selected_column].value_counts()

                if not counts.empty:
                    top_n = st.slider("Number of Categories",min_value=1,max_value=len(counts),value=min(10, len(counts)))

                else:
                    st.warning("No valid categorical values found.")

            else:

                st.warning("No categorical columns available.")

    # Step 5: Generate chart on the right

    with chart_col:

        try:
            fig = None
            if chart_type == "Histogram" and selected_column:

                visual = dv.Visualizer(cleaned_df)
                fig = visual.plot_numeric_distributions(selected_column)

            elif chart_type == "Box Plot" and selected_column:
                visual = dv.Visualizer(cleaned_df)
                fig = visual.plot_numeric_boxplot(selected_column)

            elif (chart_type == "Bar Chart"and selected_column
                and top_n is not None
            ):

                # Create a temporary copy

                chart_df = cleaned_df.copy()
                counts = chart_df[selected_column].value_counts()
                # Identify top N categories

                top_categories = counts.head(top_n).index

                # Group remaining categories into Other

                chart_df[selected_column] = (
                    chart_df[selected_column]
                    .astype("object")
                    .where(
                        chart_df[selected_column].isna()
                        | chart_df[selected_column].isin(top_categories),
                        "Other"))

                visual = dv.Visualizer(chart_df)

                fig = visual.plot_categorical_bar(selected_column)

            elif chart_type == "Missing Values Heatmap":

                visual = dv.Visualizer(cleaned_df)

                fig = visual.plot_missing_values_heatmap()

            # Display chart
            if fig is not None:
                st.pyplot(fig,use_container_width=True)

                plt.close(fig)

        except (ValueError, TypeError) as error:
            st.warning(str(error))
#-----------------------------------------------------------------------------------


#----------------------------------------------------------------------------------
# Data export
with tab_export:
    st.subheader("Export Cleaned Data")

    # Option 1: Export as CSV
    csv_data = cleaned_df.to_csv(index=False)

    st.download_button(
        label="Download Cleaned CSV",
        data=csv_data,
        file_name=f"{Path(file.name).stem}_cleaned.csv",
        mime="text/csv")
    

    # Option 2: Export as Excel
    

    st.download_button(
        label="Download Cleaned Excel",
        data=to_excel_bytes(cleaned_df),
        file_name=f"{Path(file.name).stem}_cleaned.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

    cleaning_log_df = pd.DataFrame(st.session_state.cleaning_log)

# option 3: Export cleaning log if available
    if not cleaning_log_df.empty:

        st.download_button(
            label="Download Cleaning Log",
            data=cleaning_log_df.to_csv(index=False),
            file_name=f"{Path(file.name).stem}_cleaning_log.csv",
            mime="text/csv"
        )

    else:
        st.info("No cleaning operations have been performed yet.")
