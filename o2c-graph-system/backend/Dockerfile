FROM python:3.9-slim

# Set workspace
WORKDIR /app

# Copy the backend code directly into /app
COPY backend/ /app/

# Install python packages successfully from the backend folder
RUN pip install --no-cache-dir -r requirements.txt

# CRITICAL: Copy the isolated data folder into the container's root so the JSONL loaders can find it!
COPY data/ /data/

# Open port
EXPOSE 8000

# Run the server
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
