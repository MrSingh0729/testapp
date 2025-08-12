# pages/project_goals.py

import streamlit as st
import requests
import pandas as pd
from datetime import datetime, timedelta
from streamlit_autorefresh import st_autorefresh

# ---------------- API CONFIG ----------------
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

# Goals for NTF & DER
NTF_GOALS = {"PCURR": 0.50, "AUD": 1.50, "ANTWBG": 2.00}
DER_GOALS = {"RQC": 1.20, "RQC2": 0.10, "MMI1": 0.35, "MMI2": 0.50, "ANTWBG": 0.70, "AUD": 0.70}

# ---------------- API FUNCTIONS ----------------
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

def get_project_list(token):
    today = datetime.now().strftime("%Y-%m-%d")
    headers = {"token": token, "lang-code": LANG_CODE}
    params = {"stationType": "BE", "startDate": today, "endDate": today}
    resp = requests.get(PROJECT_LIST_URL, headers=headers, params=params)
    resp.raise_for_status()
    return resp.json()["data"]

def get_fpy(token, projects):
    now = datetime.now()
    start = now.replace(hour=8, minute=0, second=0, microsecond=0)
    payload = {
        "startDate": start.strftime("%Y-%m-%d %H:%M:%S"),
        "endDate": now.strftime("%Y-%m-%d %H:%M:%S"),
        "projects": projects,
        "station": ["PCURR", "AUD", "ANTWBG", "RQC", "RQC2", "MMI", "MMI2_All"],
        "stationType": "BE",
        "current": 1,
        "size": 100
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
        "size": 50
    }
    headers = {"token": token, "lang-code": LANG_CODE}
    resp = requests.get(NTF_DETAIL_URL, headers=headers, params=params)
    resp.raise_for_status()
    return resp.json()["data"]["records"]

def get_station_der_details(token, project, station):
    """Fetch DER failure details with cleaned, renamed columns."""
    end_time = datetime.now()
    start_time = end_time - timedelta(days=1)  # last 24 hours

    params = {
        "startDate": start_time.strftime("%Y-%m-%d %H:%M:%S"),
        "endDate": end_time.strftime("%Y-%m-%d %H:%M:%S"),
        "project": project,
        "stationName": station,
        "stationType": "BE",
        "workOrder": "",
        "lineName": "",
        "current": 1,
        "size": 50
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

# ---------------- STREAMLIT UI ----------------
st.title("📊 Multi-Project RTY Goal Check & Reports")

try:
    token = get_token()
    projects = get_project_list(token)

    if "included_projects" not in st.session_state:
        st.session_state.included_projects = projects.copy()

    if "goals" not in st.session_state:
        st.session_state.goals = {p: 90.0 for p in projects}

    if not st.session_state.included_projects:
        st.warning("No running projects selected.")
    else:
        st.subheader("Select Goals (Remove Projects if Needed)")

        for project in st.session_state.included_projects.copy():
            col1, col2, col3 = st.columns([3, 2, 1])
            col1.markdown(f"**{project}**")
            st.session_state.goals[project] = col2.number_input(
                label="",
                min_value=0.0,
                max_value=100.0,
                value=st.session_state.goals.get(project, 90.0),
                step=0.1,
                key=f"goal_{project}"
            )
            if col3.button("❌ Remove", key=f"remove_{project}"):
                st.session_state.included_projects.remove(project)
                st.rerun()

        if st.button("Check Goals"):
            now_time = datetime.now().strftime("%H:%M")
            st.caption(f"Live data from today 08:00 → {now_time}. Refresh every 15 minutes.")

            results = {}
            for project in st.session_state.included_projects:
                try:
                    fpy_data = get_fpy(token, [project])
                    if not fpy_data:
                        results[project] = {"status": "No Data"}
                        continue

                    df = pd.DataFrame(fpy_data)
                    actual_rty = float(str(df["rty"].iloc[0]).replace("%", "")) if "rty" in df.columns else None
                    goal = st.session_state.goals[project]

                    if actual_rty is None:
                        results[project] = {"status": "No RTY Column"}
                    elif actual_rty < goal:
                        results[project] = {"status": "Fail", "actual_rty": actual_rty, "df": df}
                    else:
                        results[project] = {"status": "Pass", "actual_rty": actual_rty}

                except Exception as e:
                    results[project] = {"status": f"Error: {e}"}

            for project, res in results.items():
                if res["status"] == "Pass":
                    st.success(f"{project} ✅ Goal Met — Actual: {res['actual_rty']:.2f}% | Goal: {st.session_state.goals[project]:.2f}%")
                elif res["status"] == "Fail":
                    st.error(f"{project} ❌ Goal NOT Met — Actual: {res['actual_rty']:.2f}% | Goal: {st.session_state.goals[project]:.2f}%")

                    with st.expander(f"📂 Detailed NTF/DER Report for {project}"):
                        failed_stations = []
                        for _, row in res["df"].iterrows():
                            station = row.get("station")
                            ntf = float(str(row.get("ntf", "0")).replace("%", "")) if row.get("ntf") else None
                            der = float(str(row.get("der", "0")).replace("%", "")) if row.get("der") else None

                            if station in NTF_GOALS and ntf is not None and ntf > NTF_GOALS[station]:
                                failed_stations.append((station, "NTF", ntf, NTF_GOALS[station]))

                            if station in DER_GOALS and der is not None and der != ntf and der > DER_GOALS[station]:
                                failed_stations.append((station, "DER", der, DER_GOALS[station]))

                        if failed_stations:
                            fail_df = pd.DataFrame(failed_stations, columns=["Station", "Metric", "Actual (%)", "Goal (%)"])
                            st.dataframe(fail_df)

                            for station, metric, actual, goal in failed_stations:
                                st.markdown(f"**Detail for {station} ({metric} Failures)**")
                                if metric == "NTF":
                                    detail_data = get_station_ntf_details(token, project, station)
                                    if detail_data:
                                        detail_df = pd.DataFrame(detail_data)
                                        detail_df = detail_df.drop(columns=["symptom", "symptomCnName"], errors="ignore")
                                        detail_df = detail_df.rename(columns={
                                            "substation": "Computer Name",
                                            "sn": "SN",
                                            "symptomEnName": "Fault Description"
                                        })
                                        col_order = ["SN", "Fault Description", "Computer Name"]
                                        detail_df = detail_df[[col for col in col_order if col in detail_df.columns]]
                                        st.dataframe(detail_df)
                                    else:
                                        st.info(f"No detail records found for {station}.")
                                else:  # DER
                                    detail_df = get_station_der_details(token, project, station)
                                    if not detail_df.empty:
                                        st.dataframe(detail_df)
                                    else:
                                        st.info(f"No DER records found for {station}.")
                        else:
                            st.success("All relevant stations meet their NTF/DER goals.")

                elif res["status"] == "No Data":
                    st.warning(f"{project} — No current data available.")
                else:
                    st.warning(f"{project} — {res['status']}")

except Exception as e:
    st.error(f"Error fetching data: {e}")

# Auto-refresh every 15 minutes
st_autorefresh(interval=15 * 60 * 1000, key="multi_project_refresh")
