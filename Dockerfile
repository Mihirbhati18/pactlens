FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY extraction.py pilot.py make_samples.py ./
COPY fixtures ./fixtures
COPY tests ./tests
RUN python -m unittest discover -s tests
ENTRYPOINT ["python","pilot.py"]
