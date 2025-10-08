# Use an official Python runtime as a parent image
FROM python:3.11-slim

# Set the working directory
WORKDIR /app

# Install dependencies
RUN pip install fastapi "uvicorn[standard]" neo4j jinja2 httpx

# Copy the current directory contents into the container
COPY . /app

# Command to run the application
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]