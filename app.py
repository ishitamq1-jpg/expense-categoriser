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

st.title("Expense Categoriser")
file = st.file_uploader("Upload a CSV", type="csv")

if file:
    df = pd.read_csv(file)
    st.dataframe(df)

    if st.button("Categorise"):
        try:
            result = categorise(df["description"].unique().tolist())
            df["category"] = df["description"].map(result)
            df.loc[~df["category"].isin(CATEGORIES), "category"] = "Other"

            st.dataframe(df)
            st.metric("Total spent", f"₹{df['amount'].sum():,.0f}")
            st.bar_chart(df.groupby("category")["amount"].sum())
        except Exception as e:
            st.error(f"Something went wrong: {e}")