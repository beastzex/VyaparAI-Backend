import os
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import HumanMessage
from langchain.tools import tool
from twilio.rest import Client
import requests
import base64
import json
import mimetypes

# Configure Twilio
account_sid = os.getenv("TWILIO_ACCOUNT_SID")
auth_token = os.getenv("TWILIO_AUTH_TOKEN")
twilio_client = Client(account_sid, auth_token)
TWILIO_PHONE_NUMBER = os.getenv("TWILIO_PHONE_NUMBER")

# Using the single, most stable model name
model = ChatGoogleGenerativeAI(model="gemini-2.5-flash", temperature=0)

@tool
def read_handwriting_from_url(image_url: str) -> str:
    """
    Reads and transcribes text (handwritten or printed) from a Twilio Media URL using Gemini Pro Vision.
    Handles authentication required for Twilio URLs. Expects only the image URL string as input.
    """
    print(f"Attempting to download image from: {image_url}")
    if not isinstance(image_url, str) or not image_url.startswith("https://api.twilio.com"):
         print(f"Error: Invalid image_url type or format received. Got type: {type(image_url)}")
         # Attempt recovery if agent sent dict string
         try:
             input_dict = json.loads(image_url.replace("'", "\""))
             image_url = input_dict.get("image_url")
             if not isinstance(image_url, str) or not image_url.startswith("https://api.twilio.com"):
                 raise ValueError("Extracted URL is still invalid")
             print(f"(Recovered) Successfully extracted URL from dictionary string: {image_url}")
         except Exception:
            return "Error: Internal tool error - received invalid image URL format. Expected a string URL."

    try:
        media_response = requests.get(image_url, auth=(account_sid, auth_token))
        print(f"Twilio media request status code: {media_response.status_code}")
        media_response.raise_for_status()
        image_data = media_response.content
        image_mime_type = media_response.headers.get('Content-Type', 'image/jpeg')
        print(f"Image downloaded successfully. Mime type: {image_mime_type}")

        message_content = [
            {
                "type": "text",
                "text": "Transcribe the text from this image accurately. It could be handwritten or printed. Extract all relevant items, quantities, and prices if it looks like a ledger or invoice."
            },
            {
                "type": "image_url",
                "image_url": {
                    "url": f"data:{image_mime_type};base64,{base64.b64encode(image_data).decode()}"
                }
            }
        ]
        message = HumanMessage(content=message_content)

        response = model.invoke([message])
        print("Gemini Vision Response:", response.content)
        return response.content

    except requests.exceptions.RequestException as e:
        print(f"Error downloading/accessing Twilio image: {e}")
        error_details = f"Status code: {e.response.status_code if e.response else 'N/A'}. Response text: {e.response.text if e.response else 'N/A'}"
        print(error_details)
        return f"Error: Could not access the image. {error_details}. Please ensure the URL is correct and accessible."
    except Exception as e:
        print(f"Error in Gemini Vision or processing: {e}")
        return f"Error: Failed to process image. {e}"


@tool
def structure_transaction_data(raw_text: str) -> str:
    """
    Takes raw transcribed text and converts it into a clean, structured JSON format using Gemini Pro.
    """
    if raw_text.startswith("Error:"):
        print("Passing error through structure_transaction_data")
        return raw_text # Pass the error through

    prompt = f"""
    You are an expert data entry clerk. Convert the following unstructured text into a clean JSON object.
    The JSON should have a key 'transactions' which is a list of objects.
    Each object should have keys: 'item_name', 'quantity', and 'price'.
    If a value is not found, use null. If the text does not contain transaction data, return an empty list.

    TEXT:
    ---
    {raw_text}
    ---

    JSON:
    """
    try:
        response = model.invoke(prompt)
        print("Gemini Pro (Structuring) Response:", response.content)
        cleaned_response = response.content.strip().lstrip("```json").rstrip("```")
        try:
            # Validate JSON structure before returning
            json.loads(cleaned_response)
            return cleaned_response
        except json.JSONDecodeError:
             print("Error: LLM structuring response was not valid JSON.")
             # Attempt self-correction (Optional but helpful)
             fix_prompt = f"The following text was supposed to be a valid JSON object following the schema described above, but it's not. Please fix it:\n\n{cleaned_response}\n\nCorrect JSON:"
             fix_response = model.invoke(fix_prompt)
             cleaned_fixed_response = fix_response.content.strip().lstrip("```json").rstrip("```")
             try:
                 json.loads(cleaned_fixed_response)
                 print("Successfully fixed JSON.")
                 return cleaned_fixed_response
             except json.JSONDecodeError:
                 print("Error: LLM failed to fix JSON.")
                 return '{"error": "Failed to structure data into valid JSON after correction attempt."}'
    except Exception as e:
        print(f"Error in Gemini Structuring: {e}")
        return f"Error: Failed to structure data. {e}"


# --- MAJOR UPDATE: Tool now accepts ONE string argument and parses it manually ---
# --- FINAL SIMPLIFIED TOOL: Expects direct dictionary ---
@tool
def reply_to_user_on_whatsapp(user_phone_number: str, message: str) -> str:
    """
    Sends a final confirmation or error message back to the user on WhatsApp.
    Requires the user_phone_number (string, with 'whatsapp:' prefix) and the message (string).
    """
    print(f"Executing reply tool with: phone='{user_phone_number}', message='{message[:50]}...'")

    if not user_phone_number or not message:
         error_msg = "Error: Tool internal error - missing required arguments (phone number or message)."
         print(error_msg)
         return error_msg
    # Ensure phone number format is correct before calling Twilio
    if not isinstance(user_phone_number, str) or not user_phone_number.startswith("whatsapp:+"):
        error_msg = f"Error: Invalid user_phone_number format for WhatsApp reply: '{user_phone_number}'. Must start with 'whatsapp:+'. "
        print(error_msg)
        return error_msg

    try:
        message_body = message
        if len(message_body) > 1600:
            message_body = message_body[:1590] + "... (truncated)"

        print(f"Attempting to send message to {user_phone_number} via Twilio...")

        # --- Add extra try/except specifically around the Twilio call ---
        try:
            message_instance = twilio_client.messages.create(
                from_=TWILIO_PHONE_NUMBER,
                body=message_body,
                to=user_phone_number
            )
            success_msg = f"Successfully sent message to {user_phone_number} (SID: {message_instance.sid})"
            print(success_msg)
            return success_msg
        except Exception as twilio_e:
            # Catch ANY exception during the Twilio call specifically
            print(f"!!! Twilio API call failed: {twilio_e}")
            # Check for known errors and provide specific feedback
            if "Invalid From and To pair" in str(twilio_e) or "21910" in str(twilio_e):
                 error_msg = f"Failed to send message: Configuration Error - Ensure TWILIO_PHONE_NUMBER in .env starts with 'whatsapp:'. Original Twilio error: {twilio_e}"
            elif "not a valid phone number" in str(twilio_e) or "21211" in str(twilio_e):
                 error_msg = f"Failed to send message: Invalid 'To' phone number format received: {user_phone_number}. Ensure it starts with 'whatsapp:+'. Original Twilio error: {twilio_e}"
            elif "Authenticate" in str(twilio_e) or "20003" in str(twilio_e):
                 error_msg = f"Failed to send message: Twilio Authentication Error. Check Account SID/Auth Token in .env. Original Twilio error: {twilio_e}"
            else:
                 error_msg = f"Failed to send message via Twilio: An unexpected error occurred: {twilio_e}"
            print(error_msg) # Log the detailed error
            return error_msg # Return the detailed error to the agent
        # --- End of extra try/except ---

    except Exception as e:
        # Catch errors preparing the message body (less likely)
        print(f"Error preparing Twilio message: {e}")
        return f"Error: Failed to prepare message for sending: {e}"



# import os
# from langchain_google_genai import ChatGoogleGenerativeAI
# from langchain_core.messages import HumanMessage
# from langchain.tools import tool
# from twilio.rest import Client
# import requests
# import base64
# import json
# import mimetypes # To guess mime type from file path

# # Configure Twilio
# account_sid = os.getenv("TWILIO_ACCOUNT_SID")
# auth_token = os.getenv("TWILIO_AUTH_TOKEN")
# twilio_client = Client(account_sid, auth_token)
# TWILIO_PHONE_NUMBER = os.getenv("TWILIO_PHONE_NUMBER")

# # Using the single, most stable model name
# model = ChatGoogleGenerativeAI(model="gemini-2.5-flash", temperature=0)

# @tool
# def read_handwriting_from_url_or_path(input_source: str) -> str:
#     """
#     Reads and transcribes text (handwritten or printed) from either a Twilio Media URL
#     OR a local file path using Gemini Pro Vision.
#     Handles authentication required for Twilio URLs.
#     Expects either the image URL string or the local file path string as input.
#     """
#     print(f"Attempting to process input source: {input_source}")
#     image_data = None
#     image_mime_type = None

#     if not isinstance(input_source, str):
#          print(f"Error: Invalid input_source type received. Got type: {type(input_source)}")
#          return "Error: Internal tool error - received invalid input source type. Expected a string URL or file path."

#     # Check if it's a URL or a local path
#     if input_source.startswith("https://api.twilio.com"):
#         # --- Handle Twilio URL ---
#         print("Input identified as Twilio URL.")
#         try:
#             media_response = requests.get(input_source, auth=(account_sid, auth_token))
#             print(f"Twilio media request status code: {media_response.status_code}")
#             media_response.raise_for_status()
#             image_data = media_response.content
#             image_mime_type = media_response.headers.get('Content-Type', 'image/jpeg')
#             print(f"Image downloaded successfully via URL. Mime type: {image_mime_type}")
#         except requests.exceptions.RequestException as e:
#             print(f"Error downloading/accessing Twilio image: {e}")
#             error_details = f"Status code: {e.response.status_code if e.response else 'N/A'}. Response text: {e.response.text if e.response else 'N/A'}"
#             print(error_details)
#             return f"Error: Could not access the image URL. {error_details}."
#         except Exception as e:
#              print(f"Unexpected error fetching Twilio URL: {e}")
#              return f"Error: Unexpected error fetching image from URL: {e}"

#     elif os.path.exists(input_source):
#         # --- Handle Local File Path ---
#         print("Input identified as local file path.")
#         try:
#             with open(input_source, "rb") as image_file:
#                 image_data = image_file.read()
#             # Guess mime type from file extension
#             mime_type, _ = mimetypes.guess_type(input_source)
#             image_mime_type = mime_type if mime_type else 'application/octet-stream' # Default if unknown
#             print(f"Image read successfully from path. Mime type: {image_mime_type}")
#         except Exception as e:
#             print(f"Error reading local file {input_source}: {e}")
#             return f"Error: Could not read the local file provided. Details: {e}"
#     else:
#         # --- Invalid Input ---
#         print("Error: Input source is neither a valid Twilio URL nor an existing local file path.")
#         return "Error: Invalid input source provided. Must be a Twilio URL or a valid local file path."

#     # --- Process Image Data with Gemini ---
#     if image_data and image_mime_type:
#         try:
#             message_content = [
#                 {
#                     "type": "text",
#                     "text": "Transcribe the text from this image accurately. It could be handwritten or printed. Extract all relevant items, quantities, and prices if it looks like a ledger or invoice."
#                 },
#                 {
#                     "type": "image_url",
#                     "image_url": {
#                         "url": f"data:{image_mime_type};base64,{base64.b64encode(image_data).decode()}"
#                     }
#                 }
#             ]
#             message = HumanMessage(content=message_content)
#             response = model.invoke([message])
#             print("Gemini Vision Response:", response.content)
#             return response.content
#         except Exception as e:
#             print(f"Error in Gemini Vision processing: {e}")
#             return f"Error: Failed to process image with AI model. Details: {e}"
#     else:
#          # Should not happen if logic above is correct, but as a fallback
#          print("Error: Image data or mime type was not determined.")
#          return "Error: Internal tool error - failed to obtain image data."


# @tool
# def structure_transaction_data(raw_text: str) -> str:
#     """
#     Takes raw transcribed text and converts it into a clean, structured JSON format using Gemini Pro.
#     """
#     if raw_text.startswith("Error:"):
#         print("Passing error through structure_transaction_data")
#         return raw_text

#     prompt = f"""
#     You are an expert data entry clerk. Convert the following unstructured text into a clean JSON object.
#     The JSON should have a key 'transactions' which is a list of objects.
#     Each object should have keys: 'item_name', 'quantity', and 'price'.
#     If a value is not found, use null. If the text does not contain transaction data, return an empty list.

#     TEXT:
#     ---
#     {raw_text}
#     ---

#     JSON:
#     """
#     try:
#         response = model.invoke(prompt)
#         print("Gemini Pro (Structuring) Response:", response.content)
#         cleaned_response = response.content.strip().lstrip("```json").rstrip("```")
#         try:
#             json.loads(cleaned_response)
#             return cleaned_response
#         except json.JSONDecodeError:
#              print("Error: LLM structuring response was not valid JSON.")
#              fix_prompt = f"The following text was supposed to be a valid JSON object following the schema described above, but it's not. Please fix it:\n\n{cleaned_response}\n\nCorrect JSON:"
#              fix_response = model.invoke(fix_prompt)
#              print("Gemini Pro (Fixing JSON) Response:", fix_response.content)
#              cleaned_fixed_response = fix_response.content.strip().lstrip("```json").rstrip("```")
#              try:
#                  json.loads(cleaned_fixed_response)
#                  return cleaned_fixed_response
#              except json.JSONDecodeError:
#                  print("Error: LLM failed to fix JSON.")
#                  return '{"error": "Failed to structure data into valid JSON after correction attempt."}'

#     except Exception as e:
#         print(f"Error in Gemini Structuring: {e}")
#         return f"Error: Failed to structure data. {e}"


# @tool
# def reply_to_user_on_whatsapp(user_phone_number: str, message: str) -> str:
#     """
#     Sends a final confirmation or error message back to the user on WhatsApp.
#     Requires the user_phone_number (string, with 'whatsapp:' prefix) and the message (string).
#     ONLY use this tool if the user identifier indicates a WhatsApp user (e.g., contains 'whatsapp:').
#     """
#     if not user_phone_number or not message:
#          print("Error: reply_to_user_on_whatsapp called with missing arguments.")
#          return "Error: Tool internal error - missing required arguments (phone number or message)."
#     if not user_phone_number.startswith("whatsapp:"):
#         print("Warning: reply_to_user_on_whatsapp called for non-WhatsApp user. Skipping send.")
#         return "Action skipped: This tool is only for WhatsApp users."

#     try:
#         message_body = message
#         if len(message_body) > 1600:
#             message_body = message_body[:1600] + "... (message truncated)"

#         print(f"Attempting to send message to {user_phone_number}: {message_body[:100]}...")
#         message_instance = twilio_client.messages.create(
#             from_=TWILIO_PHONE_NUMBER,
#             body=message_body,
#             to=user_phone_number
#         )
#         print(f"Message sent successfully (SID: {message_instance.sid})")
#         return f"Successfully sent message to {user_phone_number} (SID: {message_instance.sid})"
#     except Exception as e:
#         print(f"Error sending Twilio message: {e}")
#         if "Invalid From and To pair" in str(e):
#              return f"Failed to send message: Configuration Error - Ensure TWILIO_PHONE_NUMBER in .env starts with 'whatsapp:'. Original error: {e}"
#         return f"Failed to send message via Twilio: {e}"