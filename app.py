"""RoleMind Streamlit entry point."""
import streamlit as st
from ui import main
from ui_components import install_styles

st.set_page_config(page_title="RoleMind · Career workspace", page_icon=":material/work_outline:", layout="wide",
                   initial_sidebar_state="expanded")
install_styles()
try:
    main()
except Exception:
    st.error("RoleMind could not load this view. Please try again or check your local configuration.")

