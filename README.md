# Expense Categoriser

Upload a CSV of expenses and Gemini sorts them into categories, with a total and a chart.

![App screenshot](screenshot.png)

## Run it
1. `pip install -r requirements.txt`
2. Create a `.env` file with `GEMINI_API_KEY=your_key`
3. `streamlit run app.py`

## What I handled
Busy models (503 errors): the app tries a backup model.

## Next
Download button, monthly filter, manual category correction.