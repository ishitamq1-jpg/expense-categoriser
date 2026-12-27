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
from datetime import timedelta

st.divider()
st.subheader("⏳ Will my money last?")

dated = data.assign(day=pd.to_datetime(data["date"], errors="coerce")).dropna(subset=["day"])

allowance = st.number_input("Money for this month (₹)", min_value=0, value=5000, step=500)
today = st.date_input("Calculate as of", value=dated["day"].max().date())

month = dated[(dated["day"].dt.year == today.year)
              & (dated["day"].dt.month == today.month)
              & (dated["day"].dt.day <= today.day)]

one_time = st.multiselect(
    "One-time payments (not daily habits)",
    month["description"].unique(),
    default=month[month["category"] == "Bills"]["description"].unique(),
)

left = allowance - month["amount"].sum()
daily = month[~month["description"].isin(one_time)]["amount"].sum() / today.day
month_end = (pd.Timestamp(today) + pd.offsets.MonthEnd(0)).date()
days_to_go = (month_end - today).days

if left <= 0:
    st.error("🆘 This month's money is already used up.")
    st.stop()
if daily == 0:
    st.info("No daily spending found for this month yet.")
    st.stop()

# 1. Survival date
if left / daily >= days_to_go:
    st.success(f"You'll make it, with about ₹{left - daily * days_to_go:,.0f} to spare.")
else:
    runout = today + timedelta(days=int(left / daily))
    st.warning(f"At this pace, your money runs out on **{runout:%d %B}**.")

a, b, c = st.columns(3)
a.metric("Money left", f"₹{left:,.0f}", border=True)
b.metric("You spend per day", f"₹{daily:,.0f}", border=True)
c.metric("Safe to spend per day", f"₹{left / max(days_to_go, 1):,.0f}", border=True)

# 2. Price in days
st.subheader("📆 Price in days")
item = st.selectbox(
    "Pick an expense", month.index,
    format_func=lambda i: f"{month.at[i, 'description']} (₹{month.at[i, 'amount']:,.0f})",
)
st.write(f"That cost you **{month.at[item, 'amount'] / daily:.1f} days** of normal spending.")

# 3. Can I afford it?
st.subheader("🤔 Can I afford it?")
price = st.number_input("Price of the thing you want (₹)", min_value=0, value=800, step=100)

if price > left:
    st.error(f"Not this month. You're ₹{price - left:,.0f} short.")
elif (left - price) / daily >= days_to_go:
    st.success("Yes! You'll still reach month-end.")
else:
    runout = today + timedelta(days=int((left - price) / daily))
    st.warning(f"You can, but your money will run out on **{runout:%d %B}**, "
               f"{price / daily:.1f} days sooner than without it.")       