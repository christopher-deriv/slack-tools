import json
import logging
import os
import sys
import uuid # Kept for generate_request_id, though not directly used by the bot currently
import datetime
from typing import Dict, Any, Optional # Kept for type hinting if other functions were to be added
from dotenv import load_dotenv

# Load .env file for local development
load_dotenv()

# Simplified service name for logging, can be overridden by ENV
SERVICE_NAME = os.getenv('SERVICE_NAME', 'Slack2x2Creator')

class JsonFormatter(logging.Formatter):
    """Custom JSON formatter for structured logging"""
    def format(self, record):
        log_record = {
            "timestamp": datetime.datetime.utcnow().isoformat() + "Z",
            "level": record.levelname,
            "service": SERVICE_NAME,
            "logger_name": record.name,
            "file": record.pathname,
            "line_number": record.lineno,
            "message": record.getMessage(),
        }
        
        # Add all extra fields from record that are not standard
        # This helps if custom fields are added via extra={}
        for key, value in record.__dict__.items():
            if key not in log_record and key not in [
                "args", "asctime", "created", "exc_info", "exc_text", 
                "filename", "funcName", "levelname", "levelno", "message", 
                "module", "msecs", "msg", "name", "pathname", "process", 
                "processName", "relativeCreated", "stack_info", "thread", "threadName"
            ]:
                log_record[key] = value
                    
        if record.exc_info:
            log_record["error_type"] = record.exc_info[0].__name__
            log_record["error_message"] = str(record.exc_info[1])
            log_record["traceback"] = self.formatException(record.exc_info).split('\\n') # Use escaped newline for JSON
            
        return json.dumps(log_record)

_logger_instance = None

def get_logger(name="slackbot"): # Added name parameter
    """Set up and configure the centralized logger"""
    global _logger_instance
    if _logger_instance and _logger_instance.name == name:
        return _logger_instance

    # Determine the absolute path for the default log file
    # This ensures logs are stored relative to this script's location
    script_dir = os.path.dirname(os.path.abspath(__file__))
    default_log_dir = os.path.join(script_dir, 'logs')
    default_log_file = os.path.join(default_log_dir, 'slack_bot.log')

    # Use LOG_FILE env var if set, otherwise use the default path
    log_file_path = os.environ.get("LOG_FILE", default_log_file)
    
    # Create log directory if it doesn't exist (only if file logging is enabled)
    if log_file_path and log_file_path.lower() != "none": # Allow disabling file logging via LOG_FILE=none
        log_file_directory = os.path.dirname(log_file_path)
        if log_file_directory: # Ensure dirname is not empty (e.g. if log_file_path is just a filename)
            os.makedirs(log_file_directory, exist_ok=True)
        else: # If log_file_path is just a filename, logs will be in CWD (if LOG_FILE is set this way)
            pass # Or handle as an error/warning if preferred
    else:
        log_file_path = None # Disable file logging

    # Create logger
    logger_obj = logging.getLogger(name)
    log_level_name = os.environ.get("LOG_LEVEL", "INFO").upper()
    log_level = getattr(logging, log_level_name, logging.INFO)
    logger_obj.setLevel(log_level)
    logger_obj.propagate = False # Avoid duplicate logs if root logger is configured
    
    # Clear existing handlers to prevent duplication if called multiple times
    if logger_obj.hasHandlers():
        logger_obj.handlers.clear()
    
    formatter = JsonFormatter()
    
    # Console Handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    logger_obj.addHandler(console_handler)
    
    # File Handler (if path is provided)
    if log_file_path:
        try:
            file_handler = logging.FileHandler(log_file_path)
            file_handler.setFormatter(formatter)
            logger_obj.addHandler(file_handler)
        except Exception as e:
            # Fallback to console if file logging fails
            sys.stderr.write(f"Warning: Failed to set up file logging at {log_file_path}. Error: {e}\\n")


    if name == "Slack2x2BotLogger": # Set the global instance only for the main logger
        _logger_instance = logger_obj
    return logger_obj

# Helper function (kept from original, though not directly used by current bot logic)
def generate_request_id():
    """Generate a unique request ID"""
    return str(uuid.uuid4())

# Example of getting the main logger for other modules:
# from logger import get_logger
# log = get_logger(__name__) # Use module name for logger
