import os
import logging
from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError
import json
import requests
from dotenv import load_dotenv
from datetime import datetime, timedelta

# Setup logging
log_file_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'slack_project_reminder.log')
logging.basicConfig(level=logging.INFO,
                    format='%(asctime)s - %(levelname)s - %(message)s',
                    handlers=[logging.FileHandler(log_file_path),
                              logging.StreamHandler()])

load_dotenv()

client = WebClient(token=os.environ.get("SLACK_BOT_TOKEN"))
LIST_ID = os.environ.get("SLACK_LIST_ID")
NOTIFICATION_CHANNEL_ID = os.environ.get("SLACK_NOTIFICATION_CHANNEL_ID")
SEND_DM = os.environ.get("SEND_DM", "false").lower() == "true"

# Column IDs from your Slack List configuration
COLUMN_ID_PM = os.environ.get("COLUMN_ID_PM", "YOUR_COLUMN_ID_PM")
COLUMN_ID_STATUS = os.environ.get("COLUMN_ID_STATUS", "YOUR_COLUMN_ID_STATUS")
STATUS_IN_PROGRESS = os.environ.get("STATUS_IN_PROGRESS", "YOUR_STATUS_IN_PROGRESS")

def get_project_list():
    try:
        response = client.api_call(
            "slackLists.items.list",
            http_verb="POST",
            params={"list_id": LIST_ID}
        )
        return response.get('items', [])
    except SlackApiError as e:
        logging.error(f"Error fetching project list: {e.response['error']}")
        return []

def get_last_business_day(days_ago):
    """
    Calculates the date 'days_ago' business days in the past.
    Skips weekends.
    """
    today = datetime.now()
    business_days_to_subtract = days_ago
    current_date = today
    while business_days_to_subtract > 0:
        current_date -= timedelta(days=1)
        # weekday() returns 0 for Monday and 6 for Sunday
        if current_date.weekday() < 5:  # Monday to Friday
            business_days_to_subtract -= 1
    return current_date

def check_daily_updates(items):
    update_threshold_date = get_last_business_day(2) # Default to 2 business days for daily
    project_updates = {}

    # First, gather the last update time for all parent and sub-tasks
    for item in items:
        parent_id = item.get('parent_record_id', item['id'])
        updated_timestamp = int(item.get('updated_timestamp', 0))

        if parent_id not in project_updates:
            project_updates[parent_id] = {'latest_update': 0, 'details': None}
        
        if updated_timestamp > project_updates[parent_id]['latest_update']:
            project_updates[parent_id]['latest_update'] = updated_timestamp

        # Store the details of the parent task
        if 'parent_record_id' not in item:
            project_updates[parent_id]['details'] = item

    stale_projects = []
    for project_id, data in project_updates.items():
        latest_update_time = datetime.fromtimestamp(data['latest_update'])
        
        if latest_update_time <= update_threshold_date:
            parent_task = data.get('details')
            if not parent_task:
                # This can happen if only subtasks are returned and not the parent, skip for now
                logging.warning(f"Parent task with ID {project_id} not found in the item list, skipping.")
                continue

            fields = parent_task.get('fields', [])
            project_name = None
            project_pm = None
            project_status = None
            for field in fields:
                if field.get('key') == 'name':
                    project_name = field.get('text')
                elif field.get('key') == COLUMN_ID_PM:
                    project_pm = field.get('user', [None])[0]
                elif field.get('key') == COLUMN_ID_STATUS:
                    select_field = field.get('select')
                    if select_field and isinstance(select_field, list) and len(select_field) > 0:
                        project_status = select_field[0]

            if project_name and project_pm and project_status == STATUS_IN_PROGRESS:
                stale_projects.append({
                    'name': project_name,
                    'pm': project_pm,
                    'updated': latest_update_time.strftime('%Y-%m-%d %H:%M:%S')
                })
                
    return stale_projects

def send_update_notification(projects):
    for project in projects:
        user_id = project['pm']
        # Generic message without a hardcoded URL
        message = (
            f"<@{user_id}> this is a reminder that the project *{project['name']}* has not been updated since *{project['updated']}*.\n\n"
            f"Please update the project tracker. Thank you!"
        )
        try:
            client.chat_postMessage(
                channel=NOTIFICATION_CHANNEL_ID,
                text=message
            )
            logging.info(f"Sent project update notification for {project['name']} to channel {NOTIFICATION_CHANNEL_ID}")
        except SlackApiError as e:
            logging.error(f"Error sending message to channel: {e.response['error']}")

        if SEND_DM:
            try:
                client.chat_postMessage(
                    channel=user_id,
                    text=message
                )
                logging.info(f"Sent project update DM for {project['name']} to {user_id}")
            except SlackApiError as e:
                logging.error(f"Error sending DM to user: {e.response['error']}")

def main():
    if not all([LIST_ID, NOTIFICATION_CHANNEL_ID, os.environ.get("SLACK_BOT_TOKEN")]):
        logging.critical("Missing required environment variables: SLACK_BOT_TOKEN, SLACK_LIST_ID, SLACK_NOTIFICATION_CHANNEL_ID")
        return

    try:
        projects = get_project_list()
        if projects:
            stale_projects = check_daily_updates(projects)
            if stale_projects:
                send_update_notification(stale_projects)
            else:
                logging.info("All projects have been updated recently.")
    except Exception as e:
        logging.critical(f"An unexpected error occurred: {e}")

if __name__ == "__main__":
    main()
