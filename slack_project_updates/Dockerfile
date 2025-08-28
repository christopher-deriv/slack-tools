# Use an official Python runtime as a parent image
FROM python:3.11-slim

# Set the working directory in the container
WORKDIR /app

# Copy the requirements file into the container at /app
COPY requirements.txt .

# Install any needed packages specified in requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Copy the rest of the application code into the container at /app
COPY . .

# Ensure logs directory exists (if file logging is enabled and not set to "none")
# This is optional if your logger creates it, but good practice.
RUN mkdir -p logs 

# Environment variables will be passed in via docker-compose.yml or -e flags
# e.g., SLACK_BOT_TOKEN, GEMINI_API_KEY, etc. (SLACK_APP_TOKEN no longer needed)

# Command to run the script (as it's now script-only)
CMD ["python", "slack_bot.py"]
