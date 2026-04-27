import streamlit as st

def apply_css():
    st.markdown(
        """
        <style>
        /* 🎨 VARIABLES */
        :root {
            --rojo-purpureo: #d51b5d;
            --picton-blue: #2bbcee;
            --cetacean-blue: #10004F;
        }

        h1, h2, h3, h5, h6 { color: var(--cetacean-blue) !important; }
        label { color: var(--cetacean-blue) !important; font-weight: 600 !important; }

        .sidebar-card-incidente { 
            background: linear-gradient(135deg, var(--rojo-purpureo), #eb3676); 
            padding: 15px; border-radius: 10px; margin-bottom: 10px; box-shadow: 0 4px 6px rgba(0,0,0,0.1); 
        }
        .sidebar-card-mantenimiento { 
            background: linear-gradient(135deg, var(--picton-blue), #4ec8f5); 
            padding: 15px; border-radius: 10px; margin-bottom: 20px; box-shadow: 0 4px 6px rgba(0,0,0,0.1); 
        }
        .sidebar-card-title { margin:0 !important; padding:0 !important; font-size: 1.05rem !important; font-weight: 600 !important; color: white !important; }
        .sidebar-card-val { margin:0 !important; padding:0 !important; font-size: 2.2rem !important; font-weight: bold !important; text-align: right !important; color: white !important; }

        .stat-box { 
            background-color: #f8f9fb; 
            padding: 15px; border-radius: 10px; margin-bottom: 12px; border-left: 6px solid var(--picton-blue);
            box-shadow: 0 2px 4px rgba(0,0,0,0.05);
        }
        .stat-box p { margin: 0 !important; font-size: 0.85rem !important; font-weight: 600 !important; color: var(--cetacean-blue) !important; }
        .stat-box h4 { margin: 5px 0 0 0 !important; font-size: 1.5rem !important; color: var(--rojo-purpureo) !important; font-weight: bold !important; }

        button[data-baseweb="tab"] { margin-right: 15px !important; padding: 10px 25px !important; border-radius: 8px 8px 0 0 !important; }
        button[data-baseweb="tab"] p { color: var(--cetacean-blue) !important; font-weight: 500 !important; }
        button[data-baseweb="tab"][aria-selected="true"] { background-color: rgba(16, 0, 79, 0.08) !important; border-bottom: 3px solid var(--rojo-purpureo) !important; }
        button[data-baseweb="tab"][aria-selected="true"] p { color: var(--rojo-purpureo) !important; font-weight: bold !important; }

        div[data-baseweb="input"] > div, div[data-baseweb="textarea"] > div, div[data-baseweb="select"] > div {
            background-color: #FFFFFF !important; border: 1px solid rgba(16, 0, 79, 0.3) !important; border-radius: 8px !important; 
        }

        div[data-testid="stSidebar"] [data-testid="stNotification"], div[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] { color: var(--cetacean-blue) !important; }
        div[data-testid="stSidebar"] [data-testid="stNotification"] { background-color: rgba(43, 188, 238, 0.1) !important; border: 1px solid var(--picton-blue) !important; }
        </style>
        """, 
        unsafe_allow_html=True
    )
