# Financial Agent Lab

A Streamlit app where AI agents research a stock, and Python double-checks the numbers.

## Features
- Two AI agents (news and stock data) plus a team coordinator, built with Agno and Groq
- Actual Agent Activity tab: shows every tool call and what it returned
- Independent Data Check: Python recomputes P/E from price and EPS to catch AI mistakes
- Price chart read directly from Yahoo Finance, for any ticker
- Automatic retry when the Groq rate limit is hit

## Run locally
1. python -m venv venv
2. venv\Scripts\activate
3. pip install -r requirements.txt
4. Create a .env file with: GROQ_API_KEY=your_key_here
5. streamlit run playground.py

## Note
Educational project only. This is not investment advice.

## Author
Muhammad Yaseen Botaj