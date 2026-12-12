import sqlite3
from datetime import date
from pathlib import Path

import requests
import streamlit as st

# -------------------- PAGE SETTINGS --------------------
st.set_page_config(
    page_title="Travel Expense Tracker",
    page_icon="📍🗺",
    layout="wide"
)

DB_FILE = Path(__file__).with_name("travel_expenses.db")


# -------------------- DATABASE --------------------
def connect_db():
    return sqlite3.connect(DB_FILE)


def create_table():
    with connect_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                purchase_date TEXT NOT NULL,
                item TEXT NOT NULL,
                category TEXT,
                amount_myr REAL NOT NULL,
                notes TEXT
            )
        """)


def add_expense(purchase_date, item, category, amount_myr, notes):
    with connect_db() as conn:
        conn.execute(
            """INSERT INTO expenses
               (purchase_date, item, category, amount_myr, notes)
               VALUES (?, ?, ?, ?, ?)""",
            (purchase_date.isoformat(), item, category, amount_myr, notes)
        )


def get_expenses():
    with connect_db() as conn:
        return conn.execute("""
            SELECT id, purchase_date, item, category, amount_myr, notes
            FROM expenses
            ORDER BY purchase_date DESC, id DESC
        """).fetchall()


def delete_expense(expense_id):
    with connect_db() as conn:
        conn.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))

# -------------------- EXCHANGE RATE --------------------

@st.cache_data(ttl=86400,show_spinner=False)
def get_exchange_rate(currency):
    try:
        url = f"https://open.er-api.com/v6/latest/{currency}"

        response = requests.get(url, timeout=10)
        response.raise_for_status()

        data = response.json()

        if data["result"] == "success":
            rate = data["rates"]["MYR"]
            return rate, data["time_last_update_utc"]

    except (requests.RequestException, ValueError, KeyError):
        pass

    return None, "Rate unavailable"


# -------------------- APP --------------------
create_table()

def load_destinations():
    destinations={}

    destination_path = Path(__file__).with_name("destinations.txt")

    with open(destination_path,'r',encoding="utf-8")as file:
        for line in file:
            line=line.strip()
            if line:
                country, currency = line.split(",")
                destinations[country.strip()]= currency.strip()

    return destinations


destinations=load_destinations()

st.sidebar.title("🗺️🧳ᯓ ✈︎₊˚🎧 Travel")

destination=st.sidebar.selectbox(
    "Choose your destinations",
    list(destinations.keys())
)

currency=destinations[destination]

rate, rate_date = get_exchange_rate(currency)
    
foreign_amount = st.number_input(
    f"Enter amount ({currency})",
    min_value=0.0,
    value=100000.0,
    step=1000.0
)
if rate is not None:
    myr = foreign_amount * rate
    st.metric("Converted amount (MYR)", f"RM {myr:.2f}")
    st.caption(f"1 {currency} = RM {rate:.6f}")
    st.caption(f"Last updated: {rate_date}")

else:
    st.error("Unable to retrieve exchange rate.")

st.divider()

@st.dialog("Confirm deletion")
def confirm_delete(expense_id, item):
    st.write(f'Confirm remove **{item}** ? ')

    col1, col2 = st.columns(2)

    with col1:
        if st.button("Remove!",type="primary"):
            delete_expense(expense_id)
            st.success("Purchase deleted!")
            st.rerun()
    with col2:
        if st.button("Cancel"):
            st.rerun()
            
st.subheader("🛍️ Record Your Purchases")

with st.form("purchase_form"):
    item = st.text_input("Expenses description")
    
    amount = st.number_input(f"Amount {currency}", min_value=0.01, value=10.00)
    
    category = st.selectbox(
        "Category",
        ["Food", "Shopping", "Transport", "Hotel", "Other"]
    )

    submitted = st.form_submit_button("Save Purchase")

    if submitted:
        if item.strip():
            if rate is not None:
                amount_myr= amount * rate
                add_expense(date.today(), item, category, amount_myr, "")
                st.success("Purchase saved!")
                st.rerun()
            else:
                st.error("Exchange rate unavailable")
        else:
            st.error("Please enter an item.")

st.divider()

#Expenses history section
st.subheader("📊 Expense Summary")

expenses = get_expenses()
total = sum(row[4] for row in expenses)

st.metric("Total Spending", f"RM {total:.2f}")

st.subheader("🧾 Purchase History")

if expenses:
    
    #To download expenses history
    csv_data = "Date,Description,Category,Amount (MYR)\n"

    for row in expenses:
        csv_data += f"{row[1]},{row[2]},{row[3]},{row[4]:.2f}\n"

    st.download_button(
        label="📥 Download Expense History",
        data=csv_data,
        file_name="travel_expense_history.csv",
        mime="text/csv"
    )
    
    for row in expenses:
        col1,col2=st.columns([5,1])

        with col1:
            st.write(f"**{row[2]}** — RM {row[4]:.2f} ({row[3]})")
            
        with col2:
            if st.button("🚮",key=f'delete{row[0]}'):
                confirm_delete(row[0],row[2])
                
else:
    st.info("No purchases recorded yet.")
