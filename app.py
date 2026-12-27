import json
import streamlit as st
import pandas as pd
from dotenv import load_dotenv
from google import genai
from google.genai import types, errors

load_dotenv()
CATEGORIES = ["Food", "Travel", "Bills", "Study", "Entertainment", "Other"]
MODELS = ["gemini-3.5-flash-lite", "gemini-3.8-flash", "gemini-3.1-flash-lite"]

def categorise(descriptions):
    client = genai.Client(http_options=types.HttpOptions(timeout=30000))
    prompt = (
        f"Assign each expense one category from {CATEGORIES}. "
        "Reply with only a JSON object mapping each description "
        f"to its category.\n{json.dumps(descriptions)}"
    )
    for model in MODELS:
        try:
            reply = client.models.generate_content(model=model, contents=prompt)
            text = reply.text
            return json.loads(text[text.find("{"): text.rfind("}") + 1])
        except errors.APIError:
            continue    # busy or unavailable, try the next one
    raise RuntimeError("All models are busy. Try again in a few minutes.")

import plotly.express as px

st.set_page_config(page_title="SpendSense", page_icon="💸", layout="wide")

st.title("💸 SpendSense")
st.caption("Upload your expenses and see where your money goes.")

with st.sidebar:
    st.header("Your data")
    file = st.file_uploader("Upload a CSV", type="csv")
    st.caption("Columns needed: date, description, amount")

if not file:
    st.info("👈 Upload a CSV from the sidebar to begin.")
    st.stop()

df = pd.read_csv(file)

if st.button("✨ Categorise my expenses", type="primary"):
    try:
        with st.spinner("Sorting your expenses..."):
            result = categorise(df["description"].unique().tolist())
        df["category"] = df["description"].map(result)
        df.loc[~df["category"].isin(CATEGORIES), "category"] = "Other"
        st.session_state["data"] = df      # remember the result
        st.session_state["name"] = file.name
    except Exception as e:
        st.error(f"Something went wrong: {e}")

if st.session_state.get("name") != file.name:
    st.dataframe(df, hide_index=True, width="stretch")
    st.stop()

data = st.session_state["data"]
totals = data.groupby("category", as_index=False)["amount"].sum()
top = totals.loc[totals["amount"].idxmax()]

c1, c2, c3 = st.columns(3)
c1.metric("Total spent", f"₹{data['amount'].sum():,.0f}", border=True)
c2.metric("Top category", top["category"], border=True)
c3.metric("Transactions", len(data), border=True)

left, right = st.columns(2)
with left:
    st.subheader("Spending split")
    st.plotly_chart(px.pie(totals, names="category", values="amount", hole=0.6))
with right:
    st.subheader("Transactions")
    st.dataframe(data, hide_index=True, width="stretch")
    st.download_button("⬇️ Download CSV", data.to_csv(index=False),
                       "categorised.csv", "text/csv")
st.divider()
st.subheader("📅 Monthly summary")

monthly = data.assign(
    month=pd.to_datetime(data["date"], errors="coerce").dt.to_period("M")
).dropna(subset=["month"])

if monthly.empty:
    st.warning("No readable dates found. Use the format YYYY-MM-DD.")
    st.stop()

months = sorted(monthly["month"].unique(), reverse=True)
chosen = st.selectbox("Month", months, format_func=lambda m: m.strftime("%B %Y"))

by_cat = monthly[monthly["month"] == chosen].groupby("category")["amount"].sum()
total = by_cat.sum()
previous = monthly[monthly["month"] == chosen - 1]["amount"].sum()
change = f"{(total - previous) / previous:+.0%} vs last month" if previous else None

a, b = st.columns(2)
a.metric("Spent this month", f"₹{total:,.0f}", change, delta_color="inverse", border=True)
b.metric("Biggest category", by_cat.idxmax(), border=True)

if st.button("📝 Write my summary"):
    prompt = (
        f"Write a friendly two-line spending summary in rupees. "
        f"Total: {total}. Last month: {previous or 'no data'}. "
        f"By category:\n{by_cat.to_string()}"
    )
    client = genai.Client(http_options=types.HttpOptions(timeout=30000))
    for model in MODELS:
        try:
            st.info(client.models.generate_content(model=model, contents=prompt).text)
            break
        except errors.APIError:
            continue
    else:
        st.error("All models are busy. Try again shortly.")