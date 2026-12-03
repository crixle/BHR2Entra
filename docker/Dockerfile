# syntax=docker/dockerfile:1

FROM python:3.14.4-slim
WORKDIR /BHR2ENTRA
COPY requirements.txt requirements.txt
RUN apt update && apt upgrade -y && apt autoremove
RUN pip install -r requirements.txt
COPY . .
CMD ["python3", "function_app.py"]


