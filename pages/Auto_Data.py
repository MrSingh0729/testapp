import streamlit as st
import requests
import pandas as pd
from datetime import datetime
from streamlit_autorefresh import st_autorefresh

# API URLs
BASE_URL = "http://10.61.248.12:8099/mesFactoryReport"
LOGIN_URL = f"{BASE_URL}/validUserInfoByMES"
PROJECT_LIST_URL = f"{BASE_URL}/linePlanQty/queryDayPlanProject"
FPY_URL = f"{BASE_URL}/fpyReport/projectFpyReport"

# Credentials
USER_CODE = "rti02"
PASSWORD = "888888"
LANG_CODE = "en"

# Functions
def get_token():
    payload = {
        "userCode": USER_CODE,
        "password": PASSWORD,
        "langCode": LANG_CODE
    }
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
        "station": ["PCURR", "AUD", "MMI", "RQC2", "ANTWBG", "RQC", "MMI2_All"],
        "stationType": "BE",
        "current": 1,
        "size": 100
    }
    headers = {
        "Content-Type": "application/json",
        "token": token,
        "lang-code": LANG_CODE
    }
    resp = requests.post(FPY_URL, json=payload, headers=headers)
    resp.raise_for_status()
    return resp.json()["data"]["records"]

# Streamlit UI
st.title("⚡ Auto FPY Report")
current_time = datetime.now().strftime("%H:%M")
st.caption(f"Live data from today 08:00 → {current_time}. Updates every 15 minutes.")

try:
    token = get_token()
    projects = get_project_list(token)
    fpy_data = get_fpy(token, projects)

    if not fpy_data:
        st.warning("No current data available.")
    else:
        df = pd.DataFrame(fpy_data)

        # Remove unwanted columns
        columns_to_remove = ['dateRange', 'workOrder', 'lineName']
        df = df.drop(columns=[col for col in columns_to_remove if col in df.columns])

        st.dataframe(df)

except Exception as e:
    st.error(f"Error fetching data: {e}")



# Auto-refresh every 2 minutes
st_autorefresh(interval=15 * 60 * 1000, key="refresh")