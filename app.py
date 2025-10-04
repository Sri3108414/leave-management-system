import streamlit as st
import database as db # Import the database module
import pandas as pd
import hashlib

# --- Configuration and Helpers ---
st.set_page_config(layout="wide")

def hash_password(password):
    """Hashes the password for secure storage/comparison."""
    return hashlib.sha256(password.encode()).hexdigest()

def check_login(username, password):
    """Checks credentials against the database."""
    user_data = db.get_user(username)
    if user_data and user_data['password'] == hash_password(password):
        return user_data
    return None

# --- UI Functions ---

def employee_view(user):
    st.title(f"Employee Dashboard 👋 ({user['username']})")
    
    col1, col2 = st.columns([1, 2])
    with col1:
        st.metric("Your Current Leave Balance", f"{user['leave_balance']} days")
    
    with col2:
        # --- Apply for Leave Form ---
        with st.expander("📝 Apply for Leave", expanded=True):
            with st.form("leave_form"):
                leave_types = db.get_leave_types()
                type_names = [t[1] for t in leave_types]

                col_a, col_b = st.columns(2)
                with col_a:
                    start_date = st.date_input("Start Date")
                with col_b:
                    end_date = st.date_input("End Date")
                    
                selected_type = st.selectbox("Leave Type", type_names)
                reason = st.text_area("Reason for Leave", height=100)
                
                submit_button = st.form_submit_button("Submit Request")
                
                if submit_button:
                    # Simple validation (better logic needed for day calculation)
                    if start_date >= end_date:
                        st.error("End Date must be after Start Date.")
                    elif start_date < pd.Timestamp.today().date():
                        st.error("Cannot apply for leave in the past.")
                    else:
                        # Logic to calculate days requested would go here
                        days_requested = (end_date - start_date).days + 1
                        
                        if days_requested > user['leave_balance']:
                            st.error(f"Insufficient balance! Requested {days_requested} days, but only {user['leave_balance']} available.")
                        else:
                            db.add_leave_request(user['id'], selected_type, str(start_date), str(end_date), days_requested, reason)
                            st.success("Leave request submitted and pending manager approval.")
                            st.experimental_rerun()

    # --- Leave History ---
    st.subheader("🗓️ My Leave History")
    history_df = db.get_leave_history(user['id'])
    st.dataframe(history_df, use_container_width=True)


def manager_view(user):
    st.title("Manager Review Dashboard 📋")
    
    # --- Pending Requests ---
    st.subheader("Awaiting Your Approval")
    pending_requests = db.get_pending_requests(user['id'])
    
    if pending_requests.empty:
        st.info("No pending requests requiring action.")
    else:
        for index, request in pending_requests.iterrows():
            with st.container(border=True):
                st.markdown(f"**Employee:** {request['username']} | **Type:** {request['leave_type_name']} | **Dates:** {request['start_date']} to {request['end_date']} ({request['days_requested']} days)")
                st.caption(f"Reason: {request['reason']}")
                
                col_app, col_rej = st.columns(2)
                with col_app:
                    if st.button("✅ Approve", key=f"app_{request['id']}"):
                        db.update_leave_status(request['id'], 'Approved', request['user_id'], request['days_requested'])
                        st.toast("Request Approved!")
                        st.experimental_rerun()
                with col_rej:
                    if st.button("❌ Reject", key=f"rej_{request['id']}"):
                        db.update_leave_status(request['id'], 'Rejected', request['user_id'], 0) # No deduction on rejection
                        st.toast("Request Rejected!")
                        st.experimental_rerun()
    
    # --- Employees History ---
    st.subheader("Managed Employees' Leave History")
    managed_history = db.get_managed_employees_history(user['id'])
    st.dataframe(managed_history, use_container_width=True)


def hr_view(user):
    st.title("HR Administration Dashboard ⚙️")
    
    st.subheader("System Overview")
    
    # Display overall usage (Placeholder for chart)
    all_requests = db.get_all_leave_requests()
    if not all_requests.empty:
        st.subheader("All Leave Requests")
        st.dataframe(all_requests, use_container_width=True)
        
        # Simple summary chart
        st.bar_chart(all_requests['status'].value_counts())
    else:
        st.info("No leave requests in the system.")


# --- Main Application Logic ---

if 'logged_in' not in st.session_state:
    st.session_state['logged_in'] = False
    st.session_state['user'] = None

# Sidebar always shows the project name and logout button if logged in
with st.sidebar:
    st.image("https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcQh71D3692_i0j_M8x3d_pT-zG_kY07FqF_qA&s", use_column_width=True) # 
    st.title("LMS Dashboard")
    if st.session_state['logged_in']:
        st.markdown(f"Logged in as: **{st.session_state['user']['role']}**")
        st.button("Logout", on_click=lambda: st.session_state.clear())


if st.session_state['logged_in']:
    user = st.session_state['user']
    
    # Route based on role
    if user['role'] == 'Employee':
        employee_view(user)
    elif user['role'] == 'Manager':
        manager_view(user)
    elif user['role'] == 'HR':
        hr_view(user)
    else:
        st.error("Unknown user role.")

else:
    # --- Login Form ---
    st.title("Leave Management System")
    st.subheader("Please Login to Continue")
    
    col_main, col_spacer = st.columns([1, 2])
    with col_main:
        with st.form("login_form"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Login")
            
            if submitted:
                user_data = check_login(username, password)
                if user_data:
                    st.session_state['logged_in'] = True
                    st.session_state['user'] = user_data
                    st.experimental_rerun()
                else:
                    st.error("Invalid Username or Password")