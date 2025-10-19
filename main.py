import os
from dotenv import load_dotenv # Keep this import here

# --- MOVED THIS LINE TO THE VERY TOP ---
load_dotenv()
# -------------------------------------

from fastapi import FastAPI, Form, Response # Other imports come after
from api.agent import create_vyaparai_agent
from twilio.rest import Client

# Initialize Twilio Client for error handling in this file
account_sid = os.getenv("TWILIO_ACCOUNT_SID")
auth_token = os.getenv("TWILIO_AUTH_TOKEN")
TWILIO_PHONE_NUMBER = os.getenv("TWILIO_PHONE_NUMBER")
twilio_client = Client(account_sid, auth_token)

app = FastAPI()
agent_executor = create_vyaparai_agent()

@app.get("/")
def read_root():
    return {"Hello": "VyaparAI WhatsApp Backend"} # Updated message

@app.post("/api/webhook/whatsapp")
async def webhook_whatsapp(
    From: str = Form(...),          # Example: "whatsapp:+91..."
    NumMedia: int = Form(...),
    MediaUrl0: str = Form(None)     # MediaUrl0 is the first image
):
    """
    Listens for incoming WhatsApp messages from Twilio and triggers the VyaparAI agent.
    (Synchronous version for WhatsApp only)
    """
    print(f"Received WhatsApp message from {From}. Media count: {NumMedia}")

    if NumMedia > 0 and MediaUrl0:
        # User sent an image, let the agent handle it
        # Pass the URL and the user's phone number as the identifier
        prompt = f"Process the image at this URL: {MediaUrl0}. The user's phone number is {From}."

        try:
            # Running agent logic synchronously
            print("Invoking agent synchronously for WhatsApp...")
            response = agent_executor.invoke({"input": prompt})
            # Agent handles the reply via its 'reply_to_user_on_whatsapp' tool if successful
            print(f"WhatsApp Agent execution finished. Final Output/Tool Result: {response.get('output')}")

        except Exception as e:
            print(f"Error during WhatsApp agent execution: {e}")
            # Send an error message back to the user
            error_msg = f"Sorry, VyaparAI encountered an error processing your request: {e}. Please try again."
            # Shorten message if needed
            if len(error_msg) > 1600:
                error_msg = error_msg[:1590] + "... Try again."
            try:
                # Use the initialized twilio_client to send the error
                twilio_client.messages.create(from_=TWILIO_PHONE_NUMBER, body=error_msg, to=From)
                print(f"Sent error message to {From}")
            except Exception as twilio_err:
                 print(f"CRITICAL: Failed to send Twilio error message back to user {From}: {twilio_err}")
                 # Log this critical failure

        # Crucially, always return an empty 200 OK response (or 204) to Twilio immediately
        # to acknowledge receipt of the webhook, regardless of agent success/failure.
        # An empty XML response works well.
        return Response(content="<Response></Response>", media_type="application/xml", status_code=200)

    else:
        # User sent a text message without media
        response_message = "Hello from VyaparAI! Please send a photo or PDF of your ledger."
        xml_response = f"<Response><Message>{response_message}</Message></Response>"
        return Response(content=xml_response, media_type="application/xml")



# import os
# from dotenv import load_dotenv
# load_dotenv() # Make sure this is the VERY FIRST code line

# from fastapi import FastAPI, Form, Response, UploadFile, File, BackgroundTasks, HTTPException
# from fastapi.middleware.cors import CORSMiddleware
# from twilio.rest import Client
# import uuid
# from typing import Dict, Any
# import shutil
# # ------------------------------------

# # --- Your existing imports ---
# from api.agent import create_vyaparai_agent
# # -----------------------------

# # --- Your existing Twilio client setup ---
# account_sid = os.getenv("TWILIO_ACCOUNT_SID")
# auth_token = os.getenv("TWILIO_AUTH_TOKEN")
# TWILIO_PHONE_NUMBER = os.getenv("TWILIO_PHONE_NUMBER")
# twilio_client = Client(account_sid, auth_token)
# # -----------------------------------------

# app = FastAPI()

# # --- UPDATE CORS Origins ---
# origins = [
#     "http://localhost:3000",    # Default Next.js port
#     "http://127.0.0.1:3000",
#     "http://localhost:5500",    # Common Live Server port
#     "http://127.0.0.1:5500",    # Common Live Server port
#     "null",                     # Allow requests from local file:// (useful for simple HTML testing)
#     # Add your frontend deployment URL here when you deploy
# ]

# app.add_middleware(
#     CORSMiddleware,
#     allow_origins=origins,
#     allow_credentials=True,
#     allow_methods=["*"],
#     allow_headers=["*"],
# )
# # -------------------------

# agent_executor = create_vyaparai_agent()

# # --- In-memory storage for task status ---
# tasks: Dict[str, Dict[str, Any]] = {}
# # ----------------------------------------

# # --- Background Task Function (Unchanged from last version) ---
# def run_agent_processing(task_id: str, file_path: str, user_identifier: str = "web_user"):
#     """Runs the agent in the background and updates the task status."""
#     print(f"Starting background task {task_id} for file: {file_path}")
#     tasks[task_id] = {"status": "PROCESSING", "status_message": "Agent starting...", "result": None, "error_message": None}

#     try:
#         prompt = f"Process the document at input_source: {file_path}. User identifier: {user_identifier}."
#         tasks[task_id]["status_message"] = "Invoking AI agent to read document..."

#         response = agent_executor.invoke({"input": prompt})
#         final_result = response.get('output', "Agent finished, but no output captured.")

#         if isinstance(final_result, str) and final_result.startswith("Error:"):
#              print(f"Task {task_id} failed with tool error: {final_result}")
#              raise Exception(final_result)

#         tasks[task_id]["status"] = "SUCCESS"
#         tasks[task_id]["status_message"] = "Processing Complete!"
#         tasks[task_id]["result"] = final_result
#         print(f"Task {task_id} completed successfully. Result stored.")

#     except Exception as e:
#         print(f"Error during background task {task_id}: {e}")
#         error_detail = str(e)
#         tasks[task_id]["status"] = "FAILURE"
#         tasks[task_id]["status_message"] = "Processing Failed."
#         tasks[task_id]["error_message"] = error_detail
#     finally:
#         try:
#             if os.path.exists(file_path):
#                 os.remove(file_path)
#                 print(f"Cleaned up temporary file: {file_path}")
#         except Exception as cleanup_error:
#             print(f"Error cleaning up file {file_path}: {cleanup_error}")

# # --- File Upload Endpoint ---
# @app.post("/api/upload_document")
# async def upload_document(background_tasks: BackgroundTasks, file: UploadFile = File(...)):
#     """Accepts file upload, starts background processing."""
#     task_id = str(uuid.uuid4())
#     temp_dir = "temp_uploads"
#     os.makedirs(temp_dir, exist_ok=True)

#     # --- CORRECTED FILENAME HANDLING ---
#     # Clean the filename first
#     cleaned_filename = file.filename.replace('..', '').replace('/', '').replace('\\', '')
#     # Then create the safe_filename using the cleaned version
#     safe_filename = f"{task_id}_{cleaned_filename}"
#     # --- END OF CORRECTION ---

#     file_path = os.path.join(temp_dir, safe_filename)

#     try:
#         with open(file_path, "wb") as buffer:
#             shutil.copyfileobj(file.file, buffer)
#         print(f"File saved temporarily to: {file_path}")

#         background_tasks.add_task(run_agent_processing, task_id, file_path, user_identifier=f"web_{task_id[:8]}")

#         tasks[task_id] = {"status": "PENDING", "status_message": "Upload received, queuing...", "result": None, "error_message": None}
#         return {"task_id": task_id, "message": "File uploaded, processing started."}
#     except Exception as e:
#         print(f"Error during file upload or task start: {e}")
#         if os.path.exists(file_path):
#              try: os.remove(file_path)
#              except: pass
#         raise HTTPException(status_code=500, detail=f"Failed to process upload: {e}")
#     finally:
#         await file.close()

# # --- Task Status Endpoint (Unchanged) ---
# @app.get("/api/task_status/{task_id}")
# async def get_task_status(task_id: str):
#     """Returns the current status and result for a task ID."""
#     task = tasks.get(task_id)
#     if not task:
#         raise HTTPException(status_code=404, detail="Task ID not found")
#     return task

# # --- Root Endpoint (Unchanged) ---
# @app.get("/")
# def read_root():
#     return {"Hello": "VyaparAI Backend"}

# # --- WhatsApp Webhook (Unchanged from last version) ---
# @app.post("/api/webhook/whatsapp")
# async def webhook_whatsapp(
#     From: str = Form(...),
#     NumMedia: int = Form(...),
#     MediaUrl0: str = Form(None)
# ):
#     """Listens for WhatsApp messages, triggers agent synchronously."""
#     print(f"Received message from {From}. Media count: {NumMedia}")

#     if NumMedia > 0 and MediaUrl0:
#         prompt = f"Process the document at input_source: {MediaUrl0}. User identifier: {From}."
#         try:
#             print("Invoking agent synchronously for WhatsApp...")
#             response = agent_executor.invoke({"input": prompt})
#             print(f"WhatsApp Agent execution finished. Tool output: {response.get('output')}")
#         except Exception as e:
#             print(f"Error during WhatsApp agent execution: {e}")
#             error_msg = f"Sorry, VyaparAI encountered an error processing your request: {e}. Please try again."
#             if len(error_msg) > 1600:
#                 error_msg = error_msg[:1590] + "... Try again."
#             try:
#                 twilio_client.messages.create(from_=TWILIO_PHONE_NUMBER, body=error_msg, to=From)
#             except Exception as twilio_err:
#                  print(f"Failed to send Twilio error message: {twilio_err}")
#         return Response(status_code=204)
#     else:
#         response_message = "Hello from VyaparAI! Please send a photo/PDF of your ledger or use the web interface."
#         xml_response = f"<Response><Message>{response_message}</Message></Response>"
#         return Response(content=xml_response, media_type="application/xml")

# # --------------------------------------------------------