import logging
from pathlib import Path
import dictdiffer
import json
import os
import asyncio
from GraphUserFunctions import update_user, create_user
import time
from dotenv import load_dotenv, dotenv_values
from BambooHR import BHR

load_dotenv(override=True)

# Global variables
version = "2026.12"
build = 1

# Initialize the BHR object.
BHR = BHR()

# Define logging standard.
logging.basicConfig(
    format='%(asctime)s %(levelname)-8s %(message)s',
    level=logging.INFO,
    datefmt='%Y-%m-%d %H:%M:%S')

prior_directory = Path(__file__).parent / "prior_directory.json"

def load_prior_directory(current_directory: dict) -> dict:
    if not prior_directory.exists():
        logging.info("[BHR2ENTRA] Prior directory not found. Using current directory.")
        return current_directory
    try:
        with prior_directory.open("r", encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError:
        logging.warning("[BHR2ENTRA] Prior directory file corrupt. Using current directory.")
        return current_directory

def save_directory(directory: dict) -> None:
    tmp = prior_directory.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(directory, f)
    os.replace(tmp, prior_directory)  # atomic

# Compares employee data against restricted attributes.
def check_employee_restrictions(employee_data) -> dict:
    # Checks employee information against specific attributes and returns True if there's a match, False otherwise.
    restrictedDivisions = ["ways"] # All values must be in lower case.
    response = {
        "match": False,
        "attr": ""
    }
    for item in restrictedDivisions:
        if item in employee_data['jobInformationDivision'].lower():
            response["match"] = True
            response["attr"] = "division"
    return response


# Compare current directory to last uploaded directory and report changes.
def compare_directories(current_directory) -> None:
    directoryChanges = []
    changedIDs = []
    priorDirectory = load_prior_directory(current_directory)
    save_directory(current_directory)
    logging.info("[BHR2ENTRA] Comparing directories...")
    # Compare differences and append changed objects to directoryChanges dict array.
    for diff in list(dictdiffer.diff(priorDirectory, current_directory)):
        directoryChanges.append(diff)
    # Proceed if there is more than 1 change.
    if len(directoryChanges) > 0:
        # Parse through every changed object
        for change in directoryChanges:
            # Match type of change
            match change[0]:
                case "change": # Existing employee is changed.
                    id = change[1][0]
                    changeField = change[1][1]
                    oldValue = change[2][0]
                    newValue = change[2][1]
                    user = current_directory[id]

                    user['changeReason'] = f"{changeField}: {oldValue} -> {newValue}"
                    if user['status'] == 'Active':
                        # Prevent redundant updates
                        if f"@{os.environ['EMAIL_DOMAIN']}" not in str(user['email']): #Skip non-domain email employees
                            pass
                        else:
                            logging.info(f"[BHR2ENTRA][{user['firstName']} {user['lastName']}] {changeField} | {oldValue} -> {newValue}")
                            changedIDs.append(user['id'])
                            logging.info(f"[BHR2ENTRA][{user['firstName']} {user['lastName']}] Updating information")
                            asyncio.run(update_user(user))
                    else:
                        logging.info("[BHR2ENTRA] User is inactive. Skipping.")
                case "add": # New employee added
                    logging.info(f"[BHR2ENTRA] New employees: ({len(change[2])})")
                        # If there is no preferred name, swap the field with the regular first name. 
                    for employee in change[2]:
                        employeeData = employee[1]
                        restrictions = check_employee_restrictions(employeeData)
                        if employeeData['preferredName'] is None:
                            employeeData['preferredName'] = employeeData['firstName']
                        if restrictions['match'] is True:
                            logging.info(f"[BHR2ENTRA] Skipping {employeeData['firstName']} due to restricted attribute: {restrictions['attr']}")
                            break
                        employeeData['changeReason'] = "ADD"
                        
                        logging.info(f"[BHR2ENTRA] Sending {employeeData['firstName']} to Entra ID!")
                        asyncio.run(create_user(employeeData))
        logging.info(f"[BHR2ENTRA] Processed {len(directoryChanges)} change(s).")
    else:
        logging.info(f"[BHR2ENTRA] No changes detected.")

def start_b2e() -> None:
    eeDirectory = BHR.get_directory(["status", "eeid", "firstName", "lastName", "preferredName", "jobInformationDivision", "jobInformationDepartment", "jobInformationLocation", "jobInformationJobTitle", "email", "workPhone", "supervisorEmail"]) # HTTP POST request for report and formatting into parsable dictionary.
    for user in eeDirectory: # Convert "eeId" key to "id" for all entries
        user['id'] = user['eeid']
        if user['preferredName'] is None:
            user['preferredName'] = user['firstName'] # If no preferred name, replace with "firstName"
        del user['eeid']
    compare_directories(eeDirectory)

if __name__ == "__main__":
    global exception_count
    while True:
        try:
            logging.info(f"[BHR2ENTRA] Version v{version} Build {build}")
            logging.info(f"[BHR2ENTRA] BHR SUB: {BHR.BHR_SUB}")
            logging.info(f"[BHR2ENTRA] Starting synchronization cycle...")
            start_b2e()
            logging.info("[BHR2ENTRA] Cycle finished!")
            logging.info(f"[BHR2ENTRA] Waiting 60 mins...")
            time.sleep(3600) # Sleep for 60 minutes before restarting.
        except Exception as error_message:
            raise InterruptedError(f"[BHR2ENTRA] Exception: {error_message}")
        
