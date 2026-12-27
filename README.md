# 💸 SpendSense

Upload a CSV of expenses. Gemini sorts them into categories and the app shows where your money goes.

![SpendSense dashboard](dashboard.png)

## Features
- AI categorisation, with backup models if one is busy
- Totals, top category and spending split chart
- Monthly summary with change from last month
- CSV download
- Survival date: predicts when your money runs out
- Price in days: shows what a purchase really costs you
- Can I afford it?: checks before you spend

## Run it
1. `pip install -r requirements.txt`
2. Create a `.env` file with `GEMINI_API_KEY=your_key`
3. `streamlit run app.py`

## Next
Mood based on your runway.