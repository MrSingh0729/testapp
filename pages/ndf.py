import streamlit as st
import requests
import pandas as pd
from datetime import datetime, timedelta
# from streamlit_autorefresh import st_autorefresh

# API URLs
BASE_URL = "http://10.61.248.12:8099/mesFactoryReport"
LOGIN_URL = f"{BASE_URL}/validUserInfoByMES"
PROJECT_LIST_URL = f"{BASE_URL}/linePlanQty/queryDayPlanProject"
FPY_URL = f"{BASE_URL}/fpyReport/projectFpyReport"
NTF_DETAIL_URL = f"{BASE_URL}/fpyReport/queryNoFailDetail"
DER_DETAIL_URL = f"{BASE_URL}/fpyReport/queryFailDetail"

# Credentials
USER_CODE = "rti02"
PASSWORD = "888888"
LANG_CODE = "en"

# Goals for stations
NTF_GOALS = {
    "PCURR": 0.50, "AUD": 1.50, "ANTWBG": 2.00
}
DER_GOALS = {
    "RQC": 1.20, "RQC2": 0.10, "MMI1": 0.35, "MMI2": 0.50, "ANTWBG": 0.70, "AUD": 0.70
}

# ---------------------- API FUNCTIONS ----------------------

def get_token():
    payload = {"userCode": USER_CODE, "password": PASSWORD, "langCode": LANG_CODE}
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    resp = requests.post(LOGIN_URL, json=payload, headers=headers)
    resp.raise_for_status()
    data = resp.json()
    if data.get("message", "").lower().startswith("successful"):
        return data["data"]
    else:
        raise Exception(f"Login failed: {data}")

def get_running_projects(token):
    today = datetime.now().strftime("%Y-%m-%d")
    headers = {"token": token, "lang-code": LANG_CODE}
    params = {"stationType": "BE", "startDate": today, "endDate": today}
    resp = requests.get(PROJECT_LIST_URL, headers=headers, params=params)
    resp.raise_for_status()
    data = resp.json()
    return data.get("data", [])

def get_fpy(token, projects):
    now = datetime.now()
    start = now.replace(hour=8, minute=0, second=0, microsecond=0)
    payload = {
        "startDate": start.strftime("%Y-%m-%d %H:%M:%S"),
        "endDate": now.strftime("%Y-%m-%d %H:%M:%S"),
        "projects": projects,
        "station": ["PCURR", "AUD", "ANTWBG", "RQC", "RQC2", "MMI", "MMI2_All"],
        "stationType": "BE",
        "current": 1, "size": 100
    }
    headers = {"Content-Type": "application/json", "token": token, "lang-code": LANG_CODE}
    resp = requests.post(FPY_URL, json=payload, headers=headers)
    resp.raise_for_status()
    return resp.json()["data"]["records"]

def get_station_ntf_details(token, project, station):
    now = datetime.now()
    start = now.replace(hour=8, minute=0, second=0, microsecond=0)
    params = {
        "startDate": start.strftime("%Y-%m-%d %H:%M:%S"),
        "endDate": now.strftime("%Y-%m-%d %H:%M:%S"),
        "project": project,
        "stationName": station,
        "stationType": "BE",
        "workOrder": "",
        "lineName": "",
        "current": 1,
        "size": 1000
    }
    headers = {"token": token, "lang-code": LANG_CODE}
    resp = requests.get(NTF_DETAIL_URL, headers=headers, params=params)
    resp.raise_for_status()
    return resp.json()["data"]["records"]

def get_station_der_details(token, project, station):
    end_time = datetime.now()
    start_time = end_time - timedelta(days=1)

    params = {
        "startDate": start_time.strftime("%Y-%m-%d %H:%M:%S"),
        "endDate": end_time.strftime("%Y-%m-%d %H:%M:%S"),
        "project": project,
        "stationName": station,
        "stationType": "BE",
        "workOrder": "",
        "lineName": "",
        "current": 1,
        "size": 1000
    }
    headers = {"token": token, "lang-code": LANG_CODE, "Accept": "application/json"}
    resp = requests.get(DER_DETAIL_URL, params=params, headers=headers)
    resp.raise_for_status()
    data = resp.json()

    records = data.get("data", {}).get("records", [])
    if not records:
        return pd.DataFrame(columns=["SN", "Responsibility", "Symptoms"])

    df = pd.DataFrame(records)
    df = df.rename(columns={
        "sn": "SN",
        "responsibilityEnName": "Responsibility",
        "symptomEnName": "Symptoms"
    })
    df = df[["SN", "Responsibility", "Symptoms"]]
    return df

# Helper for top counts
def get_top_n_counts(df, col, n=3):
    if col not in df.columns or df.empty:
        return pd.DataFrame(columns=[col, "Count"])
    counts = df[col].value_counts().head(n).reset_index()
    counts.columns = [col, "Count"]
    return counts

# ---------------------- STREAMLIT UI ----------------------

st.title("🎯 Project-Specific FPY & RTY Goal Check with NTF/DER Details")

if "selected_project" not in st.session_state:
    st.session_state.selected_project = None
if "rty_goal" not in st.session_state:
    st.session_state.rty_goal = 90.0

try:
    token = get_token()
    running_projects = get_running_projects(token)
except Exception as e:
    st.error(f"Error fetching projects list: {e}")
    running_projects = []

col1, col2 = st.columns(2)

with col1:
    if running_projects:
        selected_project = st.selectbox(
            "Select Running Project",
            options=running_projects,
            index=running_projects.index(st.session_state.selected_project) if st.session_state.selected_project in running_projects else 0
        )
    else:
        st.info("No running projects available.")
        selected_project = None

with col2:
    rty_goal_input = st.number_input("Enter RTY Goal (%)", min_value=0.0, max_value=100.0,
                                    value=st.session_state.rty_goal, step=0.1)

if st.button("Set Project") and selected_project:
    st.session_state.selected_project = selected_project
    st.session_state.rty_goal = rty_goal_input
    st.success(f"Project set to: {st.session_state.selected_project}")

if st.session_state.selected_project:
    current_time = datetime.now().strftime("%H:%M")
    st.caption(f"Live data for **{st.session_state.selected_project}** from today 08:00 → {current_time}. Updates every minute.")

    try:
        fpy_data = get_fpy(token, [st.session_state.selected_project])

        if not fpy_data:
            st.warning("No current data available for this project.")
        else:
            df = pd.DataFrame(fpy_data)
            columns_to_remove = ['dateRange', 'workOrder', 'lineName', 'py', 'fpy']
            df = df.drop(columns=[col for col in columns_to_remove if col in df.columns])
            st.dataframe(df)

            if "rty" in df.columns:
                try:
                    actual_rty = float(str(df["rty"].iloc[0]).replace("%", ""))
                    if actual_rty < st.session_state.rty_goal:
                        st.error(f"⚠ RTY Not Meeting Goal — Actual: {actual_rty:.2f}%, Goal: {st.session_state.rty_goal:.2f}%")

                        failed_stations = []
                        for _, row in df.iterrows():
                            station = row.get("station")
                            ntf = float(str(row.get("ntf", "0")).replace("%", "")) if row.get("ntf") else None
                            der = float(str(row.get("der", "0")).replace("%", "")) if row.get("der") else None

                            if station in NTF_GOALS and ntf is not None and ntf > NTF_GOALS[station]:
                                failed_stations.append((station, "NTF", ntf, NTF_GOALS[station]))
                            if station in DER_GOALS and der is not None and der > DER_GOALS[station]:
                                failed_stations.append((station, "DER", der, DER_GOALS[station]))

                        if failed_stations:
                            st.subheader("⚠ Stations Not Meeting NTF/DER Goals")
                            fail_df = pd.DataFrame(failed_stations, columns=["Station", "Metric", "Actual (%)", "Goal (%)"])
                            st.dataframe(fail_df)

                            for station, metric, actual, goal in failed_stations:
                                st.markdown(f"### Station: {station} — Metric: {metric} Failures")
                                st.markdown(f"Actual: {actual:.2f}%, Goal: {goal:.2f}%")

                                if metric == "NTF":
                                    detail_data = get_station_ntf_details(token, st.session_state.selected_project, station)
                                    if detail_data:
                                        detail_df = pd.DataFrame(detail_data)
                                        detail_df = detail_df.rename(columns={
                                            "substation": "Computer Name",
                                            "sn": "SN",
                                            "symptomEnName": "Fault Description"
                                        })
                                        detail_df = detail_df[["SN", "Fault Description", "Computer Name"]]

                                        # Top 3 computers
                                        top_computers = detail_df["Computer Name"].value_counts().head(3)

                                        for comp_name, comp_count in top_computers.items():
                                            st.markdown(f"**Computer: {comp_name} (Count: {comp_count})**")

                                            # Top 3 fault descriptions for this computer
                                            comp_faults = detail_df[detail_df["Computer Name"] == comp_name]
                                            top_faults = comp_faults["Fault Description"].value_counts().head(3).reset_index()
                                            top_faults.columns = ["Fault Description", "Count"]
                                            st.table(top_faults)
                                    else:
                                        st.info(f"No detail records found for {station}.")

                                else:  # DER
                                    detail_df = get_station_der_details(token, st.session_state.selected_project, station)
                                    if not detail_df.empty:
                                        top_symptoms = get_top_n_counts(detail_df, "Symptoms", 3)
                                        top_responsibilities = get_top_n_counts(detail_df, "Responsibility", 3)

                                        st.markdown("**Top 3 Symptoms with Qty**")
                                        st.table(top_symptoms)

                                        st.markdown("**Top 3 Responsibilities with Qty**")
                                        st.table(top_responsibilities)
                                    else:
                                        st.info(f"No DER records found for {station}.")
                        else:
                            st.success("✅ All relevant stations meet their NTF/DER goals.")

                    else:
                        st.success(f"✅ RTY Goal Met — Actual: {actual_rty:.2f}%, Goal: {st.session_state.rty_goal:.2f}%")
                except Exception:
                    st.warning("RTY column format not recognized for comparison.")
            else:
                st.warning("No RTY column found in fetched data.")

    except Exception as e:
        st.error(f"Error fetching data: {e}")

    # st_autorefresh(interval=60 * 1000, key="project_refresh")

else:
    st.info("Please select a project to start fetching data.")
