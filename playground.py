import os
from datetime import datetime
import pandas as pd
import streamlit as st
import yfinance as yf
import time
import altair as alt
from dotenv import load_dotenv
from financial_agent import build_financial_agents

load_dotenv()
st.set_page_config(page_title="Analytix Camp | Financial Agent Lab", page_icon="📈", layout="wide")


@st.cache_data(ttl=900, show_spinner=False)
def load_prices(ticker, period):
    prices = yf.Ticker(ticker).history(period=period, interval="1d", auto_adjust=False)
    if prices.empty:
        return pd.DataFrame()
    return prices[["Close", "Volume"]].dropna(subset=["Close"])

def run_with_retry(agent, prompt, tries=3):
    for attempt in range(tries):
        try:
            response = agent.run(prompt)
            text = str(getattr(response, "content", "") or "").lower()
            if "rate limit" not in text and "rate_limit" not in text:
                return response
        except Exception as error:
            if "rate" not in str(error).lower():
                raise
        if attempt < tries - 1:
            st.toast("Groq limit reached. Waiting 20 seconds, then trying again...")
            time.sleep(20)
    raise RuntimeError("Groq rate limit is still active. Please wait 1 minute and try again.")

st.title("📈 Financial Agent Lab")
st.caption("M_Yaseen | Phidata concepts, implemented with modern Agno")
st.info("Two specialist agents + one coordinator | DuckDuckGo news + Yahoo Finance data | Groq LLM")

with st.sidebar:
    st.header("Mission Control")
    user_key = st.text_input("Groq API key (optional)", type="password", placeholder="Leave empty to use the app's key")
    api_key = user_key or os.getenv("GROQ_API_KEY", "")
    model_id = st.selectbox("Model", ["openai/gpt-oss-20b", "openai/gpt-oss-120b"], index=0)
    ticker = st.text_input("Company ticker (e.g. NVDA, AAPL, TSLA)", value="NVDA").strip().upper() or "NVDA"
    mode = st.radio("Who should answer?", ["Team: News + Finance", "Stock specialist", "News specialist"], index=0)
    period = st.selectbox("Chart history", ["1mo", "3mo", "6mo", "1y"], index=1)
    st.caption("A ticker is a short market symbol. This is an educational, read-only research tool.")
    if st.button("Clear AI result", use_container_width=True):
        st.session_state.pop("agent_result", None)
        st.rerun()

quick_prompts = {
    "Company overview": "Explain the company's business and latest available stock metrics in simple words.",
    "Price and fundamentals": "Explain recent price action, available valuation metrics and two key financial risks.",
    "News and risks": "Find recent relevant news and explain potential positive and negative implications, with sources.",
    "Analyst expectations": "Summarize available analyst recommendations, explain what they mean, and explain uncertainty.",
}

report_tab, chart_tab, evidence_tab, learn_tab = st.tabs([
    "🧠 Ask the Agents", "📊 Market Chart", "🔍 Actual Agent Activity", "🎓 How the System Works"
])

with report_tab:
    st.subheader("Ask a financial research question")
    mission = st.selectbox("Quick question", list(quick_prompts), index=0)
    custom = st.text_area("Or write your own question", placeholder="What does the P/E ratio mean for this company?", height=95)
    query = custom.strip() or quick_prompts[mission]
    st.caption(f"Research subject: {ticker} | Mode: {mode}. Responses may be delayed, missing, or inaccurate.")
    if st.button("🚀 Run Financial Research", type="primary", use_container_width=True):
        if not api_key:
            st.error("Enter your Groq API key in the sidebar or a private .env file.")
        else:
            try:
                os.environ["GROQ_API_KEY"] = api_key
                news_agent, stock_agent, finance_team = build_financial_agents(model_id)
                selected = finance_team if mode.startswith("Team") else stock_agent if mode == "Stock specialist" else news_agent
                prompt = f"Company ticker: {ticker}. Research question: {query}"
                with st.spinner("Running real agent tool calls and preparing the response..."):
                    response = run_with_retry(selected, prompt)
                member_runs = list(getattr(response, "member_responses", None) or [])
                if not member_runs:
                    member_runs = [response]
                activity = []
                for run in member_runs:
                    tools = []
                    for tool in (getattr(run, "tools", None) or []):
                        tools.append({
                            "tool": str(getattr(tool, "tool_name", "Unknown tool")),
                            "arguments": str(getattr(tool, "tool_args", ""))[:1200],
                            "result_preview": str(getattr(tool, "result", ""))[:3500],
                        })
                    activity.append({
                        "agent": getattr(run, "agent_name", None) or mode,
                        "answer": str(getattr(run, "content", "") or ""),
                        "tools": tools,
                    })
                st.session_state.agent_result = {
                    "ticker": ticker,
                    "mode": mode,
                    "model": model_id,
                    "answer": str(getattr(response, "content", "") or "No answer was returned."),
                    "activity": activity,
                    "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
                }
            except Exception as error:
                st.error(f"Agent run failed: {error}")
                st.info("Check your Groq key/model, network, quota and external finance/news tool availability.")
    result = st.session_state.get("agent_result")
    if result:
        st.divider()
        st.caption(f"Last successful run: {result['generated_at']} | {result['ticker']} | {result['mode']}")
        st.markdown(result["answer"])
        st.download_button("Download research note (.md)", result["answer"], f"{result['ticker']}_research_note.md", "text/markdown")
        st.warning("Educational demonstration only. Verify market data and original sources before making any investment decision.")

with chart_tab:
    st.subheader("Independent market-data chart")
    st.caption("This chart calls Yahoo Finance through Python. It is not a chart invented by the LLM or evidence that the agent used a tool.")
    if st.button("Load / Refresh Price History", use_container_width=True):
        load_prices.clear()
        st.session_state.chart_selection = (ticker, period)
    if st.session_state.get("chart_selection") != (ticker, period):
        st.info("Click Load / Refresh Price History to request actual market data.")
    else:
        try:
            with st.spinner("Reading available historical prices..."):
                prices = load_prices(ticker, period)
            if prices.empty:
                st.warning("No historical prices were returned for the selected ticker and period.")
            else:
                first = float(prices["Close"].iloc[0])
                last = float(prices["Close"].iloc[-1])
                period_change = (last / first - 1) * 100 if first else 0.0
                currency = "USD" if ticker in {"NVDA", "AAPL", "MSFT", "GOOGL", "AMZN", "TSLA"} else "Check source"
                left, middle, right = st.columns(3)
                left.metric("Latest available daily close", f"{currency} {last:,.2f}")
                middle.metric("Selected-window change", f"{period_change:+.2f}%")
                right.metric("Last bar date", prices.index[-1].strftime("%Y-%m-%d"))
                chart_data = prices[["Close"]].reset_index()
                chart_data = prices[["Close"]].reset_index()
                chart_data.columns = ["Date", "Close"]
                st.altair_chart(
                    alt.Chart(chart_data).mark_line().encode(
                        x="Date:T",
                        y=alt.Y("Close:Q", scale=alt.Scale(zero=False)),
                    ).properties(height=340),
                    use_container_width=True,
                )
                with st.expander("Show last 12 historical rows"):
                    st.dataframe(prices.tail(12), use_container_width=True)
                st.caption("Daily bar may be provisional during a trading session. Values may be stale or adjusted by the provider. Verify before using them.")
        except Exception as error:
            st.warning(f"Yahoo Finance was unavailable: {error}")

with evidence_tab:
    st.subheader("Actual tool usage and member outputs")
    result = st.session_state.get("agent_result")
    if not result:
        st.info("Run a research question first. Only actual returned agent outputs are displayed here.")
    else:
        for index, item in enumerate(result["activity"], start=1):
            with st.expander(f"{index}. {item['agent']} | {len(item['tools'])} reported tool calls", expanded=True):
                st.markdown(item["answer"] or "No separate member summary was available in this response.")
                for tool_number, tool in enumerate(item["tools"], start=1):
                    st.write("Tool:", tool["tool"])
                    st.code(tool["arguments"], language="text")
                    st.text_area("Returned observation (truncated)", tool["result_preview"], height=125, key=f"tool_{index}_{tool_number}")
        st.caption("If no tool calls are listed, no tool-call evidence was exposed by this run. Do not assume external data was fetched.")

with learn_tab:
    st.subheader("How the three-agent research desk works")
    st.code(
        "USER QUESTION\n"
        "      |\n"
        "      v\n"
        "AGNO TEAM COORDINATOR\n"
        "      |\n"
        "      +--> FINANCIAL NEWS RESEARCHER --> DUCKDUCKGO\n"
        "      |\n"
        "      +--> STOCK DATA ANALYST ------> YFINANCE\n"
        "      |\n"
        "      v\n"
        "SOURCE-BASED RESEARCH SUMMARY\n"
        "      |\n"
        "      v\n"
        "HUMAN SOURCE AND RISK REVIEW",
        language="text",
    )
    st.markdown("**Phidata → Agno:** The project from the uploaded files used the legacy `phi` package. This class uses its actively maintained successor, `agno`, with `Team` and official toolkits.")
    st.markdown("**Specialists vs team:** A single specialist can research one part. Team mode broadcasts to both specialists and the leader synthesizes their results.")
    st.markdown("**Financial vocabulary:** **Price** is a market quote; **P/E** compares share price with earnings per share; **analyst recommendation** is an opinion, not a promise; **risk** means possible uncertainty or loss.")
    st.markdown("**Learning next:** AgentOS, authorization, evaluation, tracing, reliable source checking, market-data licensing, scheduled reports and human approvals.")
    st.warning("No actual orders, trades or portfolio transactions are performed by this classroom application.")

st.divider()
st.caption("M_Yaseen | Agno + Groq + Yahoo Finance + DuckDuckGo | For supervised learning and research only")
st.divider()
st.subheader("✅ Independent Data Check")
st.caption("Python (not the AI) reads Yahoo Finance and recomputes P/E, so you can compare it with the AI answer.")


@st.cache_data(ttl=900, show_spinner=False)
def load_facts(symbol):
    info = yf.Ticker(symbol).info
    return {
        "price": info.get("currentPrice") or info.get("regularMarketPrice"),
        "eps": info.get("trailingEps"),
        "reported_pe": info.get("trailingPE"),
    }


if st.button("Run Data Check", use_container_width=True):
    try:
        facts = load_facts(ticker)
        price, eps, reported = facts["price"], facts["eps"], facts["reported_pe"]
        if price and eps and eps > 0:
            computed = price / eps
            col1, col2, col3 = st.columns(3)
            col1.metric("Price (USD)", f"{price:,.2f}")
            col2.metric("EPS (USD)", f"{eps:,.2f}")
            col3.metric("P/E = price ÷ EPS", f"{computed:,.1f}")
            if reported and abs(reported - computed) / computed > 0.10:
                st.warning(f"Yahoo reports P/E {reported:,.1f}, but price ÷ EPS gives {computed:,.1f}. Be careful with this number.")
            else:
                st.success("The P/E matches price ÷ EPS. Compare it with the number in the AI answer above.")
        else:
            st.info("Price or EPS is missing, so P/E cannot be checked.")
    except Exception as error:
        st.warning(f"Data check failed: {error}")