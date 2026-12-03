from msgraph import GraphServiceClient
from azure.identity.aio import ClientSecretCredential
from msgraph.generated.users.item.send_mail.send_mail_post_request_body import SendMailPostRequestBody
from msgraph.generated.models.message import Message
from msgraph.generated.models.item_body import ItemBody
from msgraph.generated.models.body_type import BodyType
from msgraph.generated.models.recipient import Recipient
from msgraph.generated.models.email_address import EmailAddress
import asyncio
import logging
import os
from dotenv import load_dotenv

load_dotenv()

credentials = ClientSecretCredential(
    tenant_id = os.environ["TENANT_ID"],
    client_id = os.environ["APP_CLIENT_ID"],
    client_secret = os.environ["APP_SECRET_KEY"]
)
scopes = ['https://graph.microsoft.com/.default']

def create_email_body_success(bhrUser: dict) -> str:
    newUserEmailBody = f"""
    Please audit the following created new hire in Entra:</br></br>
    <b>ID</b>: {bhrUser['id']}</br>
    <b>Name</b>: {bhrUser['firstName']} ({bhrUser['preferredName']}) {bhrUser['lastName']}</br>
    <b>Email</b>: {bhrUser['email']}</br>
    <b>Job Title</b>: {bhrUser['jobInformationJobTitle']}</br>
    <b>Supervisor</b>: {bhrUser['supervisorEmail']}</br>
    <b>Department</b>: {bhrUser['jobInformationDepartment']}</br>
    <b>Division</b>: {bhrUser['jobInformationDivision']}</br>
    <b>Location</b>: {bhrUser['jobInformationLocation']}</br>
    </br>
    <b>Temporary Password</b>: {os.environ['BHR_TEMP_PASSWORD']}</br>
    </br>
    </br>
    <b>Attributes Updated:</b></br>
    <b>Profile Picture</b>: {bhrUser['setPFP']}</br>
    <b>Manager</b>: {bhrUser['setManager']}</br>
    <b>Business Premium License</b>: {bhrUser['setLicenses']}</br></br>
    <a href="https://{os.environ["BHR_SUB"]}.bamboohr.com/employees/employee.php?id={bhrUser["id"]}">BHR Page</a>
    """
    return newUserEmailBody
def create_email_body_fail(bhrUser: dict, error=str) -> str:
    newUserEmailBody = f"""
    The following user failed to be automatically created.</br>
    Please manually create the user.</br></br>
    <b>ID</b>: {bhrUser['id']}</br>
    <b>Name</b>: {bhrUser['firstName']} ({bhrUser['preferredName']}) {bhrUser['lastName']}</br>
    <b>Job Title</b>: {bhrUser['jobInformationJobTitle']}</br>
    <b>Supervisor</b>: {bhrUser['supervisorEmail']}</br>
    <b>Department</b>: {bhrUser['jobInformationDepartment']}</br>
    <b>Division</b>: {bhrUser['jobInformationDivision']}</br>
    <b>Location</b>: {bhrUser['jobInformationLocation']}</br></br>
    <b>Error</b>: {error}</br></br>
    <a href="https://{os.environ["BHR_SUB"]}.bamboohr.com/employees/employee.php?id={bhrUser["id"]}">BHR Page</a>
    """
    return newUserEmailBody

class MSGraph():
    async def send_email(bhrUser: dict, status: str, error: str=None) -> None:
        client = GraphServiceClient(credentials=credentials, scopes=scopes)
        match status:
            case "success":
                subject = f"New Hire Created: {bhrUser['firstName']} {bhrUser['lastName']}",
                body = create_email_body_success(bhrUser)
            case "failure":
                subject = f"Failed to Create: {bhrUser['firstName']} {bhrUser['lastName']}",
                body = create_email_body_fail(bhrUser, error)
        request_body = SendMailPostRequestBody(
            message = Message(
                subject = subject,
                body = ItemBody(
                    content_type = BodyType.Html,
                    content = body,
                ),
                to_recipients = [
                    Recipient(
                        email_address = EmailAddress(
                            address = os.environ['RECIPIENT_EMAIL'],
                        ),
                    ),
                ],
                cc_recipients = [],
            ),
            save_to_sent_items = False,
        )
        try:
            logging.getLogger().setLevel(logging.ERROR)
            await client.users.by_user_id(os.environ['SEND_AS_EMAIL']).send_mail.post(request_body)
            logging.getLogger().setLevel(logging.INFO)
            logging.info(f"[BHR2ENTRA][{bhrUser['firstName']} {bhrUser['lastName']}] Sent alert email.")
            return True
        except Exception as e:
            logging.error(f"[BHR2ENTRA][{bhrUser['firstName']} {bhrUser['lastName']}] Failed to send alert email: {e}")



if __name__ == "__main__":
    asyncio.run(MSGraph.send_email())