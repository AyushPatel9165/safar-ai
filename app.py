import streamlit as st

from core.agent import run_agent

st.set_page_config(page_title="Safar AI", page_icon="✈️")
st.title("Safar AI")

if "messages" not in st.session_state:
    st.session_state.messages = []


def submit_prompt(prompt: str) -> None:
    st.session_state.messages.append({"role": "user", "content": prompt})
    tools_used: list[str] = []
    try:
        with st.spinner("Safar AI is searching options..."):
            clean_history = [
                {"role": m["role"], "content": m["content"]}
                for m in st.session_state.messages
            ]
            answer, _, tools_used = run_agent(clean_history)
    except Exception:
        answer = "Something went wrong. Please try again shortly."
    st.session_state.messages.append(
        {"role": "assistant", "content": answer, "tools_used": tools_used}
    )


with st.sidebar:
    st.header("Try asking")
    examples = [
        "Find flights from Bhopal to Delhi tomorrow",
        "Show trains from Indore to Mumbai day after tomorrow",
        "Find the cheapest option from Bhopal to Pune",
    ]
    for index, example in enumerate(examples):
        if st.button(example, key=f"example_{index}", use_container_width=True):
            st.session_state.pending_prompt = example

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        if message.get("tools_used"):
            with st.expander("Tools used"):
                st.write(", ".join(message["tools_used"]))

pending_prompt = st.session_state.pop("pending_prompt", None)
prompt = pending_prompt or st.chat_input("Where and when would you like to travel?")
if prompt:
    submit_prompt(prompt)
    st.rerun()
