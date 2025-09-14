from flask import Flask, render_template, request, jsonify, session, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta
import json
import os
import openai
from config import Config

app = Flask(__name__)
app.config.from_object(Config)

# Initialize extensions
db = SQLAlchemy(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# OpenAI configuration
openai.api_key = app.config['OPENAI_API_KEY']

# User model
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(120), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Privacy settings for data access
    assets_access = db.Column(db.Boolean, default=True)
    liabilities_access = db.Column(db.Boolean, default=True)
    transactions_access = db.Column(db.Boolean, default=True)
    epf_access = db.Column(db.Boolean, default=True)
    credit_score_access = db.Column(db.Boolean, default=True)
    investments_access = db.Column(db.Boolean, default=True)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Financial data models
class FinancialData(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    data_type = db.Column(db.String(50), nullable=False)  # assets, liabilities, transactions, etc.
    data = db.Column(db.Text, nullable=False)  # JSON data
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

# Load mock financial data
def load_mock_data():
    try:
        with open('mock_data.json', 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        # Fallback data if file doesn't exist
        return {
            "assets": {
                "cash": 5000,
                "bank_balance": 25000,
                "property_value": 300000,
                "total_assets": 330000
            },
            "liabilities": {
                "credit_card_debt": 2500,
                "personal_loan": 15000,
                "mortgage": 200000,
                "total_liabilities": 217500
            },
            "transactions": [
                {"date": "2024-01-15", "type": "income", "amount": 5000, "description": "Salary", "category": "income"},
                {"date": "2024-01-14", "type": "expense", "amount": 1200, "description": "Rent", "category": "housing"},
                {"date": "2024-01-13", "type": "expense", "amount": 300, "description": "Groceries", "category": "food"}
            ],
            "epf_balance": {
                "employee_contribution": 50000,
                "employer_contribution": 50000,
                "total_balance": 100000,
                "monthly_contribution": 2000
            },
            "credit_score": {
                "score": 750,
                "rating": "Good",
                "last_updated": "2024-01-01"
            },
            "investments": {
                "stocks": [
                    {"symbol": "AAPL", "shares": 10, "current_price": 150, "total_value": 1500}
                ],
                "mutual_funds": [
                    {"name": "Tech Growth Fund", "units": 100, "nav": 25.50, "total_value": 2550}
                ],
                "total_investment_value": 4050
            }
        }

# AI-powered financial insights
def get_ai_insights(query, user_data, accessible_data):
    try:
        # Filter data based on user permissions
        filtered_data = {}
        for category, has_access in accessible_data.items():
            if has_access and category in user_data:
                filtered_data[category] = user_data[category]
        
        # Check if OpenAI API key is configured
        if not app.config['OPENAI_API_KEY'] or app.config['OPENAI_API_KEY'] == 'your-openai-api-key-here':
            return get_fallback_response(query, filtered_data, accessible_data)
        
        prompt = f"""
        You are a personal finance assistant. Based on the following financial data, answer the user's question: "{query}"
        
        Available financial data:
        {json.dumps(filtered_data, indent=2)}
        
        Provide:
        1. A direct answer to their question
        2. Relevant insights and analysis
        3. Actionable recommendations
        4. Keep the response conversational and easy to understand
        
        If the user asks about data they haven't granted access to, politely explain that you need permission to access that information.
        """
        
        response = openai.ChatCompletion.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=500,
            temperature=0.7
        )
        
        return response.choices[0].message.content
    except Exception as e:
        return get_fallback_response(query, filtered_data, accessible_data)

def get_fallback_response(query, filtered_data, accessible_data):
    """AI Finance Assistant - Short, factual responses based on JSON data only"""
    query_lower = query.lower()
    
    # Assets queries
    if "asset" in query_lower or "cash" in query_lower or "bank" in query_lower or "property" in query_lower:
        if 'assets' in filtered_data:
            assets = filtered_data['assets']
            if "total" in query_lower:
                return f"Your total assets are ${assets['total_assets']:,}."
            elif "cash" in query_lower:
                return f"Your cash is ${assets['cash']:,}."
            elif "bank" in query_lower:
                return f"Your bank balance is ${assets['bank_balance']:,}."
            elif "property" in query_lower:
                return f"Your property value is ${assets['property_value']:,}."
            else:
                return f"Assets: Cash ${assets['cash']:,}, Bank ${assets['bank_balance']:,}, Property ${assets['property_value']:,}, Total ${assets['total_assets']:,}."
        else:
            return "The requested information is not available in your financial data."
    
    # Liabilities queries
    elif "liabilit" in query_lower or "debt" in query_lower or "loan" in query_lower or "credit card" in query_lower or "mortgage" in query_lower:
        if 'liabilities' in filtered_data:
            liabilities = filtered_data['liabilities']
            if "total" in query_lower:
                return f"Your total liabilities are ${liabilities['total_liabilities']:,}."
            elif "credit card" in query_lower:
                return f"Your credit card debt is ${liabilities['credit_card_debt']:,}."
            elif "personal loan" in query_lower:
                return f"Your personal loan is ${liabilities['personal_loan']:,}."
            elif "mortgage" in query_lower:
                return f"Your mortgage is ${liabilities['mortgage']:,}."
            else:
                return f"Liabilities: Credit Card ${liabilities['credit_card_debt']:,}, Personal Loan ${liabilities['personal_loan']:,}, Mortgage ${liabilities['mortgage']:,}, Total ${liabilities['total_liabilities']:,}."
        else:
            return "The requested information is not available in your financial data."
    
    # Credit Score queries
    elif "credit score" in query_lower or "credit" in query_lower:
        if 'credit_score' in filtered_data:
            credit = filtered_data['credit_score']
            return f"Your credit score is {credit['score']} ({credit['rating']})."
        else:
            return "The requested information is not available in your financial data."
    
    # EPF Balance queries
    elif "epf" in query_lower or "retirement" in query_lower or "pension" in query_lower:
        if 'epf_balance' in filtered_data:
            epf = filtered_data['epf_balance']
            if "total" in query_lower:
                return f"Your EPF total balance is ${epf['total_balance']:,}."
            elif "contribution" in query_lower:
                return f"Employee contribution: ${epf['employee_contribution']:,}, Employer contribution: ${epf['employer_contribution']:,}."
            else:
                return f"Your EPF balance is ${epf['total_balance']:,}."
        else:
            return "The requested information is not available in your financial data."
    
    # Investment queries
    elif "invest" in query_lower or "portfolio" in query_lower or "stock" in query_lower or "mutual fund" in query_lower:
        if 'investments' in filtered_data:
            investments = filtered_data['investments']
            if "total" in query_lower:
                return f"Your total investment value is ${investments['total_investment_value']:,}."
            elif "gain" in query_lower or "loss" in query_lower:
                return f"Your investment gain/loss is ${investments['total_gain_loss']:,}."
            else:
                return f"Your total investment value is ${investments['total_investment_value']:,}."
        else:
            return "The requested information is not available in your financial data."
    
    # Transaction queries
    elif "transaction" in query_lower or "spend" in query_lower or "expense" in query_lower or "income" in query_lower:
        if 'transactions' in filtered_data:
            transactions = filtered_data['transactions']
            if "total" in query_lower and "expense" in query_lower:
                total_expenses = sum(t['amount'] for t in transactions if t['type'] == 'expense')
                return f"Your total expenses are ${total_expenses:,}."
            elif "total" in query_lower and "income" in query_lower:
                total_income = sum(t['amount'] for t in transactions if t['type'] == 'income')
                return f"Your total income is ${total_income:,}."
            else:
                total_expenses = sum(t['amount'] for t in transactions if t['type'] == 'expense')
                total_income = sum(t['amount'] for t in transactions if t['type'] == 'income')
                return f"Your total income is ${total_income:,} and total expenses are ${total_expenses:,}."
        else:
            return "The requested information is not available in your financial data."
    
    # Net worth queries
    elif "net worth" in query_lower or "worth" in query_lower:
        if 'assets' in filtered_data and 'liabilities' in filtered_data:
            net_worth = filtered_data['assets']['total_assets'] - filtered_data['liabilities']['total_liabilities']
            return f"Your net worth is ${net_worth:,}."
        else:
            return "The requested information is not available in your financial data."
    
    # Budget queries
    elif "budget" in query_lower or "monthly" in query_lower:
        if 'budget' in filtered_data:
            budget = filtered_data['budget']
            if "income" in query_lower:
                return f"Your monthly income is ${budget['monthly_income']:,}."
            elif "expense" in query_lower:
                return f"Your monthly expenses are ${budget['total_budgeted_expenses']:,}."
            else:
                return f"Monthly income: ${budget['monthly_income']:,}, Monthly expenses: ${budget['total_budgeted_expenses']:,}."
        else:
            return "The requested information is not available in your financial data."
    
    # Vacation affordability (simplified)
    elif "vacation" in query_lower and "afford" in query_lower:
        if 'assets' in filtered_data and 'budget' in filtered_data:
            liquid_funds = filtered_data['assets']['cash'] + filtered_data['assets']['bank_balance']
            monthly_surplus = filtered_data['budget']['monthly_income'] - filtered_data['budget']['total_budgeted_expenses']
            return f"Yes, you can afford a vacation. You have ${liquid_funds:,} in liquid funds and ${monthly_surplus:,} monthly surplus."
        else:
            return "The requested information is not available in your financial data."
    
    else:
        return "I can help you with questions about your assets, liabilities, credit score, EPF balance, investments, transactions, or net worth. What would you like to know?"

# Routes
@app.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return render_template('index.html')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        
        # Check if user already exists
        if User.query.filter_by(username=username).first():
            flash('Username already exists')
            return render_template('signup.html')
        
        if User.query.filter_by(email=email).first():
            flash('Email already exists')
            return render_template('signup.html')
        
        # Create new user
        user = User(
            username=username,
            email=email,
            password_hash=generate_password_hash(password)
        )
        db.session.add(user)
        db.session.commit()
        
        # Load mock data for the user
        mock_data = load_mock_data()
        for data_type, data in mock_data.items():
            financial_data = FinancialData(
                user_id=user.id,
                data_type=data_type,
                data=json.dumps(data)
            )
            db.session.add(financial_data)
        db.session.commit()
        
        login_user(user)
        return redirect(url_for('dashboard'))
    
    return render_template('signup.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        user = User.query.filter_by(username=username).first()
        
        if user and check_password_hash(user.password_hash, password):
            login_user(user)
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid username or password')
    
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

@app.route('/dashboard')
@login_required
def dashboard():
    # Get user's financial data
    financial_data = {}
    for data in FinancialData.query.filter_by(user_id=current_user.id).all():
        financial_data[data.data_type] = json.loads(data.data)
    
    # Get user's privacy settings
    accessible_data = {
        'assets': current_user.assets_access,
        'liabilities': current_user.liabilities_access,
        'transactions': current_user.transactions_access,
        'epf_balance': current_user.epf_access,
        'credit_score': current_user.credit_score_access,
        'investments': current_user.investments_access
    }
    
    return render_template('dashboard.html', 
                         financial_data=financial_data, 
                         accessible_data=accessible_data)

@app.route('/chat', methods=['POST'])
@login_required
def chat():
    query = request.json.get('query')
    
    # Get user's financial data
    financial_data = {}
    for data in FinancialData.query.filter_by(user_id=current_user.id).all():
        financial_data[data.data_type] = json.loads(data.data)
    
    # Get user's privacy settings
    accessible_data = {
        'assets': current_user.assets_access,
        'liabilities': current_user.liabilities_access,
        'transactions': current_user.transactions_access,
        'epf_balance': current_user.epf_access,
        'credit_score': current_user.credit_score_access,
        'investments': current_user.investments_access
    }
    
    # Get AI response
    response = get_ai_insights(query, financial_data, accessible_data)
    
    return jsonify({'response': response})

@app.route('/privacy_settings', methods=['GET', 'POST'])
@login_required
def privacy_settings():
    if request.method == 'POST':
        current_user.assets_access = 'assets' in request.form
        current_user.liabilities_access = 'liabilities' in request.form
        current_user.transactions_access = 'transactions' in request.form
        current_user.epf_access = 'epf_balance' in request.form
        current_user.credit_score_access = 'credit_score' in request.form
        current_user.investments_access = 'investments' in request.form
        
        db.session.commit()
        flash('Privacy settings updated successfully!')
        return redirect(url_for('privacy_settings'))
    
    return render_template('privacy_settings.html')

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)
