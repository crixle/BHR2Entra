import requests
from dotenv import load_dotenv
import os
import base64
import json

load_dotenv(override=True)

class BHR:
    def __init__(self):
        global BHR_SUB
        global BHR_API_KEY
        global http_req_headers
        try:
            self.BHR_SUB = os.getenv("BHR_SUB")
            self.BHR_API_KEY = (base64.b64encode(f"{os.environ['BHR_API']}:".encode('utf-8'))).decode()
            self.http_req_headers = {"accept": "application/json", "authorization": f"Basic {self.BHR_API_KEY}"}
        except KeyError as err_code:
            raise Exception(f"Missing required environment variable: {err_code}")

    def get_directory(self, fields: list) -> dict:
        url = f"https://{self.BHR_SUB}.bamboohr.com/api/v1/datasets/employee"
        payload = {"fields": fields}
        request = requests.post(url, json=payload, headers=self.http_req_headers)
        match request.status_code:
            case 200:
                return (json.loads(request.text))["data"]
            case _:
                raise Exception(f"[STED] Error getting current directory: {request.status_code} {request.text}")