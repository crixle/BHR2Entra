from azure.identity.aio import ClientSecretCredential
from msgraph import GraphServiceClient
from msgraph.generated.models.user import User
from msgraph.generated.models.password_profile import PasswordProfile
from msgraph.generated.models.reference_update import ReferenceUpdate
from msgraph.generated.users.item.assign_license.assign_license_post_request_body import AssignLicensePostRequestBody
from msgraph.generated.models.assigned_license import AssignedLicense
import os
from kiota_abstractions.api_error import APIError
from kiota_serialization_json.json_serialization_writer_factory import JsonSerializationWriterFactory
import requests
import logging
from GraphEmailFunctions import MSGraph
import uuid
import time
import json
import base64
from dotenv import load_dotenv, dotenv_values

load_dotenv()

credentials = ClientSecretCredential(
    tenant_id = os.environ["TENANT_ID"],
    client_id = os.environ["APP_CLIENT_ID"],
    client_secret = os.environ["APP_SECRET_KEY"]
)

scopes = ['https://graph.microsoft.com/.default']

BHR_API_KEY = (base64.b64encode((f"{os.getenv('BHR_API')}:").encode('utf-8'))).decode() # Base64 encode key for HTTP requests.

async def create_user(bhrUser: dict) -> None:
    client = GraphServiceClient(credentials=credentials, scopes=scopes)
    userPrefix = ((bhrUser["firstName"][0] + bhrUser["lastName"]).lower()).replace(" ", "") # Combines first name and last name strings, converts to lowercase, and then removes whitespace to create a single word.
    request_body = User(
        account_enabled=True,
        display_name=f"{bhrUser["preferredName"]} {bhrUser["lastName"]}",
        mail_nickname=userPrefix,
        usage_location="US",
        user_principal_name=f"{userPrefix}@{os.environ['EMAIL_DOMAIN']}",
        given_name=bhrUser['firstName'],
        surname=bhrUser['lastName'],
        job_title=bhrUser['jobInformationJobTitle'],
        department=bhrUser['jobInformationDepartment'],
        office_location=bhrUser['jobInformationLocation'],
        employee_id=bhrUser['id'],
        company_name=bhrUser["jobInformationDivision"],
        password_profile = PasswordProfile(
              force_change_password_next_sign_in=False,
              password=os.environ['NEW_USER_PASSWORD'],
         ),
    )
    try:
        logging.getLogger().setLevel(logging.ERROR)
        await client.users.post(request_body)
        logging.getLogger().setLevel(logging.INFO)
    except APIError as e:
        try:
            userPrefix += "2"
            request_body.user_principal_name = f"{userPrefix}@{os.environ['EMAIL_DOMAIN']}"
            request_body.mail_nickname = userPrefix
            logging.getLogger().setLevel(logging.ERROR)
            await client.users.post(request_body)
            logging.getLogger().setLevel(logging.INFO)
        except APIError as e:
            logging.error(f"[BHR2ENTRA][{request_body.given_name} {request_body.surname}] Could not create user: {e.error.message}")
            await MSGraph.send_email(bhrUser, "failure", e.error.message)
            return
    bhrUser["email"] = userPrefix + "@" + os.environ['EMAIL_DOMAIN']
    logging.info(f"[BHR2ENTRA][{request_body.given_name} {request_body.surname}] User created.")
    logging.info("[BHR2ENTRA] Waiting for user to propagate before proceeding... (30 seconds)")
    time.sleep(30)
    bhrUser["setLicenses"] = await assign_business_prem_license(bhrUser)
    bhrUser["setManager"] = await update_user_manager(bhrUser)
    bhrUser["setPFP"] = await update_profile_picture(bhrUser)
    await MSGraph.send_email(bhrUser, "success")


async def get_user(upn: str) -> User:
        client = GraphServiceClient(credentials=credentials, scopes=scopes)
        logging.getLogger().setLevel(logging.ERROR)
        try:
             user = await client.users.by_user_id(upn).get()
             return user
        except APIError as e:
             logging.error(e)

async def update_profile_picture(bhrUser: dict) -> None:
    client = GraphServiceClient(credentials=credentials, scopes=scopes)
    url = f"https://{os.environ['BHR_SUB']}.bamboohr.com/api/v1/employees/{bhrUser["id"]}/photo/medium"
    headers = {
        "accept": "image/*",
        "authorization": f"Basic {BHR_API_KEY}"
    }
    response = requests.get(url, headers=headers, stream=True)
    if response.status_code == 200:
        try:
            logging.getLogger().setLevel(logging.ERROR)
            EntraUID = (await get_user(bhrUser["email"])).id
            await client.users.by_user_id(EntraUID).photo.content.put(response.content)
            logging.getLogger().setLevel(logging.INFO)
            logging.info(f"[BHR2ENTRA][{bhrUser["firstName"]} {bhrUser["lastName"]}] Successfully updated PFP")
        except APIError as e:
             logging.error(f"[BHR2ENTRA][{bhrUser["firstName"]} {bhrUser["lastName"]}] Could not update profile picture: {e.error.code} {e.error.message}")

    else:
        logging.error(f"[BHR2ENTRA][{bhrUser["firstName"]} {bhrUser["lastName"]}] Could not find profile picture. {response.status_code}")
        return False

async def update_user_manager(bhrUser: dict) -> bool:
    client = GraphServiceClient(credentials=credentials, scopes=scopes)
    if os.environ.get("NO_SUPERVISOR_UPNS", None): # If NO_SUPERVISOR_UPNS env is defined, exclude those UPNs.
        no_supervisor_upns = json.loads(os.environ['NO_SUPERVISOR_UPNS'])
        if bhrUser["email"] in no_supervisor_upns:
            logging.info(f"[BHR2ENTRA][{bhrUser["firstName"]} {bhrUser["lastName"]}] Skipped supervisor update.")
            return True
    try:
        EntraUID = (await get_user(bhrUser["email"])).id
        managerID = (await get_user(bhrUser["supervisorEmail"])).id
        request_body = ReferenceUpdate(
            odata_id = f"https://graph.microsoft.com/v1.0/users/{managerID}",
        )
        logging.getLogger().setLevel(logging.ERROR)
        await client.users.by_user_id(EntraUID).manager.ref.put(request_body)
        logging.getLogger().setLevel(logging.INFO)
        logging.info(f"[BHR2ENTRA][{bhrUser["firstName"]} {bhrUser["lastName"]}] Updated manager.")
        return True
    except APIError as e:
         logging.error(f"[BHR2ENTRA][{bhrUser["firstName"]} {bhrUser["lastName"]}] Could not assign manager: {e.error.message}")
         return False

async def update_user(bhrUser: dict) -> None:
            client = GraphServiceClient(credentials=credentials, scopes=scopes)
            if bhrUser['preferredName'] == None or bhrUser['preferredName'] == "":
                bhrUser['preferredName'] = bhrUser['firstName']
            user = User(
                display_name=f"{bhrUser['preferredName']} {bhrUser['lastName']}",
                given_name=bhrUser['firstName'],
                surname=bhrUser['lastName'],
                job_title=bhrUser['jobInformationJobTitle'],
                department=bhrUser['jobInformationDepartment'],
                office_location=bhrUser['jobInformationLocation'],
                employee_id=bhrUser['id'],
                company_name=bhrUser["jobInformationDivision"],
            )
            try:
                # Update contact information
                logging.getLogger().setLevel(logging.ERROR)
                await client.users.by_user_id(bhrUser["email"]).patch(user)
                logging.getLogger().setLevel(logging.INFO)
                logging.info(f"[BHR2ENTRA][{user.display_name}] Updated contact information.")
            except APIError as e:
                logging.error(f"[BHR2ENTRA] Could not update contact info: {e.error.message}")
                return
            try:
                await update_profile_picture(bhrUser)
            except APIError as e:
                 logging.error(f"[BHR2ENTRA][{user.display_name}] Could not update PFP: {e}")
            try:
                await update_user_manager(bhrUser)
            except APIError as e:
                logging.error(f"[BHR2ENTRA][{user.display_name}] Could not update user: {e}")
                 

async def assign_business_prem_license(bhrUser: dict) -> bool:
    client = GraphServiceClient(credentials=credentials, scopes=scopes)
    request_body = AssignLicensePostRequestBody(
        add_licenses = [
            AssignedLicense(
                disabled_plans = [],
                sku_id = uuid.UUID("cbdc14ab-d96c-4c30-b9f4-6ada7cdc1d46"), # Business Premium
            ),
        ],
        remove_licenses = [
        ],
    )
    try:
        logging.getLogger().setLevel(logging.ERROR)
        await client.users.by_user_id(bhrUser["email"]).assign_license.post(request_body)
        logging.getLogger().setLevel(logging.INFO)
        logging.info(f"[BHR2ENTRA][{bhrUser["firstName"]} {bhrUser["lastName"]}] Added Business Premium license.")
        return True
    except APIError as e:
         logging.info(f"[BHR2ENTRA][{bhrUser["firstName"]} {bhrUser["lastName"]}] Could not add Business Premium license: {e.error.message}")
         return False