from google import genai
from google.genai import types
import os
import sys
import traceback # Import traceback for detailed error logging
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

DEFAULT_MODEL_ID = 'gemini-2.5' # Using the one previously defined, ensure this is the desired one.



def invoke_gemini(model, system_prompt, user_prompt):
    """
    Invoke Gemini AI model with specified parameters.
    
    Args:
        model (str): The Gemini model to use (e.g., 'gemini-2.5-flash-preview-05-20')
        system_prompt (function): Function that returns the system instruction prompt
        user_prompt (str): The user's input/question for the AI
    
    Returns:
        str: The AI's response text
    """
    try:
        # Initialize Gemini client with API key from environment variables
        client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

        # Ensure model name is correctly formatted (e.g., models/gemini-1.5-flash-latest)
        if not model.startswith("models/"):
            model_to_call = f"models/{model}"
        else:
            model_to_call = model
        
        print(f"--- Invoking Gemini ---")
        print(f"Model: {model_to_call}")
        print(f"System Prompt (type): {type(system_prompt())}")
        print(f"User Prompt (first 100 chars): {user_prompt[:100]}...")

        # Generate content using the specified model and configuration
        response = client.models.generate_content( # Corrected: client.generate_content, not client.models.generate_content
            model=model_to_call,
            contents=[user_prompt], # contents should be a list
            config=types.GenerateContentConfig( 
                max_output_tokens=10000,  # Maximum tokens in response
                temperature=0.1,
                system_instruction=system_prompt()  # System instruction
            ),
        )
        
        print(f"--- Gemini Response Object ---")
        print(f"Full response: {response}")
        
        if hasattr(response, 'candidates') and response.candidates:
            print(f"Response Candidates: {response.candidates}")
            for candidate in response.candidates:
                print(f"  Candidate Finish Reason: {candidate.finish_reason}")
                if hasattr(candidate, 'safety_ratings'):
                    print(f"  Candidate Safety Ratings: {candidate.safety_ratings}")
        else:
            print("Response has no candidates.")

        if hasattr(response, 'prompt_feedback'):
            print(f"Response Prompt Feedback: {response.prompt_feedback}")
        else:
            print("Response has no prompt_feedback.")

        if response.text:
            print(f"Response Text: {response.text[:200]}...") # Print first 200 chars of text
            return response.text
        else:
            print("Response text is empty.")
            return None
        
    except Exception as e:
        print(f"--- Error invoking Gemini ---")
        print(f"Error: {str(e)}")
        print(f"Traceback:")
        traceback.print_exc()
        return None
