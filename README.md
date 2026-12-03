# BHR2Entra
### A one-way synchronization tool for employee information from BambooHR to ➡️ Microsoft Entra ID.

#### *This requires an understanding of both BambooHR as well as Entra ID Enterprise Applications.* 
## Prerequisites

1. Create an enterprise application in Entra ID with the following application permissions:`User.ReadWrite.All` `LicenseAssignment.ReadWrite.All` `Mail.Send` `User.ManageIdentities.All` `ProfilePhoto.ReadWrite.All`
   * Ensure that admin consent is granted if applicable.
   * Note the application/client ID, tenant ID, and the app secret.
2. Create a BambooHR Access Level with a non-employee user (requires admin permissions).
   1. Settings > Access Levels
   2. Create or modify and existing Access Level
   3. Permit read-only access to:
      4. `Employee ID` `Status` `First Name` `Last Name` `Preferred Name` `Work Phone` `Job Title` `Department` `Division` `Location` `Reporting to`
      5. `View Only` enabled for Dashboard Access and can view `All Data`
   4. Sign-in with the non-employee user's account and note its API key.

# Build Image
1. `git clone` this repository.
2. `cd BHR2Entra/docker`
3. `docker build -t bhr2entra:latest .` <br>
To update, enter the directory and run `git pull`

## Environment Variables
| Name                | Description                                                              | Required | Type   | Default |
|---------------------|--------------------------------------------------------------------------|----------|--------|---------|
| BHR_API             | API key generated from **Prerequisites - Step 2**.                       | True     | String | N/A     |
| BHR_SUB             | Your BambooHR subdomain. E.g. yourcompany.bamboohr.com                   | True     | String | N/A     |
| TENANT_ID           | Azure subscription tenant ID                                             | True     | String | N/A     |
| APP_CLIENT_ID       | Service account client ID                                                | True     | String | N/A     |
| APP_SECRET_KEY      | Secret key for the app registration.                                     | True     | String | N/A     |
| SEND_AS_EMAIL       | Email to send from when new users are created.                           | True     | String | N/A     |
| RECIPIENT_EMAIL     | Notification email for newly created users.                              | True     | String | N/A     |
| NEW_USER_PASSWORD   | Default password for newly created users.                                | True     | String | N/A     |
| EMAIL_DOMAIN        | Email domain used by all synced staff. Ex: domain.com                    | True     | String | N/A     |
| NO_SUPERVISORS_UPNS | JSON array of user UPNs that don't have supervisors so they are skipped. | False    | String | N/A     |