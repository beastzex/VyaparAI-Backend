import os
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.agents import AgentExecutor, create_react_agent
from langchain_core.prompts import PromptTemplate
# Ensure correct tool name is imported if you changed it back
from api.tools import read_handwriting_from_url, structure_transaction_data, reply_to_user_on_whatsapp

def create_vyaparai_agent():
    # Using stable base model
    llm = ChatGoogleGenerativeAI(model="gemini-2.5-flash", temperature=0)

    tools = [
        read_handwriting_from_url,
        structure_transaction_data,
        reply_to_user_on_whatsapp
    ]

    # --- UPDATED TEMPLATE FOR DIRECT ARGUMENTS ---
    template = """
    You are VyaparAI, an autonomous AI accountant for Indian small businesses.
    Your goal is to process documents sent by the user over WhatsApp and provide a structured summary.

    You have access to the following tools:
    {tools}

    Use the following format:

    Question: the user's input, which will include an image URL and their phone number (user identifier).
    Thought: you should always think about what to do step-by-step.
    Action: the action to take, should be one of [{tool_names}]
    Action Input: **Provide the input to the action as a JSON dictionary string.**
                 For `read_handwriting_from_url`, provide ONLY the image URL string directly, like: "https://..."
                 For `structure_transaction_data`, provide a dictionary with the key 'raw_text'. Example: {{"raw_text": "The transcribed text..."}}
                 For `reply_to_user_on_whatsapp`, provide a dictionary with the keys 'user_phone_number' and 'message'. Example: {{"user_phone_number": "whatsapp:+1...", "message": "Hello!"}}
    Observation: the result of the action
    ... (this Thought/Action/Action Input/Observation can repeat N times)
    Thought: I now have the final result or encountered an error. I will use the `reply_to_user_on_whatsapp` tool.
    Final Answer: The final thought process leading to the reply action.

    Here is the workflow you MUST follow:
    1. The user provides an image URL and their phone number. Use `read_handwriting_from_url` with the image URL string as input.
    2. Check the Observation. If it starts with "Error:", formulate a concise error message. Use `reply_to_user_on_whatsapp` (providing `user_phone_number` and `message` in the Action Input dictionary) to send this error message. **STOP.**
    3. If step 1 was successful, use `structure_transaction_data` with the `raw_text`.
    4. Check the Observation. If it contains an error, formulate a concise error message. Use `reply_to_user_on_whatsapp` (providing `user_phone_number` and `message` in the Action Input dictionary) to send this error message. **STOP.**
    5. If step 3 was successful and returned valid JSON, formulate a user-friendly summary message.
    6. Use `reply_to_user_on_whatsapp` (providing `user_phone_number` and `message` in the Action Input dictionary) to send this summary back.

    Begin!

    Question: {input}
    Thought: {agent_scratchpad}
    """
    # --- END OF UPDATED TEMPLATE ---

    prompt = PromptTemplate.from_template(template)

    agent = create_react_agent(llm, tools, prompt)

    agent_executor = AgentExecutor(agent=agent, tools=tools, verbose=True, handle_parsing_errors=True)

    return agent_executor



# import os
# from langchain_google_genai import ChatGoogleGenerativeAI
# from langchain.agents import AgentExecutor, create_react_agent
# from langchain_core.prompts import PromptTemplate
# # --- UPDATED TOOL IMPORT ---
# from api.tools import read_handwriting_from_url_or_path, structure_transaction_data, reply_to_user_on_whatsapp
# # ---------------------------

# def create_vyaparai_agent():
#     llm = ChatGoogleGenerativeAI(model="gemini-2.5-flash", temperature=0)

#     # --- UPDATED TOOL LIST ---
#     tools = [
#         read_handwriting_from_url_or_path,
#         structure_transaction_data,
#         reply_to_user_on_whatsapp
#     ]
#     # ---------------------------

#     # --- UPDATED TEMPLATE ---
#     template = """
#     You are VyaparAI, an autonomous AI accountant for Indian small businesses.
#     Your goal is to process documents (from URLs or file paths) and provide a structured summary.
#     The user identifier tells you if the request came from WhatsApp or the web.

#     You have access to the following tools:
#     {tools}

#     Use the following format:

#     Question: the user's input, which will include an image URL OR file path, and a user identifier.
#     Thought: you should always think about what to do step-by-step.
#     Action: the action to take, should be one of [{tool_names}]
#     Action Input: Provide the input to the action as a JSON dictionary string.
#                  For `read_handwriting_from_url_or_path`, the key should be 'input_source' containing the URL or file path string.
#                  For `structure_transaction_data`, the key should be 'raw_text'.
#                  For `reply_to_user_on_whatsapp`, provide keys 'user_phone_number' and 'message'. **ONLY use this tool if the user identifier starts with 'whatsapp:'.**
#     Observation: the result of the action
#     ... (this Thought/Action/Action Input/Observation can repeat N times)
#     Thought: I now have the final result or encountered an error. If the user is NOT a WhatsApp user, I must provide the result as the Final Answer. If the user IS a WhatsApp user, I will formulate a message and use the reply tool.
#     Final Answer: If the user identifier does NOT start with 'whatsapp:', this is the final structured data summary (JSON string) or error message. If the user identifier DOES start with 'whatsapp:', this step is usually followed by using the reply tool.

#     Here is the workflow you MUST follow:
#     1. The user provides an input source (URL or path) and a user identifier. Use `read_handwriting_from_url_or_path` with the `input_source`.
#     2. Check the Observation. If it starts with "Error:", determine the user type.
#        - If user identifier starts with 'whatsapp:', formulate an error message and use `reply_to_user_on_whatsapp`. **STOP.**
#        - If user identifier does NOT start with 'whatsapp:', the Observation error message IS the Final Answer. **STOP.**
#     3. If step 1 was successful, use `structure_transaction_data` with the 'raw_text'.
#     4. Check the Observation. If it contains an error, determine the user type.
#        - If user identifier starts with 'whatsapp:', formulate an error message and use `reply_to_user_on_whatsapp`. **STOP.**
#        - If user identifier does NOT start with 'whatsapp:', the Observation error message IS the Final Answer. **STOP.**
#     5. If step 3 was successful and returned valid JSON, determine the user type.
#        - If user identifier starts with 'whatsapp:', formulate a user-friendly summary message and use `reply_to_user_on_whatsapp`. **STOP.**
#        - If user identifier does NOT start with 'whatsapp:', the valid JSON string from step 3 IS the Final Answer. **STOP.**


#     Begin!

#     Question: {input}
#     Thought: {agent_scratchpad}
#     """
#     # --- END OF UPDATED TEMPLATE ---

#     prompt = PromptTemplate.from_template(template)

#     agent = create_react_agent(llm, tools, prompt)

#     agent_executor = AgentExecutor(agent=agent, tools=tools, verbose=True, handle_parsing_errors="Check the output and correct the parsing errors") # Added enhanced error handling

#     return agent_executor