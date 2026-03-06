import streamlit as st
import sqlite3
import pandas as pd
from datetime import date

# ==========================================
# Database Setup & Helper Functions
# ==========================================
DB_NAME = 'project_management.db'

def get_connection():
    """Creates and returns a database connection."""
    # check_same_thread=False allows Streamlit to reuse the connection across threads
    return sqlite3.connect(DB_NAME, check_same_thread=False)

def init_db():
    """Initializes the database with tables and dummy source data."""
    conn = get_connection()
    c = conn.cursor()
    
    # 1. Create Source System Table (Mocking external ingestion)
    c.execute('''
        CREATE TABLE IF NOT EXISTS source_projects (
            project_id TEXT PRIMARY KEY,
            project_name TEXT,
            project_manager TEXT,
            current_phase TEXT
        )
    ''')
    
    # 2. Create Updates Table (Where user inputs will be stored)
    c.execute('''
        CREATE TABLE IF NOT EXISTS project_updates (
            update_id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id TEXT,
            update_timestamp TEXT,
            impediment_status TEXT,
            target_date TEXT,
            reason_details TEXT,
            FOREIGN KEY(project_id) REFERENCES source_projects(project_id)
        )
    ''')
    
    # 3. Populate Dummy Data if the source table is empty
    c.execute("SELECT count(*) FROM source_projects")
    if c.fetchone()[0] == 0:
        dummy_projects = [
            ('PRJ-1001', 'Enterprise Cloud Migration', 'Alice Smith', 'Execution'),
            ('PRJ-1002', 'Q3 Marketing Campaign', 'Bob Jones', 'Planning'),
            ('PRJ-1003', 'Security Infrastructure Audit', 'Charlie Brown', 'Review'),
            ('PRJ-1004', 'New Mobile App Launch', 'Diana Prince', 'Execution'),
            ('PRJ-1005', 'Data Warehouse Upgrade', 'Evan Wright', 'Initiation')
        ]
        c.executemany("INSERT INTO source_projects VALUES (?, ?, ?, ?)", dummy_projects)
        
        # Add a couple of dummy historical updates
        dummy_updates = [
            ('PRJ-1001', '2026-03-01 10:00:00', 'Resource Constraints', '2026-04-15', 'Waiting on final approval for extra cloud engineering contractors.'),
            ('PRJ-1003', '2026-03-02 14:30:00', 'None', '2026-03-20', 'Audit is progressing smoothly. Expected to finish slightly ahead of schedule.')
        ]
        c.executemany("INSERT INTO project_updates (project_id, update_timestamp, impediment_status, target_date, reason_details) VALUES (?, ?, ?, ?, ?)", dummy_updates)
        
    conn.commit()
    conn.close()

def fetch_source_projects():
    """Fetches ingested projects from the DB as a Pandas DataFrame."""
    conn = get_connection()
    df = pd.read_sql("SELECT * FROM source_projects", conn)
    conn.close()
    return df

def fetch_project_updates():
    """Fetches the history of project updates."""
    conn = get_connection()
    query = '''
        SELECT 
            u.update_timestamp as "Update Time",
            s.project_name as "Project",
            u.impediment_status as "Impediment",
            u.target_date as "Target Date",
            u.reason_details as "Reason / Details"
        FROM project_updates u
        JOIN source_projects s ON u.project_id = s.project_id
        ORDER BY u.update_timestamp DESC
    '''
    df = pd.read_sql(query, conn)
    conn.close()
    return df

def save_update(project_id, impediment, target_date, reason):
    """Saves a new user update into the SQL database."""
    conn = get_connection()
    c = conn.cursor()
    timestamp = pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S")
    
    c.execute('''
        INSERT INTO project_updates (project_id, update_timestamp, impediment_status, target_date, reason_details)
        VALUES (?, ?, ?, ?, ?)
    ''', (project_id, timestamp, impediment, str(target_date), reason))
    
    conn.commit()
    conn.close()

# ==========================================
# Streamlit Application UI
# ==========================================
st.set_page_config(page_title="Project Status Portal", layout="wide")

# Initialize DB on first run
init_db()

st.title("📊 Project Status & Impediment Tracker")
st.markdown("Ingest project data from the central source system and provide real-time updates on blockers, timelines, and statuses.")

# Load Data
df_projects = fetch_source_projects()

# --- Top Section: Source Data Display ---
st.subheader("📁 Ingested Source Projects")
st.dataframe(
    df_projects, 
    use_container_width=True,
    hide_index=True,
    column_config={
        "project_id": "Project ID",
        "project_name": "Project Name",
        "project_manager": "Project Manager",
        "current_phase": "Current Phase"
    }
)

st.divider()

# --- Middle Section: Update Form & History ---
col1, col2 = st.columns([1, 1.5], gap="large")

with col1:
    st.subheader("📝 Submit Project Update")
    
    # Create a mapping of project names to IDs for the dropdown
    project_options = dict(zip(df_projects['project_name'], df_projects['project_id']))
    
    with st.form("status_update_form", clear_on_submit=True):
        selected_project_name = st.selectbox(
            "Select Project to Update", 
            options=list(project_options.keys())
        )
        
        impediment_type = st.selectbox(
            "Current Impediment / Blocker",
            options=["None", "Resource Constraints", "Technical Blocker", "Budget/Funding", "Third-Party Delay", "Scope Creep"]
        )
        
        target_resolution_date = st.date_input(
            "Target Date (Resolution / Next Milestone)", 
            min_value=date.today()
        )
        
        reason_text = st.text_area(
            "Reason / Detailed Update", 
            placeholder="Please provide specifics regarding the impediment or general status...",
            height=130
        )
        
        submit_button = st.form_submit_button("Save Update", type="primary")
        
        if submit_button:
            if not reason_text.strip():
                st.error("Please provide a reason or detailed update.")
            else:
                # Get the actual ID for the selected project
                selected_id = project_options[selected_project_name]
                
                # Save to DB
                save_update(selected_id, impediment_type, target_resolution_date, reason_text)
                st.success(f"Successfully updated status for **{selected_project_name}**!")
                
                # Streamlit automatically reruns to update the UI below, 
                # but if we want to ensure immediate refresh of the dataframe, we can call st.rerun()
                # st.rerun() 

with col2:
    st.subheader("🕒 Recent Update Log")
    df_updates = fetch_project_updates()
    
    if df_updates.empty:
        st.info("No updates have been logged yet.")
    else:
        # Display the update log with a nice visual dataframe
        st.dataframe(
            df_updates,
            use_container_width=True,
            hide_index=True
        )

# Footer
st.markdown("---")
st.caption("Data is persisted in a local SQLite database (`project_management.db`). Connected to Source DB: **Active**")

 
