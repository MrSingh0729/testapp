import streamlit as st

st.set_page_config(page_title="FPY Dashboard", layout="centered")

st.title("🏭 Factory FPY Dashboard")
st.subheader("Choose Mode")

col1, col2, col3, col4 = st.columns(4)

with col1:
    st.page_link("pages/Auto_Data.py", label="⚡ Automatic Data", icon="⏱️")

with col2:
    st.page_link("pages/ndf.py", label="🎯 Project Specific Data", icon="📌")

with col3:
    st.page_link("pages/project_goals.py", label="📊 Multi-Project Goals", icon="📂")

with col4:
    st.page_link("pages/project_top_failures.py", label="📊 Multi-Project Goals", icon="📂")

st.markdown("---")
st.caption("FPY Dashboard - Live and Historical Data")
