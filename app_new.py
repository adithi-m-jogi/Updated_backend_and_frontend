from flask import Flask, request, render_template
from advisor import get_financial_advice
import os
import google.generativeai as genai
from dotenv import load_dotenv
from markdown import markdown
from crop_price import predict_price
from exp_budget import FarmerExpenseTracker

tracker = FarmerExpenseTracker()

app = Flask(__name__)

load_dotenv()
genai.configure(api_key=os.getenv("GOOGLE_API_KEY"))

risk_term_mapping = {
    "conservative": "low risk, focused on safety and essential needs",
    "moderate": "balanced risk, some growth and some stability",
    "aggressive": "high risk, focused on expansion and profit"
}

investment_term_mapping = {
    "short": "less than 5 years",
    "medium": "between 5 and 10 years",
    "long": "more than 10 years"
}


@app.route('/')
def homepage():
    return render_template("home.html")

def get_financial_advice(risk_profile, investment_term, initial_amount, monthly_saving, language):
    try:
        initial_amount = float(initial_amount)
        monthly_saving = float(monthly_saving)

        # Language instruction
        if language == "kannada":
            lang_instruction = "Generate the entire financial advice in Kannada. Avoid English except for numbers."
        else:
            lang_instruction = "Generate the entire financial advice in English."

        prompt = f"""
You are a rural financial advisor for Indian farmers.

{lang_instruction}

Provide detailed financial advice based on:
- Risk Profile: {risk_profile} ({risk_term_mapping[risk_profile]})
- Term: {investment_term} ({investment_term_mapping[investment_term]})
- Initial Amount: ₹{initial_amount}
- Monthly Saving: ₹{monthly_saving}

Do NOT return JSON.
Return a full explanation, portfolio breakdown, tables, and reasoning in clean Markdown format.
"""

        model = genai.GenerativeModel("gemini-2.0-flash")
        response = model.generate_content(prompt)

        return {"raw_output": response.text.strip()}

    except Exception as e:
        return {"error": str(e)}


@app.route("/financial-advice", methods=["GET", "POST"])
def index():
    formatted_output = None
    result = None

    if request.method == "POST":
        risk_profile = request.form.get("risk_profile")
        investment_term = request.form.get("investment_term")
        initial_amount = request.form.get("initial_amount")
        monthly_saving = request.form.get("monthly_saving")
        language = request.form.get("language")  # New

        result = get_financial_advice(
            risk_profile,
            investment_term,
            initial_amount,
            monthly_saving,
            language
        )

        if "raw_output" in result:
            formatted_output = markdown(
                result["raw_output"],
                extensions=["extra", "tables", "sane_lists"]
            )

    return render_template("financial_combined.html", result=result, formatted_output=formatted_output)
########################################################################################################
@app.route("/price-form")
def price_form():
    return render_template("crop_prediction.html")

@app.route("/predict-price", methods=["POST"])
def predict_crop_price_api():
    try:
        data = request.get_json()

        commodity = data.get("crop")
        month = int(data.get("month"))
        year = int(data.get("year"))
        rainfall = float(data.get("rainfall"))

        # Call your existing crop_price.py function
        predicted_index, min_price, max_price, avg_price = predict_price(
            commodity, month, year, rainfall
        )

        return {
            "predicted_index": predicted_index,
            "min_price": min_price,
            "max_price": max_price,
            "avg_price": avg_price
        }

    except Exception as e:
        return {"error": str(e)}
###########################################################################################################

########################################################################################################
# ⭐ EXPENSE TRACKER ROUTES (New)
########################################################################################################

@app.route("/expense-form")
def expense_form():
    return render_template("expense_form.html", categories=tracker.get_categories())

@app.route("/add-expense", methods=["POST"])
def add_expense():
    data = request.get_json()
    name = data.get("name")
    category = data.get("category")
    amount = data.get("amount")
    date = data.get("date")

    result = tracker.add_expense(name, category, amount, date)
    return result

@app.route("/set-budget", methods=["POST"])
def set_budget():
    data = request.get_json()
    amount = data.get("amount")
    return tracker.set_budget(amount)

@app.route("/expense-chart-data")
def expense_chart_data():
    budget = tracker.get_budget()
    summary = tracker.get_summary(budget=budget)

    if "message" in summary:
        return {
            "labels": [],
            "values": [],
            "percentages": [],
            "budget": budget,
            "total_spent": 0,
            "remaining": budget
        }

    labels = list(summary["by_category"].keys())
    values = list(summary["by_category"].values())

    total_spent = summary["total_spent"]
    remaining = summary["remaining"] or 0

    # Avoid division by zero
    percentages = [
        (v / budget * 100) if budget > 0 else 0
        for v in values
    ]

    return {
        "labels": labels,
        "values": values,
        "percentages": percentages,
        "budget": budget,
        "total_spent": total_spent,
        "remaining": remaining
    }

@app.route("/get-categories")
def get_categories():
    return {"categories": tracker.get_categories()}

@app.route("/add-category", methods=["POST"])
def add_category():
    data = request.get_json()
    return tracker.add_category(data.get("category"))

@app.route("/budget-summary-page")
def budget_summary_page():
    return render_template("budget_summary.html")


if __name__ == "__main__":
    app.run(debug=True)