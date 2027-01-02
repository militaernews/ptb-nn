FROM python:3.14-slim

WORKDIR /bot
COPY /bot .
RUN pip install --no-cache-dir -r ./requirements.txt

CMD ["python", "-m", "main"]